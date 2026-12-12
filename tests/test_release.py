import json
import subprocess
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import deploy
import release

SHA = "a" * 40
REPO = release.repository("api")
PULL = {"merged_at": "2026-12-12", "merge_commit_sha": SHA,
        "base": {"ref": "main", "repo": {"full_name": REPO}}}
RUN = {"id": 100, "run_attempt": 2, "path": ".github/workflows/ci.yml",
       "status": "completed", "conclusion": "success", "event": "push",
       "head_branch": "main", "head_sha": SHA, "head_repository": {"full_name": REPO},
       "repository": {"full_name": REPO}}
RECORD = {"image": "ghcr.io/" + REPO + "@sha256:" + "b" * 64, "run": "100",
          "attempt": "2", "sha": SHA}
PAYLOAD = {"api": RECORD["image"], "web": RECORD["image"].replace("-api", "-web"), "infra": SHA}


class ReleaseChecks(unittest.TestCase):
    def test_matching_main_push(self):
        release.validate("api", SHA, [PULL], RUN)
        self.assertEqual(RECORD["image"], release.verify_artifact("api", RUN, RECORD))
        deploy.validate_release(PAYLOAD, SHA)

    def test_pr_is_required(self):
        for pulls in ([], [dict(PULL, merged_at=None)], [dict(PULL, merge_commit_sha="e"*40)],
                      [dict(PULL, base={"ref": "topic"})]):
            with self.assertRaises(ValueError):
                release.validate("api", SHA, pulls, RUN)

    def test_untrusted_and_failed_runs(self):
        for change in ({"path": "other.yml"}, {"event": "pull_request"}, {"head_branch": "feature"},
                       {"conclusion": "failure"}, {"status": "queued"}, {"head_sha": "c" * 40},
                       {"head_repository": {"full_name": "fork/api"}}):
            with self.subTest(change=change), self.assertRaises(ValueError):
                release.validate("api", SHA, [PULL], {**RUN, **change})

    def test_reject_replayed_or_mutable_evidence(self):
        for change in ({"attempt": "1"}, {"run": "99"}, {"sha": "c"*40},
                       {"image": "ghcr.io/" + REPO + ":latest"}, {"image": PAYLOAD["web"]}):
            with self.assertRaises(ValueError):
                release.verify_artifact("api", RUN, {**RECORD, **change})

    def test_vm_rejects_wrong_checkout_or_input(self):
        for change in ({"infra": "c" * 40}, {"command": "untrusted"}, {"api": PAYLOAD["web"]}):
            with self.assertRaises(ValueError):
                deploy.validate_release({**PAYLOAD, **change}, SHA)

    def test_intervening_merge_aborts_dispatch(self):
        with patch.dict("os.environ", GITHUB_SHA=SHA), patch("release.select", return_value=SHA), \
                patch("release.head", side_effect=[SHA, SHA, SHA, SHA, "b"*40]):
            with self.assertRaisesRegex(ValueError, "merge intervened"):
                release.main()


class VmChecks(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.current = self.root / "current.json"
        self.current.write_text(json.dumps(PAYLOAD))
        for name in ("hostname", "check_site", "backup", "subprocess.run"):
            mock = patch("deploy." + name)
            self.addCleanup(mock.stop)
            setattr(self, name.split(".")[-1], mock.start())

    def test_web_change_skips_migration(self):
        candidate = dict(PAYLOAD, web=PAYLOAD["web"].replace("b"*64, "a"*64))
        deploy.deploy(candidate, self.root)
        self.backup.assert_not_called()
        self.assertFalse(any("--migrate" in call.args[0] for call in self.run.call_args_list))
        self.assertEqual(json.loads(self.current.read_text()), candidate)
        self.assertEqual(json.loads((self.root / "previous.json").read_text()), PAYLOAD)

    def test_backup_failure_prevents_migration(self):
        self.backup.side_effect = OSError("failed")
        with self.assertRaises(OSError):
            deploy.deploy(dict(PAYLOAD, api="new"), self.root)
        self.assertFalse(any("--migrate" in call.args[0] for call in self.run.call_args_list))
        self.assertEqual(json.loads(self.current.read_text()), PAYLOAD)

    def test_migration_failure_is_not_promoted(self):
        def run(cmd, **kwargs):
            if "--migrate" in cmd:
                raise subprocess.CalledProcessError(1, cmd)
        self.run.side_effect = run
        with self.assertRaises(subprocess.CalledProcessError):
            deploy.deploy(dict(PAYLOAD, api="new"), self.root)
        self.backup.assert_called_once()
        self.check_site.assert_not_called()
        self.assertEqual(json.loads(self.current.read_text()), PAYLOAD)

    def test_failed_health_check_is_not_promoted(self):
        self.check_site.side_effect = RuntimeError("unhealthy")
        with self.assertRaises(RuntimeError):
            deploy.deploy(dict(PAYLOAD, api="new"), self.root)
        self.assertEqual(json.loads(self.current.read_text()), PAYLOAD)
        self.assertTrue((self.root / "candidate.json").exists())
