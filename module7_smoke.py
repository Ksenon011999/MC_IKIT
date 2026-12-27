"""Deployment smoke on a new temporary SQLite database; run from any directory."""

import http.cookiejar
import json
import os
import secrets
import socket
import subprocess
import sys
import tempfile
import time
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode
from urllib.request import HTTPCookieProcessor, Request, build_opener

ROOT = Path(__file__).resolve().parent
MANAGE = ROOT / "MCIKIT" / "manage.py"
TITLE = "MC IKIT Smoke Event"


def smoke():
    with tempfile.TemporaryDirectory(prefix="mc-ikit-module7-") as directory:
        env = os.environ.copy()
        env.update(
            DJANGO_DEBUG="1",
            DJANGO_DB_ENGINE="sqlite",
            DJANGO_ALLOWED_HOSTS="localhost,127.0.0.1",
            DJANGO_DB_PATH=str(Path(directory) / "smoke.sqlite3"),
            DJANGO_SECRET_KEY=secrets.token_urlsafe(48),
            API_KEY=secrets.token_urlsafe(32),
            API_KEY_USERNAME="module7-smoke",
            SMOKE_PASSWORD=secrets.token_urlsafe(24),
        )

        def manage(*args):
            # The executable and management arguments are controlled by this script.
            return subprocess.check_output(  # noqa: S603
                [sys.executable, str(MANAGE), *args], env=env, cwd=ROOT, text=True
            )

        print(manage("check").strip(), flush=True)
        migrations = manage("migrate", "--noinput")
        print(migrations.strip(), flush=True)
        seed = """
import os
from datetime import timedelta
from django.contrib.auth import get_user_model
from django.utils import timezone
from backend.add_event.models import Event
u = get_user_model().objects.create_user(
    username=os.environ["API_KEY_USERNAME"], password=os.environ["SMOKE_PASSWORD"],
    role="user", Name_User="Smoke User", Number_of_group="TEST"
)
e = Event.objects.create(title_event="MC IKIT Smoke Event", description_Event="Synthetic data",
    event_place="Test hall", event_date=timezone.localdate()+timedelta(days=30), max_members=5)
print(e.pk)
"""
        event_id = int(manage("shell", "-c", seed).strip())
        print(f"Created synthetic event id={event_id}, role=user", flush=True)

        with socket.socket() as sock:
            sock.bind(("127.0.0.1", 0))
            port = sock.getsockname()[1]
        base = f"http://127.0.0.1:{port}"
        jar = http.cookiejar.CookieJar()
        client = build_opener(HTTPCookieProcessor(jar))

        def start():
            # The command is fixed and only the allocated loopback port varies.
            return subprocess.Popen(  # noqa: S603
                [sys.executable, str(MANAGE), "runserver", f"127.0.0.1:{port}", "--noreload"],
                cwd=ROOT,
                env=env,
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
            )

        def stop(process):
            process.terminate()
            try:
                process.wait(timeout=10)
            except subprocess.TimeoutExpired:
                process.kill()
                process.wait()

        def request(path, status, *, data=None, api=False, method=None, log=True):
            headers = {}
            if api:
                headers["X-API-Key"] = env["API_KEY"]
            if data is not None:
                headers["Content-Type"] = "application/x-www-form-urlencoded"
            # base is a fixed HTTP loopback origin; paths are fixed in the script.
            req = Request(base + path, data=data, headers=headers, method=method)  # noqa: S310
            try:
                response = client.open(req, timeout=5)
            except HTTPError as exc:
                response = exc
            with response:
                body = response.read()
                if log:
                    print(f"{req.get_method()} {path} -> {response.code}", flush=True)
                if response.code != status:
                    raise RuntimeError(f"{path}: expected {status}, got {response.code}")
                return body, response.geturl()

        def ready(process):
            for _ in range(60):
                if process.poll() is not None:
                    raise RuntimeError("Django stopped before becoming ready")
                try:
                    request("/", 200, log=False)
                    return
                except (URLError, TimeoutError):
                    time.sleep(0.25)
            raise RuntimeError("Django did not become ready")

        def csrf():
            return next(cookie.value for cookie in jar if cookie.name == "csrftoken")

        def check_count(expected):
            body, _ = request(f"/api/v1/events/{event_id}/", 200, api=True)
            data = json.loads(body)
            if data["title"] != TITLE or data["registered_count"] != expected:
                raise RuntimeError("UI and API data do not match")
            print(f"API title matches; registered_count={expected}", flush=True)

        process = start()
        try:
            ready(process)
            print("Django server ready on loopback", flush=True)
            for path in (
                "/",
                "/main/",
                "/users/login/",
                "/users/register/",
                "/api/docs/",
                "/api/schema/",
                "/static/start_page/css/start_page.css",
            ):
                request(path, 200)
            body, _ = request("/add_event/", 200)
            if TITLE.encode() not in body:
                raise RuntimeError("Event not visible in list")
            body, _ = request("/api/v1/events/", 401)
            if json.loads(body)["status"] != 401:
                raise RuntimeError("Incorrect authentication error")
            check_count(0)
            _, url = request(
                "/users/login/",
                200,
                data=urlencode(
                    {
                        "username": env["API_KEY_USERNAME"],
                        "password": env["SMOKE_PASSWORD"],
                        "csrfmiddlewaretoken": csrf(),
                    }
                ).encode(),
            )
            if not url.endswith("/main/") or not any(c.name == "sessionid" for c in jar):
                raise RuntimeError("Session login failed")
            print("Django session login confirmed", flush=True)
            request("/users/accounts/profile/", 200)
            request("/add_event/create/", 403)
            detail = f"/add_event/{event_id}/"
            request(detail, 200)
            for attempt in (1, 2):
                body, url = request(
                    detail + "register/",
                    200,
                    data=urlencode({"csrfmiddlewaretoken": csrf()}).encode(),
                )
                if not url.endswith(detail) or "Отменить регистрацию".encode() not in body:
                    raise RuntimeError("Registration state not visible in UI")
                print(f"Registration attempt {attempt}: UI shows registered state", flush=True)
                check_count(1)
        finally:
            stop(process)

        process = start()
        try:
            ready(process)
            print("Django restarted with the same temporary database", flush=True)
            check_count(1)
        finally:
            stop(process)
        print("PASS: baseline deployment smoke; no real user data used", flush=True)


if __name__ == "__main__":
    smoke()
