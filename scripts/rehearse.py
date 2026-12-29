"""Run from the deploy root. Starts staging and production side by side in disposable projects.

Uses unique project names, generated accounts and local images only. Python plays the part of
nginx: it connects to the loopback port and says that the browser used HTTPS.
"""
import http.cookiejar
import json
import os
from pathlib import Path
import secrets
import subprocess
import tempfile
import time
import urllib.error
import urllib.request

from backup import backup, restore
from settings import Site

IMAGES = {"API_IMAGE": "zi-staging-check-api:local", "WEB_IMAGE": "zi-staging-check-web:local"}


class Stack:
    def __init__(self, environment, run_id):
        self.site = Site(environment, "localhost")
        self.project = f"zi-check-{run_id}-{environment}"
        self.login = {"email": f"{environment}@example.test", "password": "T1!" + secrets.token_hex(16)}
        # WEB_PORT 0 lets Docker choose a free port.
        self.env = dict(os.environ, **IMAGES, DB_ADMIN_PASSWORD=secrets.token_hex(32),
                        DB_APP_PASSWORD=secrets.token_hex(32), WEB_PORT="0")
        for name in ("ZIAPP_ENVIRONMENT", "SITE_DOMAIN", "EDGE_PREFIX"):
            self.env.pop(name, None)

    def compose(self, *args, project=None, **kwargs):
        return subprocess.run(["docker", "compose", "--env-file", f"{self.site.environment}.env.example",
                               "-p", project or self.project, "-f", "compose.yml", *args],
                              env=self.env, check=True, **kwargs)

    def output(self, *args):
        return self.compose(*args, stdout=subprocess.PIPE).stdout.decode()

    def start(self):
        self.compose("up", "-d", "--wait", "db")
        for _ in range(2):
            self.compose("run", "--rm", "--no-deps", "-T", "api", "--migrate")
        self.compose("up", "-d", "--pull", "never")
        address = self.output("port", "web", "8080").strip()
        if not address.startswith("127.0.0.1:"):
            raise RuntimeError("The web port must listen on loopback only")
        self.url = "http://" + address
        self.ready()
        # Same command as scripts/create-user.sh, which only targets the real projects.
        self.compose("exec", "-T", "api", "dotnet", "ZiApp.Api.dll", "create-user",
                     self.login["email"], "Rehearsal Administrator", "--admin",
                     input=self.login["password"].encode() + b"\n")

    def ready(self):
        for _ in range(45):
            try:
                if Browser(self.url).get("/health") == b"Healthy":
                    return
            except OSError:
                pass
            time.sleep(1)
        raise RuntimeError("Proxy or API readiness failed")

    def down(self, project=None):
        self.compose("down", "--volumes", "--timeout", "10", project=project)


class Browser:
    def __init__(self, url):
        self.url = url
        # The browser sees HTTPS at nginx, so it returns secure cookies.
        policy = http.cookiejar.DefaultCookiePolicy(secure_protocols=("http", "https"))
        self.opener = urllib.request.build_opener(
            urllib.request.ProxyHandler({}),
            urllib.request.HTTPCookieProcessor(http.cookiejar.CookieJar(policy)))
        self.opener.addheaders = [("X-Forwarded-Proto", "https")]

    def get(self, path):
        with self.opener.open(self.url + path, timeout=6) as response:
            return response.read()

    def sign_in(self, login):
        token = json.loads(self.get("/api/auth/csrf"))["token"]
        request = urllib.request.Request(self.url + "/api/auth/login", json.dumps(login).encode(),
                                         {"Content-Type": "application/json", "X-CSRF-TOKEN": token})
        with self.opener.open(request, timeout=10) as response:
            if json.load(response)["email"] != login["email"]:
                raise RuntimeError("Unexpected account")
            return response.headers.get_all("Set-Cookie") or []


def check_site(stack):
    browser = Browser(stack.url)
    if b"<title>ZiApp</title>" not in browser.get("/portfolios"):
        raise RuntimeError("Missing SPA fallback")
    cookies = browser.sign_in(stack.login)
    if not any(c.startswith("ziapp.auth=") and {"secure", "httponly", "samesite=strict"} <=
               {flag.strip().lower() for flag in c.split(";")[1:]} for c in cookies):
        raise RuntimeError("Missing secure authentication cookie")
    print(f"{stack.site.environment}: passed deep link, health, CSRF and login", flush=True)
    return browser


def check_isolation(first, second):
    try:
        Browser(second.url).sign_in(first.login)
    except urllib.error.HTTPError as exc:
        if exc.code != 401:
            raise
    else:
        raise RuntimeError("An account from one environment works in the other")


def refused(expected, action):
    try:
        action()
    except ValueError as exc:
        if expected not in str(exc):
            raise
    else:
        raise RuntimeError(f"Expected a refusal: {expected}")


def check_recovery(stack, other):
    recovery = stack.project + "-restore"

    def isolated(*args, **kwargs):
        return stack.compose(*args, project=recovery, **kwargs)

    with tempfile.TemporaryDirectory() as tmp:
        folder = backup(stack.compose, Path(tmp), stack.site)
        restore(stack.compose, folder, stack.site)
        refused("Wrong environment", lambda: restore(other.compose, folder, other.site, confirm=True))
        try:
            isolated("up", "-d", "--wait", "db")
            restore(isolated, folder, stack.site, confirm=True)
            email = isolated("exec", "-T", "db", "psql", "-U", "ziapp", "-d", stack.site.database,
                             "-Atc", "SELECT email FROM auth_users", stdout=subprocess.PIPE)
            if email.stdout.decode().strip() != stack.login["email"]:
                raise RuntimeError("Restored account missing or unreadable by application")
            refused("empty", lambda: restore(isolated, folder, stack.site, confirm=True))
        finally:
            stack.down(project=recovery)
    print(f"{stack.site.environment}: restored a backup separately. Populated target and "
          "the other environment refused.", flush=True)


def main():
    for image in IMAGES.values():
        subprocess.run(["docker", "image", "inspect", "--format", "{{.Id}}", image], check=True)
    run_id = secrets.token_hex(8)
    staging, production = stacks = [Stack(name, run_id) for name in ("staging", "production")]
    try:
        for stack in stacks:
            stack.start()
        browsers = [check_site(stack) for stack in stacks]
        check_isolation(staging, production)
        check_isolation(production, staging)
        print("Accounts are separate", flush=True)
        check_recovery(staging, production)
        check_recovery(production, staging)
        production.compose("up", "-d", "--force-recreate", "--no-deps", "api")
        production.ready()
        for stack, browser in zip(stacks, browsers):
            if json.loads(browser.get("/api/auth/me"))["email"] != stack.login["email"]:
                raise RuntimeError("Session lost after recreation")
        print("Sessions survived a production API replacement", flush=True)
    except Exception:
        for stack in stacks:
            print(stack.output("ps", "-a"), flush=True)
        raise
    finally:
        for stack in stacks:
            stack.down()


if __name__ == "__main__":
    main()
