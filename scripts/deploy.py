"""Run only on the staging VM, under the receiver's lock."""
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import time

from release import repository, require


def validate_release(release, checkout):
    require(set(release) == {"infra", "web", "api"}, "Unexpected release fields")
    require(release["infra"] == checkout and re.fullmatch("[a-f0-9]{40}", checkout),
            "Wrong infrastructure checkout")
    for service in ("web", "api"):
        prefix = f"ghcr.io/{repository(service)}@sha256:"
        require(re.fullmatch(re.escape(prefix) + "[a-f0-9]{64}", release[service]),
                f"Invalid {service} digest")


def hostname(settings):
    require(settings.stat().st_mode & 0o077 == 0, "Run chmod 600 on staging.env")
    values = dict(line.split("=", 1) for line in settings.read_text().splitlines()
                  if line and not line.startswith("#"))
    domain = values["STAGING_DOMAIN"]
    require(re.fullmatch(r"[a-z0-9][a-z0-9.-]*\.[a-z]{2,}", domain)
            and not domain.endswith(".example.com"), "Use the VM's real hostname without https://")
    for key in ("DB_ADMIN_PASSWORD", "DB_APP_PASSWORD"):
        require(re.fullmatch("[a-f0-9]{64}", values[key]), f"Generate {key} with openssl rand -hex 32")
    require(values["DB_ADMIN_PASSWORD"] != values["DB_APP_PASSWORD"], "Use two distinct passwords")
    return domain


def check_site(domain):
    # Check this machine, even if public DNS has not converged. Validate TLS.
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
    raise RuntimeError("HTTPS, database readiness, SPA or antiforgery check failed")


def backup(compose, directory):
    directory.mkdir(mode=0o700, exist_ok=True)
    path = directory / f"{time.time_ns()}.dump"
    partial = path.with_suffix(".partial")
    with partial.open("xb") as output:
        compose("exec", "-T", "db", "pg_dump", "-U", "postgres", "-Fc", "ziapp_staging", stdout=output)
    with partial.open("rb") as source:
        compose("exec", "-T", "db", "pg_restore", "--list", stdin=source, stdout=subprocess.DEVNULL)
    partial.replace(path)
    print(f"Saved pre-migration backup: {path.name}", flush=True)


def deploy(release, root):
    settings = root / "staging.env"
    domain = hostname(settings)
    current = root / "current.json"
    previous = json.loads(current.read_text()) if current.exists() else {}
    candidate = root / "candidate.json"
    candidate.write_text(json.dumps(release, indent=2) + "\n")
    env = dict(os.environ, API_IMAGE=release["api"], WEB_IMAGE=release["web"])

    def compose(*args, **kwargs):
        subprocess.run(["docker", "compose", "-p", "ziapp-staging", "--env-file", str(settings),
                        "-f", "compose.staging.yml", *args], check=True, env=env, **kwargs)

    compose("config", "--quiet")
    compose("pull")
    compose("up", "-d", "--wait", "--wait-timeout", "100", "db")
    if release["api"] != previous.get("api"):
        compose("stop", "api")
        backup(compose, root / "backups")
        compose("run", "--rm", "--no-deps", "-T", "api", "--migrate")
    compose("up", "-d", "--pull", "never")
    check_site(domain)
    if previous and previous != release:
        (root / "previous.json").write_text(json.dumps(previous, indent=2) + "\n")
    candidate.replace(current)
    print(f"Verified https://{domain} and recorded current.json", flush=True)


if __name__ == "__main__":
    os.umask(0o077)
    payload = json.load(sys.stdin)
    validate_release(payload, subprocess.check_output(["git", "rev-parse", "HEAD"], text=True).strip())
    deploy(payload, Path.cwd().parent)
