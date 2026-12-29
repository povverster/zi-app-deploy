#!/usr/bin/env bash
# Install once OUTSIDE the checkout as ~/zi-production/promote.sh. Run as ziapp.
# Deploys to production exactly the release that staging last verified. Never automatic.
set -euo pipefail
umask 077
cd "$HOME/zi-production"
exec 9>deploy.lock
flock -n 9 || { echo 'Another production operation holds the lock'; exit 1; }
[[ -f ../zi-staging/current.json ]] || { echo 'Staging has no verified release yet. Nothing changed.'; exit 1; }
release=$(python3 -c 'import json,sys; print(json.dumps(json.load(open(sys.argv[1]))))' ../zi-staging/current.json)
sha=$(python3 -c 'import json,sys; print(json.loads(sys.argv[1])["deploy"])' "$release")
[[ $sha =~ ^[a-f0-9]{40}$ ]]

echo 'Release verified on staging:'
python3 -m json.tool ../zi-staging/current.json
echo 'Running in production now:'
if [[ -f current.json ]]; then python3 -m json.tool current.json; else echo '  nothing'; fi
[[ ! -f ../zi-staging/candidate.json ]] || echo 'Note: a newer staging deployment is running or failed. It is not included.'
read -rp 'Type production to deploy this release: ' answer
[[ $answer == production ]] || { echo 'Nothing changed.'; exit 1; }

cd deploy
test -z "$(git status --porcelain)" || { echo 'The production checkout has local changes. Nothing changed.'; exit 1; }
git fetch --no-tags origin main
git merge-base --is-ancestor "$sha" FETCH_HEAD || { echo 'This release is not on main. Nothing changed.'; exit 1; }
# PostgreSQL reads the tracked init script from inside its container.
(umask 022 && git checkout --quiet --detach "$sha")
printf '%s\n' "$release" | python3 -B scripts/deploy.py production
