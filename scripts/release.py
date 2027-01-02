"""Select one verified set of main commits. The dispatch caller supplies no image or ref."""
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import tempfile
import time

OWNER = "povverster"
SERVICES = ("deploy", "api", "web")
WAIT_MINUTES = 20
BETWEEN_CHECKS = 15


def require(condition, message):
    if not condition:
        raise ValueError(message)


def repository(service):
    require(service in SERVICES, "Unknown repository")
    return f"{OWNER}/zi-app-{service}"


def validate(service, sha, pulls, run):
    repo = repository(service)
    require(re.fullmatch("[0-9a-f]{40}", sha), "Invalid commit")
    require(any(p["merged_at"] and p["merge_commit_sha"] == sha
                and p["base"]["ref"] == "main" and p["base"]["repo"]["full_name"] == repo
                for p in pulls), f"{repo}: main must come from a merged PR")
    require(run["event"] == "push" and run["head_branch"] == "main" and run["head_sha"] == sha
            and run["path"] == ".github/workflows/ci.yml"
            and run["repository"]["full_name"] == repo and run["head_repository"]["full_name"] == repo
            and run["status"] == "completed" and run["conclusion"] == "success",
            f"{repo}: wait for the latest main CI to pass, then retry")
    for key in ("id", "run_attempt"):
        require(type(run[key]) is int and run[key] > 0, "Invalid CI identity")


def verify_artifact(service, run, record):
    prefix = "ghcr.io/" + repository(service) + "@sha256:"
    require(re.fullmatch(re.escape(prefix) + "[0-9a-f]{64}", record["image"])
            and record["sha"] == run["head_sha"] and record["run"] == str(run["id"])
            and record["attempt"] == str(run["run_attempt"]), "Release evidence mismatch")
    return record["image"]


def gh(service, *args):
    token = os.environ["DEPLOY_TOKEN" if service == "deploy" else "SOURCE_READ_TOKEN"]
    require(token, "Missing repository read token")
    env = {k: v for k, v in os.environ.items() if k not in ("SOURCE_READ_TOKEN", "DEPLOY_TOKEN")}
    return subprocess.check_output(["gh", *args], env={**env, "GH_TOKEN": token})


def api(service, path):
    return json.loads(gh(service, "api", f"repos/{repository(service)}/{path}"))


def head(service):
    return api(service, "commits/main")["sha"]


def latest_run(service, sha):
    path = f"actions/workflows/ci.yml/runs?branch=main&event=push&head_sha={sha}&per_page=1"
    runs = api(service, path)["workflow_runs"]
    return runs[0] if runs else None


def current_heads():
    heads = {s: head(s) for s in SERVICES}
    require(heads["deploy"] == os.environ["GITHUB_SHA"], "Deploy changed. Start a fresh deployment.")
    return heads


def tested_heads():
    """After two merges close together, one app asks for a deployment while the other one is still being tested.
    Wait for that and take over newer merges. This decides nothing: select() checks every result."""
    deadline = time.monotonic() + WAIT_MINUTES * 60
    answered = False
    while True:
        try:
            heads = current_heads()
            runs = {s: latest_run(s, heads[s]) for s in SERVICES}
            # GitHub needs a moment to show the run of a new merge.
            waiting = [s for s in SERVICES if not runs[s] or runs[s]["status"] != "completed"]
            answered = True
        except subprocess.CalledProcessError:
            # A wrong token fails at once. Later one failed answer does not matter.
            if not answered:
                raise
            waiting = ["an answer from GitHub"]
        if not waiting or time.monotonic() >= deadline:
            return heads
        print(f"Waiting for the main CI of: {', '.join(waiting)}", file=sys.stderr, flush=True)
        time.sleep(BETWEEN_CHECKS)


def select(service, sha):
    pulls = api(service, f"commits/{sha}/pulls")
    run = latest_run(service, sha)
    require(run, f"No CI for {service} at {sha}")
    validate(service, sha, pulls, run)
    print(f"{service}: {sha} via CI run {run['id']} attempt {run['run_attempt']}", file=sys.stderr)
    if service == "deploy":
        return sha
    with tempfile.TemporaryDirectory() as tmp:
        gh(service, "run", "download", str(run["id"]), "--repo", repository(service),
           "--name", f"staging-release-{run['run_attempt']}", "--dir", tmp)
        return verify_artifact(service, run, json.loads((Path(tmp) / "release.json").read_bytes()))


def main():
    heads = tested_heads()
    release = {s: select(s, heads[s]) for s in SERVICES}
    require(all(head(s) == heads[s] for s in SERVICES), "A merge intervened. Use the newer run.")
    print(json.dumps(release))


if __name__ == "__main__":
    main()
