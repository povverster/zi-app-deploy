"""Settings for one environment. Staging and production never share a name, database or project."""
from dataclasses import dataclass
from pathlib import Path
import re

from release import require

ENVIRONMENTS = ("staging", "production")


@dataclass(frozen=True)
class Site:
    environment: str
    domain: str

    @property
    def database(self):
        return f"ziapp_{self.environment}"

    @property
    def project(self):
        return f"ziapp-{self.environment}"


def settings_file(environment, root):
    require(environment in ENVIRONMENTS, "Use staging or production")
    return Path(root) / f"{environment}.env"


def load(environment, root):
    path = settings_file(environment, root)
    require(path.is_file(), f"Expected {path.name} beside the deployment checkout")
    require(path.stat().st_mode & 0o077 == 0, f"Run chmod 600 on {path.name}")
    values = dict(line.split("=", 1) for line in path.read_text().splitlines()
                  if line and not line.startswith("#"))
    require(values["ZIAPP_ENVIRONMENT"] == environment,
            f"{path.name} must contain ZIAPP_ENVIRONMENT={environment}")
    domain = values["SITE_DOMAIN"]
    require(re.fullmatch(r"[a-z0-9][a-z0-9.-]*\.[a-z]{2,}", domain)
            and not domain.endswith(".example.com"), "Use the site's real hostname without https://")
    for key in ("DB_ADMIN_PASSWORD", "DB_APP_PASSWORD"):
        require(re.fullmatch("[a-f0-9]{64}", values[key]), f"Generate {key} with openssl rand -hex 32")
    require(values["DB_ADMIN_PASSWORD"] != values["DB_APP_PASSWORD"], "Use two distinct passwords")
    require(re.fullmatch(r"\d{4,5}", values["WEB_PORT"]) and 1024 <= int(values["WEB_PORT"]) <= 65535,
            "WEB_PORT must be a free port from 1024 to 65535")
    require(re.fullmatch(r"\d{1,3}(\.\d{1,3}){2}", values["EDGE_PREFIX"]),
            "EDGE_PREFIX is the first three numbers of a private network")
    return Site(environment, domain)


def compose_command(site, settings):
    return ["docker", "--context", "default", "compose", "-p", site.project,
            "--env-file", str(settings), "-f", "compose.yml"]
