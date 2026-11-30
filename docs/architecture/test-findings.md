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

**For the design:** Finish handback is per AI connector. Claude: the chat runs `wfm wait` in the background. Codex: the app queues the comments into the chat's session with `codex queue`. The foreground wait stays as a fallback for any AI that can run a shell.

## 5. Task worktrees

- `git worktree add` in a folder outside the repository works. Changes there do not show up in the project folder.
- Git refuses to check out the same branch in two worktrees, which is what we want.
- **Long paths:** a 277-character path failed with "Filename too long" until Git got `-c core.longpaths=true`. Passing it per command works without changing the user's Git config. Python opened the long path fine. Keep the worktree folder short (short task IDs, short base path).
- **A file held open** (by an editor, a build or an agent) breaks `git worktree remove --force` halfway: Git forgets the worktree and deletes most files, but the folder with the open file stays, and a retry says "not a working tree". Our code must finish the cleanup itself, say which file is in use, and let the user retry. The task branch stays and must be deleted separately.
- Claude and Codex both have their own `--worktree` options. We do not use them, so worktrees behave the same with every AI.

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

## 8. Still open

- macOS and Linux: process groups instead of job objects, and the same tests in general.
- `codex queue` with the interactive Codex terminal app, and getting the chat's session ID through a Codex hook.
- Git LFS files on each host.
