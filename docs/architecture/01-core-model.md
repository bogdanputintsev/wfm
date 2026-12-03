# 1. Core model

Part of the architecture (step 1 of the roadmap in `../vision.md`). Agreed with the project owner on 2026-12-01. It uses the words from section 4 of the vision.

## Task and session

- **Everything the user does is a task.** A quick review of MR !123 is a task, and so is "fix the importer bug". There is no session outside a task.
- **A task has 1 to N sessions.**
- **Even a plain chat is a task.** The hub's "no workflow, just talk to the agent" mode is a task that follows a built-in one-step workflow. Its one step runs the **chat** module.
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
      → Step 2: Action → result saved in the task
      → ...
```

- A **workflow** is a template: a chain of steps. Every task has one, even a one-step task.
- **A task takes a copy of its workflow when it starts.** Editing the workflow later never breaks a running task.
- A **step** runs either a module or an action.
- **A module run is always a session.** A session is the module's page plus its saved state. It has 0 to N agents: some modules work without AI (the git page, or a diff the user only reads until Finish).
- **Retrying a step uses the same session**, so its history stays together. Diff fix rounds are rounds inside one session.
- **An action runs in two ways:**
  - as a step: the workflow runs it and its result goes to the task (for example tests fail, so the workflow goes back to the fix step),
  - inside a session: an agent calls it itself (`wfm action run tests`). This is not a step.

## Task states

- **running**: an agent or action is working,
- **waiting for you**: a question, an approval, a result to read, Finish,
- **interrupted**: the user interrupted or stopped it, or the app restarted (see `02-agents-and-actions.md`),
- **done**.

**When a task ends.** Plain code decides, never the AI:

- **The AI saying it is finished never ends anything.** Together with our checks (turn ended, no subagent running, result file valid) it only moves the workflow to the next step.
- **Only the user ends a task.** When the last step is finished, the task shows "waiting for you" with a **Done** button. The user can also end a task early at any time.
- **One exception:** when the last step is an action and it succeeds (for example the tests pass), the task ends by itself. If the action fails, the task waits for the user with retry, skip or stop.
- Steps the user works in end only on the user's click: publishing a review, Finish on a diff, closing a chat, Done or "still broken" on a "try it yourself" step, or the choice at the end of a worktree task (merge, open an MR, keep the branch, throw it away).
- A task the user never finishes stays in the list as "waiting for you". Nothing ends behind the user's back.
- **The module decides when its step ends**, in the middle of a workflow too. Modules like diff, review and spec need the user's approval or rejection; the workflow cannot go on without it. A step that needs no OK (for example an action) moves on by itself. Workflows need no separate "wait for OK" setting.

**Delete** is a user action in the UI. It stops the task if it runs, then removes the task's files, its worktree and its branch. If the branch has commits that were never pushed or merged, it asks first and says how many.

## One app, projects and tabs

- **One app per developer**: one server process serves every project. Reasons:
  - the AI plan limits are shared across projects, and only one app can see the total,
  - one update, one restart, one health check; "restart when the agents finish" needs one app that knows every agent,
  - one address, so `wfm` in any folder opens a tab on the same app,
  - the old tool started a new server per review, and that was a reason for the rewrite.
- A **project** is one repository folder: the user's own, or a clone the app made for reviewing a repository the user does not have. **A branch is not a project**; reviewing another branch is a task in the same project.
- A project is known by its **folder path**, so two clones of one repository are two projects.
- **Every task belongs to exactly one project.** Each project's tasks, config, memory and trust are separate. An agent of one project never sees another project's files, notes or settings.
- **Each browser tab shows one project. Nothing crosses between tabs.**
  - `wfm` in folder A starts the app, or uses the running one, and opens a tab for A. `wfm` in folder B opens a second tab on the same app.
  - The same project may be open in two tabs; both show the same live data.
  - A tab tells about its own project only: a small dot on its Tasks icon and, if the user turns it on, a browser notification (`04-page.md`).
- **Merge requests:** a project shows only MRs of its own repository. The app asks the host only for projects that have an open tab, and checks right away when a tab opens ("2 MRs waiting for your review"). Missing an MR of a project that is not open is fine. A pasted link to an MR of another repository still works through the app's own clone.

## Port and page login

- The app uses a **fixed default port**, so the page can be bookmarked. The user can change it in the user config.
- At start:
  - the port is free: the app takes it,
  - the port is held by the app itself: `wfm` opens a new tab on it,
  - the port is held by another program: one clear line with the fix ("Port N is used by another program. Set another port in `~/.wfm/config`."). Never a quiet switch to a random port.
- Because of bookmarks, the page login is a **cookie**, not a token in the URL. `wfm` opens the browser with a one-time link that sets the cookie. Every API call still checks the cookie and the origin.

## Layers and where things live

**Four layers**, later ones win. The fourth one, **local**, is new compared to the vision: private settings for one project, like Claude Code's `settings.local.json`.

| Layer | What | Where |
|---|---|---|
| built-in | shipped defaults, replaced on every update | inside the installed app |
| user | the person's settings for all projects | `~/.wfm/config/` |
| project | what the user chose to share with the team (for example shared memory notes) | `<Project>/.wfm/`, committed with the repository |
| local | the person's settings, workflows, actions and private notes for one project | `~/.wfm/data/projects/<project id>/` |

- **Local is the default for everything about a project.** Many users use the app alone, with no teammates using it.
- **The project layer is used only when the user explicitly chooses it**, at setup or per item. Anything that can go in the project layer can also stay local. Sharing is the rare case; shared memory notes are the main known one.
- The local layer lives in the user's data folder, not as an ignored file in the repository. Nothing private can be committed by accident, and all app data stays in one folder (vision section 3).
- **Memory notes** are either shared (project layer) or private (local layer); the user chooses. The AI may write private notes freely; a note becomes shared only after the user approves it.
- Other app data:
  - tasks and history: `~/.wfm/data/projects/<project id>/tasks/`,
  - the generated memory map: in the local layer, never committed,
  - the app's own clones: `~/.wfm/data/clones/`,
  - worktrees: `~/.wfm/wt/<short task id>` (a short path because of the Windows long-path problem in `test-findings.md`).
- The project ID is the folder name plus a short hash of the full path.

## Saving and cleanup

- Task state is saved after every step. Every write goes to a temporary file first and is then renamed into place, so a crash or a full disk never leaves a half-written file.
- A task's worktree is removed when the task ends (merged, MR opened, thrown away). "Keep the branch" keeps the branch but still removes the folder.
- On every start the app removes leftover worktrees whose task is gone (after a crash), using the "file still open" handling from `test-findings.md`.
- The app's own clones are removed after a number of days without use (a setting).

## Left for later topics

- Agents, actions, the AI connector, stop and resume: topic 2.
- How workflows are written, and skip conditions: topic 5 and the workflow sketch.
- The default port number and the exact folder layout: topic 6.
