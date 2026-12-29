import json
from pathlib import Path
import subprocess
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import Mock, patch

from backup import backup, restore, DUMP, MANIFEST
from settings import Site


class Archives(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.directory = Path(tmp.name)
        self.site = Site("staging", "stage.test")
        self.running = b"db\n"
        self.empty = True
        self.read_error = False
        self.writes = []
        self.compose = Mock(side_effect=self.run_compose)

    def run_compose(self, *args, **options):
        if "pg_dump" in args:
            options["stdout"].write(b"PGDMP-example")
        elif "pg_restore" in args:
            if self.read_error:
                raise subprocess.CalledProcessError(1, args)
            if "-d" in args:
                self.writes.append((args, options["stdin"].read()))
        elif "psql" in args:
            if "pg_database_size" in args[-1]:
                return SimpleNamespace(stdout=b"ziapp_staging|190000|4096|f\n")
            return SimpleNamespace(stdout=b"t" if self.empty else b"f")
        elif args[0] == "ps":
            return SimpleNamespace(stdout=self.running)
        else:
            self.fail(str(args))

    def save(self, **kwargs):
        return backup(self.compose, self.directory, self.site, **kwargs)

    def test_verify_then_atomic_restore_under_app_role(self):
        folder = self.save()
        restore(self.compose, folder, self.site)
        self.assertFalse(self.writes)
        restore(self.compose, folder, self.site, confirm=True)
        (args, data), = self.writes
        self.assertIn("--single-transaction", args)
        self.assertIn("--exit-on-error", args)
        self.assertEqual(args[args.index("-U") + 1], "ziapp")
        self.assertNotIn("--clean", args)
        self.assertEqual(data, b"PGDMP-example")

    def test_wrong_target_or_major_fails_closed(self):
        folder = self.save()
        manifest = folder / MANIFEST
        original = json.loads(manifest.read_text())
        for key, bad in (("hostname", "other.test"), ("environment", "production"),
                         ("database", "zi_app"), ("server_version_num", 180006),
                         ("id", "other"), ("bytes", -1)):
            with self.subTest(key=key), self.assertRaises(ValueError):
                manifest.write_text(json.dumps({**original, key: bad}))
                restore(self.compose, folder, self.site, confirm=True)
        self.assertFalse(self.writes)

    def test_changed_archive_never_reaches_postgres(self):
        folder = self.save()
        (folder / DUMP).write_bytes(b"PGDMP-changed")
        self.compose.reset_mock()
        with self.assertRaisesRegex(ValueError, "checksum"):
            restore(self.compose, folder, self.site, confirm=True)
        self.assertFalse(any("pg_restore" in call.args for call in self.compose.call_args_list))

    def test_apps_and_existing_objects_block_restore(self):
        folder = self.save()
        for state in (b"db\napi\n", b"web\ndb\n", b""):
            self.running = state
            with self.assertRaisesRegex(ValueError, "isolated"):
                restore(self.compose, folder, self.site, confirm=True)
        self.running = b"db\n"
        self.empty = False
        with self.assertRaisesRegex(ValueError, "empty"):
            restore(self.compose, folder, self.site, confirm=True)
        self.assertFalse(self.writes)

    def test_incomplete_dump_is_not_published_or_pruned(self):
        older = [self.save() for _ in range(3)]
        self.read_error = True
        with self.assertRaises(subprocess.CalledProcessError):
            self.save(keep=2)
        for folder in older:
            self.assertTrue(folder.is_dir())
        partial, = self.directory.glob("*.partial")
        with self.assertRaises(ValueError):
            restore(self.compose, partial, self.site, confirm=True)

    def test_retention_only_removes_matching_verified_manual_backups(self):
        before = self.save(purpose="pre-migration")
        unrelated = self.save()
        (unrelated / "other").touch()
        damaged = self.save()
        (damaged / DUMP).write_bytes(b"PGDMP-changed")
        old, recent = self.save(), self.save()
        newest = self.save(keep=2)
        self.assertFalse(old.exists())
        for folder in (before, unrelated, damaged, recent, newest):
            self.assertTrue(folder.exists())

    def test_reject_low_space_and_invalid_retention_before_writing(self):
        with self.assertRaises(ValueError):
            self.save(keep=1)
        with patch("backup.shutil.disk_usage", return_value=SimpleNamespace(free=1)):
            with self.assertRaisesRegex(ValueError, "space"):
                self.save()
        self.assertEqual(list(self.directory.iterdir()), [])
