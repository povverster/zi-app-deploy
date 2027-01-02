# Ubuntu server reference

For installation use [Set up ZiApp CI/CD on GitHub and Ubuntu](02-ci-cd-setup-step-by-step.md). This page helps operators identify a setting or service during maintenance.

Staging and production run on the same VM. The tables use staging names. For production replace `staging` with `production` in folders, settings, containers and database names. The [differences](#staging-and-production) are below.

| Task | Tutorial section |
| --- | --- |
| Set up DNS, Docker and the Linux user | [Step 6](02-ci-cd-setup-step-by-step.md#6-prepare-ubuntu-dns-and-docker) |
| Clone deployment files and read GHCR | [Step 7](02-ci-cd-setup-step-by-step.md#7-give-the-vm-read-access-to-github-and-ghcr) |
| Initialize PostgreSQL | [Step 8](02-ci-cd-setup-step-by-step.md#8-configure-the-database) |
| Create an account | [Create a user](03-operations.md#create-a-user) |
| Configure nginx and certificates | [Step 8](02-ci-cd-setup-step-by-step.md#configure-nginx-and-https) |
| Set up or update production | [Step 17](02-ci-cd-setup-step-by-step.md#17-add-production) |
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
| `/opt/ziapp/staging/deploy` | Deployment Git checkout | A reviewed deployment advances the clean checkout to a specific commit. |
| `/opt/ziapp/staging/receive.sh` | Installed SSH receiver | Update it by hand. See [the steps](03-operations.md#update-the-vm-after-a-change-on-github). |
| `/opt/ziapp/staging/staging.env` | Hostname and database settings | Edit privately as `ziapp`. Mode `600`. Never overwrite with the template. |
| `/opt/ziapp/staging/backups` | Default database backup folders | Maintain private off-host copies. Check restore and retention separately. |
| `/opt/ziapp/staging/current.json`, `previous.json`, `candidate.json` | Last verified release, preceding distinct release and pending attempt | Compare with running containers after failure. Never edit to force a rollback. |
| `/etc/nginx/sites-available/ziapp-*.conf`, `/etc/letsencrypt` | Public HTTPS sites and certificates | Edit as administrator. Run `sudo nginx -t` before every reload. Certbot renews certificates. |
| `/var/log/vhosts/ban-controlled/invest_staging_zorjd_com` | nginx access and error logs. Production uses `invest_zorjd_com` | Read by Fail2Ban. Keep the folder, the file names and the log format. Rotated automatically. |
| `/var/log/vhosts/timing/invest_staging_zorjd_com` | nginx log of response times. Production uses `invest_zorjd_com` | `urt=` is the time ZiApp took and `rt=` is the whole request, in seconds. Rotated automatically. |
| Docker volumes | PostgreSQL and Data Protection keys | Preserve across upgrades. Database dumps do not include the keys. |

## Staging and production

| | Staging | Production |
| --- | --- | --- |
| Folder | `/opt/ziapp/staging` | `/opt/ziapp/production` |
| Settings | `staging.env` | `production.env` |
| Docker project | `ziapp-staging` | `ziapp-production` |
| Database | `ziapp_staging` | `ziapp_production` |
| Local web port | `8081` | `8082` |
| Network prefix | `172.29.231` | `172.29.232` |
| Updated by | GitHub Actions through `receive.sh` | You, with `promote.sh` |
| Data | Fictional only | Real |

## Network checklist

- DNS **A** points to the VM. Keep **AAAA** only with a working IPv6 route. nginx uses the hostname in its site files and the deployment check uses `SITE_DOMAIN`. Changing DNS alone does not reconfigure them.
- Allow public TCP 80 and 443 to nginx and controlled SSH access to administrators and the Actions runner. The VM needs outbound DNS, HTTPS and GitHub SSH access. The API itself calls two outside services over HTTPS: `bank.gov.ua` for [hryvnia rates](https://github.com/povverster/zi-app-api/blob/main/docs/exchange-rates/nbu-exchange-rates.md) and `tradernet.com` for [closing prices](https://github.com/povverster/zi-app-api/blob/main/docs/market-prices/freedom24-prices.md). Neither needs a key. The web container listens only on `127.0.0.1`. API and PostgreSQL publish no ports.
- The web server forwards same-origin API requests to `api`. The API connects to `db` on the internal network using role `ziapp` in `ziapp_staging`. The database administrator is `postgres`. Do not use the local developer `zi_app` credentials.
- The web address defaults to `172.29.231.10` on the Compose network. If the subnet conflicts with an existing route, choose a free private /24 and set `EDGE_PREFIX` to its first three octets. The trusted proxy addresses follow from it: nginx arrives from `.1` and the web container is `.10`. Schedule a controlled network change.
- Use `docker --context default ps --filter label=com.docker.compose.project=ziapp-staging` to identify the correct containers. Use the [symptom table](03-operations.md#find-the-problem) for failed checks. Never share resolved settings, tokens, cookies, dumps or unredacted logs.

## Credential rotation

Keep a private inventory with owner, purpose, expiry and last verification. Issue replacement access with the same limited scope. Test one credential at a time. For an SSH host key change use the provider console to verify the replacement fingerprint. For a changed deploy key reinstall only the corresponding public entry. Revoke the old credential after a successful verification, or immediately on compromise. Coordinate database role password rotation with the stored settings and API restart. Editing the file alone cannot change a password on an initialized volume.
