# 2. Agents and actions

Part of the architecture (step 1 of the roadmap in `../vision.md`). Agreed with the project owner on 2026-12-01. Builds on `01-core-model.md` and relies on `test-findings.md`.

**Main idea: an agent in the app behaves like the same AI in the user's own chat.** The app adds a page, git hosts and our own parts around it. It does not add new rules on top of the AI.

## The app process

- The app runs **in the background**, not inside a terminal. `wfm` starts it if needed, opens a tab for the current folder's project and returns right away. It works the same from any folder.
- **Closing a tab or a terminal never stops anything.**
- The app stops in three ways only: the stop button on the page (Settings › General, "The app", next to Open the log), `wfm stop`, or the AI chat skill (which runs `wfm stop`).
- When the app stops, everything it started stops too: agents, subagents and actions. If the app crashes, Windows ends them as well (job object, see `test-findings.md` section 2).
- The app's own output goes to a log file in the data folder; the page links to it. The page and `wfm status` always show that the app is running.

## The AI connector

- One connector interface with one small adapter per AI (Claude Code, Codex). The adapter turns the AI's messages into our own events: message, tool started, approval needed, subagent started or finished, usage, done.
- **Our code decides when a step is finished:** the AI's turn has ended (Claude `result`, Codex `turn/completed`), no subagent is still running, and for a module step the result file passes our checks.
- Hooks of the AI are used only where its events miss something. Known case: getting Codex's session ID for the Finish handback (`test-findings.md` section 4).

## Permissions

**Principle: the app never says yes for the user. It may only take powers away.**

- Every question the AI would ask in the user's own chat appears on the page, and only the user answers it. While nobody answers, the task waits ("waiting for you"). How the page shows it, calmly: `04-page.md`.
- **The AI's own mode applies.** By default agents use the permission mode the user set in Claude or Codex (for Claude: manual, auto and so on). The user may override it for the app in the user layer, or for one project in the local layer: "follow the AI's setting" (default), "always ask" or "auto". **The app never changes Claude's or Codex's own files.**
- Claude's plan mode is not used: planning is a workflow step, and a read-only step gets only read tools.
- **Workflow steps can only limit.** A step may give its agent fewer tools (a review step gets only read tools, so there is nothing to approve). A step can never let an agent do more than the user's own AI settings allow. In the workflow file this is the step's `uses` (`05-config-and-extensions.md`, "Workflows"); on the page it is "What it can use", switches that only take away.
- Codex on Windows without its sandbox asks about every file write. The health check says so once and explains how to set up the Codex sandbox; setting it up is the user's choice.
- The user's allow-list should reach background agents without loading all their plugins (35k tokens to start an agent with the full setup, 8k with a lean one). **Open test:** can Claude load only the user's permission rules? If not, the app reads the rules from the user's Claude settings and passes them at start, unchanged.
- **Open test:** does `claude -p` work with the user's permission mode (including auto mode) together with our approval handling, and what reaches us when the mode refuses an action? What does Codex offer here?

## Models

- **Workflows never name a model. They name a level:** `fast`, `balanced` or `strong`.
- Each AI connector maps a level to a real model. The maps ship in the built-in layer and change with app updates; the user may change them in the user layer.
- Where the AI has short names that always point to its newest model (Claude: `opus`, `sonnet`, `haiku`), the map uses them, so new versions need no update. **Open test:** how Codex lists its models, and whether it has such short names.
- A user with only one AI gets that AI's model for each level; workflows stay AI-neutral.
- If a level's model is not on the user's plan, the app takes the next lower level and says so in one line.
- An exact model may be set only in the user's settings. A workflow, also one from an extension, may only name a level.

## Subagents

- **Claude and Codex start their own subagents; the app watches them.** It shows them on the page, counts their tokens, waits for them before a step counts as finished, and ends them on Stop (they are inside the agent's process tree).
- This is cheaper than starting a new process per subagent, and the AI already knows how to use its own subagents.
- **This replaces vision section 5's "the app starts and tracks subagents".** Starting subagents through the app stays only as a fallback for a future AI without subagents of its own.

## Interrupt and stop

- **Interrupt** works like Esc in a chat: the AI ends its turn, nothing is killed, background work keeps running. **On the page this is Stop** on a running step and on the Implement page: the agent and its helpers stop and listen, and the user tells it something, lets it go on, or skips the step (`../ui/README.md`, "Implement").
- **Ask** on the Implement page asks how it goes without stopping the agent: the answer comes from the log, and the work goes on. **Open test:** how to answer from the log while the agent's turn runs (a separate small AI job on the log, or the AI's own way to take a message mid-turn).
- **Stop** ends the agent's process tree and the actions its task started. It is used:
  - for a stuck agent, when Interrupt does nothing (for example a command waiting for input); the page then offers Stop for that task,
  - when a task is deleted,
  - when the app stops.
- **Continue** after a stop starts a new process that resumes the AI's own conversation (Claude `--resume`, Codex `thread/resume`). Our code then tells the agent what happened ("you were stopped while `npm test` was running; it was killed"). If resuming fails, the step runs again from the saved files.
- **Open test:** resume after a hard kill of the process tree, for both AIs.

## The `wfm` command for agents

- Agents use the app through the `wfm` command: run actions, read and write memory, report progress. Any AI that can run a shell can use it.
- **Rule: anything that must happen is done or checked by our code. `wfm` is a convenience for the agent, never the only way something important happens.**
  - a finished step and the progress on the page come from the AI's events,
  - a missing or wrong result file is found by our check; the agent gets one precise "fix this" message, then the step shows as failed with retry, skip or stop,
  - the memory notes that matter are put into the agent's instructions at the start; asking for more is optional,
  - if a step must run tests, our code checks that they ran after the last change, and if not, the workflow runs them itself.

## Actions

An **action** is a name for a command line in the project config (the file format, parameters and outside tools: `05-config-and-extensions.md`):

```
actions:
  build:     Scripts/Build.bat Development
  tests:     Scripts/RunTests.bat
  run-game:  Scripts/RunGame.bat   (long-running)
```

- **Three ways to run one:** as a workflow step, by the agent (`wfm action run tests`), by the user (Run in the Actions panel, in the project folder or in one task's worktree).
- **The script is a black box.** The app runs the command, saves the full log and reads the exit code. What the script does is the project's business.
- **Paths are relative to the project root**, the top folder of the repository. The app starts every action **inside the task's folder** (the project folder or the task's worktree, which has the same layout). It passes `WFM_TASK_FOLDER` and `WFM_PROJECT_FOLDER` as environment variables. A script with a hard-coded full path, or one that needs files that are not committed, does not work in a worktree; its log shows why.
- **Actions run separately from the agent.** The agent only asks the app; the app starts the action. Interrupting the agent never touches an action.
- **Long-running** (a mark in config): the app starts it and returns right away instead of waiting for an end. It runs until a step stops it, its task is done, stopped or deleted, the user stops it, or the app stops.
- **Every running action has Stop** in the Actions panel, long-running ones too: the user decides. A step that still needed it fails like any failed action, with Retry, Skip and Stop.
- **When a task is done, everything it started has ended:** its long-running actions are stopped, and each agent's process tree ends with its step. A process the agent starts itself, in its own shell, therefore ends with that step (like closing a chat ends its background commands). **A server that must live across steps is a long-running action.**
- A task ends only when the user ends it (see `01-core-model.md`), so a "try it yourself" step keeps its server alive while the user tests.
- **An action the user starts from the Actions panel belongs to the project**, not to a task, and runs until it ends, the user stops it, or the app stops (for example "keep my backend running all day").
- **Output to the agent is short:** exit code, the last lines and the path to the full log. An action may set an **important lines** pattern (for example `Error|FAILED`); our code pulls those lines out of the log and adds them. The agent opens the full log with its normal tools when it needs more.
- **The full log is always saved, never cut,** and shown on the page.
- **A project may name an action to run when a new worktree is created** (for example `npm install`). Projects where worktrees do not fit (for example Unreal, with its large build folders that are not committed) simply turn worktrees off.
- Actions run code. Nothing of a project runs before the user trusts the project, and nothing from an extension before the user trusted it when adding it (`05-config-and-extensions.md`). **Open test:** does Codex load anything from a project folder that runs code without asking?

## Left for later topics

- Worktree details and the git layer: topic 3.
- The page side of approvals, progress and logs: topic 4.
- Trust and the config format of actions: topic 5.
