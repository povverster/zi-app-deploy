# Changelog

Notable changes to ZiApp deployment are recorded here, using the
[Keep a Changelog](https://keepachangelog.com/en/1.1.0/) format.

The initial entries summarize completed development work from Git history.
They remain unreleased until assigned to an actual versioned release.
Planned work and development instructions are in [AGENTS.md](AGENTS.md).

## [Unreleased]

### Added

- The setup guide has its own step for [updating production](docs/02-ci-cd-setup-step-by-step.md#18-update-production).
- The [network checklist](docs/02-ubuntu-staging.md#network-checklist) names both outside services that the API calls: `bank.gov.ua` and, since API 1.2.0, `tradernet.com` for closing prices. No setting changes.
- Added a separate production environment on the same VM, with its own database, passwords, keys, network and backups. `promote.sh` deploys the release that staging last verified, only after the operator confirms it.
- Added nginx site examples, so ZiApp can share a VM with other websites. They add a sign-in limit per visitor and keep both sites out of search results.
- The rehearsal starts staging and production side by side and checks that accounts and backups cannot cross between them.

### Changed

- The operations guide calls the role **Administrator**, as the website does.
- **Breaking:** nginx on the host now handles HTTPS. The web container listens only on a loopback port and needs a web image that supports `TRUSTED_PROXY`. `compose.staging.yml` is now `compose.yml`. In `staging.env`, rename `STAGING_DOMAIN` to `SITE_DOMAIN` and add `ZIAPP_ENVIRONMENT`, `WEB_PORT` and `EDGE_PREFIX` from the example. Reinstall `receive.sh`.
- **Breaking:** the VM folders moved from the home folder to `/opt/ziapp/staging` and `/opt/ziapp/production`. Move an existing folder with [these steps](docs/07-repository-transition.md#move-the-vm-folder-to-opt) and reinstall `receive.sh`.
- The setup guide checks that the VM's processor supports x86-64-v2, which .NET 11 needs.
- The setup guide and the example settings use the real ZiApp addresses. The production step has its own complete blocks.
- Commands in the setup guide can be pasted whole. They keep existing swap, nginx, certbot and settings.
- The setup guide supports Ubuntu 26.04 and a VM that already hosts other sites.
- The setup guide explains how to sign in directly as `ziapp` with a personal SSH key, separate from the restricted GitHub Actions key.
- Steps 7–11 of the setup guide are shorter and say where to work, what to run and what to expect. You no longer download images or copy digests by hand: the first deployment does it. Public images need no GitHub token. The dispatch tokens moved to step 14, where they are first used.
- The setup and operations guides use a separate user account for portfolios, because administrators no longer have them.
- Step 12 of the setup guide uses the new **Accounts** menu name.
- Added [steps for updating the VM](docs/03-operations.md#update-the-vm-after-a-change-on-github) after a change on GitHub, including the separate `receive.sh` copy.
- The nginx site writes its logs to `/var/log/vhosts/ban-controlled`, where Fail2Ban can read them, and adds a log of response times in `/var/log/vhosts/timing`. The setup guide creates the folders, the log format and log rotation for staging and production.
- The nginx site closes the connection (status 444) for addresses that only scanners ask for, such as PHP files, archives and `.env`, so Fail2Ban can count them.
- Steps 2, 11 and 14 of the setup guide say that `AUTO_STAGING_ENABLED` must be a repository variable, not an environment variable, and what to do if it is missing.

### Fixed

- A staging deployment no longer turns red when you merge the API and the web app close together. It waits up to 20 minutes for the tests that still run, then deploys both. Failed tests still stop it. Waiting deployments no longer cancel each other.
- `backup.sh` and `restore.sh` work again. Both stopped with `'ArgumentParser' object is not callable` before reaching the database. Backups made during deployments were not affected.

### Security

- Keep VM configuration, backups and logs out of public artifacts. Recheck both app release records against the current main commits before staging. No changes to the receiver, server or deployment switches.
- Added ignore rules and a CI check for common private files. Contributor guidance covers safe examples and fresh clones after the public history cleanup.

### Removed

- Removed the `BOOTSTRAP_ENABLED`, `BOOTSTRAP_EMAIL` and `BOOTSTRAP_PASSWORD` staging settings. Create the first administrator with `scripts/create-user.sh` after the first deployment. Delete leftover lines from an existing `staging.env`.

### Added

- Added [`scripts/create-user.sh`](docs/03-operations.md#create-a-user) to create an account on the staging VM. It requires an API image with the `create-user` command.

- Added a [complete GitHub and Ubuntu CI/CD tutorial](docs/02-ci-cd-setup-step-by-step.md), an [operator reference](docs/02-ubuntu-staging.md), separate [repository migration instructions](docs/07-repository-transition.md) and a [backup and recovery tutorial](docs/06-backup-and-restore.md).
- Added manual staging backups with optional retention, manifests and checksums. Recovery checks the complete archive by default and requires explicit confirmation and an empty target to restore. The rehearsal now tests a second PostgreSQL stack and refusal to overwrite restored data.

- Added a pull request template for review steps, test results and related changes across repositories.

- Added [step-by-step instructions](docs/01-team-workflow.md) for reviewed changes across the release repositories, Ubuntu setup, verification and recovery. Automatic staging stays disabled until configured.
- Added a staging deployment workflow that checks merged commits, successful CI and exact GHCR image digests before requesting a restricted SSH deployment. Staging includes same-origin HTTPS, persistent keys, a private PostgreSQL database, pre-migration backups and health checks.
- Added release policy tests and a disposable rehearsal for HTTPS login, repeated migrations, database restore and session persistence. Local development Compose remains database-only.

- Documented the isolated web release checks for desktop and mobile, including built frontend acceptance against the real API. Existing Compose services and volumes are unchanged.

- Documented isolated testing of the cash editor and synthetic S&P 500 comparison using the existing PostgreSQL setup.

- Documented the existing schema and timezone data used by the daily valuation API and the isolated performance tests.

- Documented backup and migration procedures for private, revisioned portfolio cash statements.

- Documented deployment and downgrade behavior for `AddDailyCloses` and the disposable database test.

- Documented how to verify the performance example offline and where market-data storage, licensing and deployment decisions belong.

- Documented the 2025 annual preparation screen, its existing database migration and the disposable browser test that verifies portfolio coverage and saved exports after corrections.

- Documented the completed year-specific tax screen tests, the existing migration they require and the patched .NET 10 runtime for the next API image build.

- Documented annual report acceptance in the isolated web/API/PostgreSQL setup, including saved exports and recalculation after a corrected trade.

- Documented the holdings and splits browser workflow and how the isolated test runner provides synthetic exchange rates for deterministic FIFO acceptance.

- Linked the manual trading handoff and documented how the disposable browser suite covers trading on the existing local setup.

- Original local PostgreSQL development service (now in `zi-app-db/docker-compose.yml`), with configurable
  database settings and host port, a readiness health check, and persistent
  storage in the `postgres_data` volume.
- Development environment template, an ignored local `.env` file, and
  instructions for starting PostgreSQL and stopping it without deleting stored data.
- CI validation of the development Compose configuration using `.env.example`.
- An `AGENTS.md` guide covering repository ownership, local operations, migration
  coordination, deployment milestones, and changelog maintenance rules.

### Changed

- Renamed the repository to `zi-app-deploy`. Update the Git remote and use the VM checkout `~/zi-staging/deploy`. The release payload uses `deploy`. Install the matching receiver before activation. Only API, web and deployment participate in staging.
- Moved the developer database, ignored local settings and upgrade guide to `zi-app-db`. Preserve the existing `.env` and volume when following the [transition instructions](docs/07-repository-transition.md). Deployment CI validates staging. Local database CI checks developer database persistence separately.
- Pre-migration backups now use the same verified archive folders and exclusive lock as manual operations. Preserve any older bare dump separately.

- Upgraded development and staging to PostgreSQL 19.0. The default volume name stays the same. Existing version 18 installations require a [backup and restore](https://github.com/povverster/zi-app-db/blob/main/docs/04-postgresql-upgrade.md) into a new volume selected with `POSTGRES_VOLUME`.
- Updated setup instructions for .NET 11, Node.js 26.15.0 and npm 12.2.3. The staging VM runs built images.
- Added weekly Dependabot proposals for Compose and GitHub Actions and a [cross-project update checklist](docs/05-dependency-updates.md).
- Pinned checkout in CI and staging to a release that runs on Node.js 24.

- Updated local startup and disposable-test instructions for portfolio management
  and its two-account browser check using the existing database setup.

- Documented completed browser authentication/account creation and the isolated
  real-API acceptance runner, its temporary ports, DB ownership and cleanup rules.
  Portfolio UI is now the next shared stage. No Compose, production configuration,
  personal services/volumes or user-database changes.

- Documented the completed frontend foundation and three-terminal local startup
  workflow, read-only connection checks and isolated browser-test ports. Preserved
  existing local environment files and identified real login/CSRF acceptance as
  the next stage. No Compose, service, volume or user-database changes.

- Documented the API's `AddConfiguredTaxReports` migration, private yearly
  settings/snapshot backup requirements and protected downgrade. Updated the
  shared next-stage handoff to frontend foundation, without requiring specialist
  review for user-configured reports. No Compose/service/volume or user DB change.

- Documented the API's `AddAnnualPreparationDrafts` migration, which preserves
  existing data and protects annual snapshots from destructive downgrade.
  Updated private financial-data/backup and forward-upgrade guidance. No Compose,
  services, credentials, volumes or user-database state were changed.

- Added the 2025 filing-research handoff and approved separate annual-summary
  design, with private-data boundaries and explicit non-filing-ready status.
  This documentation stage requires no migration, service restart or volume change.

- Documented the API's `AddDraftTaxReports` migration after split management,
  preserved legacy runs/source data, full-precision calculated matches and protected
  snapshot history. Added controlled upgrade and backup guidance; no Compose,
  service, credential or volume changes.

- Documented the API's `AddSplitManagement` migration, preserved legacy split
  records, protected audit history and requirement to drain old API writers before
  adopting the new trade/split locking protocol. Compose and volumes are unchanged.

- Documented the API's `AddNbuExchangeRates` migration after manual trade entry,
  preserved existing data and protected audit history, outbound NBU HTTPS needs,
  and fixed-response testing. No new services, credentials, or volume reset.

- Documented the API's manual-trade migration requirement and data-preserving
  upgrade/rollback restrictions. Compose settings and existing volumes are unchanged.
- Local PostgreSQL image from `postgres:18.6-alpine` to `postgres:18.6`.
- Standardized text files on LF line endings through Git and editor settings.
