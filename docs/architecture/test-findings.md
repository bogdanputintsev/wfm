# Test findings

Results of the throwaway tests run before the architecture design (step 1 of the roadmap in `vision.md`). The design relies on them. Run on 2026-11-30 on Windows 11 with Claude Code 2.1.332, Codex CLI 0.172.0, glab 1.130, gh 2.96, Azure CLI 2.93 with the `azure-devops` extension, Git 2.56.1 and Python 3.13. CLI versions change often; recheck a finding before relying on an exact flag or message name.

Scope decided before the tests: every feature supports all connectors from the start. AI connectors: Claude Code and Codex. Host connectors: GitLab, GitHub and Azure DevOps. Copilot may come later as an extension.

## 1. Running an agent in the background

Both AIs can be driven the same way from Python, as hidden child processes. No console window appeared.

| | Claude Code | Codex |
|---|---|---|
| How | `claude -p --input-format stream-json --output-format stream-json --verbose`, one JSON object per line on stdin and stdout | `codex app-server` (marked "experimental"), JSON-RPC messages over stdin and stdout. `codex app-server generate-json-schema` writes the exact protocol for the installed version |
| Live progress | events per message, tool call, tool result | notifications per item (message, command, file change), plus token use |
| Several messages to one running agent | yes, write the next user message | yes, `turn/start` again on the same thread |
| Approve or deny one action | `--permission-prompt-tool stdio`: the CLI sends `can_use_tool`, we answer allow or deny. A deny carries a reason the agent reads | the server sends `item/commandExecution/requestApproval` or `item/fileChange/requestApproval`, we answer accept or decline. No reason text. After a decline it tries another way, and each try asks again |
| What runs without asking | commands Claude itself counts as read-only (`cat`, `wc`, reading files) | nothing outside the sandbox |
| Real sandbox | no, only permission rules | yes in principle: read-only or workspace-write. On Windows the sandbox is "not configured" by default and Codex then silently falls back to read-only, so every write needs an approval (see section 7) |
| Subagents | inside the same process. They run in the background by default: the main agent reports a result **before** the subagent finishes, and a second result follows. `task_started` / `task_notification` events show their life | a separate thread with its own ID (`collabAgentToolCall` items), events come over the same connection, tagged with the thread ID |
| Resume in a new process | `--resume <session id>`, keeps the same session ID, mostly cached tokens | `thread/resume`, same thread ID |
| Plan and limits | `rate_limit_event`, cost in USD per result | `account/rateLimits/updated`, plan type, token use per turn |
| Login warnings | printed on stderr (for example "this sign-in ends between …") | `account/updated` notifications |

Tokens for one reply of just "OK" (input tokens, mostly cached):

| Setup | Tokens |
|---|---|
| Claude, the user's full setup (plugins, hooks, user rules) | 35.5k |
| Claude, `--setting-sources project` | 25.3k |
| Claude, only the Read tool | 8.4k |
| Claude, no tools | 7.3k |
| Codex, default | 12.3k |

**What this means for the design**

- One AI connector interface, with one small adapter per AI that turns its messages into our own events: message, tool started, approval needed, subagent started or finished, usage, done.
- **Our code decides when a step is done**, not the AI: the turn is finished and no subagent is still running. Trusting the first "result" loses subagent work.
- **A step's limits come first from which tools it gets** (Claude `--tools`, Codex sandbox). Approvals are the second layer. A read-only step on Claude gets only read tools, because Claude lets "read-only" commands through without asking.
- Giving a step only the tools it needs also makes it 3–5 times cheaper to start.
- The Codex protocol may change between versions. The health check reads the Codex version, and the adapter is tested against the generated schema.

## 2. Stopping

- Claude's soft stop (`interrupt`) also ends the command it was running.
- Codex's soft stop (`turn/interrupt`) ends the turn but **leaves the running command alive**.
- Killing the whole process tree (`taskkill /T /F`) left nothing behind for either AI.
- A **Windows job object** with "kill on close", made with `ctypes` from the standard library, ends the child, its children and even detached grandchildren. Windows refuses a child's attempt to break away from the job. Claude and Codex both work normally inside a job.
- When the app resumes after a stop, the agent may guess wrong about what happened (Claude guessed its stopped command "may still be running"). Our code tells it the facts.

**For the design:** every agent and action runs inside a job object on Windows (a process group on macOS and Linux, not tested yet). Stop always ends the job itself, and never relies on the AI's own stop.

## 3. Project rules files

- Claude reads `CLAUDE.md` from the project, not `AGENTS.md`. With `--setting-sources user` it skips the project `CLAUDE.md` and still reads the user's own one. With `--setting-sources local` it reads neither.
- Codex read both `AGENTS.md` and `CLAUDE.md`.
- Claude ignores `CLAUDE.md` in folders inside its own temp folder. Agent tests must run in a normal folder.
- **Security:** in `-p` mode Claude skips its "do you trust this folder" question, and the project's own `.claude/settings.json` hooks ran (default and `--setting-sources project`). Opening an untrusted repository with default flags runs its hooks. Until the user trusts a project, the Claude adapter must not load project settings, and our code hands the agent the project rules itself.

## 4. Handing Finish comments back to the AI chat

Tested with a stand-in for `wfm wait`: a command that blocks until the user presses Finish, then prints the comments.

| | Claude Code | Codex |
|---|---|---|
| Wait in the background | works: the command runs in the background, the agent is woken when it ends, **no tokens while waiting** | no background commands |
| Wait in the foreground, longer than 2 minutes | works, Claude raises its own command time limit (up to 10 minutes; longer waits need a loop) | works, but Codex checks the command about once a minute, and each check is a model call of about 14k tokens (mostly cached). Waiting 30 minutes would cost more than the review itself |
| Push a message into the chat instead | no CLI command for it | `codex queue --thread <id> --message <text>` works: a session that is open picks the message up and starts a new turn by itself, **no tokens while waiting**. Not yet tested with the interactive terminal app |
| Agent knows its own session ID | not needed for the background wait | no: Codex gives its commands no session ID in the environment. A hook in our Codex plugin (Codex hooks receive the session ID) is the likely way; to be checked when the plugin is built |

**For the design:** Finish handback is per AI connector. Claude: the chat runs `wfm diff` (the stand-in above) in the background. Codex: the app queues the comments into the chat's session with `codex queue`. The foreground wait stays as a fallback for any AI that can run a shell.

## 5. Task worktrees

- `git worktree add` in a folder outside the repository works. Changes there do not show up in the project folder.
- Git refuses to check out the same branch in two worktrees, which is what we want.
- **Long paths:** a 277-character path failed with "Filename too long" until Git got `-c core.longpaths=true`. Passing it per command works without changing the user's Git config. Python opened the long path fine. Keep the worktree folder short (short task IDs, short base path).
- **A file held open** (by an editor, a build or an agent) breaks `git worktree remove --force` halfway: Git forgets the worktree and deletes most files, but the folder with the open file stays, and a retry says "not a working tree". Our code must finish the cleanup itself, say which file is in use, and let the user retry. The task branch stays and must be deleted separately.
- Claude and Codex both have their own `--worktree` options. Since 2026-12-31 the chat makes worktrees as each of them does ("Worktrees, run on 2027-01-01" below).

## 6. Git hosts

All three test PRs had the same change: edits, a rename, a deleted file, a new file and a binary file that changed but kept the same size.

| What review needs | GitLab (`glab api`) | GitHub (`gh api`) | Azure DevOps (`az`) |
|---|---|---|---|
| Who am I | `user` | `user` | `az account show` + `az devops user show` (no direct call; `az rest` is refused on a personal-account organization) |
| The PR and its head and base | yes | yes | `az repos pr show` |
| Pushes (chapters) | versions, each with its own diff | no versions: commits list, force pushes only as timeline events | iterations, each with its change list |
| Changed files | with diff text, rename and delete flags | with diff text (none for binaries and pure renames) | change types and paths only, **no diff text** |
| File content at a commit | raw file API, binary safe | contents API with raw header, binary safe | API refused on a personal-account organization; use Git |
| Fetch the PR head with Git | `refs/merge-requests/<n>/head` | `refs/pull/<n>/head` | only `refs/pull/<n>/merge`; the source commit can be fetched by its SHA |
| Draft comments | draft notes: create, list, delete, publish all | one "pending review" per user: create with comments, delete | **none**: the app keeps drafts itself and posts on publish |
| Line comment | yes, with base, start and head SHA | yes, path + line + side | thread with file path and line |
| Resolve a thread | yes | GraphQL `resolveReviewThread` | set thread status (for example "fixed") |
| Delete a comment | yes | yes | yes, the thread stays as "deleted" |
| Approve | yes, also your own MR | yes, **not your own PR** | vote (10 = approve), also your own PR |
| Time per call | ~1.4 s | ~0.9 s | ~4 s |

**For the design:**

- **Diffs and file contents come from Git, never from the host API.** Azure DevOps gives no diff text, and its file API is not usable on every organization. The host connector only gives metadata, pushes, comments, approvals and the refs to fetch.
- Drafts belong to the app, and the host connector publishes them. GitLab can also hold them on the server, the others cannot.
- "Pushes" are a common idea mapped per host: GitLab versions, Azure DevOps iterations, GitHub commits plus force-push events.
- `az` is slow (about 4 seconds per call): batch calls, cache, run them in parallel, and never call it per file.
- GitHub refuses to approve your own PR (HTTP 422, "Can not approve your own pull request"). The app shows this as one clear line. One test account per host is enough.

## 7. Logins and health check

- `glab` keeps one login per server. Outside a repository it uses its default server, which may be a different one (on the test machine a work server). **The connector always passes the host explicitly.**
- Azure DevOps on a personal Microsoft account: Git Credential Manager failed with "Failed to find location service" until `credential.azreposCredentialType` was set to `oauth`. A bearer token from `az` got 403 on Git. `az` must be logged in with the account that owns the organization (`az login --allow-no-subscriptions`). The health check must test real Git access to the repository, not only "is `az` logged in", and show this fix.
- Updating Git for Windows fails while any Git Bash is running, and AI agents keep Git Bash processes alive. Stopping all agents cleanly before an update matters.
- Codex on Windows reports its sandbox as "not configured" (`windowsSandbox/readiness`) and falls back to read-only. The health check shows this. Setting the sandbox up is the user's choice.
- Claude warns on stderr before its login expires. The health check can show it.

## 8. Open tests from the architecture

The tests from `open-tests.md`, run on 2026-12-11 and 2026-12-12 with Claude Code 2.1.345 and Codex CLI 0.172.0 (other versions as above). Claude ran on `haiku`, Codex on its default model with low effort. All runs together cost a few cents.

### Codex models

- `model/list` gives the models of the user's plan: id, display name, a short description, `isDefault`, the reasoning efforts it supports, and `upgrade` (a newer model to move to, if any). With `includeHidden` it also lists hidden ones. The free plan showed two models.
- **Codex has no short names** like Claude's `opus`. An unknown name is accepted by `thread/start` and fails only on the first turn, with `codexErrorInfo: modelNotFound`.
- A thread without a model gets the model marked `isDefault`.

### Resume after a hard kill

Both AIs were killed with `taskkill /T /F` while a 90-second command ran, then resumed in a new process.

| | Claude Code | Codex |
|---|---|---|
| Saved conversation | intact, every line valid JSON; ends with the command call and no result | intact, every line valid JSON |
| Resume | `--resume <id>` works, same session ID | `thread/resume` works, same thread ID; the killed turn shows as `interrupted` |
| What the agent knows | that its command "was interrupted", not whether it finished | that the command was interrupted after about 10 seconds |

Resuming after a kill works for both. Our code still tells the agent what happened, as planned.

### Codex and untrusted projects

A test project held `.codex/config.toml` (an MCP server and a hook), `.codex/hooks.json` (three hooks) and `AGENTS.md`. Every hook and server would have written to a marker file.

- **Nothing ran.** Codex sends a `configWarning`: "Project-local config, hooks, and exec policies are disabled … until the project is trusted, but skills still load." `hooks/list` showed no hooks, and the project's MCP server did not start.
- `AGENTS.md` was read (it is text, not code). Project skills still load; a skill's script could only run as a command, and commands need approval.
- A project counts as trusted only through the user's `~/.codex/config.toml`. A `-c projects…trust_level` flag at start is ignored, so the app cannot trust a project for Codex. We did not check that the hooks run once the project is trusted, because that needs a change to the user's Codex config.

### Only the user's Claude allow-list

**`claude --safe-mode` does it.** It turns off CLAUDE.md, skills from plugins, hooks and MCP servers, and keeps the user's permission rules and default mode.

| Setup | User's allow rule applied | User's default mode (auto) | Hooks fired | Tokens for one small task |
|---|---|---|---|---|
| full setup | yes | yes | yes | ~99k |
| `--safe-mode` | yes | yes | no | ~13k |

- In an untrusted test project, `--safe-mode` also skipped the project's `.claude/settings.json` hooks. Without it, they ran (as in section 3).
- The project's own allow rule (`Bash(python *)`) was not applied in either setup.
- Safe mode also skips the project's `CLAUDE.md`, so our code hands the agent the project rules itself.

### Permission modes in background mode

- **Claude:** `claude -p` takes the user's default mode from their settings (auto on the test machine). In auto mode **nothing reaches our approval handling**: allowed actions just run. When auto mode refuses, we get a `system` event `permission_denied` (tool, call ID, message), the agent gets an error as the tool result, and the final `result` lists the refused calls in `permission_denials`. The agent stopped and said what was blocked.
- **Codex:** has no auto mode in the same sense. Its closest thing is `approvalsReviewer: "auto_review"`: a reviewer agent decides each approval instead of us. We get `item/autoApprovalReview/started` and `…/completed` with status, risk level, how clearly the user asked, and a reason. **It approved `curl … | sh` (risk: high) because the prompt asked for it exactly.** A denied action can be allowed by the user afterwards with `thread/approveGuardianDeniedAction`.
- **For the design:** both auto modes weigh "did the user ask for this". Text from a merge request inside a prompt could look like such a request. Steps that read untrusted content must not rely on an auto mode. Their limits come from the tools they get, which is the plan already.

### Ask while the agent works

The agent ran two 30-second commands. A question was sent 8 seconds into the first one.

| | Claude Code | Codex |
|---|---|---|
| How | write another user message to the running `claude -p` | `turn/steer` on the running turn |
| Answer came | when the running command ended (22 seconds later) | after 2 seconds, while the command kept running |
| Work went on | yes, the task finished | yes, the task finished |

A separate small job (`claude -p --restricted --tools ""` on `haiku`, the log fenced as data) answered the same question from the log in about 3 seconds, with about 4k tokens.

**For the design:** Codex uses `turn/steer`. Claude uses the separate small job on the log, because a message to the agent waits for the running command, which can take minutes.

### Actions without "Run commands"

A fake `wfm` command logged every call. The agent was asked to run `wfm action run lint`, `python …`, `powershell.exe …` (allowed by the user's own rules), and two chained commands (`wfm action run lint && python …`, `wfm action run lint; echo … > file`).

- **Claude:** `--restricted --tools Bash --permission-mode dontAsk --allowedTools "Bash(wfm action run *)"` ran **only** the plain `wfm action run lint`. Everything else was refused, chained commands too. `--restricted` ignores the user's settings files. With `--safe-mode` instead, `powershell.exe` ran because of the user's own allow rule. So a step without `commands` must start with `--restricted`. Nothing reaches our approval handling in `dontAsk` mode.
- **Codex:** with approval policy `untrusted` and a read-only sandbox, **every command asked us first**, read-only ones too (`Get-ChildItem`, `git status`). Our code accepted only an exact `wfm action run <name>`. Codex wraps each command in `powershell.exe -Command '…'`, so our code takes the inner command out before checking it. After one decline, Codex ends the rest of its turn. The test machine has no Codex rules of its own (`~/.codex/rules`), so whether those let commands through first was not tested.
- **Another way, not tested:** Codex can be given the app's own tools (`dynamicTools` on `thread/start`, experimental, needs `experimentalApi` at `initialize`), and Claude can get one through `--mcp-config`. Then a step without `commands` gets no shell at all, only a "run action" tool.

### Blobless clones

`git clone --bare --filter=blob:none` on all three hosts, then reading code the way review does.

- **It works on GitLab, GitHub and Azure DevOps.** The clone takes 3 to 5 seconds and holds no file contents.
- Fetching the PR head (GitLab and GitHub by ref, Azure DevOps by the source commit's SHA), `git diff` between base and head (with the rename), and reading a binary file all work. Git downloads only the contents it needs.
- **`git archive <commit> -- <folder>` downloads every file of that commit**, not only the folder (10 files for a 3-file folder), in one batch. It never downloads history. `git show <commit>:<file>` downloads one file.
- Each download is a network call through the user's Git login.

### Live updates in hidden tabs

A small Python server sent one event every 10 seconds over Server-Sent Events. One SharedWorker per browser held the stream and passed each event to every tab. Each tab reported how late it got the event and whether it was hidden. Two tabs each in Chrome and Edge, hidden for 6 to 11 minutes: behind another tab, minimized, or behind other apps.

- **One connection per browser**, shared by all its tabs.
- **No event was lost.** Every tab got every event sent while it was open (about 65 each).
- **Delay:** at most 0.4 seconds, mostly a few milliseconds. After more than 5 minutes hidden, when Chrome starts slowing hidden tabs, it was still under 30 ms.
- **Notifications** from a hidden tab showed in both browsers. A new notification with the same `tag` replaces the old one; Edge then only updated it quietly in the Windows notification center, without a popup. Use `renotify: true` when a replaced notification must pop up again.
- Firefox was not tested (not installed on the test machine).

### Run on 2026-12-12, after the architecture review

Claude Code 2.1.346 on `haiku`, Codex CLI 0.172.0 on its default model, Windows 11 with the Codex sandbox not set up.

**The user's own CLAUDE.md under `--safe-mode`.** Asked to quote a rule from `~/.claude/CLAUDE.md`, Claude did it word for word without safe mode and answered "NONE" with it. **Safe mode drops the user's own CLAUDE.md too**, so our code hands it to the agent with the project's rules.

**A fixed-form answer at the end of a turn.**

| | Claude Code | Codex |
|---|---|---|
| How | `--json-schema '<schema>'` (print mode, also with `--input-format stream-json`) | `outputSchema` on `turn/start`, for that turn |
| Where the answer comes | `structured_output` in the `result` event, the same JSON as `result` | the last `agentMessage` of the turn is the JSON |
| With tools | read the file with Read, then answered in the schema | ran a command first, then answered in the schema |
| Several turns | the schema held on every turn of one running conversation (`needs_you` with a question, then `done`) | set again on each `turn/start` |
| Schema rules | accepted a schema with optional fields | **strict only**: refused the turn with `invalid_json_schema` unless every field is in `required`; an optional field must allow `null` |

One strict schema works for both.

**Codex reading code under limits.** Codex reads files with shell commands (`powershell.exe -Command 'Get-Content -LiteralPath calc.py'`), it has no separate read tool. Tried on one turn, declining every approval:

| Approval policy, sandbox | What happened |
|---|---|
| `untrusted`, read-only | asked to run `Get-Content`; declined; ended with `needs_you` asking to paste the file |
| `on-request`, read-only | the same |
| `on-request`, workspace-write | the same |
| `never`, read-only | no question; the command was blocked by the environment; ended asking to provide the file |

With the Codex sandbox not set up on Windows, **every command asks first, reading included**; without asking, nothing runs. With the sandbox set up, reading inside it should run without asking: not tested, because setting it up changes the user's machine.

### The chat in machine mode, run on 2026-12-31

Can a chat on our page behave like the user's own Claude Code or Codex? Claude Code 2.1.358 (`claude -p --input-format stream-json --output-format stream-json --verbose`, one long-running process, messages in on stdin) and Codex CLI 0.172.0 (`codex app-server`, `experimentalApi: true` at `initialize`). Two throwaway git projects, each with its own CLAUDE.md and AGENTS.md; the first also had a custom command and a skill.

| | Claude Code | Codex |
|---|---|---|
| List of commands and skills for the `/` menu | the `initialize` control request answers with every command and skill (name, description, argument hint, source), the models, agents and output styles; the `init` event lists `slash_commands`, `skills`, `plugins`, `mcp_servers`, `tools` and `terminal_slash_commands` (the ones only the terminal screen has: `doctor`, `color`, `focus`, `reload-plugins`) | `skills/list` gives the skills of the user and of the repository (name, description, path, scope) |
| Custom commands and skills | `/ping` and `/hello` sent as plain messages both worked | `$hello` as text worked, and so did a `skill` input item |
| Built-in commands as plain messages | work: `/context`, `/cost`, `/usage`, `/model` (shows the list; changing it is `set_model`), `/mcp` (a short summary), `/compact`, `/clear` (a `conversation_reset` event). Answer "isn't available in this environment": `/help`, `/status`, `/memory` | **not run: the model only pretends** ("/compact" got the answer "Compacted." and nothing happened). Built-in commands are separate requests: `thread/compact/start`, `review/start`, `thread/shellCommand`, `thread/fork`, `thread/revert`, `model/list` |
| Plugins, hooks, MCP servers, the user's CLAUDE.md | all load without `--safe-mode` (the user's 11 MCP servers, plugins, a `SessionStart` hook) | the user's skills and plugins load |
| The project's rules file | loads, **but not in a folder under the system temp folder**: Claude skips CLAUDE.md there (a test fixture must live in a normal folder) | AGENTS.md of the working folder loads |
| A second project | `--add-dir`: read and write work; its CLAUDE.md loads only with the environment variable `CLAUDE_CODE_ADDITIONAL_DIRECTORIES_CLAUDE_MD=1` | `runtimeWorkspaceRoots` on `turn/start`: read and write work (with approval); **its AGENTS.md does not load**, so our code hands it over (`additionalContext`, see below) |
| Permission questions | reach us only with `--permission-prompt-tool stdio`; without it, a write that needs a question is refused (`permission_denied`). A question is a `can_use_tool` control request with the tool, its input, a description and `permission_suggestions` (the terminal's "don't ask again" choices: add a rule, switch to `acceptEdits`). Allow and deny both work | `item/commandExecution/requestApproval` and `item/fileChange/requestApproval` with the command, its folder and the AI's reason; `accept`, `acceptForSession` and `decline` work. Without the Windows sandbox, writing inside the project asked too |
| The agent asks the user a question | `AskUserQuestion` arrives as a `can_use_tool` request; the answers go back in `updatedInput.answers` | `item/tool/requestUserInput` (questions with options and "other"); the answers go back by question ID |
| Plan mode | `set_permission_mode` to `plan` while running; the plan arrives as an `ExitPlanMode` permission request with the plan text and the plan file's path; approving it switches the mode back | a `collaborationMode` of `plan` on `turn/start` (`collaborationMode/list` gives Plan and Default); the plan arrives as a `plan` item |
| To-do list | Claude Code now uses `TaskCreate` and `TaskUpdate` (no `TodoWrite`); the page draws the list from those tool calls | `turn/plan/updated` exists; the model did not use it in this test |
| Subagents | the `Agent` tool; the subagent runs in the background: `task_started`, `task_progress`, `task_updated`, `task_notification` and `background_tasks_changed`; its tool calls carry `parent_tool_use_id`. The main turn's `result` can come before a background subagent ends | `subAgentActivity` items (started, completed) and `collabAgentToolCall`; a subagent has its own thread ID, and its approval questions carry that ID |
| Worktrees | `-w <name>` at start and the agent's own `EnterWorktree` tool both work: `<project>/.claude/worktrees/<name>`, branch `worktree-<name>` | the CLI has `--worktree` (`~/.codex/worktrees/<4 hex>/<repo>`, detached HEAD), but **`app-server` has no worktree request**: our code creates it the same way and starts the thread in it |
| `@file` | `@file-a.txt` in the text is read by Claude itself | `fuzzyFileSearch` over several roots gives the matches for our own picker; the chosen file goes in as a `mention` item |
| Stop (Esc) | the `interrupt` control request: the running command ends and the turn ends with `error_during_execution` | `turn/interrupt`: the turn ends as `interrupted` |
| Change the model while running | the `set_model` control request | `model` on the next `turn/start` |
| Resume in a new process | `--resume <session id>` remembered the earlier turn | `thread/resume` worked, but only after the old process tree was gone: killing only the `codex` process left a child that still held the thread ("already has an active writer"). Stop must always end the whole tree |
| Usage | `result` has usage and cost; `rate_limit_event` | `thread/tokenUsage/updated` |

Conclusions for the design:

- **No `--safe-mode` in the chat.** Everything the user has loads, as in their own terminal. A chat costs what their own chat costs.
- **Claude always starts with `--permission-prompt-tool stdio`**, or no question ever reaches the page.
- **The `/` menu is ours**, filled from Claude's `initialize` and Codex's `skills/list`. For Claude a command goes as text, except those it says are terminal-only, which become our own buttons. For Codex the connector maps a built-in command to its request; a command it has no request for is refused on the page and never sent to the model.
- **Our code hands the agent the rules of every extra project** (Claude: the environment variable; Codex: the instructions).
- **The connector events need more kinds** than message, tool, approval, subagent, usage and done: a question for the user, the plan to approve, the to-do list, a mode change, a compaction, a reset, a worktree entered, and a background subagent still running.

### The chat through wfm's own engine, run on 2027-01-01

One chat with each AI on a small project, through the engine the page uses. Claude Code with Haiku 5.5 and Codex with GPT-6-Luna, both on low effort.

| | Claude Code | Codex |
|---|---|---|
| Edits | `tool_use_result.structuredPatch` has the real line numbers, also for a new file | the same as a diff text; a new file comes as `@@ -0,0 +1,2 @@` too |
| Exit code | only in the text of a failed command (`Exit code 128`); none when it worked | `exitCode`. PowerShell answers 1 when git itself ended with 128 |
| To-do list | `Task #1 created successfully: ...` gives the number; updates use it | this model says it has no such tool, so there is no list |
| Helper | its report can come as a turn of its own after the answer, also after the user's next message | its report is part of the same answer |
| Context used | `modelUsage.<model>.contextWindow` | `modelContextWindow` |
| Stop | took 0.1 s, the program stays. The stopped command gets a result with a note Claude wrote for itself, so wfm drops it | took 0.1 s, the program stays. **The command it was running goes on**, so wfm ends it |
| Message while it works | read after the running command | read after the running command (`turn/steer`) |
| Left running | its background command shows and can be stopped | this model used `Start-Process`, which Codex doesn't list, so the page can't show it. It ended with the chat |
| Resume in a new process | works | works; without `excludeTurns: true` Codex sends a deprecation notice |

### The chat's controls, run on 2027-01-01

Through the engine the page uses: Claude Code 2.1.358 with Haiku 5.5 and Codex CLI 0.172.0 with GPT-5.6-Luna, both on low effort, 56 messages in all, on two small projects with their own rules files.

| | Claude Code | Codex |
|---|---|---|
| Plan mode | keep planning, then approve: works. The request says `auto_mode_offered` when auto mode is possible. The mode after the plan must be named in the answer (`updatedPermissions`, `setMode`): without it Claude goes back to the mode before the plan, which may be auto | keep planning, then "Implement the plan.": works |
| Mode | `set_permission_mode`; an unknown mode is refused (`invalid_mode`) and the chat goes on | with the next message |
| Effort | `apply_flag_settings {"effortLevel": ...}` changes it in the running program | with the next message |
| Commands | `initialize` lists them; names that start with `_` are internal; `commands_changed` sends a new list | `/compact` and `/review` work as requests on the same conversation. The review's text comes as a normal message too. Without the Windows sandbox set up, both reviews we let finish said that commands were blocked and looked at nothing |
| Turn IDs | | a review works in a turn inside its own turn. `turn/started` names only the inner one, and `turn/interrupt` takes only that one ("expected active turn id ... but found ..."); `turn/completed` names the outer one |
| Another set of folders | `--resume` with other `--add-dir` and another first folder: the conversation goes on, and the rules of both projects are known | `thread/resume` with other `runtimeWorkspaceRoots` and another `cwd`: the conversation goes on, but **`developerInstructions` have no effect there**. `additionalContext` (`application`) on `turn/start` works, also after `/compact` |
| Left running | | a command that outlives its tool call is listed; Stop ends only the current command and keeps the older one; `/stop` ends it |
| Helper | Stop while only a helper works ends it, but Claude then starts a turn of its own to say so; wfm ends that one too | this model tells about a helper only with `collabAgentToolCall` (`spawnAgent`) and the turns of the helper's own thread, without `subAgentActivity`. The helper's permission questions come to the same page |
| Stop in the wait after an answer | works, the program stays | works, the program stays |
| Stop right after sending | works | **refused with "no active turn to interrupt" until `turn/started` has come**, even though `turn/start` was answered already |
| Handover | the other AI knew what was asked before, and who answered | the same; back in its old conversation it knew what it had missed |
| wfm stopped while the AI works | the unread message is sent again after Continue | the same |

- **Codex with its Windows sandbox on** (`[windows] sandbox = "mxc"` in Codex's `config.toml`; no administrator needed), 7 more messages: `/review` reads the changes without asking and found the planted bug; Stop during a review took 0.2 s and kept the program; a command left running was listed, and `/stop` ended it. In a project Codex hasn't been told to trust, it starts read-only and asks before writing, also inside the project; in a trusted one it starts with `workspaceWrite` and wrote into both projects of the chat without asking.
- **Codex's "don't ask again" for an MCP tool** is the key `persist` with `session` or `always` in the answer's `_meta`. `session` tested with a small MCP server of our own: after it Codex didn't ask for that tool again. `always` is offered too, but wasn't tried: it changes the user's own Codex settings.
- A repository's skill (`$name`) and a file picked with `@` from the second project both work in Codex.

### Worktrees, run on 2027-01-01

Claude Code 2.1.358 with Haiku 5.5, Codex CLI 0.172.0 with GPT-5.6-Luna, git 2.56.1, on Windows.

- **`claude -p --worktree <name>` with no message and a closed input** makes the worktree and its branch in 4 to 5 seconds and ends with exit code 0, without sending anything to the AI. It copies the files of `.worktreeinclude`, runs the `SessionStart` hooks, and leaves the uncommitted changes behind. In a repository with a remote it started from `origin/main`, not from the current branch.
- It refuses a repository without a commit ("Failed to resolve base branch") and a folder that isn't a repository, both with exit code 1.
- **The worktree stays locked** after Claude has ended, so removing it takes `git worktree remove --force --force`. A folder link (junction) inside was removed without touching what it points to.
- The main folder's `git status` shows `.claude/` as untracked.
- `EnterWorktree` answers with `worktreePath` and `worktreeBranch`, `ExitWorktree` with `action`, `originalCwd` and `worktreePath`. `--resume` works from the main folder and from inside the entered worktree; both times the chat goes on in the worktree.
- `/diff` isn't available in Claude's machine mode, so wfm shows its own.
- `codex exec --worktree` makes `~/.codex/worktrees/<4 hex>/<repo>` with a detached HEAD at the current commit. In machine mode, a thread in our own worktree under `wt/` worked: it asked before its first edit, and changed only the worktree.
- Through wfm's page: one chat in two projects with Claude, one project with Codex; the files landed in the worktrees, the panel showed them, and closing with Remove took folders and branches away.
- **Two programs started at the same moment sometimes wait 5 seconds** on the test machine, git and Python alike; the cause is unknown. wfm reads the folders of a chat one after another.

## 9. Still open

- macOS and Linux: process groups instead of job objects, and the same tests in general.
- `codex queue` with the interactive Codex terminal app, and getting the chat's session ID through a Codex hook.
- Git LFS files on each host.
- Live updates in hidden tabs in Firefox.
- Whether the user's own Codex rules (`~/.codex/rules`) let a command run before our approval handling sees it.
- Codex's and Claude's own tools for the app (`dynamicTools`, `--mcp-config`) as a way to run actions without a shell.
- With the Codex sandbox set up on Windows: does reading run without asking under `on-request` and the read-only sandbox, and how does `wfm action run` reach the app from inside the sandbox (`05-config-and-extensions.md`, `uses`).
- A Claude step with `edit` but without `commands`: `--restricted` with `--permission-prompt-tool stdio` (`05-config-and-extensions.md`, `uses`).

## The AI connector, live

Run on 2027-01-01 through the real connector code: Claude Code 2.1.358 on `haiku`, Codex CLI 0.172.0 on its default model with low effort, Windows 11 with the Codex sandbox not set up.

- **Works on both:** a plain answer, allow and deny, the AI's own question, a plan to approve, Stop in the middle of a command (the command ends too) and Continue (the AI knows what was interrupted), a subagent, auto mode, a model that doesn't exist, and the list of models with their efforts (1 to 3 seconds, no model turn).
- **Codex lists only `accept`, a rule and `cancel` for a command**, but takes `decline` too. `cancel` ends its whole turn; after `decline` it goes on. wfm always sends `decline`.
- **Codex asks the user in two ways:** the request `item/tool/requestUserInput`, or `questions` on its last message (`delivery: "async"`), after which the turn ends and the next message is the answer. The same prompt gave both.
- **Claude takes a bare reason for a deny as an error of the tool.** The text must say that the user said no.
- **Claude's effort can change in the same conversation** with a new process: `--resume` with another `--effort` remembers what was said.
- **An approved plan is not a permission:** after it both AIs still ask for each change, as their own settings say.
- Messages not seen before: Claude `system/thinking_tokens` and `system/commands_changed`; Codex `turn/moderationMetadata`, `thread/goal/cleared`. They hold nothing for the page.
- **Codex says "no rollout found"** when the conversation to resume is gone. Any other refusal (a broken config, for example) says nothing about the conversation, so wfm keeps it.
- **Notifications:** a real Windows popup appears for a real task, and a click on it brings the browser to the front and opens the task's page, also from another page.
- **Stop on macOS and Linux:** by its source, Codex gives each command a session of its own, so ending its process group isn't enough; wfm also ends the groups of everything below it. Checked with the fake AI only. When the AI or wfm itself crashes there, a command it started can go on; on Windows the job object ends it.
- Not tested live: a used-up plan, an expired login, a Codex question about an MCP tool, macOS and Linux.
