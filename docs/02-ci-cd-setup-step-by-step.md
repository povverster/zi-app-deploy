# Set up ZiApp CI/CD on GitHub and Ubuntu

This tutorial takes a repository administrator and a server administrator through a complete installation of staging and production on one Ubuntu VM. At the end, merging an approved web, API or deployment pull request updates a working HTTPS test site. You decide when a tested release goes to production. Local database changes run their own tests. For everyday code changes use the [developer workflow](01-team-workflow.md).

## What you need

- GitHub admin access to the four ZiApp repositories with their workflow files and `main` branches, permissions to create packages, and an account able to read both app images.
- An Ubuntu 24.04 or 26.04 LTS x86-64 VM with at least 4 GB of memory, a stable public IP, control of two DNS hostnames, a sudo account with personal SSH key access, and a working provider console. The VM may already host other websites through nginx. ZiApp then runs beside them.
- A trusted computer with Git, PowerShell and OpenSSH, a password manager and private storage for backups. Use fictional accounts and portfolios for testing.
- A second isolated host for the restore exercise. Never test recovery by overwriting the staging database.

Run each block on the machine specified. Replace `stage.your-domain.tld` with your staging name, `invest.your-domain.tld` with your production name and `adminuser` with your own VM administrator login. The commands use SSH port 22 and the service account `ziapp`. If your server uses a different SSH port, change the firewall, SSH command, known-hosts entry and `SSH_PORT` together. Run commands in order and resolve any error before continuing.

```text
Browser ── HTTPS 443 ──→ nginx ──→ staging web ──→ staging API ──→ staging PostgreSQL
                           └──→ production web ──→ production API ──→ production PostgreSQL
GitHub Actions ── restricted SSH ──→ deployment receiver on Ubuntu
Ubuntu ── outbound ──→ GitHub for deploy files and GHCR for web and API images
```

| Steps | Work location | Outcome |
| --- | --- | --- |
| [1–5](#1-check-the-repositories) | GitHub and your computer | Green required checks, protected branches and verified packages |
| [6–7](#6-prepare-ubuntu-dns-and-docker) | DNS provider and VM | Docker runs under the deployment user and can read both images |
| [8–10](#8-configure-the-database) | VM, your computer and GitHub | Private database configuration, nginx with HTTPS and scoped deployment credentials |
| [11–13](#11-run-the-first-deployment) | GitHub, browser and VM | HTTPS site, working accounts and a verified backup |
| [14–16](#14-enable-and-test-automatic-deployment) | GitHub and browser | Automatic releases, a rollback exercise and operator handoff |
| [17](#17-add-production) | VM and browser | A separate production site that you update by hand |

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
3. In **deploy, API and web only**, go to **Settings → Secrets and variables → Actions → Variables → New repository variable**. Enter the name `AUTO_STAGING_ENABLED` and the value `false`, then save. For an existing variable use its edit button. Verify the value in the list. Use lowercase text with no quotes. A missing variable also keeps automatic staging off.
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
3. In the app run's **Summary → Artifacts**, look for `staging-release-1` on the first attempt or the matching attempt number on a rerun. Download it and open `release.json` if needed. Confirm the repository, commit, run, attempt and `@sha256:…` image identifier match this run. The artifact records which package to deploy. Keep the package and artifact available.
4. Open **povverster → Packages**. Check both `zi-app-api` and `zi-app-web`. Verify the tag `sha-<commit>-<run>-<attempt>` and whether the package is public or private. The VM can download public images without a token. If an upload is denied, open the affected **Package settings → Manage Actions access** and check that its own publishing repository has **Write** access. Inspect the job's token permissions for `Packages: write`. A successful login or a few uploaded layers alone do not mean the image published. See [package access](https://docs.github.com/en/packages/learn-github-packages/configuring-a-packages-access-control-and-visibility).
5. A skipped staging job is expected while the switches are off. Do not press **Run workflow** as a test while disabled. The manual deployment explicitly refuses to proceed.

## 6. Prepare Ubuntu, DNS and Docker

Use an Ubuntu 24.04 or 26.04 LTS x86-64 VM, a stable public address and DNS names you control. Throughout this guide replace `stage.your-domain.tld` with your actual hostname. Keep a separate administrator login and working provider console. Use synthetic test portfolios only on staging.

1. Point DNS **A** records for the staging name, the production name and the `www.` form of each to the VM. Publish **AAAA** only if IPv6 also reaches it. Use direct DNS for the initial setup.
2. Permit inbound TCP **80** and **443** for nginx and allow key-based SSH from your administrators and the deployment runner. GitHub-hosted runners need a route to SSH. If your firewall only allows your office IP, arrange controlled runner access before enabling deployment. Keep database and API ports private. Verify the provider firewall as well as the host. Allow outbound DNS, HTTPS to GitHub, registries and certificate services, and SSH to GitHub for Git fetch.
3. From **PowerShell on your computer**, check DNS and SSH. Compare the first SSH host fingerprint with the one shown by `sudo ssh-keygen -lf /etc/ssh/ssh_host_ed25519_key.pub` in the provider's trusted console. Stop on a mismatch.

```powershell
Resolve-DnsName stage.your-domain.tld
Test-NetConnection stage.your-domain.tld -Port 22
ssh adminuser@stage.your-domain.tld
```

Expect the correct address, `TcpTestSucceeded : True` and a shell on Ubuntu. Verify `hostname`, `whoami` and `uname -m` on the VM. The CPU should show `x86_64`.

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

Run `swapon --show`. If it prints nothing, the VM has no swap. Add 2 GB so a short memory peak does not stop a database:

```bash
sudo fallocate -l 2G /swapfile
sudo chmod 600 /swapfile
sudo mkswap /swapfile
sudo swapon /swapfile
echo '/swapfile none swap sw 0 0' | sudo tee -a /etc/fstab
```

Now create the service account. Create this user once. Skip creation if the staging administrator has already prepared it.

```bash
sudo adduser --disabled-password --gecos "" ziapp
sudo usermod -aG docker ziapp
sudo -iu ziapp
```

The last line opens a shell as the new deployment user. Its home should be `/home/ziapp`. The [Docker group grants root-level access](https://docs.docker.com/engine/install/linux-postinstall/). Both environments run under this user, so anyone who controls it controls production too. Do not share this login. Use different passwords for staging and production.

**Check** — run `whoami` and `docker info >/dev/null` in the new session. Expect `ziapp` and no Docker error. From a separate computer use `Resolve-DnsName stage.your-domain.tld` in PowerShell. Check the returned address against the VM. Verify the website in step 12.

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
ssh ziapp@stage.your-domain.tld
```

Step 9 adds a separate, restricted key for GitHub Actions to the same file.

## 7. Give the VM read access to GitHub and GHCR

Run these steps **as ziapp on the VM**. The VM downloads deployment files from Git and the two built images from GHCR. It needs no application source checkouts.

```bash
whoami
docker info >/dev/null
install -d -m 700 "$HOME/.ssh" "$HOME/zi-staging"
ssh-keygen -t ed25519 -N '' -f "$HOME/.ssh/id_ed25519" -C "zi-staging-read-deploy"
cat "$HOME/.ssh/id_ed25519.pub"
```

Use a fresh key. Stop if prompted to overwrite an existing key. Copy the printed **public** line into **zi-app-deploy → Settings → Deploy keys → Add deploy key**. Leave write access unchecked. The private key stays on the VM. During the first clone compare the offered fingerprint with [GitHub's published fingerprints](https://docs.github.com/en/authentication/keeping-your-account-and-data-secure/githubs-ssh-key-fingerprints) before accepting.

```bash
cd "$HOME/zi-staging"
umask 022
git clone --branch main --single-branch git@github.com:povverster/zi-app-deploy.git deploy
git -C deploy status --short --branch
install -m 700 deploy/scripts/receive.sh "$HOME/zi-staging/receive.sh"
install -m 600 deploy/staging.env.example "$HOME/zi-staging/staging.env"
```

Run those `install` commands only on first setup. Recopying the example would overwrite your secrets. The receiver sits outside the checkout so it can verify the requested revision before updating the files. Review and reinstall it separately if that script changes.

### Download the images

**Public images need no token and no `docker login`.** Start with these steps. Only if a download is refused, continue with [private images](#only-for-private-images-create-a-token).

1. On GitHub open **zi-app-api → Actions → API CI**. Select the newest green run on `main`.
2. On its **Summary** page scroll down to **Artifacts** and download `staging-release-1`. The number is higher if the run was repeated.
3. Unzip it and open `release.json`. Copy the `image` value without quotation marks. It looks like `ghcr.io/povverster/zi-app-api@sha256:…`.
4. Do the same in **zi-app-web → Actions → Web CI**.
5. On the **VM as ziapp**, run this block and paste each value when asked:

```bash
read -rp "API image including @sha256 digest: " api_image
read -rp "Web image including @sha256 digest: " web_image
docker pull "$api_image"
docker pull "$web_image"
unset api_image web_image
```

**Check** — both downloads finish with `Status: Downloaded newer image` or `Image is up to date`. `git -C "$HOME/zi-staging/deploy" status --short --branch` reports a clean `main`. Continue with step 8.

### Only for private images: create a token

Skip this section if both downloads worked. If GHCR answers `denied` or `unauthorized`, first check the pasted value for mistakes. Then open **povverster → Packages** and check whether the package is marked **Private**. Do not make a private package public just to fix access.

1. Sign in to GitHub with an account that can read both packages. Open **profile picture → Settings → Developer settings → Personal access tokens → Tokens (classic)**. GHCR does not accept fine-grained tokens.
2. Choose **Generate new token → Generate new token (classic)**. Enter a name such as `zi-staging-vm-packages`.
3. Choose an expiry date, for example 90 days, and add a calendar reminder to replace the token before then.
4. Select only `read:packages`. Leave every other box empty.
5. Choose **Generate token** and copy it. GitHub shows it only once. Save it in your password manager.
6. On the **VM as ziapp**, run this block. Enter the GitHub username, then paste the token. Nothing appears while you paste.

```bash
read -rp "GitHub username: " registry_user
read -rsp "GitHub token: " registry_token
echo
printf '%s' "$registry_token" | docker login ghcr.io -u "$registry_user" --password-stdin
unset registry_token
chmod 700 "$HOME/.docker"
chmod 600 "$HOME/.docker/config.json"
```

**Check** — expect `Login Succeeded`, then repeat the image downloads above. Docker stores the token on the VM in `~/.docker/config.json`. Never put it in a command, a ticket or a chat.

## 8. Configure the database

Still as **ziapp**, generate two different database passwords in a private terminal.

```bash
openssl rand -hex 32
openssl rand -hex 32
nano "$HOME/zi-staging/staging.env"
```

Save each secret securely in your team's password manager. Keep one `NAME=value` per line with no spaces around `=`. Fill in the three values below and leave the other lines as they are. Do not include backticks, quotation marks or placeholders.

| Setting | What to enter |
| --- | --- |
| `SITE_DOMAIN` | Your lowercase staging hostname only, without `https://`, `www.`, a path or a port |
| `DB_ADMIN_PASSWORD` | First 64-character lowercase hex output, for PostgreSQL initialization |
| `DB_APP_PASSWORD` | Second 64-character lowercase hex output, for the separate `ziapp` database role |

In nano press **Ctrl+O**, **Enter**, **Ctrl+X**. Check `stat -c '%a %n' "$HOME/zi-staging/staging.env"` shows `600`. Database passwords initialize the empty volume only. Changing this file alone cannot rotate existing roles. Keep it outside Git and out of logs. Avoid printing resolved Compose configuration.

**Check** — run this configuration check as `ziapp`. It uses placeholder image names and should finish silently. It creates no containers.

```bash
cd "$HOME/zi-staging/deploy"
API_IMAGE=unused-api:local WEB_IMAGE=unused-web:local docker compose -p ziapp-staging \
  --env-file ../staging.env -f compose.yml config --quiet
```

If `WEB_PORT` or `EDGE_PREFIX` is already used on this VM, choose a free value now. `sudo ss -ltn` lists used ports and `ip route` lists used networks.

### Configure nginx and HTTPS

nginx runs directly on Ubuntu, owns ports 80 and 443 and handles certificates. ZiApp listens only inside the VM. Run this part as your **VM administrator**, not as `ziapp`. Type `exit` to leave the `ziapp` shell.

1. Check what is installed. If nginx already serves other sites, keep it and skip its installation.

```bash
command -v nginx certbot
sudo apt install -y nginx certbot   # only for the ones that are missing
sudo nginx -t
```

**Stop if `nginx -t` reports an error.** Fix the existing configuration first.

2. Check that nginx refuses unknown HTTPS names. Without a default HTTPS server, the first site in the folder answers for every name that points to this VM.

```bash
sudo nginx -T 2>/dev/null | grep -E 'listen .*443.*default_server'
```

If it prints nothing, enable the default HTTPS file you already have, or create `/etc/nginx/sites-available/default-https.conf` with this content and link it into `sites-enabled`:

```nginx
server {
	listen 443 ssl default_server;
	listen [::]:443 ssl default_server;
	server_name _;
	ssl_reject_handshake on;
}
```

3. Fill in the four values and create the port 80 file. Keep this terminal open for the next steps.

```bash
environment=staging
site=stage.your-domain.tld
port=8081
examples=/home/ziapp/zi-staging/deploy/nginx

fill() {
  sudo sed -e "s/__ENVIRONMENT__/$environment/g" -e "s/__SITE_DOMAIN__/$site/g" \
    -e "s/__WEB_PORT__/$port/g" "$examples/$1" | sudo tee "/etc/nginx/sites-available/$2" >/dev/null
  sudo ln -s "/etc/nginx/sites-available/$2" "/etc/nginx/sites-enabled/$2"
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

5. Create the HTTPS file.

```bash
fill site-https.conf.example "ziapp-$environment-https.conf"
sudo nginx -t && sudo systemctl reload nginx
curl -sS -o /dev/null -w '%{http_code}\n' "https://$site/health"
```

**Check** — expect `502`. HTTPS works and nginx is waiting for ZiApp, which is not running yet. Open your other websites and confirm they still work.

## 9. Give GitHub Actions restricted SSH access

| Identity | Private part stays in | Public part goes to |
| --- | --- | --- |
| Your personal login | Your computer | Your VM administrator account and, if you [chose to](#optional-sign-in-directly-as-ziapp), `ziapp` |
| VM reads Git from step 7 | VM service account | Deploy repository's read-only deploy key |
| Actions requests a deployment | GitHub staging environment in zi-app-deploy | Restricted entry for the `ziapp` account |
| SSH host identity | VM SSH service | Independently verified `SSH_KNOWN_HOSTS` entry in GitHub |

The next key authorizes GitHub Actions to request a deployment. On your **trusted administrator computer**, generate a dedicated Ed25519 key. In PowerShell use `ssh-keygen -t ed25519 -f "$HOME/.ssh/zi-staging-actions" -C "zi-actions-to-staging"`. Use a fresh filename. Press Enter twice for an empty passphrase so the automated job can use it. Protect the private file. Use `Get-Content "$HOME/.ssh/zi-staging-actions.pub"` to copy the public line.

1. As **ziapp on the VM**, use `nano "$HOME/.ssh/authorized_keys"`. Append **one line**, replacing the public-key portion below with the complete line from `zi-staging-actions.pub`. Keep the restriction and command prefix on this line only. If your personal key is already in the file, leave its line unchanged and put the new one below it. Never use your personal key for GitHub Actions.
2. Save and run `chmod 600 "$HOME/.ssh/authorized_keys"`. The new key can request `ziapp-stage` through the receiver. A normal interactive SSH session with that key should fail.
3. Put the **private** file, including its BEGIN/END lines, in the zi-app-deploy environment secret `SSH_PRIVATE_KEY` in step 10. Never put that private file on the VM or in Git.

```text
restrict,command="/home/ziapp/zi-staging/receive.sh" ssh-ed25519 REPLACE_WITH_PUBLIC_KEY zi-actions-to-staging
```

To verify the server itself, read its host public key from the **trusted VM console**. This is a third identity, already owned by the SSH server.

```bash
sudo ssh-keygen -lf /etc/ssh/ssh_host_ed25519_key.pub
sudo cat /etc/ssh/ssh_host_ed25519_key.pub
```

Run those two commands as your normal administrator. Build one `SSH_KNOWN_HOSTS` line from the exact hostname you will use as `SSH_HOST` followed by the key type and public key text from the second command. Use `stage.your-domain.tld ssh-ed25519 AAAA...` on port 22 or `[stage.your-domain.tld]:2222 ssh-ed25519 AAAA...` on port 2222. Replace the examples with real values. Never accept an unverified host key from a failed run.

## 10. Configure GitHub environments and secrets

In **zi-app-deploy**, **zi-app-api** and **zi-app-web** only, go to **Settings → Environments → New environment**, name it `staging` and restrict deployment branches to the selected **branch** `main` only. Do not add tags. Leave required environment reviewers off for automatic staging after PR review. Use **Environment secrets → Add secret**. The repository switches from step 2 stay off during credential setup.

| Where | Secret name | Value |
| --- | --- | --- |
| web and API, each | `DEPLOY_DISPATCH_TOKEN` | A separate fine-grained token for each, limited to **zi-app-deploy** with **Actions read and write** to start and track a run |
| deploy | `SOURCE_READ_TOKEN` | Fine-grained token limited to **zi-app-web and zi-app-api** with read-only **Actions**, **Contents** and **Pull requests** |
| deploy | `SSH_HOST` | VM's reachable hostname or IPv4 address matching the pinned host entry |
| deploy | `SSH_USER` | `ziapp` |
| deploy | `SSH_PORT` | Optional, defaults to `22` |
| deploy | `SSH_PRIVATE_KEY` | Private Actions key from step 9, including line breaks |
| deploy | `SSH_KNOWN_HOSTS` | Verified host entry from step 9 |

For fine-grained tokens open **GitHub profile → Settings → Developer settings → Personal access tokens → Fine-grained tokens**. Select the owner `povverster`, only the repositories in the table, the stated repository permissions and an expiry. Metadata read is automatic. Use a token owner with the corresponding access. Record who renews each token and when. GitHub supplies the built-in `GITHUB_TOKEN` for each repository's own work. If your images are private, the registry token from step 7 stays on the VM. No GitHub secret needs a database password.

### Enter and check each credential

1. For each fine-grained token, choose **Generate new token**, a recognizable name and an expiry. Use **Only select repositories**. Add the exact permissions in the table. Review the selection before generating. Create two separate dispatch tokens so the API and web can be rotated independently. See [GitHub workflow dispatch permissions](https://docs.github.com/en/rest/actions/workflows#create-a-workflow-dispatch-event).
2. Return to the destination repo's **Settings → Environments → staging**. Under **Deployment branches and tags** choose **Selected branches and tags**. Add a **Branch** rule with the literal value `main`. Check that no tag or wildcard rule grants additional access. See [GitHub environment setup](https://docs.github.com/en/actions/how-tos/deploy/configure-and-manage-deployments/manage-environments).
3. Choose **Add environment secret**, paste the exact name and value, and save. For the multiline key, paste the entire file. Check the resulting list of secret names without sharing the values. If a value is wrong, replace it. Do not print it in an Actions log to debug.
4. Confirm that the VM's Git deploy key, the two dispatch tokens, the source reader, the Actions SSH key and, for private images, the VM's GHCR token have distinct purposes. The built-in workflow token supplies `DEPLOY_TOKEN` automatically. There is no additional secret with that name.

**Check** — each app has one environment secret and deployment has six, or five when using port 22 without `SSH_PORT`. All three repository variables are still off. The database repo has no staging environment.

## 11. Run the first deployment

1. Pause merges. Open **Actions** for deployment, API and web. Check the latest `main` commits each came from a merged PR and have green push builds. Confirm both app artifacts are downloadable. [Refresh expired records](03-operations.md#retry-safely) before starting.
2. In **zi-app-deploy → Settings → Secrets and variables → Actions → Variables** edit `AUTO_STAGING_ENABLED` to `true`. Keep the app switches off. The deployment repo can now deploy when its own main build succeeds.
3. In **zi-app-deploy → Actions → Deploy staging** select **Run workflow → main → Run workflow**. Open the new run, then the **deploy** job. No image tag or user-supplied command is required.
4. Expand **Verify merged heads, successful CI and exact image evidence**. Compare the three commit IDs against GitHub. The next step sends the verified release to the receiver. It pulls the images, starts PostgreSQL, captures a pre-migration backup, runs EF migrations and starts the services.
5. Expect the job to confirm the HTTPS hostname and record `current.json`. If it fails, leave the app switches off. Use the [symptom table](03-operations.md#find-the-problem). A failure after a migration can leave partially updated services. Inspect the actual containers before retrying.

## 12. Verify HTTPS and create the first accounts

From **PowerShell on your computer** run these two checks.

```powershell
(Invoke-WebRequest https://stage.your-domain.tld/health).Content
(Invoke-WebRequest https://stage.your-domain.tld/portfolios).StatusCode
```

Expect `Healthy` and `200`. Open the website in a browser and verify the certificate.

1. In the **VM shell as ziapp**, run `cd "$HOME/zi-staging/deploy"`, then create the first administrator with your own email and name: `bash scripts/create-user.sh staging you@example.com "Your Name" --admin`. Choose a password from your password manager. See [Create a user](03-operations.md#create-a-user) for the messages.
2. Sign in on the website with that account. Confirm **Create account** is in the menu and **Portfolios** is not. Administrator accounts have no portfolios.
3. Use **Create account** to give a tester their own login with the **User** role. In a private browser window sign in as that user. Confirm the portfolio page opens after a refresh. Verify the tester cannot create users or see another user's portfolios.
4. Use the [account-to-report checks](https://github.com/povverster/zi-app-web/blob/main/docs/release-checks.md) as a manual test with fictional data. Never direct a disposable automated harness at the shared site.

## 13. Take and verify the first populated backup

On the **VM as ziapp** run the following from the deployment checkout.

```bash
cd "$HOME/zi-staging/deploy"
bash scripts/backup.sh staging
read -rp "Paste the complete backup directory path: " archive
bash scripts/restore.sh staging "$archive"
```

Expect **Verification only. No data changed.** Save the folder privately off the VM. Follow [the full recovery drill](06-backup-and-restore.md#4-prepare-a-separate-recovery-vm) on an isolated machine. Confirm the synthetic account and portfolio counts there. Never pass the restore confirmation flag on the source site.

## 14. Enable and test automatic deployment

In **zi-app-api** and **zi-app-web**, open **Settings → Secrets and variables → Actions → Variables** and set `AUTO_STAGING_ENABLED` to `true`. Keep the deploy switch on. Resume merges. Test one repository at a time with small, reviewed changes using the [team workflow](01-team-workflow.md).

| Test | What to follow in GitHub | What to verify |
| --- | --- | --- |
| Web wording change | Web CI → publish → Request staging → linked Deploy staging run | Refresh the page and check the new wording |
| API change | API CI → publish → Request staging → linked Deploy staging run | Check the changed endpoint and sign-in. Confirm a pre-migration archive for a new digest |
| Deployment guide improvement | Deployment CI → Deploy staging | Check the deploy commit in `current.json`. With identical app digests no migration should run |
| Local DB guide improvement | Local database CI → validate | No staging run is requested |

In each staging run, compare the verified commit IDs and the contents of `~/zi-staging/current.json` on the VM. Check `/health` and sign-in again. If another merge arrived during a run, inspect the latest run for the new commit before retrying.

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

Finish steps 11–13 first, so that staging works.

### Prepare it once

As **ziapp on the VM**:

```bash
install -d -m 700 "$HOME/zi-production"
cd "$HOME/zi-production"
umask 022
git clone --branch main --single-branch git@github.com:povverster/zi-app-deploy.git deploy
install -m 700 deploy/scripts/promote.sh "$HOME/zi-production/promote.sh"
install -m 600 deploy/production.env.example "$HOME/zi-production/production.env"
openssl rand -hex 32
openssl rand -hex 32
nano "$HOME/zi-production/production.env"
```

Enter the production hostname in `SITE_DOMAIN` and the two **new** passwords. Never copy them from staging. Save them in your password manager.

Then repeat [Configure nginx and HTTPS](#configure-nginx-and-https) from point 3 as the **VM administrator** with these values:

```bash
environment=production
site=invest.your-domain.tld
port=8082
examples=/home/ziapp/zi-production/deploy/nginx
```

Expect `502` again at the end.

### Release to production

As **ziapp on the VM**, every time you want to update production:

```bash
bash "$HOME/zi-production/promote.sh"
```

It shows the release from staging and the one in production, and asks you to type `production`. On an API change it stops the production API, saves a verified backup and updates the database before starting the new version. Expect `Verified https://…` at the end. If it fails, do not repeat it blindly. Follow [find the problem](03-operations.md#find-the-problem).

Create the administrator and then a separate account for your own portfolios:

```bash
cd "$HOME/zi-production/deploy"
bash scripts/create-user.sh production admin@your-domain.tld "Your Name" --admin
bash scripts/create-user.sh production you@your-domain.tld "Your Name"
```

### Set up backups before entering real data

1. Take a backup and check it.

```bash
cd "$HOME/zi-production/deploy"
bash scripts/backup.sh production
read -rp "Paste the complete backup directory path: " archive
bash scripts/restore.sh production "$archive"
```

2. Run `crontab -e` as `ziapp` and add this line for a backup every night at 03:15. It keeps the latest 30 manual backups and **deletes older manual ones**.

```text
15 3 * * * cd "$HOME/zi-production/deploy" && bash scripts/backup.sh production --keep 30 >> "$HOME/zi-production/backup.log" 2>&1
```

The next day, check that `~/zi-production/backup.log` ends with `Verified manual backup`.

3. Copy backups off the VM regularly. If the VM is lost, backups stored only on it are lost too. From **PowerShell on your computer**, into a private folder outside Git and shared drives:

```powershell
scp -r adminuser@invest.your-domain.tld:/home/ziapp/zi-production/backups D:\private\ziapp-backups
```

The administrator login must be able to read that folder. If you [added your key to `ziapp`](#optional-sign-in-directly-as-ziapp), you can use `ziapp` instead of `adminuser`. The archives contain your real data and are not encrypted.

4. Practice a restore from a copy on [a separate machine](06-backup-and-restore.md#4-prepare-a-separate-recovery-vm).

**Check** — `https://invest.your-domain.tld/health` shows `Healthy`. A staging account cannot sign in to production. A restore from an off-VM copy has worked. Now you can enter real data.
