#!/usr/bin/env bash
# Install once OUTSIDE the checkout as the forced command for the Actions SSH key.
set -euo pipefail
umask 077
[[ ${SSH_ORIGINAL_COMMAND:-} == ziapp-stage ]] || exit 1
cd /opt/ziapp/staging
exec 9>deploy.lock
flock -n 9 || { echo 'Another deployment holds the staging lock'; exit 1; }
IFS= read -r -t 30 -n 2048 release
sha=$(python3 -c 'import json,sys; print(json.loads(sys.argv[1])["deploy"])' "$release")
[[ $sha =~ ^[a-f0-9]{40}$ ]]
cd deploy
test -z "$(git status --porcelain)"
git fetch --no-tags origin main
test "$(git rev-parse FETCH_HEAD)" = "$sha" || { echo 'Stale deploy revision'; exit 1; }
# PostgreSQL reads the tracked init script from inside its container.
# Keep secrets outside this checkout and make tracked files readable there.
(umask 022 && git merge --ff-only FETCH_HEAD)
test "$(git rev-parse HEAD)" = "$sha"
printf '%s\n' "$release" | python3 -B scripts/deploy.py staging
