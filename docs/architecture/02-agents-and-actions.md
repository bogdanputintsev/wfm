# 2. Agents and actions

Part of the architecture (step 1 of the roadmap in `../vision.md`). Agreed with the project owner on 2026-12-01. Builds on `01-core-model.md` and relies on `test-findings.md`.

**Main idea: an agent in the app behaves like the same AI in the user's own chat.** The app adds a page, git hosts and our own parts around it. It does not add new rules on top of the AI. The one difference: Claude agents start without the user's plugins, skills, hooks and MCP servers (`--safe-mode`, below), to save tokens; the user's permissions and rules stay.

## The app process

- The app runs **in the background**, not inside a terminal. `wfm` starts it if needed, opens a tab for the current folder's project and returns right away. It works the same from any folder.
- **Closing a tab or a terminal never stops anything.**
- The app stops in three ways only: Stop wfm on the page (in the top bar, and in Settings › General next to Open the log), `wfm stop`, or the AI chat skill (which runs `wfm stop`).
- When the app stops, everything it started stops too: agents, subagents and actions. If the app crashes, Windows ends them as well (job object, see `test-findings.md` section 2).
- The app's own output goes to a log file in the data folder; the page links to it. The page and `wfm status` always show that the app is running.

## The AI connector

- One connector interface with one small adapter per AI (Claude Code, Codex). The adapter turns the AI's messages into our own events: message, tool started, approval needed, subagent started or finished, usage, done.
- **Our code decides when a step is finished:** the AI's turn has ended (Claude `result`, Codex `turn/completed`), no subagent is still running, and for a module step the result file passes our checks.
- **The fixed-form answer** at the end of a turn (done, needs another round, needs you; the Auto chat's and the lead's answers) uses each AI's own structured output: Claude `--json-schema` (the answer comes in `structured_output`), Codex `outputSchema` on every `turn/start`. One **strict** schema serves both: every field is listed as required, and an optional field allows `null`; Codex refuses anything else (`test-findings.md` section 8).
- Hooks of the AI are used only where its events miss something. Known case: getting Codex's session ID for the Finish handback (`test-findings.md` section 4).

## Permissions

**Principle: the app never says yes for the user. It may only take powers away.**

- Every question the AI would ask in the user's own chat appears on the page, and only the user answers it. While nobody answers, the task waits ("waiting for you"). How the page shows it, calmly: `04-page.md`.
- **The AI's own mode applies.** By default agents use the permission mode the user set in Claude or Codex (for Claude: manual, auto and so on). The user may override it for the app in the user layer, or for one project in the local layer: "follow the AI's setting" (default), "always ask" or "auto". **The app never changes Claude's or Codex's own files.**
- Claude's plan mode is not used: planning is a workflow step, and a read-only step gets only read tools.
- **Workflow steps can only limit.** A step may give its agent fewer tools (a review step gets only read tools, so there is nothing to approve). A step can never let an agent do more than the user's own AI settings allow. In the workflow file this is the step's `uses` (`05-config-and-extensions.md`, "Workflows"); on the page it is "What it can use", switches that only take away.
- **Codex on Windows without its sandbox asks before every command, even reading a file** (`test-findings.md` section 8). The health check warns plainly ("Codex will ask you before every command, even reading files, until its sandbox is set up") with the fix; the user may go on (decided on 2026-12-12). It is the same in the user's own Codex chat.
- The user's allow-list reaches background agents without loading all their plugins: **Claude agents start with `--safe-mode`**, which keeps the user's permission rules and default mode and turns off plugins' skills, hooks, MCP servers and CLAUDE.md (about 13k tokens for a small task instead of 99k). Safe mode also drops the user's own `~/.claude/CLAUDE.md`, so our code hands the agent both the user's own rules and the project's (`--append-system-prompt`; `test-findings.md`, section 8).
- **In Claude's auto mode nothing reaches our approval handling.** A refused action arrives as a `permission_denied` event and in the result's list of refused calls; the page shows it as one line on the step. Codex has no such mode of its own; its `auto_review` reviewer is not used by default.
- **Auto modes trust what the prompt asks for.** Codex's reviewer approved a risky command because the prompt asked for it. A step that reads untrusted content (an MR, a diff) gets its limits from its tools, never from an auto mode.

## Models

- **Workflows never name a model. They name a level:** `fast`, `balanced` or `strong`.
- Each AI connector maps a level to a real model. The maps ship in the built-in layer and change with app updates; the user may change them in the user layer.
- Where the AI has short names that always point to its newest model (Claude: `opus`, `sonnet`, `haiku`), the map uses them, so new versions need no update.
- **Codex has no short names.** Its `model/list` gives the models of the user's plan, marks the default one and names a newer model to move to (`upgrade`). The Codex map is therefore filled from `model/list` when the app starts, not from fixed names. A name Codex does not know fails only on the first turn (`modelNotFound`); the app checks names against the list before.
- A user with only one AI gets that AI's model for each level; workflows stay AI-neutral.
- If a level's model is not on the user's plan, the app takes the next lower level and says so in one line.
- An exact model may be set only in the user's settings. A workflow, also one from an extension, may only name a level.

## Subagents

- **Claude and Codex start their own subagents; the app watches them.** It shows them on the page, counts their tokens, waits for them before a step counts as finished, and ends them on Stop (they are inside the agent's process tree).
- This is cheaper than starting a new process per subagent, and the AI already knows how to use its own subagents.
- **This replaces vision section 5's "the app starts and tracks subagents".** Starting subagents through the app stays only as a fallback for a future AI without subagents of its own.

## Interrupt and stop

- **Interrupt** works like Esc in a chat: the AI ends its turn, nothing is killed, background work keeps running. **On the page this is Stop** on a running step and on the Implement page: the agent and its helpers stop and listen, and the user tells it something, lets it go on, or skips the step (`../ui/README.md`, "Implement").
- **Ask** on the Implement page asks how it goes without stopping the agent: the answer comes while the work goes on. **Codex:** the question goes into the running turn (`turn/steer`); it answered in 2 seconds while its command kept running. **Claude:** a message to the running agent waits until its current command ends, so a separate small AI job (fast level, no tools, the log fenced as data) answers from the log instead, in about 3 seconds.
- **Stop** ends the agent's process tree and the actions its task started. It is used:
  - for a stuck agent: when the agent has not stopped 10 seconds after the user pressed Stop (for example a command waiting for input), our code ends its process tree itself, with no second button; the step shows as stopped and Continue resumes it (below),
  - when a task is deleted,
  - when the app stops.
- **Continue** after a stop starts a new process that resumes the AI's own conversation (Claude `--resume`, Codex `thread/resume`). Our code then tells the agent what happened ("you were stopped while `npm test` was running; it was killed"). If resuming fails, the step runs again from the saved files.
- Resuming after a hard kill of the process tree works for both AIs: the saved conversation stays intact. Codex marks the killed turn as interrupted; Claude's conversation simply ends with the command call, which is why our code tells the agent what happened.

## When something breaks during a task

**Paused is not failed.** A step that can't go on for a reason outside the work pauses, keeps its conversation and goes on where it stopped. Only a real error fails it.

- **The AI's plan limit is used up** (Claude's `rate_limit_event`, Codex's `account/rateLimits/updated`, `test-findings.md` section 1). The step pauses and the task goes to Needs you: "Claude's limit resets at 15:40". At that time it **goes on by itself** in the same conversation. **Continue with Codex** (or Claude, the other way round) starts the other AI fresh with a short summary of the work so far. It shows only when the health check finds the other AI installed and logged in.
- **A login expires** (the AI's or the host's CLI). The step pauses with the exact command to log in again (`claude auth login`, `codex login`, …) and **Check again**, then goes on where it stopped.
- **No network, or the host does not answer.** Background reads (the MR list, the new-code check) quietly try again later; after a few minutes one calm line says the host can't be reached. Something the user started (Publish, opening an MR) says what failed and offers **Try again**; it never posts anything twice (`03-git-and-hosts.md`, Publish).
- **The AI's process crashes.** The step fails with **Try again** and **Skip this step**; the raw error is under Details (below). Try again resumes the same conversation and tells the agent what happened, like Continue above.
- **How an error reads.** One plain sentence: what went wrong and what to do. The raw error is folded under **Details**: the exit code, the last lines, the app's version and the path to the log. Never a stack trace in the open.
- **Copy details** sits inside the open Details, so the user sees exactly what is copied before copying it (for a bug report). The app holds no logins, so there is none to leak; paths in it are the user's to share or not.
- **The health check runs** on start, when the user comes back to the tab after a long break, and right before a workflow starts. A problem found before a step starts keeps the step from starting, so it never fails halfway for a reason known in advance.

## The `wfm` command for agents

- Agents use the app through the `wfm` command: run actions, read and write memory, report progress. Any AI that can run a shell can use it.
- **Rule: anything that must happen is done or checked by our code. `wfm` is a convenience for the agent, never the only way something important happens.**
  - a finished step and the progress on the page come from the AI's events,
  - a missing or wrong result file is found by our check; the agent gets one precise "fix this" message, then the step shows as failed with Try again and Skip this step,
  - the memory notes that matter are put into the agent's instructions at the start; asking for more is optional,
  - if a step must run tests, our code checks that they ran after the last change, and if not, the workflow runs them itself.

**All the commands**, in one place:

| Command | Who | Does |
|---|---|---|
| `wfm` | the user | starts the app if needed and opens a tab for the current folder's project |
| `wfm stop`, `wfm status` | the user, the AI chat skill | stops the app; says whether it runs, on which port, and what the health check found |
| `wfm action run <name> [--<parameter> <value>]` | agents | runs an action; prints the exit code, the important lines, the last lines and the path to the full log |
| `wfm review <MR link or number>` | the AI chat skill `/wfm:review` | opens the review of an MR of this project |
| `wfm diff` | the AI chat skill `/wfm:diff` | opens the diff of the folder's changes, waits for Finish, then prints the comments into the chat (`test-findings.md` section 4) |

Memory commands come with memory (roadmap step 7).

## Actions

An **action** is a name for a command line in the project config (the file format, parameters and outside tools: `05-config-and-extensions.md`). The user writes them, or confirms the ones setup suggests from the project's scripts (`06-modules-and-folders.md`, "Setup"):

```
actions:
  build:     Scripts/Build.bat Development
  tests:     Scripts/RunTests.bat
  run-game:  Scripts/RunGame.bat   (long-running)
```

- **Two ways to run one:** by the agent (`wfm action run tests`), or by the user (Run in the Actions panel, in the project folder or in one task's worktree). Actions are not workflow steps for now; a custom step runs them (`05-config-and-extensions.md`, "Workflows").
- **The script is a black box.** The app runs the command, saves the full log and reads the exit code. What the script does is the project's business.
- **Paths are relative to the project root**, the top folder of the repository. The app starts every action **inside the task's folder** (the project folder or the task's worktree, which has the same layout). It passes `WFM_TASK_FOLDER` and `WFM_PROJECT_FOLDER` as environment variables. A script with a hard-coded full path, or one that needs files that are not committed, does not work in a worktree; its log shows why.
- **Actions run separately from the agent.** The agent only asks the app; the app starts the action. Interrupting the agent never touches an action.
- **Long-running** (a mark in config): the app starts it and returns right away instead of waiting for an end. It runs until a step stops it, its task is done, stopped or deleted, the user stops it, or the app stops.
- **Every running action has Stop** in the Actions panel, long-running ones too: the user decides. An agent that still needed it gets the stopped run as its result.
- **When a task is done, everything it started has ended:** its long-running actions are stopped, and each agent's process tree ends with its step. A process the agent starts itself, in its own shell, therefore ends with that step (like closing a chat ends its background commands). **A server that must live across steps is a long-running action.**
- A task ends only when the user ends it (see `01-core-model.md`), so an action started for the user to try something keeps running while the user tests.
- **An action the user starts from the Actions panel belongs to the project**, not to a task, and runs until it ends, the user stops it, or the app stops (for example "keep my backend running all day").
- **Output to the agent is short:** exit code, the last lines and the path to the full log. An action may set an **important lines** pattern (for example `Error|FAILED`); our code pulls those lines out of the log and adds them. The agent opens the full log with its normal tools when it needs more.
- **The full log is always saved, never cut,** and shown on the page.
- **A project may name an action to run when a new worktree is created** (for example `npm install`). Projects where worktrees do not fit (for example Unreal, with its large build folders that are not committed) simply turn worktrees off.
- Actions run code. Nothing of a project runs before the user trusts the project, and nothing from an extension before the user trusted it when adding it (`05-config-and-extensions.md`). Codex runs nothing from a project folder until the project is trusted in the user's own Codex config: project config, hooks, MCP servers and rules stay off, and Codex says so in a `configWarning`. Only text (`AGENTS.md`) and skills load. The app cannot trust a project for Codex, so a project trusted in the app but not in Codex runs without its Codex hooks.

## Left for later topics

- Worktree details and the git layer: topic 3.
- The page side of approvals, progress and logs: topic 4.
- Trust and the config format of actions: topic 5.
