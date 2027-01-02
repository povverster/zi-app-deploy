# ZiApp deployment agent guide

## Handoff for the shared VM, 2026-12-29

- Staging and production share one VM behind the host's nginx, which also serves unrelated sites. ZiApp publishes only loopback ports. Never stop nginx, take ports 80 or 443, or reload without `nginx -t`. The owner chose to publish the real site addresses here so that guide blocks can be pasted as they are. Keep the server's IP address, other configuration and secrets out of this repository.
- One `compose.yml` serves both. `scripts/settings.py` loads `staging.env` or `production.env` and derives project and database names. nginx reaches Caddy through the network gateway `.1`, Caddy trusts only that address (`TRUSTED_PROXY`) and the API trusts only Caddy at `.10`. Keep all three aligned.
- Fail2Ban on the VM reads `/var/log/vhosts/ban-controlled/*/*_access_nginx.log`. Keep that path, file name and nginx's default log format. Keep the timing log outside `ban-controlled`, because it has another format. ZiApp answers unknown addresses with its page and status 200, so the nginx site returns 444 for scanner addresses. Before adding a page, API route or public file, check that these rules do not match it.
- Production is manual. `promote.sh`, installed at `/opt/ziapp/production/promote.sh`, deploys the release in staging's `current.json`. Do not give GitHub access to production.
- Merge the companion web change before the first deployment. Older web images ignore `TRUSTED_PROXY` and sign-in fails behind nginx.
- Not yet run on the VM.

## Public repository handoff, 2026-12-20

- Keep VM configuration, backups and logs out of public artifacts. Recheck both app release records against the current main commits before staging. No changes to the receiver, server or deployment switches.
- All 19 deployment tests and staging Compose validation passed.
- Use fictional examples throughout. Keep private data, derived figures, machine paths and file hashes out of Git, PRs, logs and screenshots. Never add private records to a blocklist.
- Check the staged diff and run `python -B scripts/check_public_files.py` before pushing. The check covers common file paths only. Review JSON, text and images manually.
- Use GitHub noreply attribution. The shared history was rewritten for privacy. Keep older clones offline and start from the current main branch. [Contributor instructions](docs/08-public-repositories.md).
- Staging remains off pending VM setup and release verification. Preserve public visibility and protected main rules.

## Handoff for the repository split, 2026-12-12

- Read [README](README.md), [CI/CD steps](docs/02-ci-cd-setup-step-by-step.md), [Ubuntu reference](docs/02-ubuntu-staging.md), [operations](docs/03-operations.md) and [recovery](docs/06-backup-and-restore.md) for the task at hand. Inspect Git status, remotes and current workflows. Distinguish local work, published branches, merged workflows and verified deployments.
- The former infrastructure GitHub repository was renamed to `povverster/zi-app-deploy`. The new `povverster/zi-app-db` owns local PostgreSQL. Both application repos dispatch to deploy. The DB repository has its own CI and never participates in a release. The [first-time setup](docs/07-repository-transition.md#one-time-only-if-zi-app-db-is-empty) covers bootstrapping an empty remote before opening a normal PR. Check actual remote state first.
- Preserve the ignored developer `.env` in zi-app-db, the Compose project `zi-app` and selected volume. The [DB guide](https://github.com/povverster/zi-app-db) handles local data, [API](https://github.com/povverster/zi-app-api) owns migrations and [web](https://github.com/povverster/zi-app-web) owns Caddy. Keep database images, API fixtures and browser fixtures aligned using [maintenance](docs/05-dependency-updates.md).
- Local rehearsal passed with synthetic data, repeated migrations, HTTPS login, a verified backup, a restore under the app role, populated-target refusal and cookie persistence. This is local evidence only. No staging server has been commissioned. Prior hosted runs before the split do not validate the renamed workflows. Keep `AUTO_STAGING_ENABLED` off until the linked verification steps are complete.

## Working agreement

- Start work on a separate branch from up-to-date `main`. Use `<type>/pvr-YYYYMMDD-<short-description>` with the local creation date, for example `feat/pvr-20261212-staging-ci-cd`. Preserve unrelated work. Commit, push, open a PR, change remote settings or deploy only when requested. Review, verify and commit each repo independently.
- Use LF, `.editorconfig` and `.gitattributes`. Update this guide, the relevant tutorials and Unreleased notes in every affected repository. Keep installation tutorials independent of project status. Put transitions in separate migration notes and track pending work here. Keep instructions beginner-friendly, specify the machine and directory, give expected output and explain how to stop safely.
- Preserve API HTTP 5050, HTTPS 5051, Vite 5173 and developer PostgreSQL 5432. Preserve same-origin web routing, cookie authentication, CSRF checks, proxy trust, Data Protection keys and private database networking. EF migrations and UUIDv7 entity generation belong in the API. Never reset personal databases or volumes to resolve a routine issue.
- Keep credentials, settings, dumps, private keys, financial data and sample sheets outside Git and logs. Never run the Ubuntu operator scripts on a personal DB. Use disposable stacks for tests. No GitHub workflow deploys production.
- After a code change run the [local validation and tests](docs/03-operations.md#test-locally-without-a-server), check shell syntax and workflow files, and run `git diff --check`. Run `python -B scripts/rehearse.py` after building the local images for stack, migration or backup changes. Review the complete untracked file list as well. Do not claim hosted success based on local tests.

## Release and recovery contract

1. Require green checks and a PR into `main`. App CI publishes an exact tested GHCR digest with a run-attempt artifact. Both apps use `DEPLOY_DISPATCH_TOKEN` only in their `staging` environments. Keep workflow name `Deployment CI` aligned with the listener in `staging.yml`.
2. Verify the current `deploy`, `api` and `web` heads, PRs, successful push CI and both release records in `scripts/release.py`. While a CI run of a current head is unfinished, `tested_heads` waits for up to 20 minutes. It never decides that a release is good: every check after it stays strict. Reject stale heads, mutable tags or alternate repos. The VM payload contains the deployment SHA in `deploy` and immutable app references. No DB input or arbitrary commands.
3. The VM uses `/opt/ziapp/staging/deploy`. Keep `receive.sh` installed separately as a forced SSH command. Receiver updates require operator review and a separate install while idle. The receiver and `scripts/database.py` share `/opt/ziapp/staging/deploy.lock`. Keep private settings, candidate/current/previous releases and backups outside the checkout.
4. On a new API digest, stop the API, take a readable backup, migrate with the exact API image, then verify HTTPS before promoting the release. On failure inspect actual containers. A failed backup can leave the API stopped. Never force a downgrade or assume `current.json` describes a failed rollout.
5. Keep backup and recovery logic shared in `scripts/backup.py`. Check identity, major version, hash and archive readability. Verification is read-only by default. Restore only to a separate isolated empty target after explicit confirmation. Retention is opt-in for verified manual backups. Never prune pre-migration or unknown archives automatically.
6. Create staging accounts with `scripts/create-user.sh`, which runs the API's `create-user` command in the running container. It needs an API image that includes the command. Never add account passwords to `staging.env` or command arguments.

## Next steps in order

- [x] All four public repositories use protected main branches. Only web, API and deploy have main-only staging environments.
- [ ] Confirm current release artifacts, package tags and expiration before commissioning.
- [ ] Commission the Ubuntu VM using steps 6–17 of the CI/CD tutorial. Validate SSH, TLS, authentication, `create-user.sh`, persistence, backups, monitoring and each merge path with synthetic data. Complete the [full account-to-report journey](https://github.com/povverster/zi-app-web/blob/main/docs/release-checks.md) through the public staging proxy.
- [ ] Agree backup frequency, retention and recovery objectives. Arrange encrypted off-host copies. Rehearse recovery from one on a separate isolated VM, including report totals, roles, keys and the intended cutover procedure. Monitor disk space, health, certificates, backup age and failed jobs.
- [ ] Add production using step 17 after staging passes. Before real data, verify nightly backups, an off-VM copy and a restore from it. Keep market data provider selection, tax validation and account isolation in the application handoffs. See [schema and upgrade notes](https://github.com/povverster/zi-app-db/blob/main/docs/02-schema-and-app.md) for feature-specific data responsibilities.

## Changelog maintenance

- Update [CHANGELOG.md](CHANGELOG.md) under `Unreleased` in the same task as each
  notable completed feature, behavior change, fix, or security improvement.
- Use the relevant Keep a Changelog categories such as `Added`, `Changed`, `Deprecated`,
  `Removed`, `Fixed`, and `Security`. Omit empty categories and describe the
  effect for users or developers rather than copying commit messages.
- Document breaking changes and any required configuration or migration steps.
  Minor formatting edits do not need separate entries.
- Keep future work in this guide's development checklist, not in the changelog.
  For changes spanning repositories, update each affected repository's changelog.
- Move unreleased entries into a version/date section when an actual release is
  made. Do not invent historical releases or treat a commit as a release.
  A changelog update alone does not authorize tagging, publishing, or deployment.
