import os
from pathlib import Path
import tempfile
import unittest

from settings import Site, compose_command, load

VALID = {"ZIAPP_ENVIRONMENT": "production", "SITE_DOMAIN": "invest.ziapp.test",
         "DB_ADMIN_PASSWORD": "a" * 64, "DB_APP_PASSWORD": "b" * 64,
         "WEB_PORT": "8082", "EDGE_PREFIX": "172.29.232"}


def example(name):
    text = (Path(__file__).parents[1] / f"{name}.env.example").read_text()
    return dict(line.split("=", 1) for line in text.splitlines() if line and line[0] != "#")


class Settings(unittest.TestCase):
    def test_environments_share_no_names_ports_or_networks(self):
        staging, production = Site("staging", "a.test"), Site("production", "b.test")
        self.assertNotEqual(staging.database, production.database)
        self.assertNotEqual(staging.project, production.project)
        self.assertIn("ziapp-production", compose_command(production, "production.env"))
        first, second = example("staging"), example("production")
        self.assertEqual(set(first), set(VALID))
        self.assertEqual(set(second), set(VALID))
        for key in ("ZIAPP_ENVIRONMENT", "SITE_DOMAIN", "WEB_PORT", "EDGE_PREFIX"):
            self.assertNotEqual(first[key], second[key])

    @unittest.skipUnless(os.name == "posix", "Needs Linux file permissions")
    def test_rejects_unsafe_or_mixed_up_settings(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "production.env"

            def write(values, mode=0o600):
                path.write_text("# comment\n" + "".join(f"{k}={v}\n" for k, v in values.items()))
                path.chmod(mode)

            write(VALID)
            self.assertEqual(load("production", tmp), Site("production", "invest.ziapp.test"))
            for change in ({"ZIAPP_ENVIRONMENT": "staging"}, {"SITE_DOMAIN": "invest.example.com"},
                           {"SITE_DOMAIN": "https://invest.ziapp.test"}, {"DB_APP_PASSWORD": "a" * 64},
                           {"DB_ADMIN_PASSWORD": ""}, {"WEB_PORT": "80"}, {"WEB_PORT": "99999"},
                           {"EDGE_PREFIX": "172.29.232.0"}):
                with self.subTest(change=change), self.assertRaises(ValueError):
                    write({**VALID, **change})
                    load("production", tmp)
            write(VALID, 0o644)
            with self.assertRaisesRegex(ValueError, "chmod"):
                load("production", tmp)
            for environment in ("staging", "other"):
                with self.assertRaises(ValueError):
                    load(environment, tmp)
