# Live test setup

Live tests run against real AI tools and git hosts, only on demand (see section 12 of `vision.md`). This page says what a machine needs before they can run. Use private test accounts and test repositories only, never a client's server or code.

## Tools and logins

| Tool | Install | Log in |
|---|---|---|
| Claude Code | see Claude Code docs | `claude auth login` |
| Codex | `npm install -g @openai/codex` | `codex login` (the free plan is enough) |
| GitLab CLI | see GitLab CLI docs | `glab auth login --hostname gitlab.com --web` |
| GitHub CLI | see GitHub CLI docs | `gh auth login` |
| Azure CLI | `winget install -e --id Microsoft.AzureCLI`, then `az extension add --name azure-devops` | `az login --allow-no-subscriptions` with the account that owns the Azure DevOps organization |

Notes:

- `glab` keeps one login per server. If it is also logged in to another server, do not change its default host. Tests always pass the host explicitly.
- Azure DevOps organizations on a personal Microsoft account need `git config --global credential.azreposCredentialType oauth`, or Git cannot log in.
- If `az login` picks the wrong account, use `az logout`, then `az login --allow-no-subscriptions --use-device-code` and sign in in a private browser window.
- Update Git for Windows only with every AI tool and Git Bash closed.

## Test repositories

One private repository on each host (GitLab, GitHub, Azure DevOps), all with the same content:

- `main`: a small made-up project with Python and C++ files, a CSV file, an SVG icon, a PNG image, a small binary file (`assets/palette.bin`) and a file that the PR deletes.
- One open PR/MR from `feature/skip-empty-rows` into `main` with:
  - edits in Python, C++, SVG and the README,
  - a rename (`data/sample.csv` → `data/items.csv`),
  - a deleted file (`src/legacy_report.py`),
  - a new file (`tests/test_importer.py`),
  - a binary change that keeps the same file size (`assets/logo.png`).

Tests may add comments, drafts and approvals to that PR, and must remove them again. One account per host is enough. GitHub refuses to approve your own PR, so on GitHub the approval test checks that the app shows that refusal as one clear line.

## Cost

Agent tests use the cheapest models and tiny prompts. One full round of the step 1 tests cost a few cents on Claude and stayed within the Codex free plan.
