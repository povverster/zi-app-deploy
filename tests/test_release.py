import io
import json
import subprocess
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import backup
import deploy
import release
from settings import Site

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
PAYLOAD = {"api": RECORD["image"], "web": RECORD["image"].replace("-api", "-web"), "deploy": SHA}


class ReleaseChecks(unittest.TestCase):
    def test_deploy_is_the_third_release_repository(self):
        self.assertEqual(set(release.SERVICES), {"api", "web", "deploy"})
        self.assertEqual(release.repository("deploy"), "povverster/zi-app-deploy")
        with self.assertRaises(ValueError):
            release.repository("db")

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
        for change in ({"deploy": "c" * 40}, {"command": "untrusted"}, {"api": PAYLOAD["web"]}):
            with self.assertRaises(ValueError):
                deploy.validate_release({**PAYLOAD, **change}, SHA)

    def wait(self, *rounds, heads=None):
        """Every round has the status of the three runs, None without a run, or an error."""
        answers = iter(rounds)
        current = {}

        def latest(service, sha):
            if service == "deploy":
                current["round"] = next(answers)
            if isinstance(current["round"], Exception):
                raise current["round"]
            status = current["round"][release.SERVICES.index(service)]
            return status and {**RUN, "status": status}

        clock = {"now": 0}
        pause = lambda seconds: clock.update(now=clock["now"] + seconds)
        with patch.dict("os.environ", GITHUB_SHA=SHA), patch("release.latest_run", latest), \
                patch("release.head", side_effect=heads or (lambda service: SHA)), \
                patch("release.time.monotonic", lambda: clock["now"]), \
                patch("release.time.sleep", side_effect=pause), patch("sys.stderr", io.StringIO()) as log:
            result = release.tested_heads()
        return result, clock["now"], log.getvalue(), list(answers)

    def test_finished_tests_need_no_waiting(self):
        result, waited, log, _ = self.wait(["completed"] * 3)
        self.assertEqual((result, waited, log), ({s: SHA for s in release.SERVICES}, 0, ""))

    def test_waits_for_the_tests_of_the_other_app(self):
        _, waited, log, left = self.wait(["completed", "completed", None], ["completed", "completed", "queued"],
                                         ["completed", "completed", "in_progress"], ["completed"] * 3)
        self.assertEqual((waited, left), (3 * release.BETWEEN_CHECKS, []))
        self.assertEqual(log, "Waiting for the main CI of: web\n" * 3)

    def test_takes_over_a_merge_that_arrives_while_waiting(self):
        new = "b" * 40
        result, _, _, _ = self.wait(["completed", "in_progress", "completed"], ["completed"] * 3,
                                    heads=[SHA, SHA, SHA, SHA, new, SHA])
        self.assertEqual(result, {"deploy": SHA, "api": new, "web": SHA})

    def test_a_deploy_merge_while_waiting_needs_a_fresh_deployment(self):
        with self.assertRaisesRegex(ValueError, "Deploy changed"):
            self.wait(["completed", "in_progress", "completed"], heads=[SHA, SHA, SHA, "b" * 40, SHA, SHA])

    def test_waiting_ends_and_the_check_still_refuses(self):
        _, waited, _, _ = self.wait(*[["completed", "in_progress", "completed"]] * 200)
        self.assertEqual(waited, release.WAIT_MINUTES * 60)
        for status in ("in_progress", "queued"):
            with self.assertRaisesRegex(ValueError, "wait for the latest main CI"):
                release.validate("api", SHA, [PULL], {**RUN, "status": status, "conclusion": None})

    def test_only_a_first_failed_answer_stops_the_deployment(self):
        failed = subprocess.CalledProcessError(1, "gh")
        with self.assertRaises(subprocess.CalledProcessError):
            self.wait(failed, ["completed"] * 3)
        with patch("release.head", side_effect=failed), self.assertRaises(subprocess.CalledProcessError):
            release.tested_heads()
        _, waited, log, _ = self.wait(["completed", "completed", "in_progress"], failed, ["completed"] * 3)
        self.assertEqual(waited, 2 * release.BETWEEN_CHECKS)
        self.assertIn("an answer from GitHub", log)

    def test_failed_tests_stop_the_deployment_without_waiting(self):
        def answer(service, path):
            repo = {"full_name": release.repository(service)}
            if path.endswith("/pulls"):
                return [{**PULL, "base": {"ref": "main", "repo": repo}}]
            result = "failure" if service == "web" else "success"
            return {"workflow_runs": [{**RUN, "repository": repo, "head_repository": repo, "conclusion": result}]}

        with patch.dict("os.environ", GITHUB_SHA=SHA), patch("release.head", return_value=SHA), \
                patch("release.api", side_effect=answer), patch("release.gh"), patch("release.verify_artifact"), \
                patch("release.Path.read_bytes", return_value=b"{}"), patch("release.time.sleep") as sleep, \
                patch("sys.stderr", io.StringIO()), \
                self.assertRaisesRegex(ValueError, "zi-app-web: wait for the latest main CI"):
            release.main()
        sleep.assert_not_called()

    def test_intervening_merge_aborts_dispatch(self):
        with patch.dict("os.environ", GITHUB_SHA=SHA), patch("release.select", return_value=SHA), \
                patch("release.latest_run", return_value=RUN), \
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
        for name in ("load", "check_site", "backup", "subprocess.run"):
            mock = patch("deploy." + name)
            self.addCleanup(mock.stop)
            setattr(self, name.split(".")[-1], mock.start())

    def test_web_change_skips_migration(self):
        candidate = dict(PAYLOAD, web=PAYLOAD["web"].replace("b"*64, "a"*64))
        deploy.deploy(candidate, "staging", self.root)
        self.backup.assert_not_called()
        self.assertFalse(any("--migrate" in call.args[0] for call in self.run.call_args_list))
        self.assertEqual(json.loads(self.current.read_text()), candidate)
        self.assertEqual(json.loads((self.root / "previous.json").read_text()), PAYLOAD)

    def test_api_change_reads_server_details_and_archives_before_migration(self):
        self.load.return_value = Site("staging", "stage.ziapp.test")
        self.backup.side_effect = backup.backup

        def run(cmd, **options):
            if "psql" in cmd:
                return subprocess.CompletedProcess(cmd, 0, stdout=b"ziapp_staging|190000|8192|f\n")
            if "pg_dump" in cmd:
                options["stdout"].write(b"synthetic dump")
            if "pg_restore" in cmd:
                self.assertEqual(options["stdin"].read(), b"synthetic dump")
            return subprocess.CompletedProcess(cmd, 0)

        self.run.side_effect = run
        candidate = dict(PAYLOAD, api=PAYLOAD["api"].replace("b"*64, "a"*64))
        deploy.deploy(candidate, "staging", self.root)
        events = [event for call in self.run.call_args_list for event in call.args[0]
                  if event in ("stop", "pg_dump", "pg_restore", "--migrate")]
        self.assertEqual(events, ["stop", "pg_dump", "pg_restore", "--migrate"])
        manifest, = (self.root / "backups").glob("*/manifest.json")
        self.assertEqual(json.loads(manifest.read_text())["purpose"], "pre-migration")
        self.assertEqual(json.loads(self.current.read_text()), candidate)

    def test_backup_failure_prevents_migration(self):
        self.backup.side_effect = OSError("failed")
        with self.assertRaises(OSError):
            deploy.deploy(dict(PAYLOAD, api="new"), "staging", self.root)
        self.assertFalse(any("--migrate" in call.args[0] for call in self.run.call_args_list))
        self.assertEqual(json.loads(self.current.read_text()), PAYLOAD)

    def test_migration_failure_is_not_promoted(self):
        def run(cmd, **kwargs):
            if "--migrate" in cmd:
                raise subprocess.CalledProcessError(1, cmd)
        self.run.side_effect = run
        with self.assertRaises(subprocess.CalledProcessError):
            deploy.deploy(dict(PAYLOAD, api="new"), "staging", self.root)
        self.backup.assert_called_once()
        self.check_site.assert_not_called()
        self.assertEqual(json.loads(self.current.read_text()), PAYLOAD)

    def test_failed_health_check_is_not_promoted(self):
        self.check_site.side_effect = RuntimeError("unhealthy")
        with self.assertRaises(RuntimeError):
            deploy.deploy(dict(PAYLOAD, api="new"), "staging", self.root)
        self.assertEqual(json.loads(self.current.read_text()), PAYLOAD)
        self.assertTrue((self.root / "candidate.json").exists())
