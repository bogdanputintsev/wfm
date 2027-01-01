# 2. Agents and actions

Part of the architecture (step 1 of the roadmap in `../vision.md`). Agreed with the project owner on 2026-12-01. Builds on `01-core-model.md` and relies on `test-findings.md`.

**Main idea: an agent in the app behaves like the same AI in the user's own chat.** The app adds a page, git hosts and our own parts around it. It does not add new rules on top of the AI. **The chat is exactly the user's own AI** (decided on 2026-12-31): everything they have loads (below, "The chat"). Only the app's own small jobs (a review's brief, Ask from a log, setup's action suggestions) and, later, workflow steps start without the user's plugins, skills, hooks and MCP servers (`--safe-mode`), to save tokens; the user's permissions and rules stay.

## The app process

- The app runs **in the background**, not inside a terminal. `wfm` starts it if needed, opens a tab for the current folder's project and returns right away. It works the same from any folder. The app runs in its own folder (`~/.wfm`), never in the project's: Windows looks for programs in the current folder first, so a project could plant a fake `claude.exe`.
- **Closing a tab or a terminal never stops anything.**
- The app stops in three ways only: Stop wfm on the page (in the top bar, and in Settings › General next to Open the log), `wfm stop`, or the AI chat skill (which runs `wfm stop`).
- When the app stops, everything it started stops too: agents, subagents and actions. If the app crashes, Windows ends them as well (job object, see `test-findings.md` section 2).
- The app's own output goes to a log file in the data folder; the page links to it. The page and `wfm status` always show that the app is running.

## The chat

Decided on 2026-12-31, after the tests in `test-findings.md`, "The chat in machine mode".

- **The real CLI in its machine mode, our own page around it.** Claude Code runs as one long-running `claude -p --input-format stream-json --output-format stream-json` process per chat; Codex as `codex app-server`. The CLI does all the work (the model, its tools, skills, rules files, hooks, MCP servers, subagents, compaction); the page only shows it and sends what the user does. That is why it behaves the same as the user's terminal.
- **Everything loads**: no `--safe-mode`. A chat costs what the user's own chat costs; wfm adds nothing on top.
- **Claude always starts with `--permission-prompt-tool stdio`**, or no question ever reaches the page. The other projects of the task come in as `--add-dir`, with `CLAUDE_CODE_ADDITIONAL_DIRECTORIES_CLAUDE_MD=1` so their CLAUDE.md loads. Codex gets them as `runtimeWorkspaceRoots`; it does not load their AGENTS.md, so our code hands those over with every message (`additionalContext`): instructions given with `thread/resume` have no effect.
- **Commands.** The `/` menu is ours, filled from what the connector reports: Claude's `initialize` answer (every command and skill, with its description and source) and Codex's `skills/list`. A Claude command goes as plain text, except the ones Claude says exist only in its terminal screen, which are refused on the page in one line. Codex runs no slash command sent as text (its model only pretends), so the Codex connector maps each built-in command to its own request (`/compact`, `/review`, `/plan`, `/stop`); a command it can't map is refused on the page and never sent to the model. Before a chat exists, Home shows the commands the AI last reported for that project.
- **What the terminal screen does, the page does:** the `@` file picker over the task's projects (wfm's own search over `git ls-files`, the same for every AI; the picked path goes into the text), Esc to stop, the mode switch (the AI's own modes and names, also with Shift+Tab; Claude's `set_permission_mode`, Codex's `collaborationMode`), the model (Claude's `set_model`, Codex's `model` on the next turn), context and usage, a new chat instead of `/clear`, the history instead of `/resume`.
- **A process per chat** (changed on 2027-01-01). It stays open between messages with no time limit, as in a terminal: wfm can't know whether a quiet AI has finished or still watches something. It ends when the chat is closed or deleted, or when wfm stops; the next message resumes the same conversation in a new process (Claude `--resume`, Codex `thread/resume`). Changing the task's projects does the same with the new folders; any project can be taken out, also the first, but one always stays. When that would end a command left running, wfm names it and asks first.
- **A command left running** (a dev server) doesn't end with the answer. The page shows every one above the message box, each with its own Stop, and they all end with the chat's process. wfm knows only what the AI reports: one started fully on its own (PowerShell's `Start-Process`) doesn't show, but still ends with the process on Windows.
- **Another AI can take the chat over** (decided on 2027-01-01), from the AI menu or with "Continue with …" after a used-up plan. wfm's own code writes what it needs to know, no AI is asked: the user's messages, the answers and the changed files, without the output of commands. The record is fenced and labeled as a record, its oldest part is left out when it is too long, and the chat says so. An AI that comes back goes on in its old conversation, in the mode it had, and gets only what it missed.

| Approach | Trade-off | Decision |
|---|---|---|
| Our own page on top of each CLI's machine mode, through our connector | our look, many chats at once, one history, the review builds on it; we follow the CLIs' changes, and a few terminal-only commands need our own version | **chosen** |
| The real CLI in a terminal inside the page | identical for free, but not our design: no review, approvals or notifications on top; on Windows it needs a pseudo-console, hard with the standard library | rejected |
| The vendors' agent SDKs | a nicer interface, but the Claude SDK wraps the same CLI, there is no Python Codex SDK, and it is a dependency to watch for security fixes | rejected |

## The AI connector

- One connector interface with one small adapter per AI (Claude Code, Codex). **The rest of the app never sees which AI runs:** everything special about an AI, its texts included, is in its folder `src/wfm/connectors/ai/<ai>/`, and a new AI is a new folder. The adapter turns the AI's messages into our own events (extended on 2026-12-31, from the tests):
  - the agent's text (streamed) and its thinking, when shown,
  - a tool started, its output, and its end,
  - a permission question, with the choices the AI itself offers (Claude's `permission_suggestions`, Codex's `acceptForSession`),
  - the agent asks the user (Claude `AskUserQuestion`, Codex `requestUserInput`),
  - a plan to approve (Claude `ExitPlanMode`, Codex's `plan` item),
  - the to-do list (Claude's `TaskCreate` and `TaskUpdate`, Codex's `turn/plan/updated`),
  - a subagent started, its work, and its end, also when it keeps running in the background after the turn ends,
  - the mode or the model changed, the conversation compacted or cleared, a worktree entered or left,
  - usage, the plan limit, a refused action, an error, and the turn done.
- **What the app sends through it:** start or resume a conversation (folders, extra folders, model, mode, instructions), a message (text, files, images), the answer to a question, stop the turn, change the mode or the model, run a command, and end the process tree.
- **What it reports about itself:** its commands, models and modes, and what it can't do (the page hides what an AI lacks and says so in one line). Making a worktree is one of these: a connector without `make_worktree` gets no choice on Home.
- An unknown message from the AI is shown as a plain line and logged, never dropped. Recorded real messages of both AIs are the connectors' tests.
- **Our code decides when a step is finished:** the AI's turn has ended (Claude `result`, Codex `turn/completed`), no subagent is still running, and for a module step the result file passes our checks.
- **The fixed-form answer** at the end of a turn (done, needs another round, needs you; the Auto chat's and the lead's answers) uses each AI's own structured output: Claude `--json-schema` (the answer comes in `structured_output`), Codex `outputSchema` on every `turn/start`. One **strict** schema serves both: every field is listed as required, and an optional field allows `null`; Codex refuses anything else (`test-findings.md` section 8).
- Hooks of the AI are used only where its events miss something. Known case: getting Codex's session ID for the Finish handback (`test-findings.md` section 4).

## Permissions

**Principle: the app never says yes for the user. It may only take powers away.**

- Every question the AI would ask in the user's own chat appears on the page, and only the user answers it. While nobody answers, the task waits ("waiting for you"). How the page shows it, calmly: `04-page.md`.
- **The AI's own mode applies.** By default agents use the permission mode the user set in Claude or Codex (for Claude: manual, auto and so on). The user may override it for each AI in the user layer: "follow the AI's setting" (default), "always ask" (Claude `--permission-mode manual`, Codex approval policy `untrusted`) or "auto" (Claude `auto`, Codex `approvalsReviewer: auto_review`). **The app never changes Claude's or Codex's own files.**
- **Plan mode works in the chat** as in the user's own chat (decided on 2026-12-31). Workflow steps don't use it: planning is a step, and a read-only step gets only read tools.
- **Workflow steps can only limit.** A step may give its agent fewer tools (a review step gets only read tools, so there is nothing to approve). A step can never let an agent do more than the user's own AI settings allow. In the workflow file this is the step's `uses` (`05-config-and-extensions.md`, "Workflows"); on the page it is "What it can use", switches that only take away.
- **Codex on Windows without its sandbox asks before every command, even reading a file** (`test-findings.md` section 8). The health check says so plainly, with the address of Codex's own guide (Codex has several ways to set it up, not one command); the user may go on (decided on 2026-12-12). It is the same in the user's own Codex chat.
- **Permission questions in the chat offer exactly the choices the AI's own terminal offers**, "don't ask again" included; when the user picks one that saves a rule, the AI saves it in its own settings, as in the terminal. wfm itself still never writes to Claude's or Codex's files.
- For the app's own jobs and workflow steps, the user's allow-list reaches the agent without loading all their plugins: **those Claude agents start with `--safe-mode`**, which keeps the user's permission rules and default mode and turns off plugins' skills, hooks, MCP servers and CLAUDE.md (about 13k tokens for a small task instead of 99k). Safe mode also drops the user's own `~/.claude/CLAUDE.md`, so our code hands the agent both the user's own rules and the project's (`--append-system-prompt`; `test-findings.md`, section 8).
- **In Claude's auto mode nothing reaches our approval handling.** A refused action arrives as a `permission_denied` event and in the result's list of refused calls; the page shows it as one line on the step. Codex has no such mode of its own; its `auto_review` reviewer is used only when the user picks "auto" for Codex; Settings says there what it approved in our test.
- **Auto modes trust what the prompt asks for.** Codex's reviewer approved a risky command because the prompt asked for it. A step that reads untrusted content (an MR, a diff) gets its limits from its tools, never from an auto mode.

## Models

Changed on 2026-12-31: several AIs at once, and the AI's own names instead of our levels.

- **Several AIs can be on at the same time.** Settings › AI lists every AI wfm supports, each with a switch, its login, its default model, effort and permission mode. One is the default AI and is always on. The health check looks only at the ones that are on.
- **A chat picks its AI, model and effort** in Home's box; without a pick, the defaults from Settings apply. An AI is picked when the chat starts; inside a chat all three can change ("Another AI can take the chat over", above).
- **Models and efforts have the AI's own names.** The lists come from the AI (Claude's `initialize`, Codex's `model/list`), so new models need no update of wfm. The page offers only the efforts the picked model supports. "The AI's own default" sends no name at all.
- **Codex** takes the model and effort with every turn. **Claude** changes both during a chat (`set_model`, and `apply_flag_settings` with `effortLevel`).
- **A workflow step** may name an AI, a model and an effort, or leave them empty for the user's default. When a named one is missing on this computer or not on the user's plan, the app uses the default and says so in one line.
- **The app's own small jobs** use one setting, "Model for small jobs": Haiku on Claude, the default model with low effort on Codex. The setting comes with the first small job.
- Each connector says what its AI can do, so later the lead of a task can pick the right AI for each piece of work.

## Subagents

- **Claude and Codex start their own subagents; the app watches them.** It shows them on the page, counts their tokens, waits for them before a step counts as finished, and ends them on Stop (they are inside the agent's process tree).
- This is cheaper than starting a new process per subagent, and the AI already knows how to use its own subagents.
- **This replaces vision section 5's "the app starts and tracks subagents".** Starting subagents through the app stays only as a fallback for a future AI without subagents of its own.

## Interrupt and stop

- **Interrupt** works like Esc in a chat: the AI ends its turn, its process stays, background work keeps running. The command the AI was waiting for ends too: Claude ends it itself, for Codex our code does. **On the page this is Stop** on a running step and on the Implement page: the agent and its helpers stop and listen, and the user tells it something, lets it go on, or skips the step (`../ui/README.md`, "Implement").
- **Ask** on the Implement page asks how it goes without stopping the agent: the answer comes while the work goes on. **Codex:** the question goes into the running turn (`turn/steer`); it answered in 2 seconds while its command kept running. **Claude:** a message to the running agent waits until its current command ends, so a separate small AI job (the model for small jobs, no tools, the log fenced as data) answers from the log instead, in about 3 seconds.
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
- **Each check's answer is kept for 5 minutes** and shared by all pages. An older answer still shows while a new check runs, so pages don't wait. Check again, and coming back to a tab that shows a check, always ask anew. A program that takes over 20 seconds is stopped together with everything it started.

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
| `wfm logs` (built) | the user | shows the latest lines of the app's log and where the whole file is |
| `wfm stop`, `wfm status` | the user, the AI chat skill | stops the app; says whether it runs, on which port, and what the health check found |
| `wfm action run <name> [--<parameter> <value>]` | agents | runs an action; prints the exit code, the important lines, the last lines and the path to the full log |
| `wfm review <MR link or number>` | the AI chat skill `/wfm:review` | opens the review of an MR of this project |
| `wfm diff` | the AI chat skill `/wfm:diff` | opens the diff of the folder's changes, waits for Finish, then prints the comments into the chat (`test-findings.md` section 4) |

Memory commands come with memory (roadmap step 8).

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
