# Database backup and recovery

Use this walkthrough as the Ubuntu operator after [server setup](02-ci-cd-setup-step-by-step.md). Practice first with made-up data. The commands use staging. For production use `/opt/ziapp/production`, `production.env`, the project `ziapp-production` and the argument `production`. For a developer computer see [the local tutorial](https://github.com/povverster/zi-app-db/blob/main/docs/01-backup-and-restore.md). For a software rollback see [pause and recovery](03-operations.md#pause-recover-and-roll-back).

| Goal | Where to run it | Effect |
| --- | --- | --- |
| Save a manual backup | Staging VM | Reads the running database and writes a new private folder |
| Verify an archive | Staging or recovery VM with the matching DB running | Reads the archive and server identity without restoring data |
| Restore for a drill | **Separate, isolated recovery VM** | Writes only to a fresh, empty staging database after explicit confirmation |
| Replace a live database | Outside this procedure | Requires an approved recovery plan and a rollback point |

**Never delete a volume or empty tables to get past a refusal.** Each script needs `staging` or `production` and refuses an archive from the other environment. They share that environment's deployment lock. If it is busy, wait for the active job to finish. Never delete the lock file to force access.

## 1. Know what is protected

Each folder contains a PostgreSQL custom archive of `ziapp_staging` and a JSON manifest with the source hostname, server version, time-based identifier, purpose, size and SHA-256 checksum. The folder includes application accounts, password hashes, portfolios, trades, tax reports and settings stored in the database. Protect it as private data.

- On every **changed API digest**, including first install, deployment stops the API, backs up the database and checks that every archive record can be read before running migrations. The first such archive can be empty. A retry can contain a partially upgraded schema. Record the last good release and its time.
- Web-only changes and unchanged API images skip the migration backup. The scripts do not install a timer, copy archives off the VM or encrypt them. Arrange those separately. A snapshot on the same disk cannot cover loss of that disk.
- This is one database. Cluster roles, role passwords, PostgreSQL configuration, environment files, authentication keys, nginx sites and certificates are separate. Keep the settings, key recovery instructions and verified release identifiers in appropriate protected storage. Recovery creates the application role using [init-db.sh](../scripts/init-db.sh). The archive restores objects under that role without old ownership or grants.
- A checksum detects damage but cannot authenticate the sender. Use trusted archives and independently protected copies. A restore can execute SQL from the archive. Review [PostgreSQL dump](https://www.postgresql.org/docs/19/app-pgdump.html) and [restore](https://www.postgresql.org/docs/19/app-pgrestore.html) guidance before handling unfamiliar files. Never edit a manifest to make an archive pass.

## 2. Take a manual backup

On the **source staging VM**, sign in as the normal administrator and change to the service account. The restricted GitHub key cannot open a shell. Use Bash.

```bash
sudo -iu ziapp
cd /opt/ziapp/staging/deploy
whoami
git status --short --branch
docker --context default ps --filter label=com.docker.compose.project=ziapp-staging \
  --format 'table {{.Names}}\t{{.Status}}'
stat -c '%a %n' ../staging.env
df -h ..
```

Expect `ziapp`, the reviewed deployment checkout, a healthy `db` and settings mode `600`. Inspect available space. The backup requires the database size plus 64 MiB available on the destination. Resolve low disk space before beginning. You may leave the API online for this manual snapshot. If the archive is intended as a cutover point, pause writes and coordinate the downtime first.

```bash
bash scripts/backup.sh staging
```

Expect `Verified manual backup:` followed by an absolute path under `/opt/ziapp/staging/backups`. Record that exact path and the related release. The job writes to a temporary `.partial` directory and renames it only after checking the complete dump. A failed job leaves no new verified backup. Keep older known-good copies.

### Optional destinations and retention

To use a different protected filesystem, first confirm that the intended encrypted disk is mounted, has space and is writable by `ziapp`. Use an absolute directory outside the checkout. Replace the example path below.

```bash
bash scripts/backup.sh staging --destination /mnt/private-zi-backups/staging
```

By default nothing expires. **The following option deletes older manual backups** after a new verified backup. Use it only when a retention policy has been approved and off-host copies are verified.

```bash
bash scripts/backup.sh staging --keep 14
```

This keeps 14 verified manual snapshots in that destination, counted by folder, regardless of the number of days. Allowed values are 2 through 9999. Automatic pre-migration snapshots, other hostnames, incomplete folders and unrecognized files are excluded. Monitor disk usage and review those separately. Keep enough history to recover from an error discovered later.

## 3. Verify and protect the copy

Still in `/opt/ziapp/staging/deploy`, enter the exact folder printed in step 2. Paste an absolute path without quotation marks into the prompt. Do not choose a folder solely because it sorts last.

```bash
read -rp "Full path of the verified backup folder: " archive
ls -la "$archive"
bash scripts/restore.sh staging "$archive"
```

Look for **Verification only. No data changed.** The folder must keep its original name and contain exactly `database.dump` and `manifest.json`. The script checks the database, hostname, major version, length, checksum and complete archive readability. A successful check is only the first half of a drill.

1. Copy the entire folder through an approved encrypted transfer to private off-host storage. Keep it out of Git, GitHub Actions artifacts, tickets and shared chat. Restrict access to the recovery operators. Record the storage location separately from the decryption key.
2. Retrieve the saved copy on the recovery VM. Verify the retrieved copy again in step 5. Record the archive ID, source release, time, operator and outcome. Test this regularly and after database or backup format changes.
3. For scheduled backups, arrange a supervised scheduler to run the step 2 command as `ziapp` at the agreed interval, alert on a nonzero exit or a missing recent copy and retry after lock conflicts. Test manual recovery before enabling automatic expiry.

## 4. Prepare a separate recovery VM

**Switch machines now. Never run this part on the source VM.** Use a fresh isolated Ubuntu machine with no production or staging traffic. Do not update DNS or configure an Actions SSH key for it. Keep the original server and all its volumes intact. If a separate host is unavailable, use [the disposable local rehearsal](03-operations.md#test-locally-without-a-server) to practice with synthetic data only.

1. Follow the Docker and `ziapp` account portions of [step 6](02-ci-cd-setup-step-by-step.md#6-prepare-ubuntu-dns-and-docker). Prepare the reviewed deployment checkout at `/opt/ziapp/staging/deploy` and a mode-600 sibling `staging.env` as in steps 7–8. Use a trusted copy of the reviewed files. The recovery VM needs no deployment receiver, app packages or SSH access from GitHub.
2. Set `SITE_DOMAIN` to the original staging hostname for the manifest check. This is an identity check only. Keep DNS unchanged. Generate two new distinct local database passwords following step 8. Accounts come from the restored backup. Use the same PostgreSQL major version as the source.
3. Sign in as `ziapp` on this **recovery machine**. Confirm the machine name and Docker context. The following two Docker lists must both be empty. If either contains an entry, stop and investigate. Do not reuse an existing volume.

```bash
hostname
docker context show
docker --context default ps -a --filter label=com.docker.compose.project=ziapp-staging
docker --context default volume ls --filter name=ziapp-staging
```

4. In a fresh Bash session as `ziapp`, start **only the database**. The two temporary image values satisfy Compose's parsing requirements. They are never pulled. Do not run the API migrations on this target first.

```bash
cd /opt/ziapp/staging/deploy
dbcompose() {
  API_IMAGE=unused-api:local WEB_IMAGE=unused-web:local docker --context default compose \
    -p ziapp-staging --env-file ../staging.env -f compose.yml "$@"
}
dbcompose up -d --wait --wait-timeout 100 db
dbcompose ps --services --status running
```

Expect only `db`. There must be no application connections. Use the same terminal for the remaining steps.

## 5. Verify first, then restore

Copy the retrieved archive to a private directory readable by `ziapp` outside the checkout. Enter its full **recovery VM** path.

```bash
read -rp "Full path of the recovered backup folder: " archive
bash scripts/restore.sh staging "$archive"
```

Stop unless you see **Verification only. No data changed.** Recheck the host name, archive ID and expected recovery point. The next command writes the archive into the empty target in one transaction as database user `ziapp`. It refuses a populated database or a running app. It never drops tables.

```bash
bash scripts/restore.sh staging "$archive" --confirm-restore
```

Expect **Restore committed.** The API and web stay off. No deployment has taken place.

## 6. Prove the data is usable

For an archive from an initialized application, read the database using the application role.

```bash
dbcompose exec -T db psql -X -v ON_ERROR_STOP=1 -U ziapp -d ziapp_staging \
  -c 'SELECT "MigrationId" FROM "__EFMigrationsHistory" ORDER BY "MigrationId"' \
  -c 'SELECT count(*) FROM auth_users' \
  -c 'SELECT count(*) FROM portfolios'
```

Compare migration IDs with the API at the recorded release. Compare counts and, privately, a known synthetic portfolio and report with the recovery point. Missing application tables can mean a first-install backup was selected. Do not declare success just because the restore exited cleanly.

For a drill, record how long recovery took, what was checked and any data gap. Stop the isolated database with `dbcompose stop db` and keep or dispose of the private drill environment according to the operator's policy. For an incident, pause merges and deployment, preserve the failed system and get explicit owner approval for the chosen data-loss window, compatible application release, cutover and rollback. The scripts never switch traffic.

## If something fails

| Message or symptom | Next step |
| --- | --- |
| Another operation is running | Wait for the deployment or backup. Check Actions and the operator log before retrying. |
| Missing settings or permission error | Check `/opt/ziapp/staging/staging.env` and file mode `600`. Confirm `ziapp` can use Docker and the destination. |
| Insufficient space or `.partial` folder | Keep older copies. Check free space and the original error. Take a new backup after fixing the issue. |
| Wrong hostname, version or checksum | Recheck the trusted source and transfer. Use a matching isolated target. Obtain another copy if damaged. |
| Database must be empty or only db may run | Stop. Confirm you switched machines. Start again on a completely fresh isolated target. |
| Bare legacy `.dump` with no manifest | Preserve it separately. Ask the database maintainer to rehearse a version-matched manual restore. Do not create a fake manifest. |
| Pre-migration backup failed and the API is down | The deployment stopped the API before backup. Check the database and last verified release, correct the problem and use the [safe retry procedure](03-operations.md#retry-safely). |
