# 5. Config and extensions

Part of the architecture (step 1 of the roadmap in `../vision.md`). Agreed with the project owner on 2026-12-03. Builds on `01-core-model.md` to `04-page.md`. The layers (built-in → user → local; a project layer is kept free for later) are in `01-core-model.md`.

**Local only (decided on 2026-12-09).** wfm keeps nothing in the repository. Every setting, workflow, action and note is the user's own, on their computer. Sharing happens through extensions (a zip or a pip package). The layer design stays, so a shared project (team) layer can be added later without changing how things are found and combined.

## Files

- **JSON.** Python 3.10 reads and writes it without packages; the Settings page writes the files. TOML cannot be read by Python 3.10 and cannot be written without a package; YAML needs a package.
- JSON has no comments: keys starting with `_` are notes the app ignores (`"_about": "..."`), as in the old tool.
- **One file per item**, in every layer:

```
settings.json            plain settings (port, theme, notifications, ...)
workflows/fix-bug.json   one workflow
actions/tests.json       one action
```

  One item is one file, so it is easy to put into an extension, or into a shared layer if one comes later.

| Approach | Trade-off | Decision |
|---|---|---|
| JSON, one file per item | built into Python; one item is easy to move or pack | **chosen** |
| TOML | comments, nicer to write by hand, but not in Python 3.10 and never writable without a package | rejected |
| YAML | comments, but needs a package | rejected |
| One big file per layer | one place to look, but moving one workflow means splitting a file | rejected |

## How layers combine

Read from the top layer down; the first layer that says something wins.

- **Settings: key by key**, as in VS Code. A layer changes only what it mentions:

```
built-in:  port 7300,  theme dark,   notifications all
user:                  theme light
local:                               notifications none
result:    port 7300,  theme light,  notifications none
```

- **Named items** (workflows, actions, blocks, prompts, packages) are **replaced whole, by name**; two halves are never mixed, because the result could not be predicted. This is for extension authors (a package may replace a `wfm.` block). **The Settings page never makes a replacing copy:** Make a copy gives a new workflow with its own name, and the original stays as it is.
- **Turning off a built-in item**: `"enabled": false` in a higher layer.

## The Settings page

The user changes a setting; they never have to think about layers.

- **Every setting lives in exactly one place.** The groups on the left are in two sections:
  - **All projects**: General, Notifications, AI, Tools, Workflows, Actions, Extensions, saved in the user layer,
  - **Projects**: the user's project list with Add project and Remove, and under each project its own pages: Project, Git and hosts, Workflows, Actions, Extensions, saved in that project's local layer (decided on 2026-12-31: there is no current project any more, so each project has its own place).
- **Each page shows only its own section's items.** All projects › Workflows lists the user's workflows for every project and the built-in ones; a project's Workflows lists only the ones for that project. A task can follow both. Actions and extensions work the same way. **New workflow**, **New action** and **Add extension** save where the page is, so they never ask.
- **A few settings may differ for one project** (for example the AI, the permission mode or notifications). In the project's section the choice reads "Same as all projects (Auto)"; picking another value applies to that project only, picking "Same as all projects" goes back. When a task's projects disagree, its first project's value wins (`01-core-model.md`).
- **All projects › Workflows** has two small headings, Yours and Built-in (no tags on the rows). Only the user's own can be edited; a built-in one can be copied or turned off.
- **Workflows and actions that came with an extension** sit with the user's own, on the page of the section the extension was added in; they show no label of where they came from. They stay linked to the extension: they update with it and go away when it is removed. They can be copied or turned off, not edited; a copy is the user's own.
- **Actions** are listed in Settings like workflows (title, command, the `...` menu) and run from the Actions panel. The panel keeps **New action** and Edit as a shortcut; a new action made there is saved for the project it runs in. **Memory notes** have no group in Settings: they are added and changed in their panel.
- The look: `../ui/pages/settings.html`, one state per group; the list of pages and states is in `../ui/README.md`.

| Approach | Trade-off | Decision |
|---|---|---|
| Two sections, All projects and Projects (one place per project); every setting in one place | nothing to learn; the words say where a setting applies | **chosen** |
| A switch for who a change is for, with "from:" on every setting (VS Code) | every setting can be set in every layer, but the user has to understand layers | rejected: confusing |

## Trust

Opening someone else's repository must not run their code. Nothing of wfm's comes from a repository, but the repository can still run code through the AI: in background mode Claude skips its own "do you trust this folder?" question and runs the repository's `.claude/settings.json` hooks (`test-findings.md` section 1). So trust is asked at two moments:

- **When a project is added**, its setup page asks for trust (`06-modules-and-folders.md`, "Setup"). It warns plainly that the project's own files, such as the AI's project settings and hooks and the scripts actions run, can run commands on this machine, and that the chat loads them as the user's own chat does.
  - **Trust**: the project is added and everything works.
  - **Not now**: the project is not added; nothing runs. The user goes back where they were; on the very first project the setup page says the project was not added.
  - **What trust turns on** (decided on 2026-12-12, updated on 2026-12-31): before the user trusts a project, nothing of it runs or gets prepared: no chat can pick it, no agent starts in it, no action is made from its scripts, and no action runs. After Trust, all of these can. **The chat then loads the repository's own AI settings and hooks**, as the user's own chat does (Claude in machine mode skips its own trust question, so this one is the guard). The app's own jobs and workflow steps still run Claude with `--safe-mode`. Codex keeps a project's own config and hooks off until the user trusts it in Codex's own config (`02-agents-and-actions.md`).
  - **The answer is the project list itself**: only a trusted folder is saved in `~/.wfm/data/projects.json`, never anything in the repository, so a repository cannot trust itself. Before Trust the folder is only kept in memory.
- **When an extension is added**: Add shows what the package holds and says plainly that it runs code on this machine (`06-modules-and-folders.md`, "Adding, turning off, removing, updating"). Nothing in a package runs before that. It is added where the page is: All projects › Extensions or a project's Extensions; both stay on the user's computer.
- **Setup and both questions can't be replaced** by an extension, so no package can fake them.

| Approach | Trade-off | Decision |
|---|---|---|
| Ask once when a project is added, and when an extension is added | two clear moments; covers the AI's own folder trust that background mode skips | **chosen** |
| Ask only when an extension is added | one question less, but a repository's AI hooks could run without anyone asking | rejected |
| A restricted mode: the project opens, its AI settings stay off | opens at once, but some things quietly work differently | rejected |

## Extensions

How someone adds their own things to wfm, and what they may change.

- **Two sizes:**
  - **Single files** for small things: one workflow, one action, one prompt, one replaced block. Dropped into a layer's folder, they work.
  - **A package** for bigger things: modules, panels, services, connectors, blocks, shells, a theme, or a kit of workflows and actions a team shares. A folder (or a zip of it) with an `extension.json` (name, version, which wfm versions it works with), shared and added as one piece. The folders inside say what it holds. A paid `wfm-pro` is a package too (vision section 13). The full package shape, names, adding and removing: `06-modules-and-folders.md`.

```
acme-kit/
  extension.json                       name, version, works with wfm 1.x
  actions/deploy.json                  acme-kit.actions.deploy
  blocks/wfm.shells.default.topbar.html   replaces the built-in top bar
  theme/colors.css
```

- **Fixed places.** Every layer has one folder (`01-core-model.md`), and inside it the same subfolders, so a new layer needs no new rules:

```
settings.json
workflows/      one file per workflow
actions/        one file per action
prompts/        one file per prompt or writing style
blocks/         replaced or extra blocks
extensions/     packages, one folder each
```

  A file in the wrong place is reported by the health check, never ignored silently.
- **Packages installed with pip** are found through Python's entry points (`importlib.metadata`, in the standard library), the way pytest finds its plugins.
- **Everything is found by name, and the higher layer wins**, for single files and packages alike. A name is owner . kind . item, taken from the folders (`06-modules-and-folders.md`, "Names").
- **Everything may be replaced by name**, built-in workflows and `wfm.` blocks included, **except the setup page and the trust question when adding an extension**: otherwise a package could fake the question that protects the user.
- The contract has a version, the extension check and the extension guide (vision section 7). Stable blocks carry their own versions (`04-page.md`).

| Approach | Trade-off | Decision |
|---|---|---|
| Single files plus packages | small things stay one file; bigger things travel as one piece | **chosen** |
| Single files only | simplest, but a module or a team's kit cannot be shared as one thing | rejected |
| Packages only | one shape for everything, but a manifest for every small action | rejected |

## Workflows

One file per workflow, for example `workflows/fix-bug.json`:

```json
{
  "title": "Fix a bug",
  "about": "A bug with known steps to reproduce it.",
  "steps": [
    { "id": "fix", "run": "wfm.modules.agent", "name": "Fix", "level": "strong",
      "instructions": "Find the root cause before you change anything, then fix it.",
      "uses": ["edit", "actions.tests"] },
    { "id": "tests", "run": "wfm.modules.agent", "name": "Run tests", "level": "fast",
      "instructions": "Run the tests with the Importer filter. If any fail, say which ones and why.",
      "uses": ["actions.tests"], "backTo": "fix" },
    { "id": "diff", "run": "wfm.modules.diff", "backTo": "fix" }
  ]
}
```

**Seven kinds of step, for now.** On the page each is one choice in "Kind":

| Kind | Module | What it does |
|---|---|---|
| Custom | `wfm.modules.agent` | an agent does what the step's instructions say: fix, build, plan, run the tests, check, or just talk |
| Questions | `wfm.modules.questions` | an AI job (`balanced` by default) reads the related code first and asks only what the project can't answer and what would change what gets built, the why included (the instructions say what to ask about); the user answers or skips; the answers go to the next steps |
| Spec | `wfm.modules.spec` | the user writes a spec together with the AI |
| Explain | `wfm.modules.explain` | the AI explains a hard part of the project |
| Diff | `wfm.modules.diff` | the user reads the changes and comments |
| Try it yourself | `wfm.modules.try` | a fast AI job writes what to try from the changes and picks the action that starts it; the user checks by hand: Done or Still broken |
| Review | `wfm.modules.review` | the user reviews a merge request; a workflow of its own |

Any custom step can also ask the user to do something by hand, or ask questions, at any time, with no setting (`06-modules-and-folders.md`). Actions are not steps for now. A custom step runs them (`"uses": ["actions.tests"]`) and, when they fail, sends the work back like any other check. Actions as steps may come later.

**Built-in workflows** (decided on 2026-12-12). Fix a bug and New feature copy two proven AI-chat skills, superpowers' systematic-debugging and brainstorming, with the step kinds above:

| Workflow | Steps |
|---|---|
| Fix a bug (`wfm.workflows.fix-bug`) | **Fix** (custom, `strong`), with systematic-debugging's phases as its instructions: find the root cause before any fix (read the errors, reproduce, check recent changes, trace where the bad value comes from), compare with similar code that works, test one idea at a time with the smallest change, write a failing test first when the project has tests, make one fix and run the tests. It can't reproduce the bug: *needs you* for the steps. Three fixes failed: it stops with *needs you*, because the design itself may be wrong. One step, not one per phase: the phases need the same context. → **Try it yourself** → **Diff** |
| New feature (`wfm.workflows.new-feature`) | **Questions** (`balanced`), as brainstorming asks: the why, goals and non-goals, only what changes what gets built, nothing when the request is already clear → **Spec** (`strong`): first two or three ways to build it, with trade-offs and a recommendation, for the user to pick; then the design (the why, goals, non-goals, constraints, the approaches, what the user decided, what is left to the builder); a fresh agent reads it as the builder would and its questions come back once; the user approves → **Implement** (custom, `strong`): plans for itself first, then builds what the spec says → **Diff** |
| Small tweak (`wfm.workflows.small-tweak`) | **Implement** (custom, `balanced`) → **Diff** |
| Review a merge request (`wfm.workflows.review`) | **Review** |
| Look at my changes (`wfm.workflows.my-changes`) | **Diff** of the project folder's uncommitted changes (the old tool's local review) |
| Chat (`wfm.workflows.chat`) | the chat: one custom step with everything the user's own AI has, which ends when the user closes it (`06-modules-and-folders.md`, "The Auto chat"); what Home starts, not in the workflow list |

- **`about`**: one line; the chat reads it to pick the workflow that fits when the user asks for one (with workflows, later).
- **`run`**: the module the step runs, always by its full name (`wfm.modules.diff`; `06-modules-and-folders.md`, "Names").
- **`with`**: the module's options (`06-modules-and-folders.md`), for example `{ "endsWhen": "user" }` for a chat that ends when the user closes it.
- **`id`** is only a label inside the file, used to jump back. One workflow may use the same module twice.
- **`name`**: what the page calls the step. A custom step must have one ("Fix", "Run tests"); the other steps are called by their kind unless named.
- **`instructions`**: on the page "Instructions for the AI", and its start shows in the step's row.
  - **On a custom step it is the step's job** and must be filled: "Find the root cause before you change anything, then fix it", "Run the tests with the Importer filter", "Only look for security problems and list them" (with Change files off, that is a security check).
  - **On Questions, Spec, Explain, Try it yourself and Review it is optional**, extra words added to the step's own job, for example "Focus on security" on Review. The step's own prompt stays wfm's and keeps getting its updates.
  - Diff has none: the user does the work there. On Try it yourself it steers the list ("always test on the Development build"), on Questions what to ask about ("ask what the player sees and what can be turned off").
  - wfm always adds the task, the spec and plan if earlier steps made them, the changes so far, the safety rules for untrusted text, and how to use `wfm`; instructions can't remove them.
  - A workflow never replaces a step's whole prompt. That is done, for every workflow at once, with a file of the same name in a layer's `prompts/` folder (`06-modules-and-folders.md`, "Names").
- **`level`**: `fast`, `balanced` or `strong`, never a model (`02-agents-and-actions.md`).
- **`uses`**: what a custom step can use besides reading: `edit` (change files), `commands` (run any command) and actions by name (`actions.tests`). Without `uses`, nothing is taken away. It only takes powers away (`02-agents-and-actions.md`, "Permissions"):
  - **what it leaves out, the agent does not get at all** (Claude's tool list, Codex's sandbox), so nothing in a prompt or a file can talk the agent into it;
  - **what it lists still follows the user's own AI permissions**, so the agent asks on the page unless the user's settings allow it.
  - A workflow for all projects can name only actions for all projects; a project's workflow can name both.
  - agents run actions through the `wfm` command, which is a shell command. **A step without `commands` lets `wfm action run` through and nothing else.** Claude starts with `--restricted --permission-mode dontAsk` and one allow rule, `Bash(wfm action run *)`: chained commands are refused too, and the user's own allow-list is not loaded (with it, an allowed command slipped through).
    - **Codex reads files with shell commands**, so "accept only `wfm action run`" would leave it unable to read anything (`test-findings.md` section 8). Proposed, not tested yet: approval policy `on-request` with the read-only sandbox (workspace-write with `edit`), so reading runs inside the sandbox without asking, and anything that leaves the sandbox asks; our code accepts only an exact `wfm action run <name>` and declines the rest. It needs the Codex sandbox set up, so it is tested on a machine where it is.
    - **A Claude step with `edit` but without `commands`**, proposed, not tested yet: `--restricted` with our approval handling (`--permission-prompt-tool stdio`) instead of `dontAsk`. `wfm action run <name>` is allowed, other commands are refused, and each edit asks on the page unless wfm's own permission setting is "Auto".
- **`backTo`**: where the work goes when the step finds a problem: Diff with comments, Try it yourself with Still broken, a custom step that found one (failed tests, a security problem). It names an earlier custom step that can change files; without it, the nearest one. On the page every such step has the same field, "If it finds a problem, go back to", with the names of those steps (`06-modules-and-folders.md`, "Going back").
- **Workflow names follow the name rule**: built-in `wfm.workflows.fix-bug`, from a package `acme.workflows.fix-bug`, the user's own files without an owner (`workflows.fix-bug`). A file named `wfm.workflows.fix-bug.json` replaces the built-in one.

**Steps go in a straight line.** The only jump is `backTo`: go back to an earlier step. No general branches or loops. A straight line can be drawn and edited as blocks on the Settings page and read by anyone.

**Skipping a step:**

- `skip` says in plain words when a step is not needed. Before the step starts, a quick AI on the `fast` level answers yes or no from the task so far.
- When it is skipped, the page says so in one calm line with the reason and **Run it anyway**.
- Facts plain code can check are written as a rule instead, with no AI: `"skip": { "filesChanged": "<=1" }`.
- The user can always skip any step with a button.

| Approach | Trade-off | Decision |
|---|---|---|
| A straight line with "go back" (`backTo`) | easy to read and to edit as blocks | **chosen** |
| Branches and loops (a graph) | can express anything, but hard to read and to edit on a page | rejected |
| Skip conditions in plain words, checked by a quick AI, plus code rules | covers real cases; the user sees why and can undo | **chosen** |
| Code rules only | fully predictable, but only a short list of facts | rejected |

## Actions

What an action does is in `02-agents-and-actions.md`. One file per action, for example `actions/tests.json`:

```json
{
  "title": "Run tests",
  "command": {
    "windows": ["Scripts/RunTests.bat", "{filter}"],
    "other":   ["./scripts/run-tests.sh", "{filter}"]
  },
  "parameters": {
    "filter": {
      "about": "Which tests to run, for example Importer. Empty runs all.",
      "default": "",
      "allowed": "letters, digits and _ - . *"
    }
  },
  "importantLines": "Error|FAILED",
  "longRunning": false
}
```

- **`command`** is a list of words, never one string through a shell. **One command for every system** is the normal case (`python ...`, `npm test`). Only when a project's own scripts differ: `windows` and `other`.
- **Where the program is found:**
  - a name without `/` comes from the PATH (`git`, `clang-tidy`),
  - a path with `/` is relative to the project root (`Scripts/RunTests.bat`),
  - a program elsewhere on the machine is named as a tool: `{tool:pvs-studio}`. The action only names it in `"tools"` and says what it is (so it also works when it comes in an extension); each person sets its path in Settings › Tools (user layer, `"tools": { "pvs-studio": "C:/..." }`). If it is not set, the action stops with "Static analysis needs pvs-studio. Set where it is in Settings › Tools." and a button to that place.
- **Folders:** the action runs in the task's folder unless it sets `"folder"`. `{taskFolder}`, `{projectFolder}` and `{logFolder}` (where this run's log is saved) can be passed as arguments.
- **Parameters** let one action do more than one thing (only the importer tests after a change, all tests at the end). They are filled by:
  - the agent: `wfm action run tests --filter Importer`,
  - the user: the action's button opens a small form.
- **Every parameter says what it allows**: a list of values, a simple pattern, or a built-in check such as "a path inside the task folder". Anything else is refused with a clear message before anything runs. The default allows letters, digits and `_ - . / *`. The agent fills parameters, and a list of words is not enough on Windows: `.bat` files read their arguments again through `cmd`.

| Approach | Trade-off | Decision |
|---|---|---|
| A list of words with checked parameters | an agent cannot add a second command | **chosen** |
| One command string through a shell (npm scripts, VS Code tasks) | familiar, but anything an agent puts in a parameter could run | rejected |
| Full paths to outside tools in the action | simple, but wrong on every other machine once it is shared in an extension | rejected; tools are named and each person sets the path |
