# Keeping ZiApp dependencies current

## When an update appears

Each of the four repositories has a `.github/dependabot.yml` file. After it reaches `main`,
[Dependabot version updates](https://docs.github.com/en/code-security/dependabot/dependabot-version-updates/configuring-dependabot-version-updates)
check supported manifests weekly on Mondays. Minor and patch versions are grouped
by ecosystem. Review major versions individually. There is no automatic merge.

1. Open the proposed pull request and read the release notes. Choose stable releases.
   Avoid nightly, alpha, beta, preview and release candidate builds.
2. Check which other files need the same version using the table below.
   Dependabot cannot coordinate separate repositories or version strings in C#,
   JavaScript and documentation. Create related branches from `main` using
   `chore/pvr-YYYYMMDD-stable-updates` with the actual date. Link related PRs.
3. Run the relevant local checks. For changes spanning projects, run the
   [isolated rehearsal](03-operations.md#test-locally-without-a-server).
   Include the versions, results, remaining constraints and recovery steps in the PR.
4. Wait for green checks and a review. Merge only the tested set. Verify the
   resulting build and image publication. Follow the [staging verification steps](02-ci-cd-setup-step-by-step.md#14-enable-and-test-automatic-deployment). A successful merge does not release to production.

## What to check together

| Project | Files and versions to review | Checks |
| --- | --- | --- |
| Web | `package.json`, `package-lock.json`, `.nvmrc`, Node.js and Caddy in `Dockerfile`, npm in `ci.yml`, React and React DOM together | `npm ci`, `npm outdated`, `npm audit`, `npm run check` and the [browser release checks](https://github.com/povverster/zi-app-web/blob/main/docs/release-checks.md) |
| API | `global.json`, both Docker base images, project references, lockfiles, `dotnet-tools.json`, EF Core and the Npgsql provider | `dotnet tool restore`, `dotnet restore ZiApp.sln --locked-mode`, `dotnet list ZiApp.sln package --outdated`, `dotnet list ZiApp.sln package --vulnerable --include-transitive` and [API checks](https://github.com/povverster/zi-app-api/blob/main/docs/ci-cd.md) |
| PostgreSQL | `zi-app-db/docker-compose.yml`, `zi-app-deploy/compose.yml`, API `ApiFixture.PostgresImage` and web `tests/real-api/run.mjs` | Verify both Compose files, the API tests and real browser tests with disposable databases. For major updates rehearse [backup and restore](https://github.com/povverster/zi-app-db/blob/main/docs/04-postgresql-upgrade.md) before any cutover. |
| GitHub Actions | Pinned action commit and its release comment in every workflow | Check the upstream stable release, run workflow lint, then review hosted PR logs. Action runtime versions and the app build tools can differ. |

Check these files manually when a stable release is announced or a security
notice arrives. A quiet Dependabot queue does not prove that all versions match.
Update README, AGENTS and CHANGELOG in each affected repo. Never edit applied
EF migrations to change an old product version.

## Compatibility notes from 12 December 2026

- Node.js 26.15.0 ships with npm 11.21.3. Web CI and Docker use npm 12.2.3.
  A clean `npm ci` works with the committed lockfile. During an upgrade,
  npm 12.2.3 rejected a bundled Tailwind registry tarball with `EALLOWREMOTE`.
  If this recurs, check the registry URL and package first. For this case we
  regenerated the lockfile with bundled npm 11.21.3 using
  `npm install --package-lock-only --ignore-scripts`, then ran `npm ci` and
  `npm audit` under npm 12. Keep remote-package restrictions enabled.
- TypeScript 6.0.3 is the latest stable compiler accepted by typescript-eslint
  8.75.0. Check `npm view typescript-eslint@latest peerDependencies` before
  upgrading to TypeScript 7. Keep normal peer dependency checks enabled.
- The API uses .NET 11, a standard-term support release. It needs an x86-64-v2
  processor. Before a later .NET version, compare its hardware requirements with
  the VM, as in [step 6](02-ci-cd-setup-step-by-step.md#6-prepare-ubuntu-dns-and-docker). Track
  [Microsoft's support dates](https://dotnet.microsoft.com/platform/support/policy/dotnet-core).
  For a framework change also update the web real-API runner's compiled DLL path.
- When a NuGet update is intentional, regenerate the lockfiles with
  `dotnet restore ZiApp.sln --force-evaluate`, check LF line endings and repeat
  the locked restore. Run the EF pending-model check before considering any migration.
