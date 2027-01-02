# Staging checks and recovery

[Daily workflow](01-team-workflow.md) · [One-time VM and GitHub setup](02-ci-cd-setup-step-by-step.md)

If the site looks wrong, find the newest [Deploy staging run](https://github.com/povverster/zi-app-deploy/actions/workflows/staging.yml) first. Record its link, which step failed and the last working version. **Do not delete volumes, edit migration history or reset the database to fix a red check.**

## Test locally without a server

Run from `zi-app-deploy` with Docker Desktop using Linux containers, Python 3.10+ and the API and web sibling checkouts. Use a fresh PowerShell window without exported deployment settings. The following commands validate configuration with placeholders. They do not start services.

```powershell
$env:DB_ADMIN_PASSWORD = "validation-only"
$env:DB_APP_PASSWORD = "validation-only"
$env:API_IMAGE = "zi-staging-check-api:local"
$env:WEB_IMAGE = "zi-staging-check-web:local"
docker compose --env-file staging.env.example -f compose.yml config --quiet
docker compose --env-file production.env.example -f compose.yml config --quiet
$env:PYTHONPATH = "scripts"
python -B -m unittest discover -s tests -v
```

Expect no Compose errors and `OK` from Python. In Bash, run `for file in scripts/*.sh; do bash -n "$file" || exit 1; done` to check shell syntax. CI runs these checks on Ubuntu.

To exercise the packaged site locally, run each command below in order. Stop on any error. These tags are for disposable local builds only.

```powershell
docker build -t zi-staging-check-api:local ../zi-app-api
docker build -t zi-staging-check-web:local ../zi-app-web
python -B scripts/rehearse.py
```

The rehearsal starts staging and production side by side in uniquely named Compose projects with their own volumes, passwords and administrators. The script takes the place of nginx and connects to random loopback ports. In both environments it applies migrations twice, checks deep links, health, CSRF, login and secure cookies, and restores a backup into a separate database as the app role. It verifies that an account from one environment cannot sign in to the other, that a backup cannot be used in the wrong environment or over existing data, and that sessions survive an API replacement. Expect `Sessions survived a production API replacement` and a successful exit after cleanup. It removes only its own temporary volumes. It does not test nginx or certificates. It needs the networks `172.29.231.0/24` and `172.29.232.0/24` to be free. Close the shell to discard the variables.

This runs without GitHub credentials. Separately run the web [account-to-report browser checks](https://github.com/povverster/zi-app-web/blob/main/docs/release-checks.md) against their own disposable API. Never point the test harness at staging or a personal database.

## What a deployment does

1. After successful `main` CI, an enabled app calls [workflow dispatch](https://docs.github.com/en/rest/actions/workflows#create-a-workflow-dispatch-event) for zi-app-deploy and follows the returned run ID. A successful merge in zi-app-deploy with staging enabled starts the same workflow directly. A manual retry also uses this workflow. There are no caller-supplied image names or commands.
2. [release.py](../scripts/release.py) reads current `main` commits for the three release repositories (deploy, API and web). If the tests of one of them still run, because you merged two apps close together, it waits for up to 20 minutes and takes over newer API and web merges. Then it checks each [merged PR](https://docs.github.com/en/rest/commits/commits#list-pull-requests-associated-with-a-commit), the successful push run for that exact commit and each app's `release.json` artifact. The record must match the repo, commit, run ID, attempt and exact image digest. The script checks the branch tips again before sending. A merge after this check gets its own run.
3. [send.sh](../scripts/send.sh) verifies the SSH host and sends just the deployment commit and two digest references. The installed [receiver](../scripts/receive.sh) serializes updates with a lock shared with manual database operations, checks for a clean checkout, fetches deploy `main` and only advances to the expected commit. GitHub also queues deployments one at a time and keeps every waiting one.
4. [deploy.py](../scripts/deploy.py) verifies input and settings, records `candidate.json`, pulls images and waits for PostgreSQL. On a changed API digest, including first install, it stops the API, dumps `ziapp_staging`, hashes and reads the complete archive and runs the API's one-shot `--migrate` command. Expect brief downtime. An unchanged API skips these steps. Review schema changes for compatibility before merging.
5. Compose starts the services. A local HTTPS request using the real hostname and certificate must return database readiness, the application shell at `/portfolios` and an antiforgery token. Success promotes the candidate to `current.json` and retains the previous different release as `previous.json`. This records verified releases. It cannot guarantee the current state after a later failure.

The VM stores these records under `/opt/ziapp/staging` with `deploy/`, `staging.env`, `receive.sh` and `backups/`. Only `deploy/` is a Git checkout. PostgreSQL and authentication keys have separate persistent Docker volumes. Keep the VM disk, snapshots, backups and keys private.

## Update the VM after a change on GitHub

You do not need `git pull`. A deployment updates the files itself. This is what happens to each item in `/opt/ziapp/staging`:

| Item | After a change on GitHub |
| --- | --- |
| `deploy` | Updated by every deployment. Do not edit files in it |
| `receive.sh` | A separate copy. Update it with step 3 |
| `staging.env` | Your settings. Never overwritten. Change it only if the [changelog](../CHANGELOG.md) says so |
| `backups`, `current.json`, `previous.json`, `deploy.lock` | Created on the VM. Leave them alone |

1. **GitHub:** merge the pull request. Open [Deploy staging](https://github.com/povverster/zi-app-deploy/actions/workflows/staging.yml) and wait for a new green run. If none starts, click **Run workflow**, keep `main` and click the green **Run workflow**.
2. **VM, as `ziapp`:** check that the change arrived.

```bash
git -C /opt/ziapp/staging/deploy log -1 --oneline
```

**Expected:** the same commit as the newest one on [main](https://github.com/povverster/zi-app-deploy/commits/main).

3. **VM, as `ziapp`:** update `receive.sh`. This changes nothing if the copy is already current. If the file changed on GitHub, read that change first.

```bash
cd /opt/ziapp/staging
cmp -s deploy/scripts/receive.sh receive.sh || flock -n deploy.lock install -m 700 deploy/scripts/receive.sh receive.sh
cmp deploy/scripts/receive.sh receive.sh && echo "receive.sh is up to date"
```

**Expected:** `receive.sh is up to date`. If you see a `cmp` message instead, a deployment is probably running. Wait for it to finish and run the block again.

If files in `nginx` changed, repeat [the nginx steps](02-ci-cd-setup-step-by-step.md#configure-nginx-and-https). Production changes only when you [promote a release](02-ci-cd-setup-step-by-step.md#17-add-production).

## Check the site

- From outside the VM, visit `https://invest-staging.zorjd.com/health`. Expect `Healthy` and a valid certificate. Refresh `/portfolios` directly. The page should load without a web-server 404.
- Sign in as a normal test user, create or rename a synthetic portfolio, refresh and sign out. Verify another user cannot see its contents. Verify a normal user cannot create accounts. Test the changed feature on a narrow screen too.
- Before inviting testers, use the [release checklist](https://github.com/povverster/zi-app-web/blob/main/docs/release-checks.md) as a manual scenario for fictional trades and reports. Check the required instrument and exchange-rate inputs first. The staging stack never automatically imports the browser fixtures, real investment data or live price history.
- Record the URL, time, run link and result. A successful automated deployment alone does not exercise the complete browser journey.

## Look at the VM safely

Sign in with your **administrator** account and run `sudo -iu ziapp`, or connect as `ziapp` if you [added your personal key](02-ci-cd-setup-step-by-step.md#optional-sign-in-directly-as-ziapp). The restricted Actions key cannot open a terminal. These read-only checks work even before the first successful deployment.

```bash
cd /opt/ziapp/staging
git -C deploy status --short --branch
git -C deploy log -1 --oneline
docker ps -a --filter label=com.docker.compose.project=ziapp-staging \
  --format 'table {{.ID}}\t{{.Names}}\t{{.Status}}\t{{.Ports}}'
ls -l current.json previous.json candidate.json backups/
df -h .
docker system df
```

Missing files are normal on the first deployment. For a failing service, copy its container ID from the table and run `docker logs --tail 80 CONTAINER_ID` locally. Compare `cat current.json` with the expected release and the running image using `docker inspect --format '{{.Config.Image}}' CONTAINER_ID`. Never share raw logs, full container inspection, `staging.env`, resolved Compose config, authorization headers, cookies, tokens or personal records.

## Create a user

The website's **Create account** page is only for a signed-in administrator. On the VM you can create any account, including the first administrator. Sign in with your administrator account, run `sudo -iu ziapp`, then:

```bash
cd /opt/ziapp/staging/deploy
bash scripts/create-user.sh staging someone@example.com "Display Name"
```

Add `--admin` for an administrator. Administrators have no portfolios, so create a second account without `--admin` for your own investments. Each account needs its own email address. Add `--language Ukrainian` or `--language Russian` for another language. The script asks for the password twice without showing it. Never put the password in the command. ZiApp sends no email, so pass the password on privately. The person can change it under **My account**.

| Message | Meaning |
| --- | --- |
| `Created …. They can sign in now.` | The account is ready. |
| `Nothing changed. An account with this email already exists.` | The existing account keeps its role and password. |
| `Nothing changed. Passwords must …` | Use at least 12 characters with upper and lower case letters, a digit and a symbol. |
| `Expected one running staging API container.` | The API is stopped or a deployment is running. Check the containers above first. |

## Find the problem

| What you see | What to do |
| --- | --- |
| PR checks failed | Open the first failing check and fix the branch. No staging credentials are needed for a PR. |
| Publish refused the commit | Check whether the latest `main` commit came from a merged PR. Review any direct changes. Correct them with a reviewed PR, then restore branch rules. |
| Package push denied | Check `packages: write` policy, package ownership and the publishing repository's Actions access to that package. |
| Staging skipped | Check merged `main` CI, all three repository switches and the `staging` environment branch rule. Disabled automation skips this job. |
| Dispatch 403/404 or missing run ID | Verify the app's token scope, expiry, repository owner, Actions permissions and `staging.yml` on deploy `main`. Check deploy Actions before retrying. |
| No CI, stale commit, cancelled run or missing artifact | Wait for any newer runs. Check all three tips, including the unchanged app and read token. Follow the retry steps below. |
| SSH timeout or key rejected | Check the host, port, runner firewall access, service username, private key line breaks, authorized key prefix and file permissions. A changed host key needs independent verification at the provider console. Never bypass host checking. |
| Dirty checkout or stale deployment files | Inspect `git -C deploy status` and the requested revision. Preserve local work and resolve it with the maintainer. Keep settings outside the repo. Check the read-only GitHub deploy key and installed receiver version. |
| Image pull denied | Check on GitHub whether both packages are public. Public images need no login. If `docker pull` still fails, run `docker logout ghcr.io` to remove an expired token. For private images [create a new token](02-ci-cd-setup-step-by-step.md#only-for-private-images-create-a-token). |
| DB initialization or backup failure | Check disk space, PostgreSQL status and the two original database credentials. Stop retries until the cause is known. A failed backup can leave the API stopped. |
| nginx shows 502 | nginx works and ZiApp does not answer. Check the containers of that environment and that `WEB_PORT` matches the port in the nginx site. |
| The site does not open for one person but works for others | Fail2Ban may have banned their address. `sudo fail2ban-client banned` lists bans and `sudo fail2ban-client unban ADDRESS` removes one. |
| Page loads but sign-in returns 429 | Too many attempts from one address. Wait a minute. |
| Migration or health failure | Follow the recovery section. Review API and DB logs locally. Check DNS, IPv6, 80/443 reachability, certificate issuance, subnet conflicts and key volume access. |
| Login fails after replacement | Confirm the same public HTTPS hostname, the `X-Forwarded-Proto` line in the nginx site, the `EDGE_PREFIX` addresses and the persistent `keys` volume. `create-user.sh` cannot reset a forgotten password. |

## Retry safely

1. Check that no other deployment or migration is still running. A request timing out in an app repo does not necessarily stop the deployment run.
2. Verify all three current merged commits have green **push** CI runs. For a missing or expired artifact, open the relevant app's latest `main` CI run and choose **Re-run all jobs** if available. The new run attempt must publish its own artifact. If too old to rerun, use a small reviewed maintenance PR. A successful rerun can itself trigger staging.
3. If a deployment is still needed and deploy is enabled, open **Actions → Deploy staging → Run workflow → main**. Use a new run so the checkout and release selection are current. Check the site afterwards.

## Pause, recover and roll back

- **Pause new deployments** by setting zi-app-deploy's repository variable `AUTO_STAGING_ENABLED=false` first, then both app variables to `false`. Pause merges and check pending runs. Cancel waiting jobs if necessary. Allow an active migration to finish under supervision. Changing a variable cannot rewind a running deployment. App CI can still publish images.
- **Before changing anything**, note the failure step. Compare `candidate.json`, `current.json` and actual containers. Preserve the logs privately and take a protected snapshot. A failed health check may leave the new code running. A failed migration may have applied some changes. No automatic schema downgrade or database restore occurs.
- **Code-only regression** — if the old behavior works with the current schema, use **Revert** on the merged PR to create a new PR. Review and merge it normally. With merges paused elsewhere, re-enable deploy and run a new deployment after CI passes. Verify the site before enabling both app switches. This builds a new reviewed package. Editing `current.json` cannot roll back the site.
- **Database problem** — keep other writers stopped. Have the database maintainer compare the schema and `__EFMigrationsHistory` with the migration files in the API repo. Prefer a tested forward fix. If data recovery is required, first restore a known good archive into a separate isolated database with matching PostgreSQL and roles. Verify migrations, accounts, ownership and report totals. Document which changes would be lost and obtain approval for the target and cutover before replacing any data. Preserve the original database. Never use `down -v` on staging.
- **Backup limits** — see the [manual backup, retention and isolated restore guide](06-backup-and-restore.md). Automatic backups precede API migrations only. A later attempt can capture a partially migrated state. Identify the last known good archive by time and release. Keep encrypted copies off the VM and rehearse recovery.
- **Credential or receiver change** — pause deployments, replace the affected credential, verify the new connection, revoke the old access and record its expiry. If a key leaked, revoke it immediately. To refresh the installed receiver after a reviewed change, follow [these steps](#update-the-vm-after-a-change-on-github). Restore the switches in the order in the [setup guide](02-ci-cd-setup-step-by-step.md).

## Production

GitHub never deploys production. As `ziapp`, run `bash /opt/ziapp/production/promote.sh` to release what staging last verified. See [Update production](02-ci-cd-setup-step-by-step.md#18-update-production).

- For the checks above, replace `staging` with `production` in folder, project and script arguments.
- Before a release, test the change on staging and make sure a recent off-VM backup exists.
- To go back to an older version, revert the change through a PR, let staging verify it, then promote it. A database change is not undone this way. Follow the database rules above.
- `promote.sh` is installed outside the checkout. After a reviewed change to it, run `install -m 700 /opt/ziapp/production/deploy/scripts/promote.sh /opt/ziapp/production/promote.sh`.
