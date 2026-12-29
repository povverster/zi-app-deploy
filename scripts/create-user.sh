#!/usr/bin/env bash
# Create a ZiApp account on the VM. Run as ziapp. Asks for the password.
#   scripts/create-user.sh staging|production someone@example.com "Display Name" [--admin] [--language Ukrainian]
# Guide: docs/03-operations.md#create-a-user
set -euo pipefail
[[ ${1:-} == staging || ${1:-} == production ]] || { echo 'Use: scripts/create-user.sh staging|production <email> <display name> [--admin] [--language English|Ukrainian|Russian]' >&2; exit 2; }
environment=$1
shift
api=$(docker --context default ps -q --filter label=com.docker.compose.project=ziapp-$environment \
  --filter label=com.docker.compose.service=api --filter label=com.docker.compose.oneoff=False)
[[ -n $api && $api != *$'\n'* ]] || { echo "Expected one running $environment API container. Nothing changed." >&2; exit 1; }
# A terminal shows the hidden password prompt. Redirected input supplies one password line.
terminal=()
[[ -t 0 ]] && terminal=(-t)
exec docker --context default exec -i "${terminal[@]}" "$api" dotnet ZiApp.Api.dll create-user "$@"
