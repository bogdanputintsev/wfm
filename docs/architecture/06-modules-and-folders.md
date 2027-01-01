# 6. Modules and folders

Part of the architecture (step 1 of the roadmap in `../vision.md`). Agreed with the project owner on 2026-12-06. Builds on `01-core-model.md` to `05-config-and-extensions.md`. It settles what a module, block, panel, service and package are, how they are named, found, added, removed and checked, the setup pages, the app's folders and port, and where the old tool's parts go.

## Words

| Word | What it is | Example |
|---|---|---|
| **Module** | one developer job with its own page; runs as a workflow step. Only one kind exists: ours and anyone else's are built the same way | `wfm.modules.diff` |
| **Panel** | a tool on the right strip: an icon and a panel next to the page; always there, never a step | `wfm.panels.memory` |
| **Service** | shared Python work with no page and no job of its own | `wfm.services.changes` |
| **Connector** | the adapter to one AI or one git host | `wfm.connectors.hosts.gitlab` |
| **Shell** | the frame around every page: top bar, side list, a task's overview with what waits for the user, the step page, tool strip. One for the whole app; it can be replaced as a whole or block by block | `wfm.shells.default` |
| **Block** | one piece of the page: a template plus its CSS and, if needed, its behavior. Everything on a page is a block | `wfm.blocks.code-view` |
| **Template** | only the HTML file inside a block, a file format (topic 4) | `code-view.html` |
| **Part** | a block with its data on a real page | the code view of `Importer.cpp` |
| **Section** | one entry of the left list plus its content; a module returns a list of sections | "Brief" |
| **Package** | a folder with `extension.json` that ships any of the above as one piece | `acme/` |
| **Extension** | not a kind of thing: anything the user, a project or a package adds | |

A block is to us what a component is in Vue: a `.vue` file holds `<template>`, `<style>` and `<script>`, and the template is only its HTML part. The word "block" stays because the vision uses it.

## A module

- **Built-in modules have exactly the same shape as anyone else's.** No back door: if our own review and diff can be built with the contract, so can anyone's module, and the contract is tested every day. VS Code's built-in Git and Markdown are normal extensions too.
- A module is a folder inside a package (see "Packages" for the whole tree):

```
modules/files/
  module.json      title, about, needs, options
  module.py        start, page, on_action
  blocks/          the module's own blocks (only it may use them)
  prompts/         its prompts, each replaceable by name
```

- `module.json`:

```json
{
  "title": "Project files",
  "about": "Shows every file and folder of the project.",
  "needs": ["wfm.services.git"],
  "options": {
    "compareTo": { "about": "Branch to compare with.", "default": "HEAD", "allowed": "a branch name" }
  }
}
```

  `options` use the same format as an action's `parameters` (topic 5): each says what it allows, and anything else is refused before the step starts.

### The contract: three methods and one door

```python
class Files(Module):
    def start(self, session): ...                  # the step begins: prepare, start AI jobs; returns at once
    def page(self, session): ...                   # return the page data; reads only, changes nothing
    def on_action(self, session, name, data): ...  # the user pressed a button of this module's page
```

| Method | Called | Does |
|---|---|---|
| `start` | once, when the workflow reaches the step | reads what it needs, saves it in `session.state`, starts AI jobs in the background, returns at once |
| `page` | whenever the page is drawn: open, reload, app restart, after a change | returns the page data (sections of blocks), built only from saved state |
| `on_action` | when a button on the module's own blocks is pressed | changes the state, asks for a part to be drawn again, may end the step |

Phoenix LiveView has the same three: `mount`, `render`, `handle_event`. `page` is like a web GET (only reads), `on_action` like a POST.

**The module uses the app only through `session`** (a module run is always a session, `01-core-model.md`). It never imports the app's inner code, so the inside of the app can change without breaking anyone. The `session` object is the versioned contract, like VS Code's `ExtensionContext`.

| `session.` | Gives |
|---|---|
| `task` | the task's folder, branch, project |
| `ai`, `model`, `effort`, `uses`, `with_` | the step's settings from the workflow (`with_` holds the checked options) |
| `state` | a small dict the app saves after every change; the module keeps no state files of its own |
| `ai.job(prompt, inputs)` | an AI job: prompt in, result file out, then our checks (vision: "AI work is a job") |
| `actions.run(name, **parameters)` | runs an action |
| `git`, `host`, `memory`, `config` | shortcuts to the built-in services; `memory` gives no notes when memory is off or missing, so no module needs it to run |
| `service(name)` | any other service, only if it is in the module's `needs` |
| `update(part)` | draw one part again (topic 4 live updates) |
| `ask(question)` | a question in the step, in the shell's shared request block (topic 4) |
| `done(result)` | the step is finished; the workflow goes on |
| `back(result)` | the step needs another round; the workflow goes back (see "Going back") |
| `failed(reason)` | something went wrong; the step shows Try again and Skip this step (`02-agents-and-actions.md`) |

- **The app owns processes and the server.** AI jobs and actions are run by the app, so Stop, restarts and logs work the same for every module.
- **No web routes in modules.** A button reaches a module only as `on_action(name, data)`; the cookie and origin check stays in one place.
- `session.service("x")` refuses any service that is not in `needs`, at once and with "x is not in needs". So a dependency used in code is always declared, and the registry's check is complete.

| Approach | Trade-off | Decision |
|---|---|---|
| One class, three methods, everything through `session` | one door, versioned; the app can change inside | **chosen** |
| Modules add their own web routes (Flask blueprints) | free, but every module handles security and HTTP itself | rejected |
| Hooks and events everywhere (pytest's pluggy) | very flexible, but hard to follow what runs when | rejected |
| Modules import app code directly | quick, but every inner change breaks someone | rejected |

### Agents never talk to each other directly

| Where | How agents share work |
|---|---|
| inside one step | the AI's own subagents (topic 2); the app only watches |
| between steps of a task | each step leaves its result as a file in the task folder; the next step's agent gets it as input, plus the memory notes that matter |
| between tasks | nothing, on purpose; only the project's memory notes reach across (memory is to be rethought, vision section 8) |

Live agent-to-agent messages (AutoGen's group chat) are rejected: the user cannot see them, both agents pay for every message, and stop and resume get unclear. CI pipelines and LangGraph pass files forward the same way. If Claude or Codex gets agent-to-agent talk built in, we get it like their subagents.

## The modules

| Module | Job | Needs |
|---|---|---|
| `wfm.modules.review` | review a colleague's MR (exists today) | changes, threads, host |
| `wfm.modules.diff` | show changes and collect comments for the agent | changes, threads |
| `wfm.modules.spec` | write a spec together with the AI | ai |
| `wfm.modules.agent` | the **custom step**: an agent does what the step's instructions say (fix, build, plan, run the tests, check, or just talk) | ai, actions |
| `wfm.modules.try` | "try it yourself": the user checks by hand, then Done or Still broken | ai, actions |
| `wfm.modules.questions` | the AI asks what it needs to know before the work; the user answers or skips | ai |
| `wfm.modules.explain` | explain a hard part of the project | ai |

- **Every custom step is one module, `wfm.modules.agent`**: implement, a chat, a plan, running the tests or a security check differ only in their instructions and what they can use. Its page is the conversation with the agent, what it does now and its questions. Only the end differs: in a workflow the step ends when the agent finishes and our checks pass; as a plain chat, `"with": { "endsWhen": "user" }` and it ends when the user closes it. `01-core-model.md`'s chat module is this one.
- **The chat** is such a step, started by Home's box (decided on 2026-12-31): the user's own AI with everything they have, changing files itself, at the model the user picked (`02-agents-and-actions.md`, "The chat"). It replaces the read-only Auto chat for now.
- **The Auto chat (with workflows, later)** adds to the chat one more fixed-form answer: *start a workflow* (which one, from the workflows' `about` lines, and the task in a few lines). Our code checks that the workflow exists and can run, and it **starts without asking**: the chat says in one message what it starts ("I'll run Fix a bug: fix, then you check the diff"), like the Auto lead below. The user can say "stop" or "do it differently" in the box at any time, and nothing ends without the diff. The workflow's steps are added after the chat in the same task, each at its own level, and the first one gets a summary of the chat as input.
- **The Auto lead (a dynamic workflow; roadmap step 9).** When the user asks for work that no single workflow fits (the next step depends on what an earlier one finds), the Auto chat leads the task itself, **without asking first**: it says in one message that it leads and how it starts, and goes. A question stays a chat; only a request for work starts the lead. It is the same agent as the chat, not a new one. The user can talk to it at any time to change the plan, or Stop. It never edits code itself; each turn it gives one fixed-form answer that our code checks:
  - *run steps*: one or more steps of the seven kinds (a custom step with its instructions, Questions, Spec, Explain, Diff, Try, Review), each with one line on why. Several at once run at the same time,
  - *ask the user*: a question between steps, shown as its own item on the overview ("Go further?"), or *needs you* like any custom step,
  - *done*, with a short summary.

  Our code runs the step with the normal module, exactly as in a fixed workflow, and gives the lead back only a short result ("Fix: changed 3 files, all importer tests pass"), not the step's whole conversation, which keeps the lead cheap. Steps that need the user (Diff, Try, Review) wait for the user as always; everything else runs on its own. The lead's own limits are the AI's (its plan limit, its settings); wfm adds no step count. What our code always enforces: the diff before the task ends (`01-core-model.md`), the busy-folder question before the first step that writes, and nothing leaving the machine without the user's click.
- **Steps at the same time.** Like a chat AI that starts several subagents in one turn (Claude's Agent tool, Codex's separate threads; `test-findings.md` section 1), the lead may start several steps at once when they don't depend on each other. How many is the AI's own choice, from its settings and the instructions; the user can ask for it in words. Settings › AI › "Steps at the same time": **The lead decides** (default) or **One after another**, which turns it off: the steps then wait in a queue.
  - **All of them work in the task's own folder**, writing steps too, the way a chat AI's subagents share one folder (decided on 2026-12-12). No extra worktrees and no merging: the AI decides what can run side by side, and wfm follows. The lead's instructions say to run writing steps at the same time only when they change different files.
  - On the overview they are simply several running steps one under another, each looking like any running step, with its own page, Stop and questions.
  - The diff before the task ends covers everything.
- **Debug is a workflow**, not a module: Fix a bug, a custom step "Fix" (systematic-debugging's phases) → try → diff (topic 5, "Built-in workflows").
- **Every custom step can ask the user to do something by hand, at any time** (below): try it, look at the screen, close a program, push. Try it yourself stays a step of its own for a check the workflow always wants.
- **Questions, two ways, like Try it yourself.** Any custom step can ask questions in the middle of its work (below), and a workflow can also have a **Questions** step for what should always be asked first, usually before a spec or an implementation. Its instructions say what to ask about. **It can be skipped**: Skip the questions on its page, and the next step starts without the answers; when the task is already clear, the job asks nothing and the step ends by itself. The answers go to the next steps as input, like a spec.
- **The user can ask about a question before answering**, in both places: the box at the bottom (Implement's, and the same box on the Questions page). Claude answers there, and the questions stay open with what was already picked. For a custom step this is Ask, which never ends its *needs you*; on the Questions step the job answers and asks nothing new.
- **No Plan module.** A plan is a custom step whose instructions say to plan.
- Users make their own variants the same way, with no code.

### Sketches

Each sketch proves the base holds the module without changes.

| Module | `start` | Sections | Saves in the task | Ends |
|---|---|---|---|---|
| **review** | gets the MR and copies its code (topic 3); **no AI until the user asks**: Explain it starts an AI job that writes the brief, watch-outs and walk-through | Files (the file tree and one file's changes, no AI) or Explanation (Brief, Watch out, walk-through steps), then Finish; later rounds for new pushes | drafts, the AI's result, rounds | the user publishes or closes |
| **diff** | reads the changes from git; the same Explain it as review | **the same structure as review**: Files or Explanation, then Finish | comments | Finish: `done` with no comments, `back(comments)` with comments |
| **spec** | an AI job writes a draft | one section per part of the spec, growing live | `spec.md` | the user approves |
| **agent** | starts the agent with the task, earlier results and memory notes | no left list: the conversation, what the agent does now, approvals | the AI's conversation ID, the log | the agent is done and checks pass, or the user (chat) |
| **try** | a small AI job writes what to try from the diff (one line each; after Still broken, also the user's note) and names the project's action that starts what to try, if one fits | what to try, that action with Run, Done, Still broken with a note | the note | Done: `done`; Still broken: `back(note)` |
| **questions** | an AI job reads the related code and writes the questions, or none when the task is clear | the questions one at a time, the box to ask about them | the answers | Send answers: `done` with the answers; Skip the questions or no questions: `done` without |
| **explain** | an AI job reads the code (with the memory map) and writes an explanation | one section per part, with code views and "ask about this line" | `explain.md` | the user closes |

**An agent asks the user to do something.** Any custom step can need the user's hands at any time: try the fix in the game, look at the screen, close a program that locks a file, push with force. This must work every time, on every AI, so it doesn't use Claude's or Codex's own question tools. **Every turn of a custom step ends with an answer in a fixed form our code checks**, one of three: *done*, *needs another round* (with what is wrong; see "Going back"), or *needs you*: either something to do by hand (what to do, in plain words, and an optional list of steps), or **questions** (one or more, each with choices or a field to write in; every choice list also has Other, for the user's own words). A missing or wrong form gets one "fix this" message, like a result file (`02-agents-and-actions.md`). With *needs you* the step shows a request (`04-page.md`): the agent's words, the list, Done and Didn't work (with what happened); for questions one question at a time with tabs (1) (2) (3) on top, and Send answers once all are answered, the same block as the Questions step. The answer goes to the same agent as its next message, in the same step, and it goes on. While it waits, the agent is not running and costs nothing; it is resumed with its conversation. What the agent needs started first (the game, a server) it starts itself with the project's actions it may use.

**How try picks the action to start.** The job gets the project's actions (title, what each does, its parameters) and answers in a fixed form: the list, and one action's name with its parameter values, or none. Our code checks that the action exists and that the values pass its parameter checks; anything else is dropped, and then the page shows no Start it. The AI only suggests: nothing runs until the user presses Run, and the run is an ordinary action run (`actions.run`), with its log in Actions and stopped when the task ends.

Review and diff share most of their Python through `wfm.services.changes` (see "The mapping"); each keeps only what is its own (review: chapters, old comments, publishing; diff: comments for the agent, Finish).

## Going back

A step that sends the work back ends with `session.back(result)`. Diff with comments, try with Still broken and a custom step that found a problem (failed tests, a security problem) are the same thing.

- **The module decides *whether* to go back; the app decides *where to*.** Like an error in code: the function throws, the caller handles it. If every module decided, diff, try and spec would each carry their own copy and drift apart.
- **The rule: the result goes back to whoever made the changes.**

| Case | Who made the changes | What happens |
|---|---|---|
| a workflow with an earlier agent step (agent → diff) | that step | go back to it; it continues its own conversation, because a retried step uses the same session (`01-core-model.md`); when it finishes, the task goes forward to the same diff step |
| started from an AI chat (`/wfm:diff`) | the chat's agent | the waiting `wfm diff` command ends and prints the result into the chat, as the old tool does; the comments always go to the chat's agent, never to an agent of the app. The page's own AI work (Explain it, Ask Claude) runs in the app (vision section 5) |
| only the web app, no earlier step | nobody in the task | the app puts an agent step **before** the diff in the task's own copy of its workflow, named for the job (usually "Fix"), and goes back to it; when it finishes, the task goes forward to the same diff step. Later comments go back to the same Fix step. The overview shows `Fix → Diff` |

- **`backTo`** works on every step that can send the work back (diff, try, custom steps); it names an earlier custom step that can change files, and without it the nearest one is used:

```json
{ "id": "diff",  "run": "wfm.modules.diff",  "backTo": "implement" }
{ "id": "try",   "run": "wfm.modules.try",   "backTo": "implement" }
{ "id": "tests", "run": "wfm.modules.agent", "backTo": "implement" }
```

- **A custom step can send the work back too**, for example a security check after Fix. Its final answer says, in a fixed form our code checks, either done or "needs another round" with what is wrong (or "needs you", above); that text goes to the step it goes back to, like diff comments. A missing or wrong answer gets one "fix this" message, like a result file (`02-agents-and-actions.md`). Only a step with an earlier custom step that can change files goes back, so the first custom step of a workflow never does.
- When there is no earlier custom step that can change files, the table above applies.
- **The diff always shows all the task's changes**, never only what the last fix changed. New diff steps are never added; the task's overview shows no rounds, and the Implement log folds the earlier round.

| Approach | Trade-off | Decision |
|---|---|---|
| The diff only collects comments; going back is the app's one rule | diff stays simple; one behavior for all modules | **chosen** |
| Diff sends comments to an agent itself | one module does two jobs; every module repeats it | rejected |
| Add new steps for every fix (diff, fix, diff, fix…) | visible, but the task's steps fill up and the work splits across sessions | rejected; one agent step is put back, the diff step stays the same |

## Pages

### The shell

- The shell draws the frame: top bar, side list, **a task's overview** (its steps), **the request block** (`wfm.shells.default.request`: anything that needs the user, a question or an error with Try again and Skip this step, shown in the step it belongs to), the step page, the tool strip with its panels, notices and dialogs (topic 4).
- **The step page** (`wfm.shells.default.step`) has three spots: **list, content, pager**. When a module returns `sections`, the shell puts `wfm.blocks.section-list` (the numbered list with its marks) into the list spot and `wfm.blocks.pager` (Previous / Next) into the pager spot. A module without sections has no left list.
- **One shell for the whole app.** Every page sits in the same frame, `wfm.shells.default`. A module never brings its own frame. Different looks come from blocks, not from shells. Two ways to change the frame:
  - **replace some of its blocks**, for example only the top bar: `blocks/wfm.shells.default.topbar.html`,
  - **replace the whole shell**: a package ships its own (`acme.shells.focus`) and the user picks it for the app in settings (`"shell": "acme.shells.focus"`).
- **Every shell must have the required spots**: the request block, Stop, a way back to Home and to the task list. A shell missing one is reported by the health check, and the app falls back to `wfm.shells.default`. A question can never get lost behind a custom frame.

### Page data

```python
def page(self, session):
    return {"sections": [
        {"id": "brief", "title": "Brief", "blocks": [
            {"template": "wfm.blocks.page-header", "title": "Brief", "stop": False},
            {"template": "wfm.blocks.text", "text": "..."},
        ]},
        {"id": "step-1", "title": "The importer checks the path first", "blocks": [
            {"template": "wfm.blocks.code-view", "id": "importer", "maximize": True, "file": "Importer.cpp", "changes": [...]},
        ]},
    ]}
```

- A section: `id`, `title`, optional `group` (a heading in the list), `mark` (done, current, count), `blocks`.
- Blocks contain blocks through `data-part` (topic 4): a walk-through step and the Files view both hold `wfm.blocks.code-view`, and a code view holds `wfm.blocks.thread`, so each exists once.

### The block frame

The shell wraps **every block of a section** in a frame. It gives each one, with no code in the block:

| What | How |
|---|---|
| **an anchor** | the block's `id` (or one made from its place); the left list, a link in a watch-out or a URL (`#brief/watchout-2`) jumps to it |
| **a W/S stop** | W and S jump to the previous or next block. `"stop": false` skips it (small headers) |
| **the highlight** | the block W/S landed on is marked as the current one, until the mouse or scrolling moves away |
| **maximize** | only with `"maximize": true`: F, the grow animation, F or Esc back. The block places its own button and names it ("Whole file" in the code view, "Full screen" in Files); the frame does the rest. The block fills the page area: the top bar and tool strip stay visible (the old tool covered the whole window) |

The old tool wrote F twice (`code.js` and `file-browser.js`); the frame writes it once. Panels use the same maximize.

### Keys

**One keyboard map, owned by the shell:**

| Key | Does |
|---|---|
| A / D, J / K, ← / → | previous / next section |
| W / S | previous / next block |
| F | maximize the block under the mouse, or else the current block, or the open panel |
| Esc | back from maximize; close a dialog |

- Keys act only when the focus is not in a text field, and not while a dialog is open.
- "Go to section N" is one action of the step page. A click in the left list, Previous / Next, the keys and a link to an anchor all use it; the section-list block only shows where the user is. A page without sections ignores the section keys.
- A block that needs its own key registers it with the shell; two blocks asking for the same key is an error the health check shows, never a silent clash.
- With reduced motion asked by the system, maximize switches without the animation.

### Rules for blocks

1. **A block never knows which module it is in.** Everything comes in its data; its buttons send their action to the page's module (`on_action`).
2. **No styles from outside.** A module never restyles a block (`.review-page .code-view`). If it needs a different look, the block gets an option in its data.
3. **Blocks respond to their container, not to the window**: CSS container queries (`@container`), never `@media`. Put in a narrow column or a wide page, a block adapts the same way; an open panel makes the page narrower and the blocks follow. All current browsers support them since 2023.
4. **A module's own block moves to `blocks/` as soon as a second module needs it**, and gets a `blocks` name. It is never copied.
5. **A block is a piece with a meaning** (a page header, a card list, a code view), not an HTML tag. Plain text and headings go into `wfm.blocks.text`. Design systems (GitLab Pajamas, Material) have "Card", not "h2".

- **The design book** (`../ui/book/book.html`) shows every block with example data, wide or as narrow as a panel, like Storybook, so a block that breaks at some width shows there first. A new block is added to it in the same change.
- Where a block lives says who may use it:

| Lives in | Who may use it | Example |
|---|---|---|
| `shells/default/` | the frame | `wfm.shells.default.topbar` |
| `blocks/` | every module and panel | `wfm.blocks.code-view` |
| `modules/review/blocks/` | only that module | `wfm.modules.review.blocks.chapter` |

- A block folder looks the same everywhere: `code-view.html` (the template), `code-view.css`, `code-view.js` (only if it needs a behavior).

### Review, taken apart

| On the page | Kind | Name |
|---|---|---|
| top bar, side list, request block, tool strip | shell | `wfm.shells.default` |
| the numbered list on the left, Previous / Next | blocks the step page fills from the sections | `wfm.blocks.section-list`, `wfm.blocks.pager` |
| page header | block | `wfm.blocks.page-header` |
| brief text | block | `wfm.blocks.text` (safe markdown) |
| facts (author, branch, last push) | block | `wfm.blocks.facts` |
| watch-outs | block | `wfm.blocks.watch-out` (level, plain words, details folded, Go to code) |
| code view | block | `wfm.blocks.code-view` |
| comments on lines, text fields, AI answers | block | `wfm.blocks.thread` (inside the code view) |
| Files (the plain changes, no AI) and Explanation (the AI's walk-through, only when asked) | blocks | `wfm.blocks.toggle-group`, `wfm.blocks.file-tree`, `wfm.blocks.explain-offer` |
| Finish / Publish | blocks | `wfm.blocks.card`, `wfm.blocks.draft-list`, `wfm.blocks.toggle-group` (the verdict), `wfm.blocks.result` (published) |
| what the AI writes | prompts | `wfm.modules.review.prompts.brief`, `.watchouts`, `.walkthrough` |
| reading changes, file kinds, LFS, the "every change is shown" check | service | `wfm.services.changes` |
| saving comments, asking the AI about a line | service | `wfm.services.threads` |
| the MR, its comments, publishing | service and connector | `wfm.services.host` → `wfm.connectors.hosts.gitlab` |

**A block for the look, a service for the work.** That pair is why any module gets "ask the AI about this line" without writing it again. A new module that shows changes (for example a security review) writes one prompt, about 20 lines of Python and a workflow; it writes HTML, CSS or JavaScript only for something that looks new.

## Panels

| | Module | Panel |
|---|---|---|
| where | the main page | the right strip, next to the page |
| when | runs as a workflow step | always there, on every page |
| contract | `start`, `page`, `on_action` | `page`, `on_action` |
| sees | its own session | the current project, and the current task if one is open |

- A panel folder: `panels/ci/` with `panel.json` (`title`, `icon` from Font Awesome, `needs`), `panel.py`, `blocks/`.
- JetBrains calls these tool windows and plugins add their own; VS Code extensions add views the same way.
- Built-in panels: `wfm.panels.actions`, `wfm.panels.memory`. Tasks are in the side list and agents on their step's page, so neither is a panel (topic 4).
- **Rules:**
  - **always docked on the right**; it makes the page narrower and never covers it,
  - **resized by dragging its left edge**; the width is remembered per panel (user layer),
  - **F or the button in its header maximizes it** with the same animation as a block, until it fills the page area. The top bar and the tool strip stay visible. F or Esc brings it back,
  - **one panel open at a time**; another icon swaps it, a click on the open panel's icon closes it,
  - **calm**: a panel never opens by itself; to ask for attention it may only put a small still dot on its icon (like the task crumb's dot, topic 4),
- **Rejected:** floating panels over the page (they cover code and get lost off-screen in a browser) and panels in a separate browser window (more to keep in sync; maximize covers "more room").
- **Memory** is the service `wfm.services.memory` (keeps notes, picks the ones that matter, puts them into the agent's instructions), and the panel `wfm.panels.memory` (search, the kind of note, who decided each, add, edit and delete); Settings has no Memory group. Memory as a whole is still to be rethought and may be dropped (vision section 8). The panel needs the service: turning the service off makes the panel unable to run. **No module lists memory in its `needs`** (decided on 2026-12-12): modules use the notes when memory is on and go without them when it is off or not built, so turning memory off never stops a step.

## Services

- **Anyone can write a service**: `services/stats/` with `service.json` (`title`, `version` of its methods, `needs`) and `service.py`.
- **Reached through the session**: `session.service("acme.services.stats")`, only if listed in `needs`. The built-in ones have shortcuts (`session.git`, `session.memory`).
- **Others may use it by naming it in `needs`.** If it is missing or cannot run, they cannot run either, with one line saying why (pip and VS Code's `extensionDependencies` work alike).
- **A built-in service can be replaced** like everything else except Setup and the trust questions. The replacement must offer the same methods; `version` says which. If something is missing, the health check says so and the built-in one is used.
- **No threads or processes of its own.** A service that must do something regularly asks the app for a timer (`context.every(60, check)`); the app runs it, so Stop, shutdown and logs work for it.
- **No sandbox.** A service, like any extension's Python, runs with the app's rights; Python's standard library cannot lock code in, and VS Code does not sandbox its extensions either. That is why nothing in a package runs before the user trusted it when adding it.
- Built-in services: `config`, `git`, `host`, `ai`, `actions`, `memory`, `changes`, `threads`, `health`. The parts the loader itself needs before anything is loaded (reading settings, the registry, storage, the server) are the core and cannot be replaced.

## Names

**A name is owner . kind . item, taken from the folders.** Nobody writes the full name inside the files, so a name cannot be wrong.

| Path in package `acme` | Name |
|---|---|
| `modules/files/` | `acme.modules.files` |
| a block inside it, `modules/files/blocks/tree.html` | `acme.modules.files.blocks.tree` |
| a prompt inside it, `modules/files/prompts/summary.md` | `acme.modules.files.prompts.summary` |
| `panels/ci/` | `acme.panels.ci` |
| `services/stats/` | `acme.services.stats` |
| `connectors/hosts/bitbucket/` | `acme.connectors.hosts.bitbucket` |
| `blocks/file-tree.html` | `acme.blocks.file-tree` |
| `shells/focus/` | `acme.shells.focus` |
| `workflows/quick-fix.json` | `acme.workflows.quick-fix` |
| `actions/deploy.json` | `acme.actions.deploy` |
| `prompts/style.md` | `acme.prompts.style` |

- Two things of different kinds never share a name, and `needs`, health lines and logs are never unclear.
- **The user's own single files have no owner** (topic 5): `actions/tests.json` in a layer is `actions.tests`.
- **A single file that replaces something carries the full name**: `blocks/wfm.shells.default.topbar.html`, `prompts/wfm.modules.review.prompts.brief.md`, `workflows/wfm.workflows.fix-bug.json`.
- **A workflow step has one field, `run`**, with the module's full name: `"run": "wfm.modules.diff"`. `uses` names actions the same way: `["edit", "actions.tests"]`.
- Only the built-in package may be called `wfm`; any other package named `wfm` is refused.

| Approach | Trade-off | Decision |
|---|---|---|
| owner . kind . item from the path | one rule; no clashes between kinds; longer names | **chosen** |
| owner . item, the kind known from where a name is used (Kubernetes) | shorter, but `needs`, logs and health lines become unclear | rejected |

## Packages

One package can hold every kind. A real one usually holds one or two:

```
acme/
  extension.json            name, version, worksWith "wfm 1.x", madeFor (only for a copy of a built-in item)
  modules/files/            module.json, module.py, blocks/, prompts/
  panels/ci/                panel.json, panel.py, blocks/
  services/stats/           service.json, service.py
  connectors/hosts/bitbucket/   connector.json, connector.py
  connectors/ai/copilot/        connector.json, connector.py
  blocks/                   file-tree.html, file-tree.css, file-tree.js
  shells/focus/             frame blocks
  theme/                    colors.css, logo.svg
  workflows/   actions/   prompts/
```

- **Always these folders**, even for a package with one module, so a package grows without moving files. The folders say what a package holds; there is no `holds` field to disagree with them.
- **Each item lists its own `needs`** in its `<kind>.json`, so removing one item stops only what depends on that item.
- A connector's `connector.json` says what it recognizes (for a host: its server names, for example `bitbucket.org`), so the setup page can preselect it.
- **The built-in layer holds one package, `wfm`**, with exactly this shape (see "The app's folders").

### Where they live

| Put it in | Who gets it |
|---|---|
| `~/.wfm/config/extensions/` | the user, in all projects (Add on All projects › Extensions) |
| `~/.wfm/data/projects/<id>/extensions/` | the user, in that project only (Add on the project's Extensions page in Settings › Projects) |
| installed with pip | everyone who installs it, in all projects (found through entry points, topic 5) |

- Found by name; the later layer wins: built-in → user → local. A team shares a package by handing out the zip or the pip package; each person adds it.
- **Kept free for later:** a project layer in the repository (`<Project>/.wfm/extensions/`, the whole team) has the same shape, so it can be turned on later. Project trust already covers what it would bring.
- **An update replaces only the installed app** (its code and the built-in layer). It never touches `~/.wfm/`. Uninstalling does not delete `~/.wfm/` (VS Code keeps `~/.vscode` too).

## Adding, turning off, removing, updating

| How it arrives | Example | Seen before it arrives? |
|---|---|---|
| Settings › Extensions › **Add** | a folder or a zip | **yes**: this is where trust is asked |
| a file copy into an extensions folder | the user copies a folder by hand | no, only afterwards |
| pip | `pipx inject wfm-app acme-wfm` | no, only afterwards; the user chose to run pip |

- **Add** shows what the package holds, that it runs code (so add it only if you trust where it comes from), and what it replaces or removes if an older version is there. Then it copies the folder into the user layer or the project's local layer, by the page Add was clicked on.
- **Settings** has an Extensions page in each section: All projects › Extensions and each project's Extensions. Each lists only its own packages, with their version, what they hold and their state. A pip package (always all projects) says how to remove it with pip.
- **Two states, never mixed:**

| State | Set by | Saved | Ends |
|---|---|---|---|
| **Turned off** | the user, with a button | yes | only when the user turns it on |
| **Can't run** | the app: something it needs is missing, turned off or broken | no, worked out each time | by itself, when the missing piece is back |

- **Turn off** is the normal way: it can be undone and works for the built-in package's items too (topic 5's `"enabled": false`).
- **Remove** deletes the folder after a dialog that lists what depends on it. Nothing else is deleted or turned off; those items can't run until the package is back:

```
Remove acme?

Nothing else is deleted or turned off. These can't run until acme is back:
  2 workflows         Quick fix, Nightly check
  other.report        needs acme.services.stats
  1 running task      waits, its work is kept
                                                    [Cancel]  [Remove]
```

  - Built-in items cannot be removed, only turned off.
  - pip packages are removed with pip; the page shows the exact command. The app never runs pip.
- **A new version replaces the whole folder**; it never merges into the old one (pip and VS Code alike). If the new version no longer has an item:
  - added through the app: the Add dialog says so before installing ("xxx 2.0 removes the module xxx.modules.files. It is used by 2 workflows and 1 running task."),
  - arrived another way: the next check says so afterwards in the health box,
  - its dependents can't run; a running task at that step waits with its data kept; task data is never deleted because a package changed,
  - the extension check warns authors who remove an item without raising the major version.

### The user's own copy of a built-in item

- An update never changes the user's copy; it keeps winning.
- The copy says what it was made from: "Make my own copy" fills `"madeFor": "2.3"` in its `extension.json`.
- After an update, one line in the health box: "Your wfm.modules.review was made for 2.3; the built-in one is now 2.5. [What changed] [Use the built-in] [Keep mine]". Nothing changes without a click.
- If the copy cannot work any more (a breaking contract change), it does not load; the health box says why and the built-in item is used.
- **The app leads to the smallest replacement** (WordPress child themes work this way):

| Want to change | Replace |
|---|---|
| what the AI writes | one prompt |
| how one piece looks | one block |
| how it behaves | an option in the workflow (`with`) |
| everything | the whole module; then the user follows updates themselves |

## The registry

The registry is the app's table of everything it knows: every item, who provides it and whether it can run.

**Building it** (at start and after every change):

1. **Read, don't run**: go through all layers and pip entry points, read only `extension.json` and the `<kind>.json` files. No Python is loaded.
2. **Name table**: who provides each name; the later layer wins.
3. **Check every `needs`** and every "works with wfm 1.x". It follows the chain: if A needs B and B can't run, A can't run. Circular needs make all of them unable to run, with a line saying so.
4. **Check the workflows**: every step's `run` name is looked up.
5. **Load the Python** of the items that can run. If loading fails, the item can't run: "error in module.py, line 12".

The home page, Settings, the health check and the workflow runner all read this table.

**Before each step** the workflow runner looks the step's name up again (something may have been removed since the task began). If it can't run, the task waits with the reason; the user can always press Skip (topic 5).

**What the user sees:**

- **No popup.** The app opens normally; everything that works, works.
- **The health box on the home page**, only when there is a problem, one line per cause (not per affected item), each with its fix:

```
Health check
  • acme.modules.yyy can't run: acme.services.stats is missing
    Affects: the Nightly check workflow, other.report        [Settings › Extensions]
  • Codex is not logged in                                    [How to fix]
```

- **A workflow that can't run** is greyed out on the home page with its reason; a click shows the reason and "Open Settings › Extensions". The whole workflow is checked before it starts, so it never fails halfway.
- **In Settings › Extensions**: "can't run: needs acme.services.stats", never "off".
- Words: the **health check** is about the computer (git, AIs, logins) and shows everything; the registry's **dependency check** only feeds its problems into it.

### Noticing changes

- **The app watches files, not git.** A pull, a manual edit and a copied folder look the same: files changed.
- It keeps each file of the layer folders with its last-changed time and size, and compares (a few hundred quick file lookups, no contents read). Django's dev server notices changes the same way ("StatReloader").
- **When it checks:** when the user comes back to the tab, when the home page or Settings opens, right before any step starts. No constant background work.
- **What follows a change** is the same as at start: dependents can't run, the health box shows the cause; when fixed, the line disappears.
- **Single files in a layer folder** (workflows, actions, prompts, settings, a replaced block like `blocks/wfm.shells.default.topbar.html`) are used right away, for the next page or step. A running step keeps what it read when it started, so it never sees half of a change.
- **A package changes only after a restart, and always as a whole**, its Python, blocks, prompts and everything else together. Reloading Python in place keeps old objects alive and mixes old and new code; Django restarts its process and VS Code reloads its window too.
- **The old version keeps running from memory** until the restart:
  - at start the app imports all of a package's Python (the registry's last step) and reads its other files once into memory as text,
  - modules get their blocks, prompts and files only through the app (`session`), never by opening them, so they always get the copy in memory,
  - so replacing or deleting the folder on disk changes nothing in the running app, and running tasks finish on the old version.
  - Module authors must not import code or open their own files later on; the rules for authors say so.
- **A changed Python file is test-compiled without running it** (standard library). If it has an error, the line warns early: "acme changed, but acme/modules/yyy/module.py has an error on line 12. After a restart, acme.modules.yyy won't run." The running app keeps the old, working code.
- **The restart line:**

```
acme changed. Restart wfm to use the new code.
  no task running:   [Restart now]                  [Cancel]
  2 tasks running:   [Stop 2 tasks and restart]     [Cancel]
```

  Stopped tasks show as interrupted and can Continue (topic 2). After Cancel the line stays in the health box until the app restarts. The app never restarts by itself: nothing breaks while it waits, so there is no "restart when they finish".
- After the restart everything is the new version. If it removed something a task needs, that task waits with "can't run" (see "The registry").

| Approach | Trade-off | Decision |
|---|---|---|
| A package changes only on restart, the old one runs from memory until then | nothing can mix; even a small look change in a package needs a restart (a few seconds, the page reconnects) | **chosen** |
| Non-Python files of a package apply at once, Python after a restart | quicker for look changes, but new blocks can meet old Python | rejected |
| Copy every package to a separate folder at start and run from the copy | covers even late imports, but errors point to the copy, not the file the user edits | rejected |
| Restart by itself when the running tasks finish | no click, but a restart the user didn't ask for | rejected |

## Setup

The setup pages belong to the core and can never be replaced (topic 5). **Every project goes through the same six pages when it is added** (`wfm` in its folder, or Add project on the page), **prefilled with the earlier answers**, so a second project is mostly Continue. Until actions are built (step 4 of the roadmap) there are five pages, without Actions.

1. **Introduction and trust.** What wfm is in two lines, then the warning that the project's own files (the AI's project settings, the scripts actions run) can run commands on this machine. **Not now** (the project is not added; back where the user was; on the very first project the page says "MyGame was not added. Nothing ran.") or **Trust and continue** (`05-config-and-extensions.md`, "Trust").
2. **Git host.** GitHub, GitLab, Azure DevOps, **Not listed / local only**. The remote URL preselects one:
   - a known host we support: preselected,
   - a known host we don't support (`bitbucket.org` and other big public hosts): "This project's remote is on Bitbucket. wfm doesn't support Bitbucket yet: reviews and MRs are off, everything else works." and "Not listed / local only" preselected,
   - a server we cannot recognize: nothing preselected; picking "Not listed" shows the same calm "not supported" text without a name,
   - an installed host connector extension adds its host to the list.
   - **No git repository:** "This folder is not a git repository." and **Create a git repository here** (`git init`, as VS Code's Source Control offers). wfm needs git; it does not need a host. The button shows only when git itself says so; when git isn't installed or can't open the folder, the page says that instead.
3. **AI.** Claude Code or Codex: the default one; Settings › AI can turn on more. Each says whether it was found on this computer; one that was found is picked. Each chat can pick another.
4. **Health check.** Only what was chosen: git, the chosen AI and its login, the chosen host's CLI and login. Each missing thing has its exact fix. **Check again**, and it checks again by itself when the user comes back to the tab. Continue is possible only when git and the AI work; a missing host login only turns reviews and merge requests off.
5. **Actions** (decided on 2026-12-12). When the health check passes, a small AI job reads the project's CLAUDE.md and AGENTS.md and the list of its script files, and suggests actions: a title, the command and its parameters, in the action format of `05-config-and-extensions.md`. Our code keeps only those whose command exists. While the job runs, the page shows a skeleton. The page lists them with switches, all on; the ones left on are saved for this project (local layer), like actions the user made, and change later in This project › Actions. None found: one line says so, and Continue. Nothing is made before Trust (`05-config-and-extensions.md`, "Trust").
6. **Look, language and notifications.** Theme, page language, AI writing language, and Allow for browser notifications (the browser asks; `04-page.md`). The page itself changes as the theme is picked, so no separate preview is needed.

- **How answers are saved** (topic 5's rule): on the first project they become the user's settings for all projects. On a later project, a page left as it is saves nothing ("Same as all projects"); a change is saved for this project only (local layer), and Settings shows it as "Codex (this project only)".
- **Without a host:**

| Feature | Without a host |
|---|---|
| diff, agent, spec, try, explain | work normally |
| worktree tasks | work; the end offers keep the branch or throw it away, not open an MR |
| review of an MR | can't run |
| MRs on the home page | not shown |
| push | works if a remote exists (plain git) |

- **How the app knows:** `wfm.services.host` can't run when the project has no supported host, so everything that needs it can't run, through the registry. The reason differs: "Needs a git host. Set one in Settings › Git and hosts." or "Bitbucket is not supported yet, so reviews and MRs are off." The end of a task offers only endings that can work.
- Host connectors are an extension point; once a Bitbucket connector is installed, Bitbucket is in the list like the others.

| Approach | Trade-off | Decision |
|---|---|---|
| The user confirms AI and host, then only those are checked | checks only what is needed; one more click per page | **chosen** |
| Check everything, show, one button | fewest clicks, but warnings about tools the user never needs | rejected |
| A long wizard (models, permissions, theme, …) | thorough, but asks what the defaults already answer | rejected |

## The app's folders

**The code** (the import name is `wfm`; the package on PyPI stays `wfm-app`, like `pip install beautifulsoup4` and `import bs4`):

```
src/wfm/
  core/          server, registry, settings loader, storage, tasks, workflow runner, sessions,
                 the module contract, the setup, home and settings pages, the `wfm` command
  builtin/       the built-in layer, the same folders as every other layer:
    settings.json
    workflows/   wfm.workflows.chat, fix-bug, new-feature, small-tweak, review, my-changes (topic 5)
    actions/     empty: wfm ships no actions of its own (topic 3)
    prompts/
    extensions/
      wfm/       the built-in package, the same shape as any package:
        extension.json
        modules/      review, diff, spec, agent, try, questions, explain
        panels/       actions, memory
        services/     config, git, host, ai, actions, memory, changes, threads, health
        connectors/   ai/claude, ai/codex, hosts/github, hosts/gitlab, hosts/azure-devops  (until packages can load connectors, the AIs are in src/wfm/connectors/ai/)
        shells/default/
        blocks/
        theme/
```

**The data** (`01-core-model.md`, plus `logs/` and `run/`):

```
~/.wfm/
  config/                      user layer: settings.json, workflows/, actions/, prompts/, blocks/, extensions/
  data/
    projects.json              the user's project list
    projects/<project id>/     local layer (the same subfolders) + memory/
    tasks/<task id>/           one history for all projects; each task lists its projects
  wt/<short id>/<repo>/        Codex chat worktrees that wfm makes (short path, for Windows; Claude makes its own)
  logs/                        the app's log
  run/                         which port and process the running app uses
```

Nothing is written into the project's own folder. A project layer (`<Project>/.wfm/`, the same subfolders) is kept free for later.

- A layer's `blocks/` folder holds single replaced or extra blocks.
- `run/` is how `wfm` knows the app already runs and on which port (Jupyter keeps a file like this).
- **Where pip puts the app** depends on the install. With `pipx install wfm-app` (the README's way) it is usually `%USERPROFILE%\pipx\venvs\wfm-app\`, and the command goes to `%USERPROFILE%\.local\bin\`; `pipx environment` shows the real paths. With plain pip it is that Python's `site-packages` (`pip show wfm-app`). Nothing of the user lives there.

## Port

- **7300.** Not used by common developer tools (web dev servers 3000, 5173 and 4200; Python, Java and Jupyter 8000, 8080 and 8888; macOS AirPlay 5000 and 7000; Ollama 11434; Gradio 7860). Far below the high range Windows reserves for Hyper-V and WSL (49152 and up; on the owner's machine 50000–51197 and 55557–55656). IANA lists 7300–7359 for "swx", a trading system not found on developer machines.
- The app listens **only on `127.0.0.1`**.
- A port held by another program gives one clear line with the fix, never a silent switch (`01-core-model.md`).

## The mapping

Where each part of the old tool (the review plugin) goes. Code moves over one piece at a time, never in bulk.

**Core:**

| Old | New | What changes |
|---|---|---|
| `server/app.py`, `session.py`, `lifecycle.py` | `core/` server | one app for all projects, port 7300, a cookie instead of a token in the URL, the `run/` file instead of the URL file, no idle stop |
| `processes.py` (no console windows) | `core/` | plus the job object, so children end with the app |
| `storage.py` (safe paths, atomic writes) | `core/` | the same |
| `settings.py` | `core/` settings loader and `wfm.services.config` | the layers, things found by name |
| `ai/chat.py`, `agents/claude.py` | `wfm.services.ai`, `wfm.connectors.ai.claude` | plus `wfm.connectors.ai.codex` |
| `markdown.py` (safe markdown for untrusted text) | `core/` page data | the same |
| `page.py`, `page_state.py` | the page data a module returns; `session.state` | |
| `theme.py`, the colors in `settings.json` | `wfm` package `theme/` | |

**Page:**

| Old | New |
|---|---|
| `engine.js` (draws the page from JSON) | replaced by blocks and behaviors (topic 4); its keys and motion go into the shell (the keyboard map, the block frame) |
| `code.js` (Monaco) | `wfm.blocks.code-view` |
| `file-browser.js`, `files.js` | `wfm.blocks.file-tree` and `wfm.blocks.code-view` |
| `threads.js` | `wfm.blocks.thread` |
| `core.css`, fonts, icons, Monaco | `shells/default/`, `blocks/`, `theme/`, as in the design pages |

**Review skill:**

| Old | New |
|---|---|
| `sources/gitlab/` | `wfm.connectors.hosts.gitlab` |
| `sources/local/` | `wfm.services.git` (diff's source) |
| `sources/source.py` | the host connector interface and the changes service |
| `diffmodel.py`, `file_cache.py`, `file_kinds.py`, `lfs.py`, `evidence.py`, `context.py`, `instructions.py`, `validate.py`, `coverage.py`, `placement.py` | `wfm.services.changes`, shared by review and diff |
| `project_copy.py` | `wfm.services.changes`, kept as it is (topic 3: the MR's code copied with `git archive`) |
| `chat_prompts.py` | `wfm.services.threads` (asking the AI about a line) |
| `prepare.py`, `chapters.py`, `chapter_views.py`, `page_builder.py`, `layout.py`, `session.py`, `serve.py` | `wfm.modules.review` (and the shared parts used by `wfm.modules.diff`) |
| `settings/review-style/*.md`, `analysis.schema.json`, `reference/blocks.md` | the review module's `prompts/`, each replaceable by name |
| `parse.py` (the skill's argument) | the `wfm` command and the home page's start box |
| `demo.py` (a fake `glab`) | tests with fake connectors |
| `SKILL.md` | the chat skills `/wfm:review` and `/wfm:diff`, which only run `wfm` |

## Left for later

- Paid packages need nothing of their own: no keys, no locked state (vision section 13, "License and money").
- Each module's deep design comes right before it is built (vision section 9).
