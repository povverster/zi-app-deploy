# Getting one change onto the test site

**Start here if you write code, change text or review a pull request.** Only the person setting up the server needs the [CI/CD setup tutorial](02-ci-cd-setup-step-by-step.md). If a deployment is red, use the [recovery guide](03-operations.md).

Before your first commit, follow the [public repository checklist](08-public-repositories.md) for Git email, sample data and pre-push review.

## What happens to my change?

Suppose the portfolio page has a spelling mistake. You fix it in your own copy of the work, ask a teammate to check it, and then add it to the team's shared version. GitHub tests that version before the test site can change.

```text
Short-lived branch → pull request → green checks → review → merge into main
                                                             ↓
                                              checks on the merged code
                                                             ↓
                                      publish web/API image when applicable
                                                             ↓
                              if enabled, update and verify the staging site
```

| Word | Meaning here |
| --- | --- |
| Repository (repo) | One project's files and their history. Each of the four has its own branches and pull requests. |
| Branch | A named line of work. `main` is the shared version. Use a new branch for each task, including docs. |
| Commit / push | Save a change in local Git / send those commits to GitHub. Pushing your branch does not put it on the site. |
| Pull request (PR) / merge | Ask to include your work / accept it into `main`. A reviewer can ask for edits first. |
| CI | GitHub Actions runs tests and builds the project. Each check turns green or shows a failure. |
| Image | A runnable package. GitHub Container Registry (GHCR) stores it. A digest identifies its exact contents. |
| CD / staging | Automatic delivery to a separate test website for the team, using made-up data. Staging is an environment. There is no `staging` Git branch. |
| Production | The live site with real data. It changes only when the operator [promotes a release](02-ci-cd-setup-step-by-step.md#17-add-production) that staging verified. |

Merges in web, API and deployment can update the test site when automatic staging is enabled. A local database merge runs its own checks. Normal development needs neither an SSH key nor a server password.

## 1. Pick a repository

| Change | Open | Checks to look for on the PR |
| --- | --- | --- |
| Screens, translations, browser tests, Caddy web server | [zi-app-web](https://github.com/povverster/zi-app-web) | Web CI → `check` and `image` |
| Login, calculations, endpoints, database migrations | [zi-app-api](https://github.com/povverster/zi-app-api) | API CI → `build-and-test` and `image` |
| Local PostgreSQL, developer backups | [zi-app-db](https://github.com/povverster/zi-app-db) | Local database CI → `validate` only |
| Staging, server Compose, server scripts, these guides | [zi-app-deploy](https://github.com/povverster/zi-app-deploy) | Deployment CI → `validate` |

If you need two repos, use two branches and two PRs. Link them in both descriptions. Each merge can go live on staging separately. For example, add a compatible API field first, wait for green staging, then merge the screen that reads it. Remove an old field in a later PR once nobody uses it.

## 2. Start from an up-to-date main

Open PowerShell in the folder containing the checkouts. If this is your first day, open the repo link above, select **Code → HTTPS**, and run `git clone` followed by the copied URL. Sign in to GitHub if prompted. Clone each repo you need into the same parent folder. Open its README for local setup.

This example fixes the web README. The branch name uses `docs/` for the type of change, `pvr-` for the developer prefix and `20261212` for the creation date in `YYYYMMDD` format. Use the date you create the branch and the same name when you push it.

```powershell
cd zi-app-web
git status --short --branch
```

If you see changed files below the branch name, stop and save that work on its own branch first. Ask its author if you are unsure who owns it. Never discard a teammate's files to start a task.

```powershell
git switch main
git pull --ff-only
git switch -c docs/pvr-20261212-clarify-portfolio-help
```

You should see `Switched to a new branch`. If the pull fails, resolve that with a teammate before editing. In Visual Studio you can instead use **Git → New Branch**, choose the updated `main` as the starting point and check out the new branch.

## 3. Edit, check and send your branch

Make the change and save the file. Update tests and user instructions when behavior changes. Keep new release notes under **Unreleased**. Run the checks for your repo from its root.

- Web — after installing the versions in its README, run `npm ci`, `npm run check` and `npm run test:e2e`. See the [web checklist](https://github.com/povverster/zi-app-web/blob/main/docs/ci-cd.md) for the built site.
- API — start Docker and follow the [API checklist](https://github.com/povverster/zi-app-api/blob/main/docs/ci-cd.md) for a locked restore, Release build and tests.
- DB — with Docker, Python 3 and Git Bash, run `bash scripts/check.sh`. It verifies persistence in a disposable project.
- Deploy — use the [local checks](03-operations.md#test-locally-without-a-server). No staging credentials are needed.

```powershell
git diff
git status --short
git add -- README.md
git diff --cached
git commit -m "Clarify where to find portfolio help"
git push -u origin docs/pvr-20261212-clarify-portfolio-help
```

`git add` picks files for this commit. Substitute your own filenames. `git diff --cached` shows exactly what will be saved. Stop if it contains any password, key, .env file, personal report, spreadsheet or database dump. If a secret reached GitHub, tell the maintainer privately and replace it immediately.

## 4. Open the PR and review it

1. On the repository page choose **Compare & pull request**. Alternatively open **Pull requests → New pull request**. Set **base** to `main` and **compare** to your branch.
2. Fill in the pull request template. If this is the initial setup PR, the template may be missing. Describe what changed, how someone can check it, what you tested, any related PRs and whether the database changes. Use fictional examples in screenshots.
3. Select **Create pull request**. Ask a teammate to review **Files changed** and check the results in **Checks**. Review workflow, Dockerfile, dependency, migration and server changes carefully. Merged code can run with additional permissions.
4. A red check means open **Details**, expand the first failing step, fix it on this same branch, then add the changed files, commit and run `git push` again. The PR updates automatically. Avoid starting another PR for the fix.
5. When reviews and checks are complete, choose **Squash and merge** and confirm. A regular merge commit is also supported. Never push directly to `main`. If the merge button is unavailable, read the reason beside it and ask the maintainer for help.

## 5. Check the result

1. On **Actions** open the newest CI run for **main**, matching the merged commit. Green PR checks alone do not prove the merged build succeeded. Web and API also run `publish` here.
2. For a change confined to the local DB, a green `validate` ends the CI process. Continue to step 4. For a web or API change with staging enabled, open **Request staging** in the app repo and follow the run link in its log. For deployment changes go straight to [Deploy staging](https://github.com/povverster/zi-app-deploy/actions/workflows/staging.yml). A green deployment ends with a verified HTTPS address. A skipped job made no change.
3. Open the team's staging URL, sign in with a staging account and try what changed. For the spelling example, check the text at desktop and phone widths. For a docs-only change, check the merged page on GitHub. If anything fails, share the run link, commit and exact symptom with the team. Keep sensitive logs private.
4. After the merge, use `git switch main` and `git pull --ff-only` to refresh your checkout. Start the next task with a new branch.

You can merge the API and the web app one right after the other. The first deployment then waits for the tests of the second app and brings both to staging. **Request staging** stays yellow for that time. Verify the newest run and the three commit IDs in its log. See [operations](03-operations.md) if the latest one is still red.
