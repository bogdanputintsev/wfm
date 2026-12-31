# 1. Core model

Part of the architecture (step 1 of the roadmap in `../vision.md`). Agreed with the project owner on 2026-12-01. It uses the words from section 4 of the vision.

## Task and session

- **Everything the user does is a task.** A quick review of MR !123 is a task, and so is "fix the importer bug". There is no session outside a task.
- **A task has 1 to N sessions.**
- **Even a plain chat is a task.** **Auto** on Home starts a chat: a task whose first step is a read-only custom step that ends when the user closes it (`"endsWhen": "user"`). When the user asks for a change, the chat starts the workflow that fits by itself: its steps are added after the chat, in the same task, and the first one gets a summary of the chat (`06-modules-and-folders.md`, "The Auto chat").
- The screen does not have to show the word "task". A task with one session shows as one item, for example "Review MR !123".

| Approach | Trade-off | Decision |
|---|---|---|
| Every session belongs to a task | one kind of thing for the hub, agents, stop, resume, history and worktrees; a quick review carries a little structure it barely uses | **chosen** |
| Sessions can stand alone | lighter for one-off work; two kinds of things everywhere (two list types, two ways to resume) | rejected |

**The words stay as in the vision** (task outside, session inside). Swapping them was considered and rejected:

- a task has a goal and gets done, while a session is a stretch of work,
- one session is roughly one AI conversation, and Claude and Codex call that a session too,
- Claude Code has its own "Task" tools, so the word should not name small pieces in agent instructions.

## From user input to sessions

```
user input
  → Task  (follows its own copy of a Workflow)
      → Step 1: Module → Session → 0..N agents
      → Step 2: Module → Session → 0..N agents
      → ...
```

- A **workflow** is a template: a chain of steps. Every task has one, even a one-step task.
- **A task takes a copy of its workflow when it starts.** Editing the workflow later never breaks a running task.
- **The task owns its list of steps, and the list can grow while it runs.** The workflow is only where the list starts. The Auto chat adds a workflow's steps after the chat, and when it leads the task itself (a dynamic workflow), it adds one step at a time (`06-modules-and-folders.md`, "The Auto lead"). Nothing in the base may assume the steps are known at the start.
- A **step** runs a module. **Actions are not steps for now**: a custom step runs them and sends the work back when they fail (`05-config-and-extensions.md`, "Workflows"). Actions as steps may come later.
- **A module run is always a session.** A session is the module's page plus its saved state. It has 0 to N agents: some modules work without AI (a diff the user only reads until Finish).
- **Retrying a step uses the same session**, so its history stays together. Going back to an agent step from a diff continues that step's session.
- **An action runs inside a session**: an agent calls it itself (`wfm action run tests`), or the user runs it from the Actions panel.

## Task states

- **running**: an agent or action is working,
- **waiting for you**: a question, an approval, a result to read, Finish,
- **interrupted**: the user interrupted or stopped it, or the app restarted (see `02-agents-and-actions.md`); on the page it sits under Needs you with Continue,
- **done**.

**When a task ends.** Plain code decides, never the AI:

- **The AI saying it is finished never ends anything.** Together with our checks (turn ended, no subagent running, result file valid) it only moves the workflow to the next step.
- **Only the user ends a task.** When the last step is finished, the task shows "waiting for you" with a **Done** button. The user can also end a task early at any time.
- Steps the user works in end only on the user's click: publishing a review, Finish on a diff, closing a chat, Done or "still broken" on a "try it yourself" step, or the choice at the end of a task that changed files (in a worktree: open an MR, keep the branch, throw it away; in the project folder: commit, or leave the changes uncommitted; `03-git-and-hosts.md`).
- **End the task now** (the task menu) skips the steps left, but the diff rule below still holds: if files changed and no diff was seen after the last change, the diff opens first.
- A task the user never finishes stays in the list as "waiting for you". Nothing ends behind the user's back.
- **A task that changed files shows its diff before it ends.** Before Done, and before its changes are committed or sent anywhere, the user sees the diff of what changed. If no Diff step came after the last change, the app adds one. This holds for every workflow, fixed or dynamic, so neither a workflow nor the AI can skip it.
- **The module decides when its step ends**, in the middle of a workflow too. Modules like diff, review and spec need the user's approval or rejection; the workflow cannot go on without it. A step that needs no OK (for example a custom step) moves on by itself. Workflows need no separate "wait for OK" setting.

**Delete** is a user action in the UI. It stops the task if it runs, then removes the task's files, its worktree and its branch. If the branch has commits that were never pushed or merged, it asks first and says how many.

## One app, projects and tabs

- **One app per developer**: one server process serves every project. Reasons:
  - the AI plan limits are shared across projects, and only one app can see the total,
  - one update, one restart, one health check; only one app can know which agents are running before a restart,
  - one address, so `wfm` in any folder opens a tab on the same app,
  - the old tool started a new server per review, and that was a reason for the rewrite.
- A **project** is one repository folder of the user's own. **A branch is not a project**; reviewing another branch is a task in the same project.
- A project is known by its **folder path**, so two clones of one repository are two projects.
- **Every task belongs to exactly one project.** Each project's tasks, config, memory and trust are separate. An agent of one project never sees another project's files, notes or settings.
- **Each browser tab shows one project. Nothing crosses between tabs.**
  - `wfm` in folder A starts the app, or uses the running one, and opens a tab for A. `wfm` in folder B opens a second tab on the same app.
  - The same project may be open in two tabs; both show the same live data.
  - A tab tells about its own project only: the task moves to Needs you in the side list, a small still dot shows on the task crumb when the list is hidden, and, if the user turns it on, a browser notification (`04-page.md`). The project switcher marks another project where a task waits, so the user knows to look there; it never shows what waits.
- **Switching projects:** an arrow next to the project name in the top bar opens the recently opened projects; picking one opens it in the same tab. There is no Browse button: a browser can't give the app a folder's path. A new project is opened by running `wfm` in its folder or by using the skill inside it.
- **There is always a project**: the app only starts from `wfm` in a folder or from the skill. The one exception, Not now on the very first project, is a closed state of the setup page (`06-modules-and-folders.md`, "Setup"). A recent project whose folder is gone shows greyed in the list with Remove.
- **Merge requests:** a project shows only MRs of its own repository. The app asks the host only for projects that have an open tab, and checks right away when a tab opens ("2 MRs waiting for your review"). Missing an MR of a project that is not open is fine. **Only MRs of the project's own repository can be reviewed** (decided on 2026-12-12): the app keeps no clones of other repositories, and a pasted link to an MR of another repository gets one plain line saying so.

## Port and page login

- The app uses a **fixed default port, 7300**, so the page can be bookmarked (why this number: `06-modules-and-folders.md`). It listens only on `127.0.0.1`. The user can change it in the user config.
- At start:
  - the port is free: the app takes it,
  - the port is held by the app itself: `wfm` opens a new tab on it,
  - the port is held by another program: one clear line with the fix ("Port N is used by another program. Set another port in `~/.wfm/config/settings.json`."). Never a quiet switch to a random port.
- Because of bookmarks, the page login is a **cookie**, not a token in the URL. `wfm` opens the browser with a one-time link that sets the cookie (it works once, for one minute). The command gets that link from the running app with a key from the `run/` file, which only the user can read. The cookie's secret is kept in `~/.wfm/data/`, so a bookmark still works after a restart. Every API call still checks the cookie and the origin, and every request the Host header.

## Layers and where things live

**Layers**, later ones win. **Local only for now (decided on 2026-12-09):** wfm keeps nothing in the repository (vision section 7).

| Layer | What | Where |
|---|---|---|
| built-in | shipped defaults, replaced on every update | inside the installed app |
| user | the person's settings for all projects | `~/.wfm/config/` |
| local | the person's settings, workflows, actions and notes for one project | `~/.wfm/data/projects/<project id>/` |
| *project (later)* | *kept free: what a team shares in the repository* | *`<Project>/.wfm/`, not used now* |

- **Everything about a project is local**, in the user's data folder. Nothing can be committed by accident, and all app data stays in one folder (vision section 3).
- **Teams share through extensions**: a package with workflows, actions and more, added by each person (`05-config-and-extensions.md`).
- **Room for a project layer.** Every layer has the same folders, and things are found by name with the later layer winning. A project layer between user and local can be added later without changing that code; project trust is already asked when a project first opens.
- **Memory notes** are the user's own, in the local layer. Memory as a whole is to be rethought (vision section 8).
  - **A new note has a small yellow dot** until the user has seen it once (it was on screen in the panel or on the page). The dot is still and sits on the note only, not on the Memory icon: notes never call for attention.
- Other app data:
  - tasks and history: `~/.wfm/data/projects/<project id>/tasks/`,
  - the generated memory map: in the local layer, never committed,
  - worktrees: `~/.wfm/wt/<short task id>` (a short path because of the Windows long-path problem in `test-findings.md`).
- The project ID is the folder name plus a short hash of the full path.

## Saving and cleanup

- Task state is saved after every step. Every write goes to a temporary file first and is then renamed into place, so a crash or a full disk never leaves a half-written file.
- A task's worktree is removed when the task ends (an MR opened, the branch kept, thrown away). "Keep the branch" keeps the branch but still removes the folder.
- On every start the app removes leftover worktrees whose task is gone (after a crash), using the "file still open" handling from `test-findings.md`.

## Left for later topics

- Agents, actions, the AI connector, stop and resume: topic 2.
- How workflows are written, and skip conditions: topic 5 and the workflow sketch.
- The default port number and the exact folder layout: settled in `06-modules-and-folders.md`.
