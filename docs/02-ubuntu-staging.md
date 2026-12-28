# Ubuntu staging reference

For installation use [Set up ZiApp CI/CD on GitHub and Ubuntu](02-ci-cd-setup-step-by-step.md). This page helps operators identify a setting or service during maintenance.

| Task | Tutorial section |
| --- | --- |
| Set up DNS, Docker and the Linux user | [Step 6](02-ci-cd-setup-step-by-step.md#6-prepare-ubuntu-dns-and-docker) |
| Clone deployment files and read GHCR | [Step 7](02-ci-cd-setup-step-by-step.md#7-give-the-vm-read-access-to-github-and-ghcr) |
| Initialize PostgreSQL | [Step 8](02-ci-cd-setup-step-by-step.md#8-configure-the-database) |
| Create an account | [Create a user](03-operations.md#create-a-user) |
| Restrict the Actions key | [Step 9](02-ci-cd-setup-step-by-step.md#9-give-github-actions-restricted-ssh-access) |
| Add secrets to GitHub | [Step 10](02-ci-cd-setup-step-by-step.md#10-configure-github-environments-and-secrets) |
| Deploy and verify the site | [Step 11](02-ci-cd-setup-step-by-step.md#11-run-the-first-deployment) |
| Run a backup and restore drill | [Operator guide](06-backup-and-restore.md) |

## Which machine owns which files?

| Location | Contents | Update method |
| --- | --- | --- |
| Administrator's computer | Personal SSH key and trusted operator tools | Keep private. Never share your administrator login. |
| GitHub Actions | Application build logs and release evidence | Rebuild via CI. Never edit the release artifact. |
| GitHub staging environments | Two dispatch tokens, a source reader and restricted SSH settings split across three repos | Rotate in the owning repository and verify a new run. |
| `/home/ziapp/zi-staging/deploy` | Deployment Git checkout | A reviewed deployment advances the clean checkout to a specific commit. |
| `~/zi-staging/receive.sh` | Installed SSH receiver | Reinstall manually after review while idle. See [operations](03-operations.md#pause-recover-and-roll-back). |
| `~/zi-staging/staging.env` | Hostname and database settings | Edit privately as `ziapp`. Mode `600`. Never overwrite with the template. |
| `~/zi-staging/backups` | Default database backup folders | Maintain private off-host copies. Check restore and retention separately. |
| `~/zi-staging/current.json`, `previous.json`, `candidate.json` | Last verified release, preceding distinct release and pending attempt | Compare with running containers after failure. Never edit to force a rollback. |
| Docker volumes | PostgreSQL, Data Protection keys, Caddy certificates and configuration | Preserve across upgrades. Database dumps do not include the other volumes. |

## Network checklist

- DNS **A** points to the VM. Keep **AAAA** only with a working IPv6 route. Caddy uses the hostname in `STAGING_DOMAIN`. Changing DNS alone does not reconfigure the containers.
- Allow public TCP 80 and 443 to the web container and controlled SSH access to administrators and the Actions runner. The VM needs outbound DNS, HTTPS and GitHub SSH access. Keep API and PostgreSQL off public ports.
- The web server forwards same-origin API requests to `api`. The API connects to `db` on the internal network using role `ziapp` in `ziapp_staging`. The database administrator is `postgres`. Do not use the local developer `zi_app` credentials.
- The web address defaults to `172.29.231.10` on the Compose network. If the subnet conflicts with an existing route, choose a free private /24 and set `EDGE_PREFIX` to its first three octets. Review the resulting trusted proxy address and schedule a controlled network change.
- Use `docker --context default ps --filter label=com.docker.compose.project=ziapp-staging` to identify the correct containers. Use the [symptom table](03-operations.md#find-the-problem) for failed checks. Never share resolved settings, tokens, cookies, dumps or unredacted logs.

## Credential rotation

Keep a private inventory with owner, purpose, expiry and last verification. Issue replacement access with the same limited scope. Test one credential at a time. For an SSH host key change use the provider console to verify the replacement fingerprint. For a changed deploy key reinstall only the corresponding public entry. Revoke the old credential after a successful verification, or immediately on compromise. Coordinate database role password rotation with the stored settings and API restart. Editing the file alone cannot change a password on an initialized volume.
