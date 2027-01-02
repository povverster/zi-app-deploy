# ZiApp deployment

[![CI](https://github.com/povverster/zi-app-deploy/actions/workflows/ci.yml/badge.svg?branch=main)](https://github.com/povverster/zi-app-deploy/actions/workflows/ci.yml)

Follow a release from a reviewed pull request to staging. The [setup guide](docs/02-ci-cd-setup-step-by-step.md) covers each step and the [recovery guide](docs/06-backup-and-restore.md) explains how to test a restore.

```mermaid
flowchart LR
  App[API or web PR] --> CI[Checks and image tests]
  CI -->|Merged| Registry[GHCR image digest]
  Registry --> Gate[Verify both releases]
  Deploy[Deployment PR] -->|Merged and tested| Gate
  Gate -->|Staging enabled| VM[Ubuntu staging]
  VM -->|Operator promotes| Prod[Ubuntu production]
  Prod --> Backup[Private database backups]
```

**Public repository.** Use synthetic data for examples, tests and screenshots. See [how to keep your data private](docs/08-public-repositories.md) before pushing changes.

This repository assembles the API, web app and a private PostgreSQL database on one Ubuntu VM, as separate staging and production copies behind nginx. It also owns the operating instructions, deployment checks, backups and recovery exercises. Automatic staging is opt-in. Production changes only when an operator runs a command on the VM.

## Start with your task

| I want to… | Follow this guide |
| --- | --- |
| Set up GitHub Actions, Ubuntu, automatic deployment and recovery | [CI/CD step by step](docs/02-ci-cd-setup-step-by-step.md) — complete installation in 17 steps |
| Fix a screen, create a branch or open my first PR | [Everyday team workflow](docs/01-team-workflow.md) |
| Start PostgreSQL on my computer and apply migrations | [Local database tutorial](https://github.com/povverster/zi-app-db#start-local-postgresql) |
| Move an existing version 18 data volume to 19 | [PostgreSQL upgrade](https://github.com/povverster/zi-app-db/blob/main/docs/04-postgresql-upgrade.md) |
| Look up server paths, credentials and network settings | [Ubuntu reference](docs/02-ubuntu-staging.md) |
| Update the server after a change on GitHub | [Update the VM](docs/03-operations.md#update-the-vm-after-a-change-on-github) |
| Test the full stack locally or diagnose a failed release | [Checks, troubleshooting and recovery](docs/03-operations.md) |
| Take a backup, verify it or rehearse recovery | [Staging backup and restore](docs/06-backup-and-restore.md) |
| Review a dependency change | [Maintenance checklist](docs/05-dependency-updates.md) |

## Which folder should I open?

Keep four independent Git repositories side by side. Select the one that owns the change.

| Folder | Contents |
| --- | --- |
| [zi-app-web](https://github.com/povverster/zi-app-web) | React, translations, browser tests, web image and Caddy routing |
| [zi-app-api](https://github.com/povverster/zi-app-api) | ASP.NET Core, business logic, EF Core migrations, API image and tests |
| [zi-app-db](https://github.com/povverster/zi-app-db) | Development PostgreSQL, local volume selection, local backup and upgrade instructions |
| [zi-app-deploy](https://github.com/povverster/zi-app-deploy) | Staging Compose, release verification, Ubuntu operator scripts and team guides |

For older checkouts, see [Migrating from the former infrastructure repository](docs/07-repository-transition.md).

## How a change reaches the test site

```text
Branch → pull request → required checks and review → merge into main
    DB       → validate local PostgreSQL → finished
    API/web  → retest → publish exact image to GHCR → request staging if enabled
    Deploy   → validate configuration and scripts → deploy if enabled
                             ↓
    Verify the three merged commits and both image digests
                             ↓
    Ubuntu → pull → back up and migrate on API change → start → HTTPS checks
                             ↓
    Operator runs promote.sh → the same release goes to production
```

To release to production, follow [Update production](docs/02-ci-cd-setup-step-by-step.md#18-update-production).

Staging and production use the same [Compose file](compose.yml) with separate settings, networks and volumes. It pulls the two built application images. It never connects to a coworker's database or needs the DB repository on the server. Only web publishes a port, on the VM's loopback address. nginx on the host handles public HTTPS using the [site examples](nginx). The API and PostgreSQL communicate on the private Compose network. Deployment requires verified merged commits and a successful build on each release repository. The [workflow](.github/workflows/staging.yml) accepts no arbitrary image name or remote command.

## Test without a server

Run [the local checks](docs/03-operations.md#test-locally-without-a-server) before submitting a PR. For a full rehearsal with Docker, Python 3.10+ and the two application checkouts, run these commands in separate steps from this folder. Stop on an error.

```powershell
docker build -t zi-staging-check-api:local ../zi-app-api
docker build -t zi-staging-check-web:local ../zi-app-web
python -B scripts/rehearse.py
```

The exercise uses test credentials, dedicated volumes and random local ports. It starts both environments side by side and checks login, account separation, backup recovery into a second stack, refusal to overwrite populated data and session continuity after API replacement. It cannot verify nginx, certificates, public DNS, hosted permissions or the VM.

Read [the handoff](AGENTS.md) for current development status and [the changelog](CHANGELOG.md) for changes that affect existing installations.
