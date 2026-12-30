# Migrating from the former infrastructure repository

Use these instructions only for the original move from `zi-app-infra` to four repositories. For a new team installation use the [CI/CD setup tutorial](02-ci-cd-setup-step-by-step.md).

## Update existing checkouts

1. Save work and check `git status --short --branch` in each checkout. Keep the existing Git history. Do not make a second clone over a working directory.
2. Preserve your ignored `.env`, including any `POSTGRES_VOLUME` override. Follow [the local database transition](https://github.com/povverster/zi-app-db#moving-an-existing-checkout). Never commit the file or overwrite a working copy.
3. Rename the former infrastructure folder to `zi-app-deploy` once. In that directory check `git remote get-url origin`. If still on the old URL, set `git remote set-url origin git@github.com:povverster/zi-app-deploy.git` or use its HTTPS clone URL from **Code**. Check the result.
4. Keep automatic staging disabled across the three release repos during the switch. Review the DB changes, then deployment, API and web in separate PRs. The deploy workflow listens for `Deployment CI`. The app dispatch target is `povverster/zi-app-deploy`. Check token access after renaming the repository.
5. If a VM was configured with the old path, pause deployments and verify its layout, backups and release history before changing the checkout. The new receiver expects `~/zi-staging/deploy` and payload key `deploy`. Install the matching [receiver](03-operations.md#pause-recover-and-roll-back) while idle. Never replace a populated `staging.env` with the template.

## One time only if zi-app-db is empty

GitHub needs a first commit on `main` before it can compare branches. This section is for the owner with the prepared, uncommitted files on a new local branch and **no existing remote branches**. If someone has already published files, stop, fetch and use a normal branch based on their `main`. Never force-push.

1. From `zi-app-db`, run `git remote get-url origin` and `git ls-remote --heads origin`. Expect the correct DB repository and a successful command with **no branch rows**. A connection error is not proof of an empty repository. Run `git status --short --branch` and confirm that the current branch is your dated work branch and has no commits.
2. In PowerShell, create an empty starting point on that branch. No database files or project files belong in this first commit. Stop if anything is already staged. Push only that empty commit as `main`. This is the one-time initialization exception. Do not run it in an existing repository.

```powershell
git diff --cached --name-only
# Continue only with no listed files and no local commits.
git commit --allow-empty -m "Initialize ZiApp local database repository"
git show --stat HEAD
# Check the commit is empty and the remote is still empty before publishing.
git push origin HEAD:main
```

3. Confirm GitHub now lists `main`. Stay on your dated branch. Review `git status --short` and `git check-ignore .env`. Stage only the intended public files. Verify `git diff --cached`. No credentials, database contents or `.env` should appear. Commit the reviewed files and push the **work branch** using the [team instructions](01-team-workflow.md#3-edit-check-and-send-your-branch). Open a normal PR into the new `main`. After merge use `git fetch origin` and `git switch --track origin/main` if a local main branch does not exist.

## Move the VM folder to /opt

ZiApp used to live in `/home/ziapp/zi-staging`. It now lives in `/opt/ziapp/staging`. These steps are for a VM where **no deployment has run yet**. If containers are already running, pause deployments first and plan a short downtime.

1. As the VM administrator, check that nothing runs. Expect an empty list.

```bash
sudo docker ps -a --filter label=com.docker.compose.project=ziapp-staging --format '{{.Names}}'
```

2. Move the folder with its settings. This keeps the owner and the passwords.

```bash
sudo install -d -o ziapp -g ziapp -m 750 /opt/ziapp
sudo test ! -e /opt/ziapp/staging && sudo mv /home/ziapp/zi-staging /opt/ziapp/staging
sudo ls -la /opt/ziapp/staging
```

Expect `deploy`, `receive.sh` and `staging.env`, owned by `ziapp`.

3. As `ziapp`, get the new scripts and reinstall the receiver.

```bash
cd /opt/ziapp/staging
git -C deploy pull --ff-only
install -m 700 deploy/scripts/receive.sh receive.sh
grep '^cd /opt' receive.sh
```

Expect `cd /opt/ziapp/staging`. If you already added the GitHub Actions key, change the path in `/home/ziapp/.ssh/authorized_keys` to `/opt/ziapp/staging/receive.sh`.
