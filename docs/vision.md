# Vision

Where the project is going, in full. It is the base for the architecture design (step 1 of the roadmap). It was written while the old plugin still existed. Written 2026-11-29 from a long talk with the project owner. Things marked **(proposal)** came from that talk as a suggestion and were accepted; things under **Open** are not decided yet.

## 1. What this is

Today the project is one Claude Code skill, `review`, that turns a GitLab merge request or a local diff into a guided review page. The goal is much bigger.

**The app** is called **wfm** ("works for me"; a neutral name). It is the place where a developer spends the working day in an AI-first world. Most developers today spend most of their time in an AI chat and then check what the AI did. The app makes that work easier, faster and more pleasant. It connects three things:

- **AI** (Claude Code, Codex, …) through their own CLI and the user's own login,
- **git hosts** (GitLab, Azure DevOps, GitHub, …) through their own CLI,
- **our own parts**: modules with pages, deterministic scripts and checks, project actions.

It is tool agnostic: no part may depend on one AI, one git host or one operating system.

**The center is the chat** (decided on 2026-12-31). The user talks to Claude Code or Codex on a page, and the chat behaves exactly like their own Claude Code or Codex: the same skills, commands, plugins, hooks, MCP servers, plan mode, subagents and worktrees, with nothing new to learn and nothing missing. Only the look is ours. A chat works on one or more of the user's projects at once, picked in the chat, like Devin. **Why:** in web development one task often needs changes in several repositories (one per microservice). The chat changes them together, the user reviews all the changes on one page before anything is committed, and the end opens one merge request per repository. Workflows, review and the other modules are built around the chat, and workflows come later.

**It does not rebuild the editor or the debugger.** The IDE stays as one more outside program the app can call (for example "open this file at line 42"). Whatever can be run as a command (start the application, automated tests, sanitizers) the project registers as an **action**, and workflows use it.

**Why now:** the current tool works but is one skill, has hardcoded branding (in about 390 places), starts a new server for every review, cannot run more than one thing at a time, and its architecture does not reflect this goal.

## 2. Principles

These four are fixed. They go into the README and CLAUDE.md of the new repository.

1. **Flexibility.** Any project can set up the workflow that suits it: turn modules on or off, change prompts, writing styles, output, preferences, look and language, and write its own workflows, modules, views and blocks. Some parts cannot change, and flexibility must never make the app hard to use. **The default config must already give a great result**; config only adjusts on top of good defaults. Nobody should need to read docs before the first review.
2. **Deterministic where possible.** Anything that can be deterministic must be deterministic. Assume the AI will get things wrong and give it deterministic tools and checks (example: code checks that every changed line is on the review page). Only the parts that cannot be deterministic (explanations, writing style) are left to the AI.
3. **Token efficiency.** Wasting tokens is unacceptable. Every feature is designed with this in mind.
4. **Satisfaction.** The user should love working with the app. It makes work easier, never more complicated. It should feel satisfying, even a bit addictive.

Rules that follow from them:

- **Checks are cheap, AI steps and questions are expensive.** Deterministic checks cost no tokens; add them freely. Each extra AI step, heavy action (like a full test suite after every small change) or question to the user must earn its place.
- **Nothing goes out without the user seeing it.** Nothing is posted to a git host, and nothing is written into the repository by wfm, without the user's action.
- **Nothing is hidden.** Memory notes, agent work, token use and time are visible on the page.
- **Never quietly half-working.** If something is missing (a login, the code, a tool), the user sees one clear line about it instead of an agent that wanders around.
- **Never block the user.** Write protective code and think through every possible outcome (a crash, a killed process, a lost login, a broken file, a full disk). Whatever goes wrong, the user is told what happened and can always go on: retry, skip, stop or throw away.
- **Works with every AI, not only Claude.** Every agent feature goes through the AI connector and must work with at least Claude and Codex before it counts as done. When an AI lacks something, the app falls back to another way or tells the user plainly.

## 3. Ways to run

There is always **one app**. Every entry point starts it if it is not running, or uses the one that is.

- **Terminal command:** `wfm` starts the app (or opens the running one) in the browser. Run in a project folder, it adds that folder to the user's projects if it is new (with the trust question) and opens Home with that project picked for the next chat. `wfm logs` shows the latest lines of the app's log. The app always runs in the background, never in the terminal.
- **Skills / commands inside an AI chat** (Claude Code plugin, Codex plugin): thin entry points that call the installed app and open a new session in it. They never contain the app. The app works without any of them.
- **Hosted:** today this means **one long-running app per developer**, on their machine or their own dev box. A shared team server installed once on a host is possible later, but not built now. To keep it possible, three rules hold from day one:
  - never assume the browser and the app run on the same machine,
  - login and permissions live in one replaceable layer,
  - all app data lives under one data folder, never scattered next to the user's files.

## 4. Words

Agreed terminology. Code, docs and talks use these words.

| Word | Meaning | Examples |
|---|---|---|
| **App** | the whole product | wfm |
| **Project** | one repository folder the user added to wfm; a chat or task works on one or more of them; a subfolder is a different project | `C:\Projects\MyGame` |
| **Chat** | a conversation with Claude Code or Codex on the page, behaving like the user's own; the simplest task | "why does the importer crash?" on MyGame and Tools |
| **Module** | one developer job with its own page | review, diff, explain, spec, questions, try it yourself |
| **Service** | a shared part with no job of its own, used by modules and agents | memory, config |
| **Shell** | the app's own frame around the modules | hub, the task list |
| **Session** | one run of a module on one thing | review of MR !123, my current diff |
| **Task** | one piece of work with a goal; it can go through several sessions | "fix the importer bug" → fix → try it yourself → diff |
| **Workflow** | a configurable chain of steps a task follows | questions → spec → implement → diff |
| **Step** | one stage of a workflow; it runs one module | the spec step |
| **View** | another way to show the same session | walk-through, architecture diagram |
| **Block** | one piece of a page | brief, watch-outs, code block, diagram |
| **Agent** | one running AI process doing work | a Claude Code or Codex process |
| **Connector** | the adapter to an outside CLI: **AI connector** or **host connector** | `claude`, `codex` / `glab`, `az`, `gh` |
| **Action** | a deterministic command the project registers, called by name by steps and agents | build, run app, tests, sanitizers, lint |
| **Check** | deterministic code that checks or fixes what the AI made | every changed line is on the page |
| **Entry point** | how the user starts the app | terminal command, skill, web page |
| **Profile** | the settings for one project, in layers: built-in → user → local (the user's own for this project) | |
| **Extension** | anything a user adds: workflow, view, block, module, connector, action, prompt; a team shares them as a package | |

We avoid "skill" for our own things (it is a Claude Code word) and "tool" (AI tools like Read and Grep already use it). "Skill" only means the thin entry point inside an AI chat.

## 5. Agents

- **The chat is the user's own AI, on a page** (decided on 2026-12-31). It starts the real CLI with everything the user has (no safe mode), so skills, commands, plugins, hooks, MCP servers, plan mode, subagents and worktrees work as in their terminal. It changes files itself, like Claude Code. The user picks the model and the mode as they would there. It costs what their own chat costs; wfm adds nothing on top. Details: `architecture/02-agents-and-actions.md`, "The chat".
- **An agent always runs in the background** for a task, through an AI connector (Claude, Codex, …). **The user can have several AIs on at once** (decided on 2026-12-31): one is the default, for all projects or for one project, and each chat can pick another. Models and efforts have the names the AI itself gives them; wfm has no levels of its own. A workflow step may name its AI, model and effort, or leave them empty for the user's default.
- **One agent per task, not per project.** Tasks running in parallel must not share one conversation.
- **A fresh agent for each heavy step,** handed a small file (for example the approved spec and plan) instead of a long chat history. This saves tokens, makes results steadier and lets steps use different models (cheap for routing, strong for implementing). **(proposal)**
- **Subagents:** Claude and Codex start their own; the app watches them, shows them, counts their tokens and stops them (`architecture/02-agents-and-actions.md`, "Subagents").
- **A workflow step can only take powers away.** Each step lists what its agent can use (for example: read only; or change files and run named actions). What is not listed, the agent does not get at all. What is listed still follows the user's own AI permissions, and every question shows on the page for the user to approve or deny. This must work the same with Claude, Codex and later AIs.
- **Agents use the app through our own terminal command** (`wfm …`): run actions, read and write memory, start subagents. Any AI that can run a shell can use it, and it costs almost no tokens. **No MCP server for now:** our agents are started by the app and told about the command in their instructions, so MCP would add nothing for them. It only makes sense later if the user's own plain AI chat, outside the app, should use app parts like memory. The agent-facing commands sit behind one layer, so an MCP wrapper can be added then without changes elsewhere.
- **AI work is a job.** A module's AI work is always: instructions and context in, a result file out, then our checks. **When a session starts from an AI chat** (decided on 2026-12-12), the AI work on the page (Explain it, Ask Claude on a line) runs in the app, as when it starts from Home. What goes back to the chat is the diff's comments on Finish: the chat's agent made the changes, so it fixes them, never an agent of the app. There is no second mode per module.
- **Tasks survive restarts, crashes and updates.** State is saved to files after every step. After a restart, a step that was running shows as "interrupted"; resume either continues the AI's own conversation through its CLI's resume feature (when the connector supports it, to save tokens) or runs the step again from the saved files. **Updating the app while agents work:** a new version needs the app to restart. The app never restarts by itself; the user always starts the restart. If steps are running, the button says so ("Stop 2 tasks and restart"): the running steps are interrupted and can continue after the restart.
- **Stop works everywhere.** The user can stop a whole task or one step at any moment, also when the agent is stuck: the app ends the agent process and all its subagents itself. What was done so far is kept; the user can resume or throw it away (throwing away also removes the task's worktree).
- **Health check** when the app starts and before a task begins: AI CLI installed and logged in, host CLI logged in, the agent's folder really holds the code. Problems show as one clear line with the fix (for example "Codex is not logged in, run `codex login`").
- **Agents see the project rules** from the files the project already has (CLAUDE.md, AGENTS.md, …), of every project the task works on, plus the memory notes that matter for the step. We do not invent a new rules file. Our own config only adds what is ours (for example "this step must run the `tests` action").

## 6. Parallel work on one project

Most workflow steps only read (review, explain, questions, spec; review reads from its own `git archive` copy). The chat and custom steps that change files write.

- **By default a task works in the project folders**, like an AI chat does today.
- **A worktree is optional**: a task can work in its own git worktree on its own branch. **Writing in parallel means worktrees.** **The chat makes and uses worktrees exactly the way its CLI does** (decided on 2026-12-31): Claude Code's `--worktree` and its own worktree tool, Codex's managed worktree. A task with several projects gets a worktree in each of them, on the same branch name (`architecture/03-git-and-hosts.md`, "Worktrees").
- If a chat starts writing in a folder where another chat or task is already writing, the page says so in one calm line, and nothing is blocked, as with two terminal chats in one folder. A workflow that is about to write there (later) asks first: start it in a worktree, or wait. Two tasks never write into the same folder without the user knowing.
- **The diff always shows exactly what git shows**: all uncommitted changes of the task's folder, as today. No filtering by "who changed what", so what the user sees is what a commit contains.

**How a writing task ends.** All projects the task changed are shown together on one diff page, before anything is committed. Then the end applies to every changed project at once; **open merge requests** opens one MR per changed repository, each linking to the others. In the project folder the user chooses: commit (with a suggested message the user can edit), or leave the changes uncommitted (decided on 2026-12-12). In a worktree the user chooses at the end: open an MR, keep the branch, or throw it away. The app never commits or pushes without that choice. Build and run actions execute inside the task's folder.

**Only the user's own projects.** A review is always of an MR in the repository of one of the user's projects, from its git host. The app keeps no clones of other repositories (decided on 2026-12-12).

## 7. Config, layers, sharing and trust

**Layers**, later ones win:

1. **built-in**: shipped with the app, replaced on every update, never edited by the user,
2. **user**: `~/.wfm/`, for all projects,
3. **local**: the user's own settings for one project, also under `~/.wfm/`.

**Local only (decided on 2026-12-09).** wfm keeps nothing in the repository: no folder of its own, nothing that comes in with a `git pull`. Many teams don't want a tool's folder in their repository, and on a client's repository it may not be allowed. Teams share workflows and actions as extensions (a zip or a pip package). A **project layer** (a folder in the repository, shared with the team) is kept free in the design: every layer has the same folders and the same rules, so it can be added later without changing anything else.

Our updates never touch the user's layers. Defaults and user settings never live in the same place.

**Config covers:** which modules are on, connectors and models, workflows, actions, prompts and writing styles, rules, preferences, look (colors, logo, favicon), and **language** (the UI language and the AI's writing language are separate settings). Workflows can be edited on the page with blocks, not only in files.

**What is shared:**

| Thing | Where |
|---|---|
| Project rules for the AI | the repository's own files (CLAUDE.md, AGENTS.md), which the team already shares; wfm only reads them |
| Workflows, actions, custom modules, themes | the user's own; a team shares them as an extension |
| Project settings | the user's own, for this project |
| Memory notes and the memory map | the user's own (memory is to be rethought, section 8) |
| Which AI and model | the person decides |
| UI language, look, AI writing language | the user's own |
| History: reviews, diffs, chats, drafts | private |
| Specs | drafts private; an approved spec can be saved to the repo |
| Token and time stats | private |
| Secrets | never in config; only references like "use `glab`'s login" |

**Trust.** Opening a colleague's or a client's repository must not run their code, also not through the AI (Claude's background mode runs a repository's own hooks without asking). The chat starts the AI with everything, the repository's own AI settings and hooks included, as the user's own chat does, so this question is the only guard. So wfm asks **when a project is added** (like VS Code's "Do you trust this folder?"; a chat can pick only trusted projects) and **when an extension is added**, where the user sees what it holds and that it runs code. Whether a package runs code:

| Extension | Made of | Runs code on your machine? |
|---|---|---|
| Rules, writing styles, prompts | markdown | no |
| Action definition | one command line in config | defining no, running yes |
| Workflow | a file with steps, the module or action of each step, skip conditions; also editable on the page | no |
| View | which blocks it shows, what the AI fills in (a schema), a writing style | no |
| Block | a small JS file that draws it from data, plus CSS | yes |
| Module | Python for the deterministic part, JS for its page, prompts | yes |
| Connector | Python, one file | yes |

With AI writing most code, "do you need to program?" matters little; "does it run code?" decides trust.

**Extension contract.** The extension API has a version. Within one major version we never break it; anything we plan to remove warns for a while first. The **extension check** is deterministic code that validates an extension (files, schema, API version) and says exactly what is wrong; the AI may help fix what it reports. An **extension guide** explains how to write each kind, written for agents as much as for people, and it matches the API version. It must survive updates (the user's layers keep their own copies where needed). The app ships a **create extension** workflow: describe what you want, the agent writes it, the extension check proves it fits, you see it live.

## 8. Memory

**To be rethought.** What memory is for, and whether wfm needs it at all next to CLAUDE.md, AGENTS.md and the AI's own memory, is open; it may be dropped. Until then, the ideas below stand, all local: notes are the user's own and are never shared.

- Stored per project, in the user's folder.
- **Map:** a map of the project that lets agents find what they need quickly from a local database instead of reading files. The goal is to save a lot of tokens. Like graphify, the base map is built from the files **without AI** and rebuilt when files change; AI only adds deeper links where needed. The user can see the map of the whole project (its look is open).
- **Notes:** the user can write notes (for example technical debt) and they are available everywhere. Agents get only the notes that matter for the step, not all of them.
- **The AI may write notes freely**; they are the user's own and stay on their computer.
- **Memory is never hidden.** The memory page lists every note with who wrote it (the user or the AI), when, and which tasks used it, with edit and delete right there.
- Optional, like every module and service.

## 9. Modules and shell parts

What is known now. Each module gets its own deep design right before it is built (see section 13).

### Review (exists)

- Works on GitLab, GitHub and Azure DevOps from the start.
- Many sessions in one running app: from the web page the user opens a review, a diff, another review, all without starting anything again. Starting from an AI chat stays possible.
- More views, for example a picture of the architecture and how parts talk to each other (also for diff).
- Everything the current review promises stays: every change is on the page, proven by code; binary and LFS files are never guessed about; chapters for new pushes; nothing is posted without the reviewer acting.

### Diff (exists inside review today)

- Becomes its own module.
- The user writes comments for the agent on lines and files ("fix this"), like review comments on an MR.
- **Finish** sends all comments to the agent as one fix round.
  - Started from an AI chat: the comments go back to the agent in the chat that started it.
  - Started in the app: the task's agent gets them, and the page shows the progress (details open).
- After a fix round the user can diff again, write PR notes and send the next round.

### Explain (new)

- Works like diff and review: a page with blocks and views.
- Helps the user understand a hard topic in their project (for example "how does the importer work").
- The user can ask the AI about a specific line.

### Spec (new)

- Write specifications together with the AI in the browser, seeing the document grow on the screen like co-working.
- Comment on a specific sentence to disagree or ask for a change.
- Can be a step of a bigger workflow (idea, questions, spec, plan, implementation, testing; all configurable).
- The built-in New feature workflow follows the brainstorming skill: Questions, then Spec (the ways to build it first, the user picks one, then the design, a builder check and the user's approval), Implement, Diff (`architecture/05-config-and-extensions.md`, "Built-in workflows"). The Spec page itself is designed right before it is built.

### Debug (a workflow)

- Not a module: a built-in workflow "Fix a bug": a custom step that finds the root cause first (based on the systematic-debugging skill), then fixes it; Try it yourself; Diff.

### Memory (new service)

See section 8.

### Hub (shell)

- The home page: a calm, good-looking page with one input box, like Claude Code's input. **Writing in it starts a chat** (decided on 2026-12-31). Under the box: **Projects ▾**, a list of all the user's projects with a checkbox each (the chat works on the checked ones), and the AI with its model. The projects can change between messages.
- **No project switcher.** Every tab shows the whole app: one history of chats and tasks for all projects, each with its projects as small tags.
- **Later, with workflows:** the user can also pick a workflow, and the chat can start the workflow that fits when the user asks for one. A plain chat stays the default.
- Merge requests from colleagues (for review, and comments on the user's own) appear in the side list's Merge requests group, so the user can open and review them directly. The app asks the hosts of the user's projects for them while a wfm tab is open (no webhooks on a local machine).

### Git (no page of its own)

- **Dropped: the git page.** For daily git the user keeps their own git tool, and agents use git themselves, as in a normal chat (`architecture/03-git-and-hosts.md`, "No git page").
- Plain deterministic code over the `git` command, no AI, serves the rest of the app: task worktrees, the diff and the endings of a task (commit, push, open an MR on the user's click). There are no built-in git actions and no git steps (decided on 2026-12-12).
- wfm itself never pushes, discards changes or deletes a branch without the user's click, and asks first when work would be lost. What an agent runs in its own shell follows the user's own AI permissions, as in their normal chat (decided on 2026-12-12).

### Workflows

- Different workflows for different jobs (design a new feature, small tweak, bug fix, …). The project and the user can add their own.
- A step can say **when it is skipped**, in plain words, checked by code when possible (example: skip the spec when the task touches one file). The user can always press **Skip**. There is no separate "quick path" idea.
- The workflow decides when heavy actions run (for example a fast targeted test after a change, the full suite once at the end).

### Orchestrator: the Auto lead (decided on 2026-12-12; comes with workflows)

- **Switching between tasks** is the shell's task list: the side list with Needs you, the task menu, notifications.
- **The orchestrator is the Auto chat leading a task** (a dynamic workflow): the steps are not known in advance; the lead decides the next one while the task runs. Auto either starts one fixed workflow or, when the work doesn't fit one, leads the task itself; both without asking first. It starts only from the Auto chat.
- The lead picks steps from the seven kinds and never edits code itself; our code runs each step and checks what matters. It runs on its own; the user steps in where a step waits anyway (Diff, Try, Review). Details: `architecture/06-modules-and-folders.md`, "The Auto lead".
- **Steps at the same time:** the lead may start several steps at once when they don't depend on each other, as a chat AI starts subagents. Like those subagents, they all work in the task's own folder: the AI decides what can run side by side, and wfm follows. A setting turns it off, and then the steps wait in a queue.

### Config (service)

See section 7. A very important part: it is how a project makes the app its own.

## 10. Look and feel

- **Keep today's design:** calm, focused, nothing pulling the eye, never sloppy. GitLab is the reference for a tidy developer tool; Dribbble and Behance are sources of ideas, not a style to copy.
- **Two moods:**
  - **focus screens** (reviewing code, writing a spec, reading a diff) stay quiet: nothing moves that the user did not cause,
  - **waiting and hub screens** may have some decoration, always next to real information.
- **Animation where it helps understanding** (example: the code block opening into full mode, a new step sliding in). Nothing loops or bounces for fun. Motion is off when the system asks for reduced motion.
- **Pleasant waiting comes from information:** what the agent does right now ("reading `Importer.cpp`", "running tests 34/120"), how far the step is, tokens and time so far.

## 11. Anti-goals

The app has failed, even if it technically works, when:

1. **core features break**: the core must be boring and solid,
2. **an agent cannot do its job** because it cannot see the code or cannot answer,
3. **it is overengineered**: too many tokens or too much time for a simple task, extra AI steps or heavy actions where they are not needed, too many questions,
4. **features have to be rebuilt** because the architecture was not thought through: this is why the base is designed in full depth before anything is built.

## 12. Testing

- **Quick suite:** runs every time, stays under a minute.
- **Slow tests:** git, worktrees, project copies; run before a merge.
- **Live tests:** against real hosts and tools, only on demand, never in the normal run. The owner provides a fake GitLab repository (later a fake Azure DevOps one) and tests Codex with its free version.
- Tests written while building may be temporary. When a feature is done, each test must earn its place (20/80):
  - a test **stays** if it guards a **contract** (interfaces, the extension API, file formats), a **promise** (for example "every changed line is on the page"), or a **bug we once had**,
  - a test **goes** if it repeats another test or only checks plain wiring.
- **Promises are the exception to 20/80**: the small part of the code that keeps them is tested thoroughly, otherwise principle 2 is just "trust the AI" again.

## 13. Product and install

- **Built like a product and open from the start.** The repository is public. Building as a product costs little now:
  - a neutral name, no branding in the code (any look is a theme in config),
  - English in code, logs, terminal output and docs; every text on the page comes from a language file by its key, so the page can be translated,
  - only permissive licenses for bundled parts (MIT, Apache, BSD; SIL OFL for fonts, CC BY for icons), no GPL/AGPL in the app,
  - no internal URLs or hosts in defaults.
- **Install:**
  1. main: one terminal line, as a Python command-line tool (`pipx install <package>` or `uv tool install <package>`), then `wfm` starts the app. The package is called `wfm-app` (the name `wfm` is already taken on PyPI) while the command stays `wfm`; the same on Windows, macOS and Linux,
  2. AI plugins (Claude Code, Codex): thin entry points that call the installed app,
  3. later: a downloadable installer.
- **License and money (decided on 2026-12-12).**
  - **The core is Apache-2.0** (`LICENSE`), owned by Bogdan Putintsev. Everyone may use, change and share it, also for paid work. Who shares a copy keeps the license and the `NOTICE` file (the copyright line); nobody may present a copy as the official wfm.
  - **Donations:** GitHub Sponsors on the repository, and one quiet "Support wfm" link in Settings › General, next to the app's version. Never a popup or a reminder.
  - **Paid extensions:** ordinary extension packages, in their own private repositories, sold through a shop that handles VAT (a merchant of record), under their own license. The buyer adds the zip in Settings › Extensions like any other extension.
  - **One direction only.** Paid extensions use the free core through the same extension contract as everyone else. The core never needs a paid part to work. If we cannot build a paid extension with the contract, it is not good enough for anyone.
  - **Free and paid code never share a folder or a repository**, so license, history and releases stay apart.
  - **No license keys and no locked modules.** Python can be read and changed, so a key check is easy to remove; it would only annoy honest buyers. Buyers pay to stay legal and to get updates and support.
  - **What is free stays free.** What the core does is decided before the first real release and never moved into a paid extension later.

## 14. Constraints carried over

These hold today and stay unless the architecture work gives a strong reason to change them:

- Python 3.10+ standard library only, no pip packages at runtime (keeps install to one line). The page is plain JS and CSS with no outside files at runtime (no CDN).
- Git hosts and AI tools only through their own CLI, using the user's own login. The app never reads, stores or asks for tokens.
- Content from merge requests, diffs and repositories is untrusted data in prompts: fenced and labeled, never instructions. Untrusted text is escaped before it becomes HTML.
- The local server only answers its own pages (session token and origin check on every API call).
- Windows first; child processes run without opening console windows. macOS and Linux must work too.

## 15. Approaches for the move

| Approach | Trade-off | Decision |
|---|---|---|
| **New repository, carry over the good parts** | clean structure and name from day one; costs moving and adapting code | **chosen** |
| Reshape this repository in place | keeps history; the rename alone touches almost every file, and the old structure keeps pulling the new design back | rejected |
| Start from zero | cleanest, but throws away proven parts (diff model, coverage checks, page engine, file cards, connectors) | rejected |

No migration: the current plugin keeps working from this repository until the new review module replaces it, then this plugin is deleted. Saved reviews of the old tool are not moved over, so carried-over code can be reshaped freely.

Parts worth carrying over (the architecture step maps each to the new words): the diff model, coverage and placement checks, the page engine and blocks, file cards for binary and LFS files, the theme, the safe markdown renderer, the GitLab connector, the local diff source, the project copy, the long-running AI chat process, the fixtures (`mr1`, `mr2`, `diff1`).

## 16. Roadmap

Updated on 2026-12-31. **Every step supports all connectors from the start**: Claude Code and Codex, GitLab, GitHub and Azure DevOps. There are no separate connector steps.

**The first goal is the chat** (decided on 2026-12-31): a web app where the user works with Claude Code or Codex exactly as in their own terminal, on one or more projects at once. Then the review replaces the old plugin (step 3), and the rest of the base comes after that (step 4). Each part ends with something that runs and can be tried.

0. **Project preparation.** Done: the name (wfm), the repository, the docs, the `wfm-app` name on PyPI, the license (Apache-2.0).
1. **Architecture.** Done: `docs/architecture/` (the base, agents and actions, git and hosts, the page, config and extensions, modules and folders), the results of the throwaway tests (`docs/architecture/test-findings.md`), and the look of every designed page (`docs/ui/`). The tests still open there (macOS and Linux, Git LFS on each host, Firefox, a few Codex details) run when their part is built.
2. **The chat and the base it needs.** In this order:
   1. **Skeleton.** Done on 2026-12-13: the local server with its login cookie and origin check, the `wfm` command, the page runtime (templates, behaviors, actions that can't be sent twice, and a dialog when an action fails), the page texts in a language file (English only for now), the app log (the same warning at most once a minute), the app frame, Home with an empty side list, Stop wfm, and the tests in GitHub Actions. The package folder is `src/wfm/`. Only the blocks these pages use became real page files; every other design block is converted when the page that uses it is built. Start, Settings and the tool strip are there but do nothing yet. Built for one project per tab with a project switcher; part 2 changes that.
   2. **Projects, settings and setup.** Done on 2026-12-31: the user's project list in `~/.wfm/data/projects.json` (a folder gets there only after Trust), added with `wfm` in its folder or by pasting its path on Home or in Settings, removed in Settings; every tab shows the whole app, with crumbs instead of the project switcher; the config layers (built-in, user, local; key by key; a wrong value is left out and reported); setup in five pages (trust, git host, AI, health check, look and language); Settings › General, AI, Projects, and each project's Project and Git and hosts pages; the page language (English and Czech) and the AI writing language; the health check (git, the AI and its login, each project's host CLI and login, real git access on Azure DevOps, broken settings files) with the health box on Home; and `wfm logs`. Left for later parts: the setup's Actions page and Settings › Tools, Workflows, Actions and Extensions (step 4 and 5), Home opening with the project picked (part 5).
   3. **Tasks and history.** Done on 2026-12-31: tasks saved in `~/.wfm/data/tasks/`, one history for all projects in the side list (Needs you, Running, Open, Closed), the task page with what it needs from the user, Continue, Try again, Stop, Close and Delete, the task menu in the top bar, interrupted tasks after a restart or a crash, live updates over one shared connection, the notice and the page while wfm can't be reached, browser notifications with Allow in setup and in Settings › Notifications. The AI connector plugs in as the `Runner` in `core/tasks.py`. Left for later parts: the conversation on the task page (part 5), and the other kinds of notifications, each with its feature.
   4. **AI connector.** Done on 2027-01-01: Claude Code and Codex in their machine modes behind one connector interface, both tested live; several AIs at once, with the models and efforts each AI names itself; Start on Home with one project, the AI, model and effort; on the task page permission questions, the AI's own questions, a plan to approve and the last answer as plain text; Stop ends everything the AI started, Continue goes on in the same conversation; a used-up plan pauses the task until the reset, an expired login until the user logs in; Settings › AI with a switch, login, model, effort and permission mode per AI; the health note when Codex on Windows has no sandbox. Every event is saved in the task's folder. Left for part 5: the conversation itself, replying, the `/` and `@` menus, switching mode, model or AI inside a chat (the connector can do the first two), starting in plan mode, several projects in one chat, and "Continue with Codex" after a limit. Codex's "don't ask again" for MCP tools, and one look at whether a command left running in the background (a dev server) should end with the answer. On macOS and Linux, a crash of the AI or of wfm can leave a command running. "Model for small jobs" comes with the first small job (step 4).
   5. **The chat.** Home's box with Projects ▾ and the AI and model (`wfm` in a project folder opens Home with that project picked); the chat page: messages, tool calls, subagents, the to-do list, the plan to approve, questions, the `/` menu, the `@` file picker, Esc, the mode switch, context and usage; worktrees the way each CLI makes them; when a chat that changed files is closed, the files it changed, per project. The design pages for Home and the chat were redone with the owner first. It is built in three rounds:
      1. **The conversation.** Done on 2027-01-01, tested live with both AIs: the AI's process stays open between messages; formatted messages, what the AI read, its edits as small diffs, commands with their result, helpers, the to-do list, questions and plans in place of the message box, context used; writing at any time, Stop like Esc, commands left running with their own Stop; Home opens at once with the last known models. Every chat opened since wfm started stays in memory until it is deleted.
      2. **The controls.** Done on 2027-01-01, tested live with both AIs: the `/` and `@` menus, plan mode, several projects in one chat, switching the mode, model or AI inside a chat, "Continue with Codex" after a limit, `wfm` in a project folder opening Home with that project picked, and Codex's "don't ask again" for MCP tools. Everything special about an AI moved into its own connector folder. Not tested live: "Continue with" after a real limit.
      3. **Worktrees and changes.** Done on 2027-01-01, tested live with both AIs: a chat in new worktrees, made as each AI makes its own, one per project; the Changes panel with every changed file, from the line count in the top bar or `/diff`; keeping or removing the worktrees when the chat is closed; one calm line when another chat works in the same folder.
3. **Review, then the old plugin is deleted.**
   1. **Host connector.** GitLab, GitHub and Azure DevOps through their CLIs: the login check, an MR's details, diff and comments, the side list's merge requests of all the user's projects, publishing a review.
   2. **Review a merge request**, on all three hosts, everything the old review does: the review's own copy of the code, the brief, watch-outs and the walk-through, Ask about a line, comments and drafts, publishing, chapters for new code.
   3. **Look at my changes**: the uncommitted changes of one or more project folders on one page, read with an explanation like the old local review (no comments, no host). The same diff page shows everything a chat changed, in all its projects, before it is closed. Comments for the agent come with workflows (step 5).
   4. **Delete the old plugin** once both run on real work and nothing the old tool did is missing. Known problems of the old tool (`known-problems.md`) are fixed here when they belong to the review.
4. **The rest of the base.** The git layer with the endings of a task, for all its projects at once (commit, one merge request per repository, leave the changes, keep or throw away the worktrees); actions with the Actions panel on the tool strip, the setup's Actions page (a small AI job suggests actions; it waited for the AI connector and actions), Settings › Actions and Tools, and the `wfm` command for agents; the extension contract v1 and the registry.
5. **Workflows.** The custom step and its page (Implement), with questions and "do this by hand" at any time; Questions and Try it yourself; the workflow editor and skip conditions; picking a workflow on Home, and the chat starting the workflow that fits when the user asks for one; the diff before a task ends, with comments for the agent, Finish, fix rounds and handing comments back to the AI chat that started it. Debug is a built-in workflow here (Fix, Try it yourself, Diff), not a module.
6. **Explain.**
7. **Spec.**
8. **Memory**, if it stays (section 8). Memory makes every other module cheaper, so it may move earlier once token numbers are known.
9. **The Auto lead**: dynamic workflows, steps at the same time.

Later, not planned yet: a downloadable installer, paid extensions, a team layer.

Known small problems of today's tool (listed in `docs/known-problems.md`) are fixed while moving the parts they belong to.

## 17. Open

- Which paid extensions to make, and which shop sells them.
- The Spec page in detail (its deep design, roadmap step 7).
- Memory: whether wfm needs it at all, and if so, how the map looks and how it is stored.
- A shared project (team) layer in the repository, if teams ask for more than extensions.
- A shared team server later: install service, logins, permissions.
