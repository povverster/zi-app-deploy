"""Run only on the VM. receive.sh (staging) or promote.sh (production) holds the lock."""
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import time

from release import repository, require
from backup import backup
from settings import compose_command, load, settings_file


def validate_release(release, checkout):
    require(set(release) == {"deploy", "web", "api"}, "Unexpected release fields")
    require(release["deploy"] == checkout and re.fullmatch("[a-f0-9]{40}", checkout),
            "Wrong deployment checkout")
    for service in ("web", "api"):
        prefix = f"ghcr.io/{repository(service)}@sha256:"
        require(re.fullmatch(re.escape(prefix) + "[a-f0-9]{64}", release[service]),
                f"Invalid {service} digest")


def check_site(domain):
    # Go through nginx on this machine, even if public DNS has not converged. Validate TLS.
    for _ in range(45):
        try:
            def read(path):
                return subprocess.check_output(["curl", "--silent", "--fail", "--max-time", "5",
                    "--resolve", f"{domain}:443:127.0.0.1", f"https://{domain}{path}"])
            if (read("/health") == b"Healthy" and b"<title>ZiApp</title>" in read("/portfolios")
                    and json.loads(read("/api/auth/csrf")).get("token")):
                return
        except (subprocess.CalledProcessError, ValueError):
            pass
        time.sleep(3)
    raise RuntimeError("nginx, HTTPS, database readiness, SPA or antiforgery check failed")


def deploy(release, environment, root):
    site = load(environment, root)
    command = compose_command(site, settings_file(environment, root))
    current = root / "current.json"
    previous = json.loads(current.read_text()) if current.exists() else {}
    candidate = root / "candidate.json"
    candidate.write_text(json.dumps(release, indent=2) + "\n")
    env = dict(os.environ, API_IMAGE=release["api"], WEB_IMAGE=release["web"])

    def compose(*args, **kwargs):
        return subprocess.run([*command, *args], check=True, env=env, **kwargs)

    compose("config", "--quiet")
    compose("pull")
    compose("up", "-d", "--wait", "--wait-timeout", "100", "db")
    if release["api"] != previous.get("api"):
        compose("stop", "api")
        backup(compose, root / "backups", site, "pre-migration")
        compose("run", "--rm", "--no-deps", "-T", "api", "--migrate")
    compose("up", "-d", "--pull", "never")
    check_site(site.domain)
    if previous and previous != release:
        (root / "previous.json").write_text(json.dumps(previous, indent=2) + "\n")
    candidate.replace(current)
    print(f"Verified https://{site.domain} and recorded current.json", flush=True)


if __name__ == "__main__":
    os.umask(0o077)
    require(len(sys.argv) == 2, "Use: deploy.py staging|production")
    payload = json.load(sys.stdin)
    validate_release(payload, subprocess.check_output(["git", "rev-parse", "HEAD"], text=True).strip())
    deploy(payload, sys.argv[1], Path.cwd().parent)
