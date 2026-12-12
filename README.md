# ZiApp infrastructure

Local development and deployment configuration for Zorjd Investments.

## Where to start

| I want to… | Read |
| --- | --- |
| Make a change, open my first pull request or see whether it reached the test site | [1. Everyday team workflow](docs/01-team-workflow.md) |
| Protect the three main branches now and connect an Ubuntu VM later | [2. One-time setup for GitHub and Ubuntu](docs/02-ubuntu-staging.md) |
| Try the full stack without a server, check a deployment or recover from a failure | [3. Local checks and staging operations](docs/03-operations.md) |
| Run only the local development database | [Start local PostgreSQL](#start-local-postgresql) below |
| Move local data from PostgreSQL 18 to 19 | [4. Back up and upgrade PostgreSQL](docs/04-postgresql-upgrade.md) |
| Review dependency updates and keep the projects in sync | [5. Dependency checklist](docs/05-dependency-updates.md) |

Work on a new branch, review the pull request and merge it into `main`. GitHub reruns checks and publishes the web or API image when applicable. Once enabled, staging verifies all three repositories and updates the test site with the exact tested images.

**Before the VM exists**, leave `AUTO_STAGING_ENABLED` off in all three repos. You can use CI and publish images without a server. There is no production release job. The staging Compose file has its own project, database and volumes. Keep real financial data out of staging.

The application source stays in sibling repositories:

```text
zorjd-investments/
  zi-app-api/
  zi-app-web/
  zi-app-infra/
```

## Start local PostgreSQL

**Existing version 18 database?** Read the [upgrade guide](docs/04-postgresql-upgrade.md) before starting PostgreSQL 19.0. The old volume must be backed up and restored to a separate volume. The steps below are for new or already upgraded setups.

Create your untracked local environment file once:

```powershell
if (-not (Test-Path .env)) { Copy-Item .env.example .env }
```

Start the database:

```powershell
docker compose -f compose.dev.yml up -d postgres
docker compose -f compose.dev.yml ps
```

Stop services without deleting data:

```powershell
docker compose -f compose.dev.yml down
```

The default local connection string is:

```text
Host=localhost;Port=5432;Database=zi_app;Username=zi_app;Password=zi_app_local_dev
```

The defaults are development-only. Production secrets must come from the deployment
environment and must never be committed.

## Database migrations

Start PostgreSQL here, then apply migrations from the sibling API repository using
its [migration instructions](../zi-app-api/README.md#apply-pending-migrations).
API startup does not apply them automatically.

The manual-trade stage requires `AddManualTradeEntry` after the existing identity
migration. It preserves existing data; do not delete tables or the Docker volume.
See the [trade guide](../zi-app-api/docs/trading/manual-trade-entry.md#exchange-rate-handoff-and-migrations)
for the new pending-rate/correction schema and downgrade restrictions. Successful
API integration tests use separate disposable databases, not your local database.

NBU rate resolution additionally requires `20260920191527_AddNbuExchangeRates`
after `AddManualTradeEntry`. This preserves existing rates/trades and adds
provenance and resolution audit fields. Downgrade refuses to erase that new history.
Use the same migration procedure, without resetting the database.

The API needs outbound HTTPS to `bank.gov.ua` for on-demand rate requests, with
no API key. There is no rate scheduler or automatic backfill to configure.
See the [NBU guide](../zi-app-api/docs/exchange-rates/nbu-exchange-rates.md)
for exact-date behavior, errors, and acceptance checks. Automated tests use fixed
NBU responses. Existing Compose services and volumes are unchanged.

## Split/holdings upgrade

The API additionally requires `20261002125349_AddSplitManagement` after
`AddNbuExchangeRates`. It preserves existing splits/trades/rates/reports and adds
split ordering/provenance/correction storage. Downgrade refuses to erase new
split history; use forward migrations without deleting the database.

Drain older API writers before upgrading: this stage coordinates trade and split
changes with a shared/exclusive ledger lock that older writers do not take.
Apply the migration to the confirmed target, then run only updated writers.
Use the [split/holdings acceptance guide](../zi-app-api/docs/holdings/splits-and-holdings.md).
No Compose/volume changes or extra network configuration are needed; holdings
GET does not fetch rates. Passing integration tests does not migrate your local DB.

## Saved draft report upgrade

The later [2025 filing-readiness research](../zi-app-api/docs/reports/ua-2025-filing-readiness.md)
remains a legal-research baseline, not filing approval. Its separate annual
preparation API is now implemented; see the additional upgrade below. The
existing saved-report upgrade instructions remain unchanged.

The API requires `20261002140835_AddDraftTaxReports` after `AddSplitManagement`.
It preserves source data and existing runs, adds nullable report snapshot metadata
and widens calculated match columns to retain full .NET decimal precision.
Legacy runs are not backfilled with guessed historical inputs. Downgrade refuses
to erase saved snapshots or narrow calculated values with precision/range loss.

Stop/drain old API writers, back up the confirmed target database and apply the
forward migration before starting updated instances. Use the
[report acceptance guide](../zi-app-api/docs/reports/draft-tax-reports.md) to verify
saved history, exports, missing-rate handling and privacy. Reports are drafts,
not official filings, and never contact NBU during creation or reads.

No Compose/volume changes or extra services are needed. Backups must preserve
private report snapshots together with their source/audit data. Automated tests
use disposable databases and do not migrate the user's development database.

## Annual preparation upgrade

The [annual preparation contract](../zi-app-api/docs/reports/annual-preparation-drafts.md)
requires `20261003152645_AddAnnualPreparationDrafts` after `AddDraftTaxReports`.
It adds only a separate owner-scoped snapshot table with its index/constraints.
Previous portfolio reports, trades and values remain unchanged. Downgrade refuses
to erase any saved annual drafts; use forward migrations without resetting data.

Confirm/back up the target and follow the same controlled migration procedure.
API startup and tests do not migrate the user's database. No new Compose service,
secret, external network dependency or volume is needed. Include annual snapshots,
outside-app amounts and evidence references in private-data backup/logging design.
All annual drafts remain non-filing-ready, with no payable or accepted loss deduction.

## Configured-tax reporting upgrade

The [configured-report API](../zi-app-api/docs/reports/configured-tax-reports.md)
needs `20261004144649_AddConfiguredTaxReports` after `AddAnnualPreparationDrafts`.
It adds private yearly settings revisions and configured-report snapshots without
rewriting existing data. Downgrade refuses to erase saved settings/reports.
Follow the same target-confirmation, backup and controlled forward-migration
procedure above. No volume reset, new service or Compose change is required.
Include these private records in backup/restore design. Tests migrated only
disposable databases, not the user's database.

User-configured reporting does not wait for the older specialist-review gate.
Official forms remain separate; web foundation/authentication are implemented.
The [web tax report guide](../zi-app-web/docs/configured-tax-ui.md) covers per-portfolio rates and taxes. The [2025 annual preparation guide](../zi-app-web/docs/annual-preparation-ui.md) covers the separate summary across portfolios. Its browser acceptance creates and removes an isolated PostgreSQL instance and uses the existing annual preparation migration.

The API uses .NET 11. Check the SDK against the API repository's `global.json` and use matching 11.0 base images. [API changelog](../zi-app-api/CHANGELOG.md)

Performance development starts with the [offline calculation and source assessment](../zi-app-api/docs/performance/portfolio-performance.md). The reference example requires neither a database nor market-data credentials. Apply `20261211202733_AddDailyCloses` after `AddConfiguredTaxReports` in the normal backed-up schema window. It creates an empty `daily_closes` table. Include revisions in backups. Downgrade refuses to drop a populated table. The API integration suite verifies upgrades and rollback on disposable PostgreSQL. The next migration, `20261211203520_AddPortfolioCashStatements`, adds owner-private opening cash, coverage and movement history. Back up both cash tables together with portfolios and instruments. Downgrade refuses to erase even a confirmed empty statement. Apply only to a confirmed, backed-up target. Compose needs no additional service or credentials.

The [daily valuation API](../zi-app-api/docs/performance/portfolio-performance.md#daily-valuation-api) uses the same migrations. The API image already installs tzdata for exchange close times. Run `dotnet test ZiApp.sln -c Release --filter FullyQualifiedName~Performance` from `zi-app-api` with Docker running. The integration cases seed synthetic data in disposable PostgreSQL. A local database without closing observations will show price or benchmark gaps.

Run `npm run test:api:real` in the sibling web checkout with Docker for the [performance UI example](../zi-app-web/docs/performance-ui.md). The harness seeds prices and index levels only in a disposable database and removes it after verification. No additional services, migrations or provider credentials are required for this UI change.

## Run the local web app

The three repositories stay independent. Use separate terminals:

1. **Database**, in `zi-app-infra`: start PostgreSQL with the commands above.
   Preserve the existing .env and postgres_data volume.
2. **API**, in `zi-app-api`: follow its [setup/migration guide](../zi-app-api/README.md).
   Confirm/back up the intended database and apply pending forward migrations
   deliberately, not as a side effect of opening the frontend. First-admin setup
   is documented in the [authentication guide](../zi-app-api/docs/security/authentication.md);
   keep passwords out of Git/logs. Then run:

   ```powershell
   dotnet run --project src/ZiApp.Api --launch-profile http
   ```

3. **Web** — In `zi-app-web`, follow the [web setup guide](https://github.com/povverster/zi-app-web/blob/main/README.md#start-locally)
   to select Node.js 26.15.0 and npm 12.2.3. Then start the web app.

   ```powershell
   npm ci
   npm run dev
   ```

Open [http://localhost:5173](http://localhost:5173). The web server proxies /api
and /health to the API on port **5050**; the browser uses a single origin.
Select **Connection → Check connection** for read-only API/database health.
Readiness does not prove the migration history or account login. Sign in with an
existing account; super admins see **Create account**. No public registration or
email invitation is available. Open **Portfolios** to create, rename, archive or
restore your portfolios. Trade entry and report screens follow in the web roadmap.

The shell also runs without the API or Docker and shows an unavailable state
when a requested check fails. Its automated tests use isolated servers on
**4173** and **5510**, not PostgreSQL; see the [web README](../zi-app-web/README.md).
The separate `npm run test:api:real` command in the web repo verifies portfolios and actual
cookies/CSRF using a temporary API on **5511**, web on **4174**, and a newly
labelled disposable PostgreSQL DB on a random port. It applies migrations and
creates generated test accounts only there, then removes its own fixture.
The [release checks](../zi-app-web/docs/release-checks.md) include a desktop gain and mobile loss from administrator provisioning through saved reports and downloads. For the built frontend run `npm run check` first, then run the real suite with `PLAYWRIGHT_PREVIEW=1`. Both modes need the sibling API and Docker. Neither uses the development Compose database.
No personal DB migration, Compose change or volume reset is part of this stage.
Vite dev/preview servers are local tools, not a production deployment.

## Repository ownership

This repository owns [staging Compose](compose.staging.yml), [release verification](scripts/release.py) and the [deployment workflow](.github/workflows/staging.yml). Web owns Caddy and its image. API owns its image and EF migrations. Production configuration, monitoring, scheduled off-host backups and operational acceptance are separate work.
