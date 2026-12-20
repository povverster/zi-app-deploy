# Working in a public ZiApp repository

Anyone can read these repositories, including old versions, PR conversations and public CI output. Keep private investment records on your own machine. Use a fresh fictional account for screenshots and demonstrations.

## Start on a new computer

1. Clone the repositories into a new folder using the [team guide](01-team-workflow.md). Use a new clone for any checkout that predates the December 2026 history cleanup. A synchronized checkout already on the replacement history can stay in use.
2. Keep older clones and recovery bundles private and offline. Never merge old branches into a fresh clone. To recover unpublished work, review it locally and reapply only the safe changes on a new branch. Preserve local settings and database volumes separately.
3. Open [GitHub email settings](https://github.com/settings/emails). Choose a private commit email and copy the GitHub-provided noreply address. Consider blocking command-line pushes that expose your email. Check the address GitHub will use when merging in the browser too.
4. Run these commands inside **each** checkout. Substitute your own noreply address. Check the result locally.

```powershell
git config --local user.email "YOUR-ID+YOUR-USERNAME@users.noreply.github.com"
git config --local --get user.email
```

## Before you push

1. Invent new trades, calendar dates, amounts and rates. Choosing a new account name alone can leave an identifiable trade history. For FIFO, preserve the edge case and calculate expected results independently. See the [worked example](https://github.com/povverster/zi-app-api/blob/main/docs/domain/synthetic-examples.md).
2. Keep broker statements, exports, database archives, environment files and keys outside the working tree. Use tracked example settings with placeholders. Inspect screenshots, browser traces and pasted logs for names, email addresses, tokens, balances and paths.
3. Stage only the files you intend to share. Review them on your machine.

```powershell
git status --short
git diff --cached --stat
git diff --cached
python -B scripts/check_public_files.py
```

4. Expect **Public file check passed**. If it fails, inspect `git ls-files` locally. Use `git restore --staged -- path/to/file` to unstage a new file. Move private files outside Git. The check catches common filenames even when added by force. It cannot identify personal data inside ordinary source files, JSON, Markdown or screenshots.
5. Review every outgoing commit with `git log --oneline origin/main..HEAD` and inspect each diff. CI runs after a push, when the content is already visible. Keep PR descriptions and troubleshooting messages synthetic too.

## If private information was published

Stop pushing, tell the owner privately and revoke any exposed credentials immediately. Preserve only the evidence needed to locate the affected refs. A deletion commit leaves the previous contents in history. Follow [GitHub's sensitive-data removal guide](https://docs.github.com/en/authentication/keeping-your-account-and-data-secure/removing-sensitive-data-from-a-repository) for cleanup, coordination and requests to remove cached PR references.

After any authorized history rewrite, verify the public branch tips, rulesets and CI. Confirm both release records correspond to new, reviewed main merges. Keep automatic staging off until those checks and the [commissioning procedure](02-ci-cd-setup-step-by-step.md) are complete.
