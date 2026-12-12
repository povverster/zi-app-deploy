# Move the local ZiApp database from PostgreSQL 18 to 19

Use this guide once if you already have local data in `zi-app_postgres_data`.
A new checkout with no database can follow [Start local PostgreSQL](../README.md#start-local-postgresql).
EF migrations update application tables. [PostgreSQL major upgrades](https://www.postgresql.org/docs/19/upgrading.html)
also require moving the stored data to the new server version.

This procedure covers the default **local** Compose project with one ZiApp
database and one owner. If you have extra roles, databases, custom volumes or
a different project name, inventory them and plan their migration separately.
Staging has separate roles and volumes. Never use this procedure on staging.

## 1. Make a backup with version 18

Stop the API and any other programs writing to the database. In PowerShell,
open `zi-app-infra`. Keep the existing `.env` credentials. Use the same terminal
for all steps and stop at the first error. Keep the backup private.

```powershell
docker volume inspect zi-app_postgres_data --format '{{.Name}}'
docker compose -f compose.dev.yml config --volumes
docker volume ls --format '{{.Name}}' | Select-String '^zi-app_postgres_data_19$'
```

The first command must print `zi-app_postgres_data`. The second should show
`postgres_data`. The last command must print nothing. If a destination already
exists, stop and check its contents before planning a retry.

The following temporary override starts the last 18.x patch used in this
rehearsal with the original volume. It keeps the existing data in place.

```powershell
'services: {postgres: {image: "postgres:18.7"}}' | docker compose -f compose.dev.yml -f - up -d --wait postgres
docker compose -f compose.dev.yml exec -T postgres sh -ec 'psql -U "$POSTGRES_USER" -d "$POSTGRES_DB" -c "SHOW server_version" -c "\dt"'
```

Check for version 18 and the tables you expect. Record the original table
list and key row counts in DBeaver for comparison. If the database looks
empty or unfamiliar, stop here.

```powershell
$backup = Join-Path $HOME ("zi-app-" + (Get-Date -Format yyyyMMdd-HHmmss) + ".dump")
docker compose -f compose.dev.yml exec -T postgres sh -ec 'pg_dump -U "$POSTGRES_USER" -Fc -f /tmp/zi-upgrade.dump "$POSTGRES_DB"'
docker compose -f compose.dev.yml cp postgres:/tmp/zi-upgrade.dump $backup
Get-Item -LiteralPath $backup
```

Confirm the copy succeeded and the file has a nonzero size. Keep its path.
The next step stops the old server. **Keep the original volume and the dump**.
Never run `down -v` when working with your own database.

## 2. Restore into a separate volume

```powershell
docker compose -f compose.dev.yml stop postgres
$env:POSTGRES_VOLUME = 'zi-app_postgres_data_19'
(docker compose -f compose.dev.yml config --format json | ConvertFrom-Json).volumes.postgres_data.name
```

Confirm the printed name is `zi-app_postgres_data_19`. Leave the API stopped.

```powershell
docker compose -f compose.dev.yml up -d --wait postgres
docker compose -f compose.dev.yml cp $backup postgres:/tmp/zi-upgrade.dump
docker compose -f compose.dev.yml exec -T postgres sh -ec 'pg_restore --exit-on-error --single-transaction -U "$POSTGRES_USER" -d "$POSTGRES_DB" /tmp/zi-upgrade.dump'
docker compose -f compose.dev.yml exec -T postgres sh -ec 'psql -U "$POSTGRES_USER" -d "$POSTGRES_DB" -c "SHOW server_version" -c "\dt"'
```

Check for version 19 and compare the tables, the rows in `__EFMigrationsHistory`
and your recorded counts in DBeaver. Refresh the connection to port 5432 if
needed. If a check fails, use the recovery instructions below.

## 3. Keep the verified database

Add this line once to your untracked `.env` so new terminals select the same volume.

```dotenv
POSTGRES_VOLUME=zi-app_postgres_data_19
```

Open a fresh PowerShell session in `zi-app-infra`. Verify that the command
below still prints `zi-app_postgres_data_19`, start the API, then sign in
and check a known portfolio. Keep the backup and version 18 volume.

```powershell
(docker compose -f compose.dev.yml config --format json | ConvertFrom-Json).volumes.postgres_data.name
```

## Recover before resuming writes

Stop the API and run `docker compose -f compose.dev.yml stop postgres`.
Remove the new `POSTGRES_VOLUME` line from `.env` and open a fresh terminal.
Run the temporary version 18 override in step 1 and recheck the original tables.
Keep using that override while investigating. Changes made after switching to
version 19 will only exist on the new volume. Reconcile them before switching back.

## Staging

A new VM starts directly on PostgreSQL 19. For an existing version 18 staging
site, pause automatic deployments and application writes first. Back up the
database **before** replacing the server. Provision a separate 19 database
with the staging roles, restore and verify it, then switch over with a rollback
plan. The regular deployment backup runs after database startup and cannot
perform a major upgrade. See [operations](03-operations.md).
