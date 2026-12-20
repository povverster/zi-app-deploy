## What changed and why?

<!-- Explain in one or two sentences. Link related issues and PRs, including the order to merge them. -->

## What will happen on the VM?

<!-- List affected services, settings by name only, expected downtime and recovery steps. Mention any manual receiver update. Write “No VM change” if appropriate. -->

## What did you test?

<!-- List the checks you ran, what passed, and anything you could not test. Include one way to verify the change after merge. -->

## Before merging

- [ ] The PR targets `main` from a separate branch.
- [ ] I reviewed the changed files for secrets and private data.
- [ ] I checked examples, screenshots and logs for real transactions, account details and local paths.
- [ ] I checked the impact on existing volumes, permissions, deployment credentials and backup and restore operations.
- [ ] I updated the relevant guides, AGENTS.md and Unreleased notes where needed.
- [ ] Required checks passed and review comments are resolved.

[How to follow the deployment](https://github.com/povverster/zi-app-deploy/blob/main/docs/01-team-workflow.md)
