#!/usr/bin/env python3
"""Back up and verify the SQLite database used by MC_IKIT."""

import argparse
import hashlib
import json
import re
import sqlite3
import subprocess
import tempfile
from contextlib import closing
from datetime import UTC, datetime
from pathlib import Path

BACKUP_ID = re.compile(r"[0-9]{8}T[0-9]{12}Z-(full|diff)")


def backup_id(value):
    if not BACKUP_ID.fullmatch(value):
        raise ValueError(f"Недопустимый идентификатор копии: {value}")
    return value


def run(*arguments):
    # Call sites choose the executable and pass paths as discrete arguments.
    subprocess.run(arguments, check=True)  # noqa: S603


def sha256(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def read_only(path):
    return sqlite3.connect(f"{path.resolve().as_uri()}?mode=ro", uri=True)


def inspect_database(path):
    with closing(read_only(path)) as db, db:
        db.execute("BEGIN")
        if db.execute("PRAGMA integrity_check").fetchall() != [("ok",)]:
            raise ValueError("Нарушена целостность SQLite")
        if db.execute("PRAGMA foreign_key_check").fetchone():
            raise ValueError("Обнаружены нарушения внешних ключей")
        schema = db.execute(
            "SELECT type, name, tbl_name, sql FROM sqlite_schema ORDER BY type, name"
        ).fetchall()
        counts = {}
        for kind, name, *_ in schema:
            if kind == "table" and not name.startswith("sqlite_"):
                identifier = '"' + name.replace('"', '""') + '"'
                query = f"SELECT COUNT(*) FROM {identifier}"  # noqa: S608
                counts[name] = db.execute(query).fetchone()[0]
    return {
        "schema_sha256": hashlib.sha256(json.dumps(schema).encode()).hexdigest(),
        "row_counts": counts,
    }


def copy_file(source, destination):
    run("rclone", "copyto", "--immutable", str(source), str(destination))


def unpack(directory, identifier, output):
    bundle = directory / backup_id(identifier)
    manifest = json.loads((bundle / "manifest.json").read_text())
    if manifest["id"] != identifier or manifest["kind"] != identifier.rsplit("-", 1)[1]:
        raise ValueError("Тип или идентификатор копии не совпадает с манифестом")
    payload = bundle / "database.zst"
    if manifest["kind"] == "full":
        run("zstd", "-qd", str(payload), "-o", str(output))
    else:
        baseline = backup_id(manifest["baseline"])
        if not baseline.endswith("-full"):
            raise ValueError("Для разностной копии требуется полная база")
        full_path = output.parent / "baseline.sqlite3"
        unpack(directory, baseline, full_path)
        run("zstd", "-qd", f"--patch-from={full_path}", str(payload), "-o", str(output))
    if sha256(output) != manifest["sha256"]:
        raise ValueError(f"SHA-256 восстановленной базы не совпадает: {identifier}")
    return manifest


def upload_bundle(directory, identifier, remote):
    bundle = directory / identifier
    for filename in ("database.zst", "manifest.json"):
        copy_file(bundle / filename, f"{remote.rstrip('/')}/{identifier}/{filename}")


def backup(args):
    directory = args.local.resolve()
    directory.mkdir(mode=0o700, parents=True, exist_ok=True)
    identifier = datetime.now(UTC).strftime("%Y%m%dT%H%M%S%fZ") + f"-{args.kind}"
    with tempfile.TemporaryDirectory(dir=directory) as work_dir:
        work = Path(work_dir)
        snapshot = work / "snapshot.sqlite3"
        with (
            closing(read_only(args.source)) as source,
            closing(sqlite3.connect(snapshot)) as target,
        ):
            source.backup(target)
        staged = work / "bundle"
        staged.mkdir(mode=0o700)
        manifest = {
            "id": identifier,
            "kind": args.kind,
            "sha256": sha256(snapshot),
            **inspect_database(snapshot),
        }
        flags = []
        if args.kind == "diff":
            full_copies = sorted(
                path.name
                for path in directory.glob("*-full")
                if BACKUP_ID.fullmatch(path.name) and (path / "manifest.json").is_file()
            )
            if not full_copies:
                raise ValueError("Сначала создайте полную копию")
            manifest["baseline"] = full_copies[-1]
            baseline = work / "full.sqlite3"
            unpack(directory, full_copies[-1], baseline)
            flags.append(f"--patch-from={baseline}")
        run("zstd", "-q", *flags, str(snapshot), "-o", str(staged / "database.zst"))
        (staged / "manifest.json").write_text(json.dumps(manifest, indent=2) + "\n")
        staged.rename(directory / identifier)
    print(f"Локальная копия: {identifier}", flush=True)
    if args.remote:
        if manifest.get("baseline"):
            upload_bundle(directory, manifest["baseline"], args.remote)
        upload_bundle(directory, identifier, args.remote)
        print(f"Вторая копия передана: {identifier}")


def download_bundle(directory, identifier, remote):
    bundle = directory / backup_id(identifier)
    bundle.mkdir()
    for filename in ("manifest.json", "database.zst"):
        copy_file(f"{remote.rstrip('/')}/{identifier}/{filename}", bundle / filename)
    return json.loads((bundle / "manifest.json").read_text())


def restore(args):
    identifier = backup_id(args.id)
    output = args.output.parent.resolve() / args.output.name
    with tempfile.TemporaryDirectory(dir=output.parent) as work_dir:
        work = Path(work_dir)
        directory = args.local.resolve() if args.local else work
        if args.remote:
            manifest = download_bundle(directory, identifier, args.remote)
            if identifier.endswith("-diff"):
                baseline = backup_id(manifest["baseline"])
                if not baseline.endswith("-full"):
                    raise ValueError("Для разностной копии требуется полная база")
                download_bundle(directory, baseline, args.remote)
        candidate = work / "restored.sqlite3"
        manifest = unpack(directory, identifier, candidate)
        check = inspect_database(candidate)
        if any(value != manifest[key] for key, value in check.items()):
            raise ValueError("Структура или количество строк отличается от снимка")
        # A hard link publishes the verified result atomically and refuses an existing path.
        candidate.chmod(0o600)
        output.hardlink_to(candidate)
    print(json.dumps({"backup_id": identifier, "sha256": manifest["sha256"], **check}, indent=2))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    subcommands = parser.add_subparsers(dest="command", required=True)
    create = subcommands.add_parser("backup")
    create.add_argument("--kind", choices=("full", "diff"), required=True)
    create.add_argument("--source", type=Path, required=True)
    create.add_argument("--local", type=Path, required=True)
    create.add_argument("--remote")
    create.set_defaults(action=backup)
    recover = subcommands.add_parser("restore")
    location = recover.add_mutually_exclusive_group(required=True)
    location.add_argument("--local", type=Path)
    location.add_argument("--remote")
    recover.add_argument("--id", required=True)
    recover.add_argument("--output", type=Path, required=True)
    recover.set_defaults(action=restore)
    args = parser.parse_args()
    try:
        args.action(args)
    except (OSError, sqlite3.Error, ValueError, KeyError, subprocess.CalledProcessError) as error:
        parser.exit(1, f"Ошибка: {error}\n")


if __name__ == "__main__":
    main()
