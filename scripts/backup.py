"""Database archives shared by deployment, the operator CLI and recovery drills."""
from datetime import datetime, timezone
import hashlib
import json
import os
import re
import secrets
import shutil
import subprocess

from release import require

ROLE = "ziapp"
DUMP = "database.dump"
MANIFEST = "manifest.json"
NAME = re.compile(r"\d{8}T\d{6}\.\d{6}Z-[0-9a-f]{12}")
DB_EXEC = ("exec", "-T", "db")


def query(compose, site, sql):
    result = compose(*DB_EXEC, "psql", "-X", "-v", "ON_ERROR_STOP=1", "-U", "postgres",
                     "-d", site.database, "-Atc", sql, stdout=subprocess.PIPE)
    return result.stdout.decode().strip()


def identify(compose, site):
    row = query(compose, site, "SELECT current_database(), current_setting('server_version_num'), "
                "pg_database_size(current_database()), pg_is_in_recovery()")
    name, version, size, standby = row.split("|")
    require(name == site.database and standby == "f" and int(version) >= 190000,
            f"Expected the primary {site.database} database on PostgreSQL 19 or later")
    return int(version), int(size)


def digest(stream):
    sha = hashlib.sha256()
    for data in iter(lambda: stream.read(1024 * 1024), b""):
        sha.update(data)
    return sha.hexdigest()


def check_archive(compose, source):
    # Render every record to the container's null device. Listing the TOC alone skips data.
    compose(*DB_EXEC, "pg_restore", "--exit-on-error", "--file=/dev/null", stdin=source)


def metadata(folder, site):
    require(NAME.fullmatch(folder.name) and not folder.is_symlink() and folder.is_dir(),
            f"Expected a complete {site.environment} backup folder")
    require({p.name for p in folder.iterdir()} == {DUMP, MANIFEST} and
            all(p.is_file() and not p.is_symlink() for p in folder.iterdir()),
            "Unexpected or missing files in backup")
    info = json.loads((folder / MANIFEST).read_text(encoding="utf-8"))
    require(isinstance(info, dict) and info.get("format") == "ziapp-pg-v1"
            and info.get("id") == folder.name and info.get("environment") == site.environment
            and info.get("hostname") == site.domain and info.get("database") == site.database
            and info.get("purpose") in ("manual", "pre-migration")
            and type(info.get("server_version_num")) is int
            and type(info.get("bytes")) is int and info["bytes"] > 0
            and (folder / DUMP).stat().st_size == info["bytes"],
            "Wrong environment, hostname, database or invalid backup manifest")
    return info


def check_hash(source, info):
    require(digest(source) == info.get("sha256"), "Database archive checksum mismatch")
    source.seek(0)


def retain(directory, site, keep, newest):
    require(2 <= keep <= 9999, "Keep between 2 and 9999 manual backups")
    complete = []
    for folder in sorted(directory.iterdir(), reverse=True):
        if not NAME.fullmatch(folder.name):
            continue
        try:
            info = metadata(folder, site)
            if info["purpose"] != "manual":
                continue
            with (folder / DUMP).open("rb") as source:
                check_hash(source, info)
        except (ValueError, OSError):
            continue
        complete.append(folder)
    require(complete and complete[0] == newest, "Check backup clock and storage before retention")
    for folder in complete[keep:]:
        # Never recursively delete. Unrecognized files, partial and deployment backups stay.
        (folder / DUMP).unlink()
        (folder / MANIFEST).unlink()
        folder.rmdir()
        print(f"Retired manual backup {folder.name}", flush=True)


def backup(compose, directory, site, purpose="manual", keep=None):
    require(purpose in ("manual", "pre-migration"), "Unknown archive purpose")
    require(keep is None or (purpose == "manual" and 2 <= keep <= 9999), "Invalid retention")
    version, size = identify(compose, site)
    directory.mkdir(mode=0o700, parents=True, exist_ok=True)
    require(not directory.is_symlink(), "Choose a real backup directory")
    require(shutil.disk_usage(directory).free >= size + 64 * 1024**2, "Insufficient backup space")
    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S.%fZ")
    name = f"{stamp}-{secrets.token_hex(6)}"
    partial = directory / (name + ".partial")
    final = directory / name
    partial.mkdir(mode=0o700)
    with (partial / DUMP).open("xb") as output:
        compose(*DB_EXEC, "pg_dump", "-U", "postgres", "-Fc", "--no-privileges", site.database,
                stdout=output)
        output.flush()
        os.fsync(output.fileno())
    with (partial / DUMP).open("rb") as source:
        checksum = digest(source)
        length = source.tell()
        require(length > 0, "Empty database dump")
        source.seek(0)
        check_archive(compose, source)
    info = {"format": "ziapp-pg-v1", "id": name, "environment": site.environment,
            "hostname": site.domain, "database": site.database, "server_version_num": version,
            "purpose": purpose, "bytes": length, "sha256": checksum}
    with (partial / MANIFEST).open("x", encoding="utf-8", newline="\n") as output:
        json.dump(info, output, indent=2)
        output.write("\n")
        output.flush()
        os.fsync(output.fileno())
    partial.rename(final)
    print(f"Verified {purpose} backup: {final}", flush=True)
    if keep is not None:
        retain(directory, site, keep, final)
    return final


# A new database initialized by scripts/init-db.sh has only system objects.
EMPTY = """
SELECT NOT (
    EXISTS (SELECT FROM pg_namespace WHERE nspname !~ '^pg_' AND nspname NOT IN ('public','information_schema'))
 OR EXISTS (SELECT FROM pg_class WHERE relnamespace = 'public'::regnamespace)
 OR EXISTS (SELECT FROM pg_proc WHERE pronamespace = 'public'::regnamespace)
 OR EXISTS (SELECT FROM pg_type WHERE typnamespace = 'public'::regnamespace)
 OR EXISTS (SELECT FROM pg_extension WHERE extname <> 'plpgsql')
 OR EXISTS (SELECT FROM pg_largeobject_metadata)
 OR EXISTS (SELECT FROM pg_stat_activity WHERE datname = current_database() AND pid <> pg_backend_pid())
)"""


def restore(compose, folder, site, *, confirm=False):
    info = metadata(folder, site)
    version, _ = identify(compose, site)
    require(info["server_version_num"] // 10000 == version // 10000,
            "Restore using the original PostgreSQL major version")
    with (folder / DUMP).open("rb") as source:
        check_hash(source, info)
        check_archive(compose, source)
        print(f"Verified {folder.name} for {site.domain}", flush=True)
        if not confirm:
            print("Verification only. No data changed.")
            return
        running = compose("ps", "--status", "running", "--services", stdout=subprocess.PIPE)
        require(running.stdout.decode().split() == ["db"], "Only the isolated db may be running")
        require(query(compose, site, EMPTY) == "t", "Target must be empty with no other connections")
        source.seek(0)
        compose(*DB_EXEC, "pg_restore", "-U", ROLE, "-d", site.database, "--no-owner",
                "--no-privileges", "--single-transaction", "--exit-on-error", stdin=source)
    print("Restore committed. Verify the data before starting any applications.")
