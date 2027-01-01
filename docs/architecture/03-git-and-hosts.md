# 3. Git and hosts

Part of the architecture (step 1 of the roadmap in `../vision.md`). Agreed with the project owner on 2026-12-02. Builds on `01-core-model.md` and `02-agents-and-actions.md`, and relies on sections 5 to 7 of `test-findings.md`.

## Settled by the tests

- **Diffs and file contents always come from git, never from the host.** The host connector only gives MR details, pushes, comments, approvals and the refs to fetch.
- **Drafts belong to the app.** The host connector publishes them.
- **"Pushes"** are one idea, mapped per host: GitLab versions, Azure DevOps iterations, GitHub commits plus force-push events.
- `az` is slow (about 4 seconds per call): its calls are grouped, cached and run in parallel, never one per file.
- `glab` always gets the host passed explicitly.
- The health check tests real git access on Azure DevOps, not only the `az` login.
- The chat uses worktrees the way its AI does (below, "Worktrees"). This replaced, on 2026-12-31, the earlier rule that the app makes all worktrees itself.

## The git layer

- **One git layer for the whole app**: plain code over the `git` command (`wfm.services.git`). Worktrees, the diff and the end of a task all use it.
- **Our git commands never wait for a password.** Prompts are turned off, so a missing login fails with a clear message instead of hanging.
- **Our background reads take no lock.** Read-only commands (status, diff) run with `--no-optional-locks`, so they never make the user's own `git commit` fail on `index.lock`.
- **One writing git command at a time per folder.** The app's own writes wait in a queue instead of clashing.
- Every command gets `-c core.longpaths=true` (Windows long paths, without changing the user's git config).

## No git page

**The vision's git page (section 9, "Git") is dropped.** For daily git the user keeps their own git tool, and agents use git themselves, as in a normal chat.

- **No built-in git actions** (decided on 2026-12-12). Commit, push and opening an MR are plain functions of the git layer, used only by the end of a task (below: commit in the project folder; commit, push and open an MR in a worktree), on the user's click. They are not actions and not workflow steps, and wfm ships no actions of its own.
- What the app itself does with git that leaves the machine or loses work (push, throwing away a worktree, deleting a branch) happens only on the user's click, and asks first when work would be lost. What an agent runs in its own shell follows the user's AI permissions (`02-agents-and-actions.md`).

| Approach | Trade-off | Decision |
|---|---|---|
| No git page; the git layer serves only worktrees, the diff and the end of a task | little to build; the user's own git tool does the rest | **chosen** |
| Built-in git actions (commit, push, open an MR) that workflows use as steps | a workflow could make sure a commit happens, but actions are not steps for now, and agents already use git themselves | rejected |
| A small git page (status, stage, commit, push, pull, branches) | handy, but it repeats what every git tool already does | rejected |
| A full git client as in the vision | months of work with nothing to do with AI | rejected |

## Branch watch

- While a task writes in the project folder, the app watches the folder's current branch. If it changes, the task page shows one line: "The branch changed from `main` to `feature/x` while this task was writing." Nothing is interrupted and nothing is decided for the user.
- Why, when a normal chat has nothing like it: in a chat the agent works in front of the user, while in the app tasks run in the background, maybe several at once, and it is easy to forget one is still writing.
- Cheap: the app reads the tiny `.git/HEAD` file when the agent reports a finished tool call, and every few seconds while the task runs. No git command, no extra process. It runs only for tasks that write in the project folder; worktree tasks have their own branch.

## The end of a task in the project folder

Decided on 2026-12-12. When a task that worked in the project folder changed files, its end offers two choices (with several projects, for all changed projects at once, after one diff of all of them; the commit message can differ per project):

- **Commit**: the app commits what the task's diff showed (all uncommitted changes of the folder, vision section 6) on the folder's current branch, with a suggested message the user can edit. Nothing is pushed.
- **Leave the changes uncommitted**: nothing happens in git; the user commits later with their own tool.

## Worktrees

Decided on 2026-12-31: **the chat makes and uses worktrees exactly the way its CLI does** (tests: `test-findings.md`, "The chat in machine mode").

- **Where:** Home offers **Project folder** (the default) or **New worktree**, for an AI whose connector can make one (`make_worktree`). Every project of the chat gets its own, also one added later. They are made in the background; the user can write, stop, close or delete meanwhile. When it fails, the chat says why and offers Try again.
- **Claude Code:** wfm runs Claude briefly with `--worktree <name>` and no message in every project, so the user's own settings, hooks and `.worktreeinclude` count and nothing is sent to the AI. The worktree is `<project>/.claude/worktrees/<name>` on the branch `worktree-<name>`, by default from the remote's main branch.
- **Codex:** its machine mode has no request for a worktree, so our code makes it the same way: from the current commit, without a branch, with the ignored files that `.worktreeinclude` names. It lives in `~/.wfm/wt/<short id>/<repo>` (a short path, because of the Windows long-path problem in `test-findings.md`), not in Codex's own folder, because wfm never writes to Codex's files.
- **The agent can enter and leave a worktree itself** (Claude's `EnterWorktree` and `ExitWorktree`). The chat follows, and the page says where it works.
- **The Changes panel** opens beside the chat with the button that counts the changed lines, or with `/diff`, and updates while the AI works. In a worktree it shows everything since the worktree was made, committed or not. In a project folder it shows what git calls uncommitted, also when the chat didn't change it: git can't tell who did.
- **Closing a chat** shows the panel first when there is something to look at, with what the AI's own chat offers: keep the worktrees or remove them. Worktrees without any work go by themselves, as in Claude Code; files git ignores don't count as work. Before removing, the page says how many uncommitted files and how many commits that are nowhere else would be lost; if more has changed since, nothing is removed and it asks again. Opening merge requests comes with the endings of a task (roadmap step 4).
- **wfm removes only worktrees this chat made.** One that was there before stays, whatever the chat did in it. When the user removed a worktree's folder by hand, its branch stays. A removed worktree is made again when the user writes in the chat.

## Worktree tasks of workflows (later)

A workflow task runs in the project folder by default. It runs in a worktree when the user chooses it for the task or the project makes it the default (vision section 6).

- **Only writing counts.** When a workflow that changes files is about to start in the project folder while another task writes there, the app asks: start it in a worktree, or wait (vision section 6). A plain chat never asks: it gets one calm line instead, as two terminal chats in one folder would; the question comes when a workflow the chat starts begins, or, when the Auto lead leads the task, before its first step that writes. Then the task waits for the answer, shown in the step that is about to write. The folder picked on Home is for that workflow: a worktree is made only when it starts. Review never asks: it works in its own copy.

- **Start.** The worktree starts from the last commit of the user's current branch, on a new branch. Uncommitted changes in the project folder are not in it, and the app says so ("3 files you have not committed are not in the worktree").
- **During the task**, the diff of a worktree task shows everything since the worktree started, committed and uncommitted, because some AI setups commit as they go.
- **End: the same as a normal AI chat with a worktree.** The app does not bring the changes back into the project folder. The user chooses:
  - **open an MR**: the app commits what is not committed yet (with a suggested message the user can edit), pushes the branch and opens the MR; with several projects, one MR per repository, each linking to the others,
  - **keep the branch**: the app commits what is not committed yet the same way, then removes the folder,
  - **throw it away**: the folder and the branch are removed (with the question from `01-core-model.md` if there are commits that were never pushed).
- Bringing the work into the user's branch is the user's job with plain git, as in a normal chat.

| Approach | Trade-off | Decision |
|---|---|---|
| Same endings as a normal chat (MR, keep, throw away) | simplest; the user merges by hand, as today | **chosen** |
| Add "bring into my folder" (update the worktree, fix conflicts there, then put the changes into the project folder as uncommitted files) | safe and handy, but more than a chat does | not now, may come later |
| "Merge into my branch" from the vision | runs a merge in the user's folder while they work there: conflict markers in half-edited files and an unasked-for merge commit | rejected |

## Reviewing an MR: where the code comes from

**Carried over from the old review tool as it is** (`project_copy.py`):

- The MR's head commit is fetched into the project's repository, into `FETCH_HEAD` only. No branch, ref or file of the user changes.
- The code at that commit is copied with `git archive` into the task's own folder. Only text files are copied: no binary files, no files over 2 MB, no Git LFS pointers. This keeps the copy small, so it also works for big projects like Unreal.
- Only MRs of the user's projects are reviewed; the app keeps no clones of other repositories (`01-core-model.md`).

## New code during a review

**Carried over from the old review tool** (`chapters.py`, `session.py` freshness, `prepare.py`):

- **While a review is open**, the app asks the host for the MR's newest head about once a minute (one cached answer per minute, like the old tool). **Only real new code counts:** when the diff of the reviewed files is the same (a rebase alone), nothing is shown.
- **New code arrived:** one card on top of the review, never a popup: "author pushed new code to 3 files since you started. Finish this review, and the new code comes as the next round, only what changed. Or start over on the new code." Buttons: **Start over on the new code** and **Keep reviewing**. The task moves to Needs you with "New code arrived".
- **Start over** deletes this review and its drafts and starts again on the new code, so it asks first.
- **On Finish** after new code, one more card: how many of the user's comments are on files that changed (they may show as outdated), and that approving now approves code the user hasn't seen. Approve stays possible; where the host refuses it because the head moved, the page says to approve on the host after a look.
- **After publishing**, new code becomes the next round when the review is opened again: only what changed since the last round, with the earlier rounds folded above it (`06-modules-and-folders.md`, review sketch). The MR's row in the side list says "New code since your review".
- **The diff step** has no host: when files of the task change while its diff is open (the user edited them), it says "Files changed since this diff was made" with **Refresh**, which makes the diff again, like the old tool's local review.

## Which host a project uses

- MRs come from the `origin` remote. A local-layer setting can name another remote. Forks are not a use case for now.
- **The user confirms the host once per project**, on the project setup page (see "Setup" below). The app never silently decides it. The answer is saved in the **local layer**, like every project setting (`01-core-model.md`).
- The app preselects its best guess, and the user confirms with one click:
  - the server name says it (`github.com`, `gitlab.com`, `dev.azure.com`, `*.visualstudio.com`, or a name containing `gitlab`, `github` or `azure`),
  - otherwise, the host CLI that is logged in to that server (`glab auth status --hostname <server>`, `gh auth status --hostname <server>`).
- No servers are built in (product rule).

## The host connector

One interface, one adapter each for GitLab, GitHub and Azure DevOps. It covers:

- **who am I**, and **the list of open MRs** (asked only while a wfm tab is open, `01-core-model.md`),
- **one MR**: its details, head and base commits, its pushes, and the ref to fetch,
- **comments**: read the existing threads, post a comment, resolve a thread, delete a comment,
- **the verdict**: approve, request changes or comment only, as each host allows (a host without one: the rule below), and **open an MR** (for the "open an MR" ending).

Rules:

- **Where hosts differ, the page hides what a host cannot do** and explains it in one line (for example, GitHub refuses to approve your own PR).
- **Drafts are kept by the app on every host**, in the task's files. GitLab's own server drafts are not used.
- **Publish** posts the drafts one by one. Each draft is marked as sent as soon as the host accepts it, so a publish that fails halfway (a lost connection, a slow `az`) can be retried without posting anything twice. The page shows the progress.
- Nothing is posted without the user pressing Publish (vision section 9).

| Approach | Trade-off | Decision |
|---|---|---|
| App drafts on every host | the same on all hosts, one way in the code; drafts on the page and in the GitLab website do not see each other | **chosen** |
| GitLab server drafts (as the old tool), app drafts elsewhere | GitLab users keep page and website in sync; two ways to keep drafts | rejected: the owner does not mix the page and the website |

## Setup

The setup pages are part of the core. What they show and save goes through the **config service** and the **health check** (a service too: the hub and `wfm status` use it as well). **The final design is in `06-modules-and-folders.md`, "Setup"**: six pages, the same for every project (trust, git host, AI, health check, actions, look), and what works without a host.

- The health check also runs later (on start, and from the page), because logins expire.

## Left for later topics

- The setup pages and the health check: settled in `06-modules-and-folders.md`.
- Trust, and the config format of actions and their parameters: topic 5.
