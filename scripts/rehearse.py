"""Run from the deploy root. Uses a unique project, generated accounts and local images only."""
import http.cookiejar
import json
import os
from pathlib import Path
import secrets
import ssl
import subprocess
import tempfile
import time
import urllib.request

from backup import backup, restore


def main():
    project = "zi-check-" + secrets.token_hex(8)
    login = {"email": "investor@example.test", "password": "T1!" + secrets.token_hex(16)}
    env = dict(os.environ, DB_ADMIN_PASSWORD=secrets.token_hex(32),
               DB_APP_PASSWORD=secrets.token_hex(32), STAGING_DOMAIN="localhost",
               API_IMAGE="zi-staging-check-api:local",
               WEB_IMAGE="zi-staging-check-web:local", HTTP_LISTEN="127.0.0.1:0",
               HTTPS_LISTEN="127.0.0.1:0")
    base = ["docker", "compose", "--env-file", "staging.env.example",
            "-p", project, "-f", "compose.staging.yml"]

    def compose(*args):
        return subprocess.check_output([*base, *args], env=env)

    for service in ("web", "api"):
        subprocess.run(["docker", "image", "inspect", "--format", "{{.Id}}",
                        env[service.upper() + "_IMAGE"]], check=True)

    try:
        compose("up", "-d", "--wait", "db")
        for _ in range(2):
            compose("run", "--rm", "--no-deps", "-T", "api", "--migrate")
        print("Applied migrations twice", flush=True)
        compose("up", "-d", "--pull", "never")
        port = compose("port", "web", "443").decode().strip().split(":")[-1]
        base_url = "https://localhost:" + port
        with tempfile.TemporaryDirectory() as temporary:
            cert = Path(temporary) / "root.crt"
            for attempt in range(30):
                if subprocess.run([*base, "cp", "web:/data/caddy/pki/authorities/local/root.crt",
                                   str(cert)], env=env, capture_output=True).returncode == 0:
                    break
                time.sleep(1)
            context = ssl.create_default_context(cafile=str(cert))
        jar = http.cookiejar.CookieJar()
        browser = urllib.request.build_opener(urllib.request.ProxyHandler({}),
            urllib.request.HTTPCookieProcessor(jar), urllib.request.HTTPSHandler(context=context))

        def get(path):
            with browser.open(base_url + path, timeout=6) as response:
                return response.read()

        def ready():
            for _ in range(45):
                try:
                    if get("/health") == b"Healthy":
                        return
                except OSError:
                    pass
                time.sleep(1)
            raise RuntimeError("Proxy or API readiness failed")

        ready()
        # Same command as scripts/create-user.sh, which only targets the staging project.
        subprocess.run([*base, "exec", "-T", "api", "dotnet", "ZiApp.Api.dll", "create-user",
                        login["email"], "Rehearsal Administrator", "--admin"],
                       input=login["password"].encode() + b"\n", env=env, check=True)
        if b"<title>ZiApp</title>" not in get("/portfolios"):
            raise RuntimeError("Missing SPA fallback")
        token = json.loads(get("/api/auth/csrf"))["token"]
        request = urllib.request.Request(base_url + "/api/auth/login", json.dumps(login).encode(),
            {"Content-Type": "application/json", "X-CSRF-TOKEN": token})
        with browser.open(request, timeout=10) as response:
            if json.load(response)["email"] != login["email"]:
                raise RuntimeError("Unexpected account")
            cookies = response.headers.get_all("Set-Cookie") or []
        if not any(c.startswith("ziapp.auth=") and {"secure", "httponly", "samesite=strict"} <=
                   {flag.strip().lower() for flag in c.split(";")[1:]} for c in cookies):
            raise RuntimeError("Missing secure authentication cookie")
        print("Passed HTTPS, deep link, health, CSRF and login", flush=True)
        def run(*args, **kwargs):
            return subprocess.run([*base, *args], env=env, check=True, **kwargs)
        with tempfile.TemporaryDirectory() as tmp:
            folder = backup(run, Path(tmp), "localhost")
            restore(run, folder, "localhost")
            recovery = [*base]
            recovery[recovery.index("-p") + 1] = project + "-restore"

            def isolated(*parts, **kwargs):
                return subprocess.run([*recovery, *parts], check=True, env=env, **kwargs)

            try:
                isolated("up", "-d", "--wait", "db")
                restore(isolated, folder, "localhost", confirm=True)
                email = isolated("exec", "-T", "db", "psql", "-U", "ziapp", "-d", "ziapp_staging",
                                 "-Atc", "SELECT email FROM auth_users", stdout=subprocess.PIPE)
                if email.stdout.decode().strip() != login["email"]:
                    raise RuntimeError("Restored account missing or unreadable by application")
                try:
                    restore(isolated, folder, "localhost", confirm=True)
                except ValueError as exc:
                    if "empty" not in str(exc):
                        raise
                else:
                    raise RuntimeError("Second restore should have been refused")
                print("Restored account in a separate stack. Populated target refused.")
            finally:
                isolated("down", "--volumes", "--timeout", "10")
        compose("up", "-d", "--force-recreate", "--no-deps", "api")
        ready()
        if json.loads(get("/api/auth/me"))["email"] != login["email"]:
            raise RuntimeError("Session lost after recreation")
        print("Session survived API replacement", flush=True)
    except Exception:
        print(compose("ps", "-a").decode(), flush=True)
        raise
    finally:
        compose("down", "--volumes", "--timeout", "10")


if __name__ == "__main__":
    main()
