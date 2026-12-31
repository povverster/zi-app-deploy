import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

import database
from settings import Site
from test_settings import VALID


@unittest.skipUnless(os.name == "posix", "Needs Linux file permissions and locks")
class Commands(unittest.TestCase):
    """Runs the commands behind backup.sh and restore.sh, without Docker."""

    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name).resolve()
        settings = self.root / "production.env"
        settings.write_text("".join(f"{k}={v}\n" for k, v in VALID.items()))
        settings.chmod(0o600)
        self.site = Site("production", VALID["SITE_DOMAIN"])

    def run_command(self, *args):
        script = self.root / "deploy" / "scripts" / "database.py"
        with patch("database.__file__", str(script)), patch("sys.argv", ["database.py", *args]), \
                patch("database.backup") as save, patch("database.restore") as recover:
            database.main()
        return save, recover

    def test_backup_command(self):
        save, recover = self.run_command("backup", "production")
        self.assertEqual(save.call_args.args[1:], (self.root / "backups", self.site))
        self.assertEqual(save.call_args.kwargs, {"keep": None})
        recover.assert_not_called()

    def test_restore_command_only_verifies_by_default(self):
        folder = self.root / "backups" / "example"
        save, recover = self.run_command("restore", "production", str(folder))
        self.assertEqual(recover.call_args.args[1:], (folder, self.site))
        self.assertEqual(recover.call_args.kwargs, {"confirm": False})
        save.assert_not_called()
        _, recover = self.run_command("restore", "production", str(folder), "--confirm-restore")
        self.assertEqual(recover.call_args.kwargs, {"confirm": True})
