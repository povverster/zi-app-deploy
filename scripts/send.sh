#!/usr/bin/env bash
set -euo pipefail
umask 077
: "${SSH_HOST:?}" "${SSH_USER:?}" "${SSH_PRIVATE_KEY:?}" "${SSH_KNOWN_HOSTS:?}"
port=${SSH_PORT:-22}
[[ $SSH_HOST =~ ^[a-zA-Z0-9][a-zA-Z0-9.-]*$ && $SSH_USER =~ ^[a-z_][a-z0-9_-]*$ && $port =~ ^[0-9]{1,5}$ ]]
dir=$(mktemp -d)
trap 'rm -f "$dir/key" "$dir/known_hosts"; rmdir "$dir"' EXIT
printf '%s\n' "$SSH_PRIVATE_KEY" > "$dir/key"
printf '%s\n' "$SSH_KNOWN_HOSTS" > "$dir/known_hosts"
unset SSH_PRIVATE_KEY SSH_KNOWN_HOSTS
ssh -T -i "$dir/key" -p "$port" -o IdentitiesOnly=yes -o BatchMode=yes \
  -o ConnectTimeout=20 -o StrictHostKeyChecking=yes -o UserKnownHostsFile="$dir/known_hosts" \
  "$SSH_USER@$SSH_HOST" ziapp-stage < "$1"
