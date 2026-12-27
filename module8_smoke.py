"""Smoke of Compose on a unique disposable project and database volume."""

import argparse
import json
import os
import secrets
import socket
import subprocess
import tempfile
from pathlib import Path
from urllib.error import HTTPError
from urllib.request import Request, urlopen

ROOT = Path(__file__).resolve().parent
TITLE = "MC IKIT container smoke"


def smoke(image):
    project = f"mcikit-module8-{secrets.token_hex(5)}"
    token = secrets.token_hex(32)
    with tempfile.TemporaryDirectory(prefix="mcikit-module8-") as directory:
        with socket.socket() as sock:
            sock.bind(("127.0.0.1", 0))
            port = sock.getsockname()[1]
        env_file = Path(directory) / "compose.env"
        env_file.write_text(
            "\n".join(
                [
                    f"DJANGO_SECRET_KEY={secrets.token_hex(32)}",
                    "DJANGO_DEBUG=1",
                    "DJANGO_ALLOWED_HOSTS=127.0.0.1,localhost",
                    "DB_NAME=mc_ikit",
                    "DB_USER=mc_ikit",
                    f"DB_PASSWORD={secrets.token_hex(32)}",
                    f"API_KEY={token}",
                    "API_KEY_USERNAME=module8-smoke",
                    f"APP_PORT={port}",
                    "EMAIL_HOST_USER=",
                    "EMAIL_HOST_PASSWORD=",
                ]
            )
            + "\n",
            encoding="utf-8",
        )
        env_file.chmod(0o600)
        # Clear inherited interpolation values so the disposable settings take priority.
        env = os.environ.copy()
        for name in (
            "DJANGO_SECRET_KEY",
            "DJANGO_DEBUG",
            "DJANGO_ALLOWED_HOSTS",
            "DB_NAME",
            "DB_USER",
            "DB_PASSWORD",
            "API_KEY",
            "API_KEY_USERNAME",
            "APP_PORT",
            "COMPOSE_FILE",
            "COMPOSE_PROJECT_NAME",
            "COMPOSE_PROFILES",
        ):
            env.pop(name, None)
        env.update(APP_IMAGE=image, APP_ENV_FILE=str(env_file))
        command = [
            "docker",
            "compose",
            "--project-name",
            project,
            "--project-directory",
            str(ROOT),
            "--env-file",
            str(env_file),
            "-f",
            str(ROOT / "docker-compose.yml"),
        ]

        def compose(*args, capture=False, check=True):
            # Commands are fixed by this script and target the unique project.
            result = subprocess.run(  # noqa: S603
                command + list(args),
                cwd=ROOT,
                env=env,
                check=check,
                text=True,
                capture_output=capture,
            )
            return result.stdout.strip() if capture else ""

        base = f"http://127.0.0.1:{port}"

        def http(path, status, *, data=None, method=None, api=False):
            headers = {}
            if api:
                headers["X-API-Key"] = token
            if data is not None:
                headers["Content-Type"] = "application/json"
                data = json.dumps(data).encode()
            # A fixed loopback HTTP address and fixed API paths only.
            req = Request(base + path, data=data, method=method, headers=headers)  # noqa: S310
            try:
                response = urlopen(req, timeout=10)  # noqa: S310
            except HTTPError as exc:
                response = exc
            with response:
                print(f"{req.get_method()} {path} -> {response.code}", flush=True)
                if response.code != status:
                    raise RuntimeError(f"Expected {status}, got {response.code} for {path}")
                return response.read()

        try:
            compose("up", "-d", "--wait", "--wait-timeout", "180", "--no-build")
            compose("ps")
            seed = """
from django.contrib.auth import get_user_model
from django.db import connection
assert connection.vendor == "postgresql"
u = get_user_model().objects.create_user(username="module8-smoke", role="pro_user")
print(u.pk)
"""
            user_id = int(
                compose(
                    "exec",
                    "-T",
                    "app",
                    "python",
                    "MCIKIT/manage.py",
                    "shell",
                    "-c",
                    seed,
                    capture=True,
                )
            )
            print("PostgreSQL connection confirmed; created synthetic user", flush=True)
            http("/", 200)
            http("/add_event/", 200)
            http("/static/start_page/css/start_page.css", 200)
            http("/api/v1/events/", 401)
            created = json.loads(
                http(
                    "/api/v1/events/",
                    201,
                    method="POST",
                    api=True,
                    data={
                        "title": TITLE,
                        "description": "Synthetic smoke event",
                        "place": "Test hall",
                        "date": "2099-01-01",
                        "time": "12:00",
                        "max_members": 5,
                    },
                )
            )
            event_id = created["id"]
            registration = f"/api/v1/events/{event_id}/registrations/{user_id}/"
            http(registration, 201, method="PUT", api=True, data={})
            http(registration, 200, method="PUT", api=True, data={})

            def check_event():
                event = json.loads(http(f"/api/v1/events/{event_id}/", 200, api=True))
                if event["title"] != TITLE or event["registered_count"] != 1:
                    raise RuntimeError("Unexpected event or registration count")
                if TITLE.encode() not in http("/add_event/", 200):
                    raise RuntimeError("Event absent in UI")
                print("Event visible; registered_count=1", flush=True)

            check_event()
            compose("restart", "db")
            compose("up", "-d", "--wait", "--wait-timeout", "180", "--no-build", "db")
            compose("restart", "app")
            compose("up", "-d", "--wait", "--wait-timeout", "180", "--no-build")
            print("Containers restarted; verifying persisted data", flush=True)
            check_event()
            compose("down")  # Named volumes stay intact.
            compose("up", "-d", "--wait", "--wait-timeout", "180", "--no-build")
            compose("ps")
            print("Containers recreated with the same named volume", flush=True)
            check_event()
            print("PASS: Compose startup, API workflow, repeat PUT and persistence", flush=True)
        finally:
            # Removes only this run's randomly named, disposable project/volumes.
            compose("down", "--volumes", "--remove-orphans", check=False)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--image", default="mc-ikit:module8", help="Previously built local app image"
    )
    smoke(parser.parse_args().image)
