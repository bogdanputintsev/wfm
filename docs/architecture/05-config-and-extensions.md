# 5. Config and extensions

Part of the architecture (step 1 of the roadmap in `../vision.md`). Agreed with the project owner on 2026-12-03. Builds on `01-core-model.md` to `04-page.md`. The four layers (built-in → user → project → local, local by default) are in `01-core-model.md`.

## Files

- **JSON.** Python 3.10 reads and writes it without packages; the Settings page writes the files. TOML cannot be read by Python 3.10 and cannot be written without a package; YAML needs a package.
- JSON has no comments: keys starting with `_` are notes the app ignores (`"_about": "..."`), as in the old tool.
- **One file per item**, in every layer:

```
settings.json            plain settings (port, theme, notifications, ...)
workflows/fix-bug.json   one workflow
actions/tests.json       one action
```

  Sharing one workflow with the team is moving one file from the local layer to the project layer.

| Approach | Trade-off | Decision |
|---|---|---|
| JSON, one file per item | built into Python; easy to share one item | **chosen** |
| TOML | comments, nicer to write by hand, but not in Python 3.10 and never writable without a package | rejected |
| YAML | comments, but needs a package | rejected |
| One big file per layer | one place to look, but sharing one workflow means splitting a file | rejected |

## How layers combine

Read from the top layer down; the first layer that says something wins.

- **Settings: key by key**, as in VS Code. A layer changes only what it mentions:

```
built-in:  port 7300,  theme dark,   notifications dot
user:                  theme light
local:                               notifications dot + browser
result:    port 7300,  theme light,  notifications dot + browser
```

- **Named items** (workflows, actions, templates) are **replaced whole, by name**. A local `fix-bug` workflow replaces the project's `fix-bug` completely; two halves are never mixed, because the result could not be predicted. A step the team adds later does not reach a local copy, so the Settings page says "your copy replaces the team's" with a button to drop the copy.
- **Turning off a built-in item**: `"enabled": false` in a higher layer.

## The Settings page

The user changes a setting; they never have to think about layers.

- **Every setting lives in exactly one place.** The groups on the left are in two sections:
  - **Me**: the user's own settings for all projects (General, AI, Tools), saved in the user layer,
  - **the project's name**: the user's own settings for this project (Project, Git and hosts, Workflows, Actions, Memory, Modules), saved in the local layer. Nobody else sees them.
- **A few personal settings may differ for one project** (for example the permission mode or notifications). In the project's section the choice reads "Same as all projects (Auto)"; picking another value applies to this project only, picking "Same as all projects" goes back.
- **Sharing with the team exists only for workflows, actions and memory notes**: each item has a tag (**built-in**, **team** or **only me**) and buttons.
  - **Share with the team** moves the file to the project layer; making it private moves it back.
  - **Editing a team item** asks: "change it for the whole team" (edits the shared file, which the user commits) or "only for me" (a local copy that replaces it). The team's copy then shows greyed out, "replaced by your copy", with a button to drop the own copy.
- Plain settings are never shared from the page.
- The look: `../design/pages/settings.html`, `settings-project.html` and `settings-workflows.html`.

| Approach | Trade-off | Decision |
|---|---|---|
| Two sections, Me and the project; every setting in one place | nothing to learn; the words say whose a setting is | **chosen** |
| A switch for who a change is for, with "from:" on every setting (VS Code) | every setting can be set in every layer, but the user has to understand layers | rejected: confusing |

## Trust

Opening someone else's repository must not run their code.

- **The first time a project opens, its setup page asks for trust**, together with confirming the host (`03-git-and-hosts.md`). It warns plainly that the project's files can run commands on this machine.
  - **Trust**: the project opens and everything works, the team's shared actions and page changes included.
  - **Not now**: the project does not open; nothing runs. The user goes back to the project list.
- This question also stands in for Claude's and Codex's own "do you trust this folder?", which background mode skips (`test-findings.md` section 1).
- **The answer is saved in the local layer**, never in the repository: a repository cannot trust itself.
- **A review never uses the shared folder from the code under review.** The project layer always comes from the user's own checkout, so an MR that adds a harmful action cannot run it on the reviewer's machine.

| Approach | Trade-off | Decision |
|---|---|---|
| Ask once when the project first opens; nothing runs until trusted | one simple rule; replaces the AI's own folder trust | **chosen** |
| A restricted mode: text and workflows on, code-running shared items off | the project opens at once, but a table of what works to understand | rejected |
| Ask again whenever shared actions or page changes arrive with a pull | safer, but the user is asked often | rejected |

## Extensions

How someone adds their own things to wfm, and what they may change.

- **Two sizes:**
  - **Single files** for small things: one workflow, one action, one prompt, one replaced template. Dropped into a layer's folder, they work.
  - **A package** for bigger things: a module, a connector, a theme, or a kit of actions, templates and a theme together. A folder with an `extension.json` (name, version, which wfm versions it works with, what it holds), shared or installed as one piece. A paid `wfm-pro` is a package too (vision section 15).

```
acme-kit/
  extension.json      name, version, works with wfm 1.x
  actions/deploy.json
  templates/topbar.html
  theme/colors.css
```

- **Fixed places.** Every layer has one folder (`01-core-model.md`), and inside it the same subfolders:

```
settings.json
workflows/      one file per workflow
actions/        one file per action
prompts/        one file per prompt or writing style
templates/      replaced or extra templates
extensions/     packages, one folder each
```

  A file in the wrong place is reported by the health check, never ignored silently.
- **Packages installed with pip** are found through Python's entry points (`importlib.metadata`, in the standard library), the way pytest finds its plugins.
- **Everything is found by name, and the higher layer wins**, for single files and packages alike. Names start with their owner (`04-page.md`, "Names and versions").
- **Everything may be replaced by name**, built-in workflows and `wfm.` templates included, **except the setup and trust page**: otherwise a project could fake the question that protects the user.
- The contract has a version, the extension check and the extension guide (vision section 7). Stable templates carry their own versions (`04-page.md`).

| Approach | Trade-off | Decision |
|---|---|---|
| Single files plus packages | small things stay one file; bigger things travel as one piece | **chosen** |
| Single files only | simplest, but a module or a company kit cannot be shared as one thing | rejected |
| Packages only | one shape for everything, but a manifest for every small action | rejected |

## Workflows

One file per workflow, for example `workflows/fix-bug.json`:

```json
{
  "title": "Fix a bug",
  "about": "A bug with known steps to reproduce it.",
  "steps": [
    { "id": "questions", "module": "wfm.questions", "level": "balanced",
      "skip": "the bug report already says how to reproduce it" },
    { "id": "implement", "module": "wfm.implement", "level": "strong",
      "may": ["edit", "action:tests"] },
    { "id": "diff", "module": "wfm.diff" },
    { "id": "tests", "action": "tests", "ifFails": "implement" }
  ]
}
```

- **`about`**: one line; auto mode reads it to pick the workflow for what the user typed.
- **A step runs a `module` or an `action`** (`01-core-model.md`), always by its full name (`wfm.diff`, `greencode.diff`), so two with the same short name never mix.
- **`id`** is only a label inside the file, used to jump back. One workflow may use the same module twice.
- **`level`**: `fast`, `balanced` or `strong`, never a model (`02-agents-and-actions.md`).
- **`may`**: what the step's agent may do without asking. Reading is always allowed; a step adds `edit` and named actions. It can only limit the user's own AI settings, never go beyond them.
- **Workflow names follow the owner rule**: built-in `wfm.fix-bug`, from a package `greencode.fix-bug`, the user's or project's own files without a prefix (`fix-bug`). A file named `wfm.fix-bug.json` replaces the built-in one.

**Steps go in a straight line.** The only jump is `ifFails` on an action step: go back to an earlier step. No general branches or loops; a module's own rounds (diff fix rounds) stay inside its step. A straight line can be drawn and edited as blocks on the Settings page and read by anyone.

**Skipping a step:**

- `skip` says in plain words when a step is not needed. Before the step starts, a quick AI on the `fast` level answers yes or no from the task so far.
- When it is skipped, the page says so in one calm line with the reason and **Run it anyway**.
- Facts plain code can check are written as a rule instead, with no AI: `"skip": { "filesChanged": "<=1" }`.
- The user can always skip any step with a button.

| Approach | Trade-off | Decision |
|---|---|---|
| A straight line with "if it fails, go back" | easy to read and to edit as blocks | **chosen** |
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
  - a program elsewhere on the machine is named as a tool: `{tool:pvs-studio}`. The shared file only names it in `"tools"` and says what it is; each person sets its path in Settings › Tools (user layer, `"tools": { "pvs-studio": "C:/..." }`). If it is not set, the action stops with "Static analysis needs pvs-studio. Set where it is in Settings › Tools." and a button to that place.
- **Folders:** the action runs in the task's folder unless it sets `"folder"`. `{taskFolder}`, `{projectFolder}` and `{logFolder}` (where this run's log is saved) can be passed as arguments.
- **Parameters** let one action do more than one thing (only the importer tests after a change, all tests at the end). They are filled by:
  - a workflow step: `{ "action": "tests", "with": { "filter": "Importer" } }`,
  - the agent: `wfm action run tests --filter Importer`,
  - the user: the action's button opens a small form.
- **Every parameter says what it allows**: a list of values, a simple pattern, or a built-in check such as "a path inside the task folder". Anything else is refused with a clear message before anything runs. The default allows letters, digits and `_ - . / *`. The agent fills parameters, and a list of words is not enough on Windows: `.bat` files read their arguments again through `cmd`.

| Approach | Trade-off | Decision |
|---|---|---|
| A list of words with checked parameters | an agent cannot add a second command | **chosen** |
| One command string through a shell (npm scripts, VS Code tasks) | familiar, but anything an agent puts in a parameter could run | rejected |
| Full paths to outside tools in the shared file | simple, but wrong on every other machine | rejected; tools are named and each person sets the path |
