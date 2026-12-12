# Set up staging once

**Audience** — the GitHub repository administrator and the person responsible for the new Ubuntu VM. Developers only need the [everyday workflow](01-team-workflow.md). For failures see [operations](03-operations.md).

**No VM yet? Complete part A and stop.** Leave all three staging switches off. There is no domain, server or production credential bundled with these files. Commands in the VM sections are Bash commands for a dedicated, fresh Ubuntu host. Do not run them against an existing database.

## A. Prepare GitHub before the server exists

1. In [infra](https://github.com/povverster/zi-app-infra), [API](https://github.com/povverster/zi-app-api) and [web](https://github.com/povverster/zi-app-web), confirm `main` is the default branch. In **Settings → Actions → General**, allow GitHub Actions and the GitHub-owned actions in these workflows. Keep the default token read-only. The app `publish` jobs request package write access explicitly. Confirm account policies allow package creation and the desired private visibility, and check Actions minutes and storage allowances.
2. **Settings → Secrets and variables → Actions → Variables → New repository variable**. Set `AUTO_STAGING_ENABLED` to `false` in **each** repo. Missing also means off. Use a repository variable, since the jobs check it before loading an environment. Do not define the same name elsewhere.
3. Push the setup branches when ready and open three PRs targeting `main`. Wait for the checks in the table below to appear. Inspect **Files changed**, especially workflows, scripts and secrets handling.
4. In each repository open **Settings → Rules → Rulesets**, create an active branch ruleset targeting `main` (or use **Branches → branch protection**). Require a pull request before merging, block force pushes and deletion, require the corresponding checks below, and require updates from `main` before merging. Avoid bypass privileges. Require one independent approval and dismiss stale reviews where another reviewer is available. A solo maintainer can require PRs and checks with zero approvals until a second reviewer joins. Select the checks shown by GitHub Actions after the first run.
5. Use **Squash and merge** or **Create a merge commit** for each setup PR, starting with infra, then API, then web. Let each merged commit finish CI. Do not require `publish`, `Request staging` or `Deploy staging` on PRs. They run after the merge. A direct push cannot supply the merged PR evidence required for staging.
6. Check **Actions** on `main`. Both apps should have a green `publish` job and a `staging-release-1` artifact on a first attempt. Check the owner’s **Packages** page for `ghcr.io/povverster/zi-app-api` and `ghcr.io/povverster/zi-app-web`. Keep packages private and grant the matching repo write access if a package already exists. Skipped staging jobs are expected.

| Repository | Required checks | What they cover |
| --- | --- | --- |
| zi-app-infra | `validate` | Both Compose files, shell syntax and release rules |
| zi-app-api | `build-and-test`, `image` | Release build, unit and disposable PostgreSQL tests, image startup |
| zi-app-web | `check`, `image` | Static checks, unit tests, build, desktop/mobile browser tests with a stub and image startup |

Branch rules and GitHub environments can depend on plan and visibility. If the controls are unavailable for these repositories, keep staging disabled until the owner can protect `main` and limit staging secrets to approved deployments. See [branch protection](https://docs.github.com/en/repositories/configuring-branches-and-merges-in-your-repository/managing-protected-branches/about-protected-branches) and [environments](https://docs.github.com/en/actions/how-tos/deploy/configure-and-manage-deployments/manage-environments).

**Checkpoint A** — three protected branches and green merged builds, two private images, no server connection. If setup is delayed, the artifact may expire. See [how to refresh a release](03-operations.md#retry-safely).

## B. Prepare a dedicated VM

Use an Ubuntu 24.04 LTS x86-64 VM, a stable public address and a DNS name you control. Throughout this guide replace `stage.your-domain.tld` with your actual hostname. Keep a separate administrator login and working provider console. Use synthetic test portfolios only.

1. Point a DNS **A** record for that name to the VM. Publish **AAAA** only if IPv6 also reaches it. Use direct DNS for the initial setup. Avoid another proxy or service on the same ports.
2. Permit inbound TCP **80** and **443** for [Caddy HTTPS](https://caddyserver.com/docs/automatic-https) and allow key-based SSH from your administrators and the deployment runner. GitHub-hosted runners need a route to SSH. If your firewall only allows your office IP, arrange controlled runner access before enabling deployment. Keep database and API ports private. Verify the provider firewall as well as the host. Allow outbound DNS, HTTPS to GitHub, registries and certificate services, and SSH to GitHub for Git fetch.
3. As your normal **VM administrator**, install updates, reboot if required, and install Docker Engine and its Compose plugin using [Docker's Ubuntu guide](https://docs.docker.com/engine/install/ubuntu/). Use a current Compose v2 plugin supporting `up --wait`. Verify a second key-based administrator session before changing any SSH policy.

```bash
sudo apt update
sudo apt install -y ca-certificates curl git openssh-server openssl python3 util-linux nano
sudo systemctl enable --now docker
sudo docker version
sudo docker compose version
sudo adduser --disabled-password --gecos "" ziapp
sudo usermod -aG docker ziapp
sudo -iu ziapp
```

The last line opens a shell as the new deployment user. Its home should be `/home/ziapp`. The [Docker group grants root-level access](https://docs.docker.com/engine/install/linux-postinstall/). Reserve this VM for staging. Do not let teammates share this login or reuse production credentials.

## C. Give the VM read access

Run these steps **as ziapp on the VM**. The VM downloads infrastructure from Git and the two built images from GHCR. It needs no application source checkouts.

```bash
whoami
docker info >/dev/null
install -d -m 700 "$HOME/.ssh" "$HOME/zi-staging"
ssh-keygen -t ed25519 -N '' -f "$HOME/.ssh/id_ed25519" -C "zi-staging-read-infra"
cat "$HOME/.ssh/id_ed25519.pub"
```

Use a fresh key. Stop if prompted to overwrite an existing key. Copy the printed **public** line into **zi-app-infra → Settings → Deploy keys → Add deploy key**. Leave write access unchecked. The private key stays on the VM. During the first clone compare the offered fingerprint with [GitHub's published fingerprints](https://docs.github.com/en/authentication/keeping-your-account-and-data-secure/githubs-ssh-key-fingerprints) before accepting.

```bash
cd "$HOME/zi-staging"
umask 022
git clone --branch main --single-branch git@github.com:povverster/zi-app-infra.git infra
git -C infra status --short --branch
install -m 700 infra/scripts/receive.sh "$HOME/zi-staging/receive.sh"
install -m 600 infra/staging.env.example "$HOME/zi-staging/staging.env"
```

Run those `install` commands only on first setup. Recopying the example would overwrite your secrets. The receiver sits outside the checkout so it can verify the requested revision before updating the files. Review and reinstall it separately if that script changes.

For private images, grant a dedicated GitHub account read access to both packages. Create a [personal access token (classic) for GHCR](https://docs.github.com/en/packages/working-with-a-github-packages-registry/working-with-the-container-registry) with just `read:packages`. Use the following prompts. Never put a token directly in a command or a ticket.

```bash
read -rp "GitHub package reader username: " registry_user
read -rsp "GHCR read token: " registry_token
echo
printf '%s' "$registry_token" | docker login ghcr.io -u "$registry_user" --password-stdin
unset registry_token
chmod 700 "$HOME/.docker"
chmod 600 "$HOME/.docker/config.json"
```

Expect `Login Succeeded`. Protect this account and its Docker configuration. Use a credential helper where available. Track the token expiry.

## D. Configure the new database and first administrator

Still as **ziapp**, generate two different database passwords and a separate random part for the first admin password in a private terminal.

```bash
openssl rand -hex 32
openssl rand -hex 32
openssl rand -hex 24
nano "$HOME/zi-staging/staging.env"
```

Save each secret securely in your team's password manager. Keep one `NAME=value` per line with no spaces around `=`. Replace the six values in the file. Do not include backticks, quotation marks or placeholders.

| Setting | What to enter |
| --- | --- |
| `STAGING_DOMAIN` | Your lowercase DNS hostname only, without `https://`, a path or a port |
| `DB_ADMIN_PASSWORD` | First 64-character lowercase hex output, for PostgreSQL initialization |
| `DB_APP_PASSWORD` | Second 64-character lowercase hex output, for the separate `ziapp` database role |
| `BOOTSTRAP_ENABLED` | `true` for this first launch only |
| `BOOTSTRAP_EMAIL` | The staging administrator's login email |
| `BOOTSTRAP_PASSWORD` | The third random output with an uppercase letter, lowercase letter, digit and `!` appended. Avoid `$` and `#` in this file. |

In nano press **Ctrl+O**, **Enter**, **Ctrl+X**. Check `stat -c '%a %n' "$HOME/zi-staging/staging.env"` shows `600`. Database passwords initialize the empty volume only. Changing this file alone cannot rotate existing roles. Keep it outside Git and out of logs. Avoid printing resolved Compose configuration.

## E. Give GitHub Actions restricted access to this VM

This is a second key pair in the opposite direction. On your **trusted administrator computer**, generate a dedicated Ed25519 key. In PowerShell use `ssh-keygen -t ed25519 -f "$HOME/.ssh/zi-staging-actions" -C "zi-actions-to-staging"`. Use a fresh filename. Press Enter twice for an empty passphrase so the automated job can use it. Protect the private file.

1. As **ziapp on the VM**, use `nano "$HOME/.ssh/authorized_keys"`. Append **one line**, replacing the public-key portion below with the complete line from `zi-staging-actions.pub`. Keep the restriction and command prefix. Preserve any existing entries.
2. Save and run `chmod 600 "$HOME/.ssh/authorized_keys"`. The new key can request `ziapp-stage` through the receiver. A normal interactive SSH session with that key should fail.
3. Put the **private** file, including its BEGIN/END lines, in the infra environment secret `SSH_PRIVATE_KEY` in part F. Never put that private file on the VM or in Git.

```text
restrict,command="/home/ziapp/zi-staging/receive.sh" ssh-ed25519 REPLACE_WITH_PUBLIC_KEY zi-actions-to-staging
```

To verify the server itself, read its host public key from the **trusted VM console**. This is a third identity, already owned by the SSH server.

```bash
sudo ssh-keygen -lf /etc/ssh/ssh_host_ed25519_key.pub
sudo cat /etc/ssh/ssh_host_ed25519_key.pub
```

Run those two commands as your normal administrator. Build one `SSH_KNOWN_HOSTS` line from the exact hostname you will use as `SSH_HOST` followed by the key type and public key text from the second command. Use `stage.your-domain.tld ssh-ed25519 AAAA...` on port 22 or `[stage.your-domain.tld]:2222 ssh-ed25519 AAAA...` on port 2222. Replace the examples with real values. Never accept an unverified host key from a failed run.

## F. Store GitHub credentials

In **each** repo go to **Settings → Environments → New environment**, name it `staging` and restrict deployment branches to the selected **branch** `main` only. Do not add tags. Leave required environment reviewers off for automatic staging after PR review. Use **Environment secrets → Add secret**. The repository switches from part A stay off until part G.

| Where | Secret name | Value |
| --- | --- | --- |
| web and API, each | `DEPLOY_DISPATCH_TOKEN` | A separate fine-grained token for each, limited to **zi-app-infra** with **Actions read and write** to start and track a run |
| infra | `SOURCE_READ_TOKEN` | Fine-grained token limited to **zi-app-web and zi-app-api** with read-only **Actions**, **Contents** and **Pull requests** |
| infra | `SSH_HOST` | VM's reachable hostname or IPv4 address matching the pinned host entry |
| infra | `SSH_USER` | `ziapp` |
| infra | `SSH_PORT` | Optional, defaults to `22` |
| infra | `SSH_PRIVATE_KEY` | Private Actions key from part E, including line breaks |
| infra | `SSH_KNOWN_HOSTS` | Verified host entry from part E |

For fine-grained tokens open **GitHub profile → Settings → Developer settings → Personal access tokens → Fine-grained tokens**. Select the owner `povverster`, only the repositories in the table, the stated repository permissions and an expiry. Metadata read is automatic. Use a token owner with the corresponding access. Record who renews each token and when. GitHub supplies the built-in `GITHUB_TOKEN` for each repository's own work. The registry token from part C stays on the VM. No GitHub secret needs a database password.

## G. Turn it on and prove it works

1. Pause merges for setup. Check all three current `main` builds are green and the two release artifacts can still be downloaded. Refresh expired ones using [operations](03-operations.md#retry-safely).
2. Change **only infra's repository variable** `AUTO_STAGING_ENABLED` to `true`. Infra merges can now deploy. Open **zi-app-infra → Actions → Deploy staging → Run workflow**, select **main**, then **Run workflow**. There is no image or branch override. Watch the steps through HTTPS verification.
3. From a different computer visit the actual HTTPS address and `/health`. Expect a trusted certificate and `Healthy`. Sign in as the first admin. Keep the password securely. If the login fails, stop here and use [operations](03-operations.md).
4. Back on the VM as `ziapp`, edit `~/zi-staging/staging.env`. Set `BOOTSTRAP_ENABLED=false` and leave `BOOTSTRAP_EMAIL=` and `BOOTSTRAP_PASSWORD=` empty. Run **Deploy staging** on `main` again. Compose recreates the API with the new settings. This removes startup provisioning and preserves the account. Sign out, sign back in, and create a normal test user.
5. Set the same repository variable to `true` in **web and API**. Merge a small reviewed change in each app in turn. Follow **Request staging** to the infra run. Confirm the expected merged commit in its log and complete the [site checklist](03-operations.md#check-the-site). Test an infra-only PR too.
6. Record the URL, responsible maintainer, run links, credential renewal dates and result of the recovery rehearsal privately. Share the URL and the [team guide](01-team-workflow.md) with coworkers. Issue separate test accounts. Never share the bootstrap login.

**Finished** means all three merge paths have been seen to work on the actual VM. The local rehearsal cannot verify GitHub permissions, remote SSH, public DNS or certificate issuance. Production remains a separate future decision.
