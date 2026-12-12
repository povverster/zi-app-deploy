# ZiApp Infrastructure: agent guide

## Current handoff for staging, 2026-12-12

- Start [here for the team workflow](docs/01-team-workflow.md). Make new changes on a short-lived branch from up-to-date `main` in each affected repository. Keep one PR per repo. Commit, push, create PRs or change GitHub settings only when requested. Never push directly to `main`.
- Implemented PR checks and digest publication for reviewed web/API merges, infra validation and an opt-in staging deployment for all three merge paths. A new merge triggers the current verified set. Preserve exact PR, CI run, attempt and digest checks. Do not let callers supply mutable tags or shell commands. Maintain the separate installed copy of `scripts/receive.sh` as described in [operations](docs/03-operations.md).
- Verified locally with both Compose configurations, shell syntax, workflow lint, ten policy and deployment tests, two non-root app image checks and [the isolated rehearsal](docs/03-operations.md#test-locally-without-a-server). Repeated migrations, HTTPS/CSRF, login, a restore into a separate database and session survival across API replacement passed. Personal databases and the existing development stack were outside the test.
- [Infrastructure CI](https://github.com/povverster/zi-app-infra/actions/runs/48969226868) passed on `013377c`. Both apps also published verified images and release artifacts. Staging was skipped as intended. The checkout action now targets Node.js 24 in validation and deployment. Keep the full action commit and version comment in sync when updating it.
- Stable updates on 2026-12-12. Development and staging target PostgreSQL 19.0. **Before starting an existing database**, follow the [18 to 19 guide](docs/04-postgresql-upgrade.md). Keep the original volume. Only set `POSTGRES_VOLUME` for a verified destination. A synthetic restore from 18.6 via 18.7 to 19.0 passed. The local development stack was then recreated on a fresh PostgreSQL 19 volume. All 11 EF migrations were verified with none pending. The old volume remains disconnected. Check the active volume on each machine before starting Compose.
- Weekly Dependabot configuration covers Compose and GitHub Actions. Review the [maintenance checklist](docs/05-dependency-updates.md) for all three projects. The local staging rehearsal passed with .NET 11 and the React 19.3.1 web image on Caddy 2.11.9.
- **Next release step** — confirm branch protection in [part A](docs/02-ubuntu-staging.md#a-prepare-github-before-the-server-exists) and check the next hosted run for deprecation warnings. The owner plans to provide a dedicated Ubuntu VM later. Leave `AUTO_STAGING_ENABLED` unset or false until the VM and secrets exist. Then follow parts B–G and verify real merged deployments, public TLS, account-to-report acceptance and recovery before inviting testers. Public hosting and production verification remain pending.

## Purpose and repository boundaries

This repository owns local environments and staging deployment operations for
ZiApp. Application source and Dockerfiles belong in the sibling
[API](../zi-app-api/AGENTS.md) and [web](../zi-app-web/AGENTS.md) repositories.
Keep the three repositories separate; deployment should compose their built images.

The product is a multi-user investment tracker with private portfolios, FIFO UAH
tax calculations, and English/Ukrainian/Russian UI. Its database and authentication
keys must survive routine service restarts and deployments.

## Working agreement

- When creating a branch, use `<type>/pvr-YYYYMMDD-<short-description>` with the local date of branch creation and a lowercase, hyphenated description. For example, `feat/pvr-20261212-staging-ci-cd`.
- Inspect Git status, current Compose files, README, and related API/web contracts
  before changes. Preserve unrelated work and make one verifiable stage at a time.
- Keep LF line endings and follow `.editorconfig` and `.gitattributes`.
- Create `.env` from `.env.example` only when absent; preserve existing local
  values. Keep real secrets, database dumps, TLS private keys, and authentication
  keys out of Git and logs. Example credentials are for local development only.
- Preserve the API's local HTTP port `5050` and HTTPS port `5051`.
  Local PostgreSQL defaults to port `5432`, configurable via `POSTGRES_PORT`.
- Keep EF Core schema migrations in the API repository. Infrastructure runs the
  documented migration procedure against an identified target database.
- The backend generates UUIDv7 entity keys stored as PostgreSQL `uuid`.
  A UUID generation change alone does not require rebuilding the database.
- Inspect the exact database/volume and current user authorization before any
  destructive reset. Routine stop/restart commands must preserve stored data.
- Keep API and browser requests on the same origin in production to support
  the existing HTTP-only cookie and CSRF authentication flow.
- Commit or push only when requested; verify and commit each repository separately.
- Update this guide and operational documentation after each completed stage.
  Distinguish configuration present in Git from services actually running or deployed.
  The roadmap does not authorize deploying every remaining stage automatically.

## Changelog maintenance

- Update [CHANGELOG.md](CHANGELOG.md) under `Unreleased` in the same task as each
  notable completed feature, behavior change, fix, or security improvement.
- Use the relevant Keep a Changelog categories: `Added`, `Changed`, `Deprecated`,
  `Removed`, `Fixed`, and `Security`. Omit empty categories and describe the
  effect for users or developers rather than copying commit messages.
- Document breaking changes and any required configuration or migration steps.
  Minor formatting edits do not need separate entries.
- Keep future work in this guide's development checklist, not in the changelog.
  For changes spanning repositories, update each affected repository's changelog.
- Move unreleased entries into a version/date section when an actual release is
  made. Do not invent historical releases or treat a commit as a release.
  A changelog update alone does not authorize tagging, publishing, or deployment.

## Development progress

Baseline inspected on 2026-09-05, at commit `09f7ca7`.
Annual-preparation/configured-tax handoff updated on 2026-10-04: infrastructure
documentation only; the API has additive migrations. No Compose/service/volume changes or
user-database migration were performed. Infrastructure milestones remain unchanged.

Frontend-foundation handoff updated 2026-10-05: README now describes the three-
terminal local workflow and web-only checks. The app shell is implemented in
`zi-app-web`. No Compose, volume, service configuration or database change was needed.
The following authentication stage supersedes that stage's open login acceptance.

Authentication handoff updated 2026-10-16: localized browser account access is
implemented and five real API/CSRF browser cases passed with an isolated temporary
API and disposable PostgreSQL container. Personal Compose volumes and services
were not changed. This proves local proxy/authentication, not production TLS,
full API/web Compose or investment workflows.

- [x] Separate infrastructure Git repository and LF conventions.
- [x] Local PostgreSQL Compose service: `postgres:19.0`, configurable local
  environment, persistent `postgres_data` volume, and readiness health check.
- [x] `.env.example`, ignored local `.env`, and startup/stop documentation.
- [x] CI validation of `compose.dev.yml`.
- [x] Disposable three-service rehearsal with `compose.staging.yml`. Keep `compose.dev.yml` database-only.
- [x] Opt-in CI/CD and dedicated-VM instructions. Hosted verification is pending.
- [ ] Production deployment, reverse proxy/TLS, backups/restore, monitoring,
  and persistent ASP.NET Core Data Protection keys.

## Remaining development steps

The [2025 annual preparation screen](../zi-app-web/docs/annual-preparation-ui.md) uses the existing PostgreSQL setup. The [performance contract](../zi-app-api/docs/performance/portfolio-performance.md) records the source assessment and offline fixture. The API migration `20261211202733_AddDailyCloses` creates daily close history. Its downgrade refuses to erase observations. Verification uses disposable PostgreSQL. Apply `20261211203520_AddPortfolioCashStatements` after `AddDailyCloses` in a controlled migration window. Include `portfolio_cash_statements` and `portfolio_cash_movements` in private backups. The cash migration was exercised only on disposable PostgreSQL. The [daily valuation API](../zi-app-api/docs/performance/portfolio-performance.md#daily-valuation-api) reads the existing schema. Ensure the runtime can resolve `America/New_York` using the existing tzdata package. The `fixture` source is synthetic. The [web performance workspace](../zi-app-web/docs/performance-ui.md) is implemented. Its real browser tests use disposable PostgreSQL. The [web release checks](../zi-app-web/docs/release-checks.md) cover the account-to-report journey. The packaged web image and local same-origin HTTPS rehearsal passed. Next, verify the first real staging deployment when the VM is available. Keep the development environment provider-independent. Record actual storage/display permissions, history, secrets and attribution when a live source is chosen. For an API rebuild use the ASP.NET Core 11.0 image targeted by the API Dockerfile.

1. [ ] Complete local acceptance across all three repos. The README now documents
   database startup, controlled migration/bootstrap references, API start and
   frontend start. The web uses localhost:5173 with a same-origin proxy to 5050.
   Browser acceptance covers login/CSRF, trades, rate resolution, the two
   portfolio reports and annual preparation on disposable PostgreSQL. Local
   HTTPS rehearsal covers login and recovery. Check the complete report journey
   through public staging separately. Preserve the local database-only workflow.
2. [ ] Verify hosted image publication and staging rollout. For future production use API/web Dockerfiles from
   their source repos, versioned release images, runtime secrets, health checks,
   and persistent storage. Verify the composed app in a disposable environment.
3. [ ] Reverse proxy and TLS: same-origin web/API routing, certificate renewal,
   trusted forwarded headers, HTTPS cookies, and deliberate database network
   exposure. Verify authentication through the actual proxy.
4. [ ] Authentication key persistence: persist ASP.NET Core Data Protection keys,
   protect access, and share compatible keys/configuration across any API replicas.
   Verify login sessions survive intended restarts and replica routing.
5. [ ] Database operations: documented migration ordering, database backup schedule,
   retention, protected off-host storage, and a restore procedure. Prove restore
   works in a separate database and verify application data after restoration.
6. [ ] Deployment and recovery workflow: pre-deploy checks/backups, controlled
   migration execution, versioned rollout, health verification, and recovery
   instructions compatible with schema changes. Rehearse on staging.
7. [ ] Monitoring and alerts: service/database health, useful logs without secrets,
   disk/storage capacity, backup failures, and certificate expiry.
8. [ ] Production acceptance: verify user isolation, login/logout/CSRF, portfolio
   and reporting workflows, restore/recovery, and operational
   handoff documentation before releasing access to other users.

Steps 3-7 are release prerequisites, not evidence that production is already ready.

## Local commands and verification

Run Compose commands from this repository root. Create the local environment
file once; this guard avoids overwriting an existing configuration:

```powershell
if (-not (Test-Path .env)) { Copy-Item .env.example .env }
docker compose --env-file .env.example -f compose.dev.yml config --quiet
docker compose -f compose.dev.yml up -d postgres
docker compose -f compose.dev.yml ps
```

Stop without deleting the database volume:

```powershell
docker compose -f compose.dev.yml down
```

Validate changed Compose configuration with the example environment as CI does.
For runtime configuration changes, also start the affected services and inspect
health/readiness. Review logs locally without exposing credentials. Database
persistence changes need a restart/restore check using appropriate test data.
For documentation-only changes, verify paths, commands, LF endings, and
`git diff --check`; no service restart is required.

Apply migrations from the API repository root, after confirming the target.
For non-default database settings, set `ConnectionStrings__Database` consistently
for the API and its design-time migration tooling:

```powershell
dotnet tool restore
dotnet ef migrations list --project src/ZiApp.Infrastructure --startup-project src/ZiApp.Api
dotnet ef database update --project src/ZiApp.Infrastructure --startup-project src/ZiApp.Api
```

The API does not migrate the development database on startup. Testcontainers used
by backend integration tests create separate disposable databases; passing those
tests does not mean the user's local database has been migrated.

As of 2026-09-20, manual trade entry requires the API's `AddManualTradeEntry`
migration after `AddIdentityAuthentication`; NBU resolution additionally requires
`20260920191527_AddNbuExchangeRates`. See the
[trade migration contract](../zi-app-api/docs/trading/manual-trade-entry.md#exchange-rate-handoff-and-migrations).
It preserves existing records and adds pending FX/correction audit support.
Do not reset the volume. Downgrade refuses to erase correction history or pending
rates; the NBU migration's downgrade also refuses to erase response provenance or
rate-resolution audit history. Prefer a forward migration.

See the [NBU operations/acceptance guide](../zi-app-api/docs/exchange-rates/nbu-exchange-rates.md).
On-demand rate fetching needs outbound HTTPS to `bank.gov.ua` without an API key.
Retries/timeouts are bounded; there is no scheduled import/backfill service to deploy.
Backend tests use fixed responses plus disposable PostgreSQL, not live NBU requests.
No Compose or volume changes are needed. This documentation update does not mean
the user's database has been migrated or the infrastructure roadmap has advanced.

As of 2026-10-02, splits/holdings and current trade readers also require
`20261002125349_AddSplitManagement` after `AddNbuExchangeRates`. See the
[split migration/acceptance guide](../zi-app-api/docs/holdings/splits-and-holdings.md).
The migration preserves existing split IDs/ratios, backfills ordering keys, and
does not invent old provenance. Downgrade blocks loss of new audit history.
Drain older API writers before upgrading: all quantity-changing writers must
use the new shared/exclusive transaction advisory lock before portfolio locks.
Apply the forward migration, then run only updated writers. No new services,
network dependencies, credentials or volume changes are needed for this stage.
Holdings reads do not contact NBU. Tests use disposable databases, not the user's DB.

As of 2026-10-03, saved draft reports require
`20261002140835_AddDraftTaxReports` after `AddSplitManagement`. Read the
[report migration/acceptance guide](../zi-app-api/docs/reports/draft-tax-reports.md).
It adds nullable immutable-snapshot metadata and widens calculated match columns
to unconstrained numeric; source-trade/rate precision and existing IDs/data remain
unchanged. Legacy runs are preserved without invented snapshot backfills.
Downgrade refuses to erase saved drafts or narrow calculated values with data loss.

Use a controlled schema window: stop/drain old API writers, back up and confirm
the target database, apply forward migrations, then start updated instances.
Reports save a single Repeatable Read view of inputs and never call NBU.
No new services, secrets, Compose/volume changes or background jobs are needed.
Stored snapshots include private financial history: backups must retain and protect
these alongside source/audit rows. Passing disposable-DB tests does not apply this
migration to the user's development database or complete an infrastructure stage.

## Filing-research handoff

The [2025 review](../zi-app-api/docs/reports/ua-2025-filing-readiness.md) records
scope decisions, official-source findings and open legal/form/rounding gates.
The user approved a separate annual preparation summary while retaining current
one-portfolio drafts. The [annual preparation API](../zi-app-api/docs/reports/annual-preparation-drafts.md)
is now implemented and requires `20261003152645_AddAnnualPreparationDrafts`
after `AddDraftTaxReports`. It adds a separate immutable annual snapshot table,
owner FK/index/checks and no changes to existing report/source data. Downgrade
refuses to erase saved annual drafts. Apply forward to a confirmed, backed-up target
in a controlled schema window; do not reset the database or volume.

Annual summaries include outside-app financial inputs and prior-loss
evidence references. Treat them as private financial data in backup/logging design,
with owner isolation and preserved snapshots. Research has not enabled official
filings, tax payable, automated submission or a scheduler. No new services,
credentials or network dependencies are needed. Only disposable test databases
were migrated during API verification; the user's local database remains unchanged.

The added personal `zi-samples` workbooks were inspected read-only by the API
task; see the [sample audit](../zi-app-api/docs/domain/spreadsheet-sample-audit.md).
Do not copy these private source files into deployment images, Git or backups
configured implicitly for this stage. Their availability is not a service dependency.

## Configured-tax handoff, 2026-10-04

The [configured-report contract](../zi-app-api/docs/reports/configured-tax-reports.md)
adds year-specific private settings revisions and immutable configured reports.
It preserves signed negative losses with zero taxes on loss years. Dividends are
deferred; their rate alone is stored. Official statutory/form validation remains
separate and does not block this user-configured workflow.

Apply `20261004144649_AddConfiguredTaxReports` after
`20261003152645_AddAnnualPreparationDrafts` to a confirmed, backed-up target in
the established controlled schema window. It adds `tax_settings_revisions` and
`configured_tax_reports` with restrictive source/settings references. Existing
ledger/report data is unchanged. Downgrade refuses to erase either table's data.
No reset, Compose change, network dependency, secret or background service is needed.
Include settings revisions and private report snapshots in backup/restore design.
The API suite used only disposable test databases; the user's DB was not migrated.

For another AI: read all three AGENTS guides and the linked contract; do not
repeat the superseded specialist-review/review-package step. Follow the shared
web roadmap, preserve volumes and apply no user DB migration
without confirming the target. Commit/push only when requested.

## Frontend foundation handoff, 2026-10-05

Read the [web guide](../zi-app-web/AGENTS.md) and
[foundation decisions](../zi-app-web/docs/frontend-foundation.md). For current setup,
use the web [`.nvmrc`](../zi-app-web/.nvmrc) version (Node.js 26.15.0 with npm 12.2.3).
Run `npm ci` and `npm run dev` in `zi-app-web` to serve the app on port 5173.
`API_PROXY_TARGET` is a web-server-only origin setting, defaulting to
http://localhost:5050. Keep secrets out of browser VITE_* variables.

The frontend stub suite starts isolated loopback servers on 4173/5510; it neither
uses nor migrates PostgreSQL. Real backend connection checks are read-only and
manual. A healthy DB check does not prove current migrations or account access.
No frontend production Dockerfile, TLS proxy, container composition, secret/key
persistence, release or deployment has been added.

## Authentication UI handoff, 2026-10-16

Read [web authentication decisions and next-stage brief](../zi-app-web/docs/authentication-ui.md).
Login, session restoration, logout and super-admin account creation work in
en/uk/ru. Same-origin cookie flags and CSRF remain intact. No new production
configuration, services, secrets or schema changes were needed.

Web `npm run test:auth:real` requires Docker, the sibling API SDK/tools and
Playwright Chromium. It builds the API, reserves temporary loopback ports 5511
(API) and 4174 (web), and creates a labelled `ziapp.auth-test` PostgreSQL container
on a random loopback port. Only that DB is migrated/bootstrapped with generated
test accounts. Cleanup checks exact container ownership before removing it and
its anonymous volumes. It does not use the user's 5432 database or 5050 API.
Do not run a blanket Docker prune/reset if a test is interrupted; inspect and
remove only the identified test fixture. See the web guide for the full procedure.

Five real API browser cases, 66 web unit/component tests and 20 browser cases
on both dev/preview passed. API locked restore and Release build passed.
Remote CI, the full backend suite and production TLS/proxy acceptance were not
rerun. This repo changed only documentation; Compose and personal DB/volumes
remain unchanged.

## Portfolio UI handoff, 2026-11-29

The [portfolio workspace](../zi-app-web/docs/portfolio-ui.md) uses the same local
three-repository setup. Run `npm run test:api:real` from the web checkout with
Docker running. This extends the existing disposable authentication harness to
verify portfolio persistence and two-account isolation. The personal Compose
database is independent of the harness.

## Manual trading handoff, 2026-11-30

The same disposable harness exercises buys, sells, corrections, archive and cross-account isolation. See the [trading guide](../zi-app-web/docs/trading-ui.md).

## Holdings and splits handoff, 2026-12-02

The [holdings guide](../zi-app-web/docs/holdings-ui.md) covers split management and exact FIFO values. The [annual report guide](../zi-app-web/docs/annual-report-ui.md) covers immutable yearly drafts, signed gains and losses, and CSV/JSON downloads. Both browser fixtures seed exchange rates only in a newly created disposable PostgreSQL database.
