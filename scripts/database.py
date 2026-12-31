"""Manual Ubuntu backups. Use the same exclusive lock as receive.sh and promote.sh."""
import argparse
import os
from pathlib import Path
import subprocess
import sys

from backup import backup, restore
from release import require
from settings import ENVIRONMENTS, compose_command, load, settings_file


def main():
    import fcntl

    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    save = commands.add_parser("backup")
    save.add_argument("environment", choices=ENVIRONMENTS)
    save.add_argument("--destination", type=Path)
    save.add_argument("--keep", type=int)
    recover = commands.add_parser("restore")
    recover.add_argument("environment", choices=ENVIRONMENTS)
    recover.add_argument("folder", type=Path)
    recover.add_argument("--confirm-restore", action="store_true",
                         help="Apply the verified archive to a fresh isolated database")
    args = parser.parse_args()
    checkout = Path(__file__).resolve().parents[1]
    root = checkout.parent
    settings = settings_file(args.environment, root)
    require(settings.is_file(), f"Expected {settings.name} beside the deployment checkout")
    os.umask(0o077)
    with (root / "deploy.lock").open("a") as lock:
        try:
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError as exc:
            raise ValueError("Another deployment or database operation is running") from exc
        site = load(args.environment, root)
        command = compose_command(site, settings)
        # Use the VM's local Docker socket. No pull, start, migration or image change.
        # Compose requires syntactically valid placeholders for the stopped app services.
        env = {"HOME": os.environ["HOME"], "PATH": os.environ["PATH"],
               "API_IMAGE": "unused-api:local", "WEB_IMAGE": "unused-web:local"}
        def compose(*parts, **kwargs):
            return subprocess.run([*command, *parts], cwd=checkout, env=env, check=True, **kwargs)
        if args.command == "backup":
            directory = args.destination or root / "backups"
            require(directory.is_absolute() and not directory.resolve().is_relative_to(checkout),
                    "Choose an absolute destination outside the checkout")
            backup(compose, directory, site, keep=args.keep)
        else:
            restore(compose, args.folder, site, confirm=args.confirm_restore)


if __name__ == "__main__":
    try:
        main()
    except (OSError, ValueError, KeyError, subprocess.CalledProcessError) as exc:
        sys.exit(f"Database operation failed: {exc}")
