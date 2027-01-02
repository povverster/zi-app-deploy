# Set up ZiApp CI/CD on GitHub and Ubuntu

This tutorial takes a repository administrator and a server administrator through a complete installation of staging and production on one Ubuntu VM. At the end, merging an approved web, API or deployment pull request updates a working HTTPS test site. You decide when a tested release goes to production. Local database changes run their own tests. For everyday code changes use the [developer workflow](01-team-workflow.md).

## What you need

- GitHub admin access to the four ZiApp repositories with their workflow files and `main` branches, permissions to create packages, and an account able to read both app images.
- An Ubuntu 24.04 or 26.04 LTS x86-64 VM with at least 4 GB of memory, a stable public IP, control of two DNS hostnames, a sudo account with personal SSH key access, and a working provider console. The VM may already host other websites through nginx. ZiApp then runs beside them.
- A trusted computer with Git, PowerShell and OpenSSH, a password manager and private storage for backups. Use fictional accounts and portfolios for testing.
- A second isolated host for the restore exercise. Never test recovery by overwriting the staging database.

Run each block on the machine specified. **The commands use the real ZiApp addresses, so you can copy each block as it is:** `invest-staging.zorjd.com` for staging and `invest.zorjd.com` for production. The VM administrator is `root`. The commands use SSH port 22 and the service account `ziapp`. If your server uses a different SSH port, change the firewall, SSH command, known-hosts entry and `SSH_PORT` together. Run commands in order and resolve any error before continuing.

```text
Browser ── HTTPS 443 ──→ nginx ──→ staging web ──→ staging API ──→ staging PostgreSQL
                           └──→ production web ──→ production API ──→ production PostgreSQL
GitHub Actions ── restricted SSH ──→ deployment receiver on Ubuntu
Ubuntu ── outbound ──→ GitHub for deploy files and GHCR for web and API images
```

| Steps | Work location | Outcome |
| --- | --- | --- |
| [1–5](#1-check-the-repositories) | GitHub and your computer | Green required checks, protected branches and verified packages |
| [6–7](#6-prepare-ubuntu-dns-and-docker) | DNS provider and VM | Docker and the deployment files are ready |
| [8–10](#8-configure-the-database) | VM, your computer and GitHub | Settings, nginx with HTTPS and access for GitHub Actions |
| [11–13](#11-run-the-first-deployment) | GitHub, browser and VM | HTTPS site, working accounts and a verified backup |
| [14–16](#14-enable-and-test-automatic-deployment) | GitHub and browser | Automatic releases, a rollback exercise and operator handoff |
| [17](#17-add-production) | VM and browser | A separate production site that you update by hand |
| [18](#18-update-production) | VM and browser | The newest tested version in production. **For an update, do only this step** |

## 1. Check the repositories

Open the four repositories in separate browser tabs. In each one confirm **Code → main** is the default branch and **Settings** is available. On **Code** open `.github/workflows` and look for `ci.yml` in every repo. The two apps also have `request-staging.yml` and deployment has `staging.yml`. If you are introducing a workflow via a PR, check its branch until step 5.

| Open this repository | What a pull request tests | What a merge to `main` can do |
| --- | --- | --- |
| [zi-app-db](https://github.com/povverster/zi-app-db) | Local database CI → `validate` | Retest the developer database only |
| [zi-app-deploy](https://github.com/povverster/zi-app-deploy) | Deployment CI → `validate` | Verify staging files, then deploy if enabled |
| [zi-app-api](https://github.com/povverster/zi-app-api) | API CI → `build-and-test` and `image` | Retest and publish the API image, then request staging if enabled |
| [zi-app-web](https://github.com/povverster/zi-app-web) | Web CI → `check` and `image` | Retest and publish the web image, then request staging if enabled |

**CI** is the automatic check of a change. **CD** here updates the team's test website after an approved merge passes CI. A Docker image is the packaged application. **GHCR** is GitHub's storage for those packages. A **digest** identifies the exact contents of an image. **Staging** is a separate website with fictional data. There is no branch called staging.

## 2. Configure Actions and the staging switches

1. In **all four** tabs open **Settings → Actions → General**. Allow Actions and the GitHub-owned actions used in the checked-in workflows. If an organization policy blocks a required action, have the administrator review the pinned action. Do not grant unrestricted permissions to resolve an unrelated error.
2. Under **Workflow permissions** keep the default token read-only and save. API and web explicitly request package write access for the publish job. Verify that the owner allows container package creation. Check the billing and artifact storage limits for the account.
3. In **deploy, API and web only**, go to **Settings → Secrets and variables → Actions → Variables**. The page has two sections. Use the lower one, **Repository variables**, and click the green **New repository variable**. Enter the name `AUTO_STAGING_ENABLED` and the value `false`, then save. **It must be a repository variable.** An environment variable does not work here. For an existing variable use its edit button. Verify the value in the list. Use lowercase text with no quotes. A missing variable also keeps automatic staging off.
4. Leave the database repo without this switch or deployment credentials. Never put a private key in **Variables**. GitHub supplies [the workflow token](https://docs.github.com/en/actions/security-for-github-actions/security-guides/automatic-token-authentication) automatically.

**Check** — Actions is available in each repository. The three switches stay off while you prepare access and verify the release candidates.

## 3. Run a first pull request

Use an existing reviewed change or start from updated `main` and make a small improvement to the setup instructions. Follow [the worked example](01-team-workflow.md#2-start-from-an-up-to-date-main). Use a separate PR per repository. If each repo already has a successful PR run, inspect those checks and move to step 4.

1. In PowerShell inside the checkout run `git status --short --branch`. Confirm the expected name, for example `chore/pvr-20261212-split-db-deploy`. Use the actual creation date for a new branch.
2. Run the local checks linked from its README. Review and commit only the intended changes. When ready, `git push -u origin HEAD` publishes the checked-out work branch. Confirm you are **on your work branch** first.
3. On GitHub select **Pull requests → New pull request**. Set **base** to `main` and **compare** to that work branch. Check **Files changed**, complete the template, link the companion PRs and choose **Create pull request**. Leave it open for step 4.
4. Click **Checks**. Match the green jobs against the table at the top. On API and web a skipped `publish` on a PR is expected. A red `image` is a build or smoke-test problem on GitHub, independent of the deployment server. Open **Details**, expand the first red step and correct that branch. If the workflow file is new and checks are missing, inspect **Actions**, repository policies and any pending approval for the run.

## 4. Protect the main branch

Repeat this in each repo after the first checks have appeared. GitHub can only offer recently reported checks. If an existing rule already covers `main`, edit it and preserve any stricter requirements.

1. Open **Settings → Rules → Rulesets → New ruleset → New branch ruleset**. Name it `Protect main`. Set enforcement to **Active**. Under **Target branches** add **Include default branch** and confirm the default is `main`.
2. Enable **Restrict deletions**, **Block force pushes** and **Require a pull request before merging**. Require one independent approval and dismiss stale approvals if a second reviewer is available. A solo owner can start with zero approvals while retaining mandatory PRs and checks.
3. Enable **Require status checks to pass** and **Require branches to be up to date before merging**. Select **Add checks**. Search for the job names in the first table for this repository and select the GitHub Actions results. Both `validate` jobs have the same job name in different repos. Never require `publish`, `Request staging` or `Deploy staging` on a pull request. They cannot complete before a merge.
4. Leave bypass access empty, save and reopen the ruleset. Verify the target and required checks. On the open PR, read the merge requirements. If a check name is stuck at **Expected**, compare it with the exact check reported in step 3.
5. On **Settings → General → Pull Requests**, allow squash merging or merge commits. Use one of those methods for this project. Release verification matches the merged PR to the exact commit on `main`.

If the plan or repository visibility makes a control unavailable, consult [GitHub rulesets](https://docs.github.com/en/repositories/configuring-branches-and-merges-in-your-repository/managing-rulesets/creating-rulesets-for-a-repository) or [branch protection](https://docs.github.com/en/repositories/configuring-branches-and-merges-in-your-repository/managing-protected-branches/about-protected-branches). Keep staging disabled until the release branches and environment secrets are protected.

## 5. Verify merged builds and packages

1. Merge each approved PR with **Squash and merge** or **Create a merge commit**. Check the latest push run if the PR was merged already. For related changes, merge a compatible API before its screen. Never merge a red required check.
2. On each merged PR open the merged commit. In **Actions**, find its CI run for **push** on **main**. Match the short commit ID. A green check from the earlier PR is separate. DB and deploy finish with `validate`. In each app check that `publish` is green too.
3. In the app run's **Summary → Artifacts**, look for `staging-release-1` on the first attempt or the matching attempt number on a rerun. You do not need to download it. The deployment reads it to find the right image. Keep the package and artifact available.
4. Open **povverster → Packages**. Check both `zi-app-api` and `zi-app-web`. Verify the tag `sha-<commit>-<run>-<attempt>` and whether the package is public or private. The VM can download public images without a token. If an upload is denied, open the affected **Package settings → Manage Actions access** and check that its own publishing repository has **Write** access. Inspect the job's token permissions for `Packages: write`. A successful login or a few uploaded layers alone do not mean the image published. See [package access](https://docs.github.com/en/packages/learn-github-packages/configuring-a-packages-access-control-and-visibility).
5. A skipped staging job is expected while the switches are off. Do not press **Run workflow** as a test while disabled. The manual deployment explicitly refuses to proceed.

## 6. Prepare Ubuntu, DNS and Docker

Use an Ubuntu 24.04 or 26.04 LTS x86-64 VM, a stable public address and DNS names you control. The addresses are `invest-staging.zorjd.com` and `invest.zorjd.com`. Keep a separate administrator login and working provider console. Use synthetic test portfolios only on staging.

1. Point DNS **A** records for the staging name, the production name and the `www.` form of each to the VM. Publish **AAAA** only if IPv6 also reaches it. Use direct DNS for the initial setup.
2. Permit inbound TCP **80** and **443** for nginx and allow key-based SSH from your administrators and the deployment runner. GitHub-hosted runners need a route to SSH. If your firewall only allows your office IP, arrange controlled runner access before enabling deployment. Keep database and API ports private. Verify the provider firewall as well as the host. Allow outbound DNS, HTTPS to GitHub, registries and certificate services, and SSH to GitHub for Git fetch.
3. From **PowerShell on your computer**, check DNS and SSH. Compare the first SSH host fingerprint with the one shown by `sudo ssh-keygen -lf /etc/ssh/ssh_host_ed25519_key.pub` in the provider's trusted console. Stop on a mismatch.

```powershell
Resolve-DnsName invest-staging.zorjd.com
Test-NetConnection invest-staging.zorjd.com -Port 22
ssh root@invest-staging.zorjd.com
```

Expect the correct address, `TcpTestSucceeded : True` and a shell on Ubuntu. Verify `hostname`, `whoami` and `uname -m` on the VM. The CPU should show `x86_64`.

Check that the processor can run .NET 11:

```bash
/lib64/ld-linux-x86-64.so.2 --help | grep x86-64-v2
```

**Expected:** `x86-64-v2 (supported, searched)`. **If `supported` is missing**, ask your VPS provider for a CPU type with SSSE3, SSE4.1, SSE4.2 and POPCNT. This usually needs a reboot. ZiApp does not start without it.

### Install Docker and create the service account

As your normal **VM administrator**, install updates, reboot if required, and verify a second key-based administrator session before changing SSH policy. On an Ubuntu 24.04 or 26.04 amd64 machine with no Docker packages, use the [Docker Ubuntu repository instructions](https://docs.docker.com/engine/install/ubuntu/) below. If you already have Docker, check the installed versions and use the official upgrade instructions instead of replacing a working installation. Use the Compose plugin supporting `up --wait`.

```bash
sudo apt update
sudo apt install -y ca-certificates curl git openssh-server openssl python3 util-linux nano
sudo install -m 0755 -d /etc/apt/keyrings
sudo curl -fsSL https://download.docker.com/linux/ubuntu/gpg -o /etc/apt/keyrings/docker.asc
sudo chmod a+r /etc/apt/keyrings/docker.asc
sudo tee /etc/apt/sources.list.d/docker.sources >/dev/null <<EOF
Types: deb
URIs: https://download.docker.com/linux/ubuntu
Suites: $(. /etc/os-release && echo "$VERSION_CODENAME")
Components: stable
Architectures: amd64
Signed-By: /etc/apt/keyrings/docker.asc
EOF
sudo apt update
sudo apt install -y docker-ce docker-ce-cli containerd.io docker-buildx-plugin docker-compose-plugin
sudo systemctl enable --now docker
sudo docker version
sudo docker compose version
```

Check both Docker client and server versions and a Compose version. If any command failed, resolve it before continuing. Installing Docker does not change nginx or your other sites.

Add 2 GB of swap so a short memory peak does not stop a database. If the VM already has swap, this changes nothing:

```bash
if [ -z "$(swapon --show)" ]; then
  sudo fallocate -l 2G /swapfile
  sudo chmod 600 /swapfile
  sudo mkswap /swapfile
  sudo swapon /swapfile
  echo '/swapfile none swap sw 0 0' | sudo tee -a /etc/fstab
fi
swapon --show
```

Now create the service account. Create this user once. Skip creation if the staging administrator has already prepared it.

```bash
sudo adduser --disabled-password --gecos "" ziapp
sudo usermod -aG docker ziapp
sudo install -d -o ziapp -g ziapp -m 750 /opt/ziapp
sudo -iu ziapp
```

The last line opens a shell as the new deployment user. ZiApp lives in `/opt/ziapp`, with one folder for staging and one for production. The home folder `/home/ziapp` holds only personal files such as SSH keys. The [Docker group grants root-level access](https://docs.docker.com/engine/install/linux-postinstall/). Both environments run under this user, so anyone who controls it controls production too. Do not share this login. Use different passwords for staging and production.

**Check** — run `whoami` and `docker info >/dev/null` in the new session. Expect `ziapp` and no Docker error. From a separate computer use `Resolve-DnsName invest-staging.zorjd.com` in PowerShell. Check the returned address against the VM. Verify the website in step 12.

### Optional: sign in directly as ziapp

You can always sign in as the administrator and run `sudo -iu ziapp`. To connect as `ziapp` directly, add your personal public key. Anyone with that key controls staging and production, so protect it with a passphrase.

1. In **PowerShell on your computer**, show your public key. Change the file name if you use another key. Copy the whole line. Never copy the file without `.pub`.

```powershell
Get-Content "$HOME\.ssh\id_ed25519.pub"
```

2. On the **VM as ziapp**, paste it on its own line and save. Create this file as `ziapp`, not as `root`, or SSH may refuse to use it.

```bash
install -d -m 700 "$HOME/.ssh"
nano "$HOME/.ssh/authorized_keys"
chmod 600 "$HOME/.ssh/authorized_keys"
ls -l "$HOME/.ssh/authorized_keys"
```

Expect `-rw-------` and the owner `ziapp ziapp`.

3. Keep the current session open and test from a **new PowerShell window**.

```powershell
ssh ziapp@invest-staging.zorjd.com
```

Step 9 adds a separate, restricted key for GitHub Actions to the same file.

## 7. Give the VM read access to GitHub and GHCR

The VM needs a copy of `zi-app-deploy`. It does not need the source code of the applications. **You do not download any images here.** The first deployment in step 11 does that by itself.

### 7.1 Create a key for reading the repository

**Where:** VM, as `ziapp`.

```bash
install -d -m 700 ~/.ssh /opt/ziapp/staging
test -f ~/.ssh/id_ed25519 || ssh-keygen -t ed25519 -N '' -f ~/.ssh/id_ed25519 -C "zi-staging-read-deploy"
cat ~/.ssh/id_ed25519.pub
```

**Expected:** one line that starts with `ssh-ed25519`. Copy the whole line. An existing key is kept.

### 7.2 Add the key to GitHub

**Where:** GitHub, [zi-app-deploy → Settings → Deploy keys](https://github.com/povverster/zi-app-deploy/settings/keys).

1. Click **Add deploy key**.
2. **Title:** `zi-staging-vm`. **Key:** paste the line from 7.1.
3. Leave **Allow write access** unticked and click **Add key**.

### 7.3 Copy the deployment files

**Where:** VM, as `ziapp`. Existing settings are kept.

```bash
cd /opt/ziapp/staging
umask 022
git clone --branch main --single-branch git@github.com:povverster/zi-app-deploy.git deploy
install -m 700 deploy/scripts/receive.sh receive.sh
test -f staging.env || install -m 600 deploy/staging.env.example staging.env
ls -l
```

The first time, SSH asks whether to trust `github.com`. Type `yes` only if the fingerprint matches [GitHub's list](https://docs.github.com/en/authentication/keeping-your-account-and-data-secure/githubs-ssh-key-fingerprints).

**Expected:** `deploy`, `receive.sh` and `staging.env`.

**If it fails** with `Permission denied (publickey)`, check the key from 7.2.

### Only for private images: create a token

**Skip this if your images are public.** The VM can then download them without a login. To check, open **your GitHub profile → Packages**. Private packages are marked **Private**.

1. Open [GitHub → Tokens (classic)](https://github.com/settings/tokens) and choose **Generate new token (classic)**. GHCR does not accept fine-grained tokens.
2. **Note:** `zi-staging-ghcr`. **Expiration:** pick a date and put a reminder in your calendar.
3. Tick only `read:packages`, click **Generate token** and copy it. GitHub shows it only once.
4. On the VM as `ziapp`, run this. At `Password:` paste the token. Nothing shows while you paste.

```bash
docker login ghcr.io -u povverster
```

**Expected:** `Login Succeeded`. Docker keeps the token in `/home/ziapp/.docker/config.json`. When it expires, create a new one and run `docker login` again.

## 8. Configure the database

### Create the settings

**Where:** VM, as `ziapp`.

1. Create the two database passwords. This writes them to the file without showing them and keeps values that are already set.

```bash
python3 - /opt/ziapp/staging/staging.env <<'PY'
import secrets, sys
from pathlib import Path
path = Path(sys.argv[1])
lines = path.read_text().splitlines()
for i, line in enumerate(lines):
    if line in ("DB_ADMIN_PASSWORD=", "DB_APP_PASSWORD="):
        lines[i] = line + secrets.token_hex(32)
path.write_text("\n".join(lines) + "\n")
print("Passwords are set.")
PY
```

2. Set the address and show the file.

```bash
sed -i 's/^SITE_DOMAIN=.*/SITE_DOMAIN=invest-staging.zorjd.com/' /opt/ziapp/staging/staging.env
cat /opt/ziapp/staging/staging.env
```

Copy the two passwords to your password manager. Never paste this output into a chat or a ticket. Do not change them after the first deployment: the database keeps the first ones.

3. Check the file.

```bash
cd /opt/ziapp/staging/deploy
stat -c '%a %n' ../staging.env
API_IMAGE=unused-api:local WEB_IMAGE=unused-web:local docker compose \
  --env-file ../staging.env -f compose.yml config --quiet && echo "Settings are complete"
```

**Expected:** `600 ../staging.env` and `Settings are complete`.

If `WEB_PORT` or `EDGE_PREFIX` is already used on this VM, choose a free value now. `ss -ltn` lists used ports and `ip route` lists used networks.

### Configure nginx and HTTPS

nginx runs directly on Ubuntu, owns ports 80 and 443 and handles certificates. ZiApp listens only inside the VM. Run this part as your **VM administrator**, not as `ziapp`. Type `exit` to leave the `ziapp` shell.

1. Install nginx and certbot **only if they are missing**. This block keeps what you have, including a certbot installed with snap.

```bash
command -v nginx || sudo apt install -y nginx
command -v certbot || sudo apt install -y certbot
sudo nginx -t
```

**Expected:** the two paths and `test is successful`. **Stop if `nginx -t` reports an error.** Fix the existing configuration first.

2. Make nginx refuse unknown HTTPS names. Without this, one of your sites answers for every name that points to the VM. If a default HTTPS server already exists, this changes nothing.

```bash
if sudo nginx -T 2>/dev/null | grep -qE '^[^#]*listen .*443.*default_server'; then
  echo "Already there"
else
  sudo tee /etc/nginx/sites-available/default-https.conf >/dev/null <<'EOF'
server {
	listen 443 ssl default_server;
	listen [::]:443 ssl default_server;
	server_name _;
	ssl_reject_handshake on;
}
EOF
  sudo ln -sfn /etc/nginx/sites-available/default-https.conf /etc/nginx/sites-enabled/default-https.conf
  sudo nginx -t && sudo systemctl reload nginx
fi
```

3. Create the port 80 file. Keep this terminal open for the next steps.

```bash
environment=staging
site=invest-staging.zorjd.com
site_name=${site//[.-]/_}   # invest_staging_zorjd_com, for the log folders
port=8081
examples=/opt/ziapp/staging/deploy/nginx

fill() {
  sudo sed -e "s/__ENVIRONMENT__/$environment/g" -e "s/__SITE_DOMAIN__/$site/g" \
    -e "s/__SITE_NAME__/$site_name/g" -e "s/__WEB_PORT__/$port/g" "$examples/$1" | sudo tee "/etc/nginx/sites-available/$2" >/dev/null
  sudo ln -sfn "/etc/nginx/sites-available/$2" "/etc/nginx/sites-enabled/$2"
}

fill site-http.conf.example "ziapp-$environment-http.conf"
sudo nginx -t && sudo systemctl reload nginx
```

nginx reloads only if the test passes, so a mistake does not affect your other sites. To undo, remove the new link from `sites-enabled` and reload.

4. Request the certificate. This covers the name with and without `www.` and renews automatically.

```bash
sudo mkdir -p /var/www/html
sudo certbot certonly --webroot -w /var/www/html -d "$site" -d "www.$site" \
  --deploy-hook "systemctl reload nginx"
```

Continue only after `Successfully received certificate`.

5. Create the log folders. nginx writes an access log and an error log to `ban-controlled`, which Fail2Ban reads, and a log of response times to `timing`. The block also adds the timing format and log rotation if the VM does not have them yet.

```bash
logs=/var/log/vhosts
sudo install -d -o root -g www-data -m 2755 "$logs/ban-controlled" "$logs/timing"
sudo install -d -o root -g www-data -m 2750 "$logs/ban-controlled/$site_name" "$logs/timing/$site_name"
sudo grep -rqsE '^\s*log_format\s+timing\s' /etc/nginx/nginx.conf /etc/nginx/conf.d ||
  sudo install -m 644 "$examples/log-format-timing.conf" /etc/nginx/conf.d/log-format-timing.conf
sudo grep -rqs '/var/log/vhosts/' /etc/logrotate.d ||
  sudo install -m 644 "$examples/logrotate-vhosts.conf" /etc/logrotate.d/nginx-vhosts
ls -ld "$logs"/*/"$site_name"
```

**Expected:** two folders, both `drwxr-s---` and `root www-data`.

6. Create the HTTPS file.

```bash
fill site-https.conf.example "ziapp-$environment-https.conf"
sudo nginx -t && sudo systemctl reload nginx
sleep 2   # nginx needs a moment to load the new certificate
curl -sS -o /dev/null -w '%{http_code}\n' "https://$site/health"
```

**Check** — expect `502`. HTTPS works and nginx is waiting for ZiApp, which is not running yet. Open your other websites and confirm they still work.

## 9. Give GitHub Actions restricted SSH access

GitHub logs in to the VM as `ziapp` to start a deployment. It gets its own key, which can only run `receive.sh`.

| Key | Used for |
| --- | --- |
| Your personal key | Your own logins. Never give it to GitHub Actions. |
| `~/.ssh/id_ed25519` on the VM, from step 7 | The VM reads the deploy repository |
| `zi-staging-actions`, from this step | GitHub Actions starts a deployment |

### 9.1 Create the key

**Where:** VM, as `ziapp`.

```bash
ssh-keygen -t ed25519 -N '' -C "zi-actions-to-staging" -f ~/zi-staging-actions
printf '\nrestrict,command="/opt/ziapp/staging/receive.sh" %s\n' "$(cat ~/zi-staging-actions.pub)" >> ~/.ssh/authorized_keys
chmod 600 ~/.ssh/authorized_keys
tail -n 1 ~/.ssh/authorized_keys
```

**Expected:** one line that starts with `restrict,command=` and ends with `zi-actions-to-staging`. Your own key in this file stays as it is.

### 9.2 Test the key

```bash
ssh -i ~/zi-staging-actions -o IdentitiesOnly=yes -o BatchMode=yes -o StrictHostKeyChecking=no \
  -o UserKnownHostsFile=/dev/null ziapp@127.0.0.1 whoami; echo "exit $?"
```

**Expected:** `exit 1` and **no** `ziapp` line. The VM accepts the key but refuses every command except a deployment. A "Permanently added" warning is normal.

**If it fails:** `Permission denied` and `exit 255` mean that the key is not in `authorized_keys`. If you see `ziapp`, the `restrict,command=` part is missing. Fix the line before you continue.

### 9.3 Print the values for GitHub

```bash
SSH_HOST=invest-staging.zorjd.com
echo "$SSH_HOST $(cut -d' ' -f1,2 /etc/ssh/ssh_host_ed25519_key.pub)"
```

**Expected:** one line, `invest-staging.zorjd.com ssh-ed25519 AAAA…`. This is `SSH_KNOWN_HOSTS` in the next step. If SSH uses another port, for example 2222, write the name as `[invest-staging.zorjd.com]:2222`.

## 10. Configure GitHub environments and secrets

This does not start a deployment.

### 10.1 Create the token that reads the builds

**Where:** GitHub, [Fine-grained tokens → Generate new token](https://github.com/settings/personal-access-tokens/new).

1. **Token name:** `zi-staging-source-read`. **Resource owner:** `povverster`. **Expiration:** pick a date and put a reminder in your calendar.
2. **Repository access:** **Only select repositories** → `zi-app-api` and `zi-app-web`.
3. **Permissions → Repositories:** add **Actions**, **Contents** and **Pull requests**, all **Read-only**. **Metadata** is added automatically.
4. Click **Generate token** and copy it. GitHub shows it only once.

### 10.2 Add the secrets

**Where:** GitHub, [zi-app-deploy → Settings → Environments](https://github.com/povverster/zi-app-deploy/settings/environments) → `staging`.

If `staging` does not exist, click **New environment** and create it. Under **Deployment branches and tags** choose **Selected branches and tags** and allow only the branch `main`. Do not add reviewers.

Click **Add environment secret** once for each row:

| Name | Value |
| --- | --- |
| `SOURCE_READ_TOKEN` | The token from 10.1 |
| `SSH_HOST` | `invest-staging.zorjd.com` |
| `SSH_USER` | `ziapp` |
| `SSH_KNOWN_HOSTS` | The whole line from 9.3 |
| `SSH_PRIVATE_KEY` | On the VM run `cat ~/zi-staging-actions`. Copy **all** lines, from `-----BEGIN` to `KEY-----` at the end |

Add `SSH_PORT` only if SSH does not use port 22.

**Expected:** five secrets in the `staging` environment. Check the names. GitHub never shows the values again.

### 10.3 Delete the key files from the VM

**Where:** VM, as `ziapp`. The private key now lives only in GitHub.

```bash
rm ~/zi-staging-actions ~/zi-staging-actions.pub
```

## 11. Run the first deployment

**Where:** GitHub.

1. Open [zi-app-deploy → Settings → Secrets and variables → Actions → Variables](https://github.com/povverster/zi-app-deploy/settings/variables/actions). Under **Repository variables** set `AUTO_STAGING_ENABLED` to `true`. If it is missing, click the green **New repository variable**. Leave it `false` or missing in the API and web repositories for now. Step 14 turns it on there.
2. Open **Actions** in `zi-app-deploy`, `zi-app-api` and `zi-app-web`. The newest run on `main` must be green in all three. Do not merge anything until the deployment ends.
3. Open [zi-app-deploy → Actions → Deploy staging](https://github.com/povverster/zi-app-deploy/actions/workflows/staging.yml). Click **Run workflow**, keep `main` and click the green **Run workflow**.
4. Open the new run and click **deploy**.

GitHub finds the newest tested versions by itself. The VM then downloads the images, starts the database, saves a backup, updates the database and starts ZiApp.

**Expected:** the job is green. The last step ends with `Verified https://invest-staging.zorjd.com and recorded current.json`.

**If it fails:** open the red step and read its last lines.

| Message | What to do |
| --- | --- |
| `wait for the latest main CI to pass` | The tests in the named repository failed or took more than 20 minutes. Fix them or wait for the green run, then start again. |
| `no valid artifacts found` or a missing artifact | The build is older than 90 days. [Refresh it](03-operations.md#retry-safely). |
| `Permission denied (publickey)` or `Host key verification failed` | Check `SSH_PRIVATE_KEY` or `SSH_KNOWN_HOSTS` from step 10. |
| `The current CPU is missing one or more of the following instruction sets` | Ask your VPS provider for a newer CPU type, as described in [step 6](#6-prepare-ubuntu-dns-and-docker). |
| `denied` or `unauthorized` during the image download | Your images are private. [Create the token](#only-for-private-images-create-a-token). |
| Anything else | Use the [symptom table](03-operations.md#find-the-problem) before you try again. |

## 12. Verify HTTPS and create the first accounts

From **PowerShell on your computer** run these two checks.

```powershell
(Invoke-WebRequest https://invest-staging.zorjd.com/health).Content
(Invoke-WebRequest https://invest-staging.zorjd.com/portfolios).StatusCode
```

Expect `Healthy` and `200`. Open the website in a browser and verify the certificate.

1. In the **VM shell as ziapp**, create the first administrator. The command asks for your email, name and a new password. Save the password in your password manager.

   ```bash
   cd /opt/ziapp/staging/deploy
   read -rp "Email: " email && read -rp "Name: " name && bash scripts/create-user.sh staging "$email" "$name" --admin
   ```

   See [Create a user](03-operations.md#create-a-user) for the messages.
2. Sign in on the website with that account. Confirm **Accounts** is in the menu and **Portfolios** is not. Administrator accounts have no portfolios.
3. Open **Accounts → Create account** to give a tester their own login with the **User** role. In a private browser window sign in as that user. Confirm the portfolio page opens after a refresh. Verify the tester cannot create users or see another user's portfolios.
4. Use the [account-to-report checks](https://github.com/povverster/zi-app-web/blob/main/docs/release-checks.md) as a manual test with fictional data. Never direct a disposable automated harness at the shared site.

## 13. Take and verify the first populated backup

On the **VM as ziapp** run the following from the deployment checkout.

```bash
cd /opt/ziapp/staging/deploy
bash scripts/backup.sh staging
read -rp "Paste the complete backup directory path: " archive
bash scripts/restore.sh staging "$archive"
```

Expect **Verification only. No data changed.** Save the folder privately off the VM. Follow [the full recovery drill](06-backup-and-restore.md#4-prepare-a-separate-recovery-vm) on an isolated machine. Confirm the synthetic account and portfolio counts there. Never pass the restore confirmation flag on the source site.

## 14. Enable and test automatic deployment

Until now you started deployments by hand. These steps let a merge in the API or web repository start one.

1. Open [Fine-grained tokens → Generate new token](https://github.com/settings/personal-access-tokens/new). Create two tokens, `zi-api-dispatch` and `zi-web-dispatch`. For both choose **Only select repositories** → `zi-app-deploy`, and the permission **Actions: Read and write**. Put a reminder for the expiry date in your calendar.
2. In **zi-app-api → Settings → Environments → staging** add the environment secret `DEPLOY_DISPATCH_TOKEN` with the first token. Do the same in **zi-app-web** with the second token. If the environment is missing, create it as in step 10.2.
3. Open the variables of [zi-app-api](https://github.com/povverster/zi-app-api/settings/variables/actions) and [zi-app-web](https://github.com/povverster/zi-app-web/settings/variables/actions). In each one, under **Repository variables**, change `AUTO_STAGING_ENABLED` to `true`. If it is missing, click the green **New repository variable**, enter that name and the value `true`, and click **Add variable**.

   **It must be a repository variable, not an environment variable.** Do not click **Manage environment variables**. GitHub reads this switch before it opens the `staging` environment, so a variable saved there is ignored.

Keep the deploy switch on. Resume merges. To check that a change reached the VM, see [Update the VM after a change on GitHub](03-operations.md#update-the-vm-after-a-change-on-github). Test one repository at a time with small, reviewed changes using the [team workflow](01-team-workflow.md).

| Test | What to follow in GitHub | What to verify |
| --- | --- | --- |
| Web wording change | Web CI → publish → Request staging → linked Deploy staging run | Refresh the page and check the new wording |
| API change | API CI → publish → Request staging → linked Deploy staging run | Check the changed endpoint and sign-in. Confirm a pre-migration archive for a new digest |
| Deployment guide improvement | Deployment CI → Deploy staging | Check the deploy commit in `current.json`. With identical app digests no migration should run |
| Local DB guide improvement | Local database CI → validate | No staging run is requested |

In each staging run, compare the verified commit IDs and the contents of `/opt/ziapp/staging/current.json` on the VM. Check `/health` and sign-in again. If another merge arrived during a run, inspect the latest run for the new commit before retrying.

## 15. Rehearse a rollback

Use the harmless wording change from step 14. Choose a change with no database migration or data dependency. On GitHub open the merged web PR and select **Revert**. Review the new PR and merge it after checks pass. Follow the new CI, publication and staging runs. Verify that the original wording returns and the synthetic account and portfolio are intact.

For schema changes follow the [database incident procedure](03-operations.md#pause-recover-and-roll-back). Never edit a release record to force a rollout. To pause automation, disable deployment first, then the two app switches. Check already running jobs separately.

## 16. Hand the site to the team

- [ ] All four protected branches report the required checks. Both app images have verified release records.
- [ ] HTTPS, sign-in, account isolation, the report journey and all three automatic deployment paths passed.
- [ ] Each teammate has an individual test account.
- [ ] A retrieved off-host backup was restored in isolation. Record the recovery time and outcome. Assign owners for backup frequency, retention, capacity monitoring and alerts.
- [ ] Record the URL, run links, credential owners and renewal dates privately. Before expiry, issue replacement tokens with the same scopes, replace them in their original locations, verify access, then revoke the old tokens.
- [ ] Share the site URL and [daily workflow](01-team-workflow.md). Keep the [VM reference](02-ubuntu-staging.md), [operations guide](03-operations.md) and [recovery tutorial](06-backup-and-restore.md) available to operators.

## 17. Add production

Production is a second copy of ZiApp on the same VM. It has its own database, passwords, sign-in keys, network and backups. It never updates by itself. You run one command to give it the exact release that staging last verified. GitHub has no access to it.

**Production already runs?** Skip this step and go to [Update production](#18-update-production).

Finish steps 11–13 first, so that staging works.

### Prepare it once

As **ziapp on the VM**:

```bash
install -d -m 700 /opt/ziapp/production
cd /opt/ziapp/production
umask 022
git clone --branch main --single-branch git@github.com:povverster/zi-app-deploy.git deploy
install -m 700 deploy/scripts/promote.sh /opt/ziapp/production/promote.sh
test -f production.env || install -m 600 deploy/production.env.example production.env
```

Create the settings with two new passwords. Never copy them from staging.

```bash
python3 - /opt/ziapp/production/production.env <<'PY'
import secrets, sys
from pathlib import Path
path = Path(sys.argv[1])
lines = path.read_text().splitlines()
for i, line in enumerate(lines):
    if line in ("DB_ADMIN_PASSWORD=", "DB_APP_PASSWORD="):
        lines[i] = line + secrets.token_hex(32)
path.write_text("\n".join(lines) + "\n")
print("Passwords are set.")
PY
sed -i 's/^SITE_DOMAIN=.*/SITE_DOMAIN=invest.zorjd.com/' /opt/ziapp/production/production.env
cat /opt/ziapp/production/production.env
```

Copy the two passwords to your password manager.

Now set up nginx as the **VM administrator**. Create the port 80 file:

```bash
environment=production
site=invest.zorjd.com
site_name=${site//[.-]/_}   # invest_zorjd_com, for the log folders
port=8082
examples=/opt/ziapp/production/deploy/nginx

fill() {
  sudo sed -e "s/__ENVIRONMENT__/$environment/g" -e "s/__SITE_DOMAIN__/$site/g" \
    -e "s/__SITE_NAME__/$site_name/g" -e "s/__WEB_PORT__/$port/g" "$examples/$1" | sudo tee "/etc/nginx/sites-available/$2" >/dev/null
  sudo ln -sfn "/etc/nginx/sites-available/$2" "/etc/nginx/sites-enabled/$2"
}

fill site-http.conf.example "ziapp-$environment-http.conf"
sudo nginx -t && sudo systemctl reload nginx
```

Request the certificate in the same terminal:

```bash
sudo certbot certonly --webroot -w /var/www/html -d "$site" -d "www.$site" \
  --deploy-hook "systemctl reload nginx"
```

After `Successfully received certificate`, create the log folders. This keeps an existing timing format and log rotation:

```bash
logs=/var/log/vhosts
sudo install -d -o root -g www-data -m 2755 "$logs/ban-controlled" "$logs/timing"
sudo install -d -o root -g www-data -m 2750 "$logs/ban-controlled/$site_name" "$logs/timing/$site_name"
sudo grep -rqsE '^\s*log_format\s+timing\s' /etc/nginx/nginx.conf /etc/nginx/conf.d ||
  sudo install -m 644 "$examples/log-format-timing.conf" /etc/nginx/conf.d/log-format-timing.conf
sudo grep -rqs '/var/log/vhosts/' /etc/logrotate.d ||
  sudo install -m 644 "$examples/logrotate-vhosts.conf" /etc/logrotate.d/nginx-vhosts
ls -ld "$logs"/*/"$site_name"
```

**Expected:** two folders, both `drwxr-s---` and `root www-data`.

Create the HTTPS file:

```bash
fill site-https.conf.example "ziapp-$environment-https.conf"
sudo nginx -t && sudo systemctl reload nginx
sleep 2   # nginx needs a moment to load the new certificate
curl -sS -o /dev/null -w '%{http_code}\n' "https://$site/health"
```

**Expected:** `502`, because production is not running yet.

### Release to production

As **ziapp on the VM**, every time you want to update production:

```bash
bash /opt/ziapp/production/promote.sh
```

It shows the release from staging and the one in production, and asks you to type `production`. On an API change it stops the production API, saves a verified backup and updates the database before starting the new version. Expect `Verified https://…` at the end. If it fails, do not repeat it blindly. Follow [find the problem](03-operations.md#find-the-problem).

Create the administrator:

```bash
cd /opt/ziapp/production/deploy
read -rp "Administrator email: " email && read -rp "Name: " name && bash scripts/create-user.sh production "$email" "$name" --admin
```

Then create a separate account, with a different email, for your own portfolios:

```bash
read -rp "Your email: " email && read -rp "Name: " name && bash scripts/create-user.sh production "$email" "$name"
```

### Set up backups before entering real data

1. Take a backup and check it.

```bash
cd /opt/ziapp/production/deploy
bash scripts/backup.sh production
read -rp "Paste the complete backup directory path: " archive
bash scripts/restore.sh production "$archive"
```

2. Run `crontab -e` as `ziapp` and add this line for a backup every night at 03:15. It keeps the latest 30 manual backups and **deletes older manual ones**.

```text
15 3 * * * cd /opt/ziapp/production/deploy && bash scripts/backup.sh production --keep 30 >> /opt/ziapp/production/backup.log 2>&1
```

The next day, check that `/opt/ziapp/production/backup.log` ends with `Verified manual backup`.

3. Copy backups off the VM regularly. If the VM is lost, backups stored only on it are lost too. From **PowerShell on your computer**, into a private folder outside Git and shared drives:

```powershell
scp -r root@invest.zorjd.com:/opt/ziapp/production/backups D:\private\ziapp-backups
```

The archives contain your real data and are not encrypted.

4. Practice a restore from a copy on [a separate machine](06-backup-and-restore.md#4-prepare-a-separate-recovery-vm).

**Check** — `https://invest.zorjd.com/health` shows `Healthy`. A staging account cannot sign in to production. A restore from an off-VM copy has worked. Now you can enter real data.

## 18. Update production

Use this step every time you want the newest version in production. Production must already run. Nothing from step 17 is needed again.

1. Open `https://invest-staging.zorjd.com`, sign in and check what has changed. Production gets exactly this version. Note the version at the bottom of the menu.

2. As **ziapp on the VM**:

```bash
bash /opt/ziapp/production/promote.sh
```

It shows the release from staging and the one in production. If it says that a newer staging deployment is running or failed, press Enter to cancel and look at staging first. Otherwise type `production`.

On an API change it stops the production API, saves a verified backup and updates the database before starting the new version. The site does not work fully during that time.

**Expected last line:** `Verified https://invest.zorjd.com and recorded current.json`

If you see an error, do not run the command again. Follow [find the problem](03-operations.md#find-the-problem).

3. Open `https://invest.zorjd.com` and sign in.

**Expected:** the menu shows the same version as staging, and your portfolios and trades are there.
