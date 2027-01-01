# 4. The page

Part of the architecture (step 1 of the roadmap in `../vision.md`). Agreed with the project owner on 2026-12-02. Builds on `01-core-model.md` to `03-git-and-hosts.md`.

## Layout

Every browser tab shows the whole app, all projects (`01-core-model.md`, decided on 2026-12-31). Every page sits in the same frame (`../ui/blocks/app-frame/`):

- **The top bar**: the button that hides the side list, the wordmark (it leads home), then where the page is as crumbs. There is no project switcher: a chat picks its projects itself. The task crumb is a menu that switches to another task; a step's crumb goes to the task's overview or to another step. On the right: the page's own buttons, **Settings**, then **Stop wfm**, which asks first. Light or dark is a setting, not a button.
- **The side list** on the left, which the user can hide and resize. On Home and on a task's overview it lists all chats and tasks, of every project, each with its projects as small tags, in groups: **Needs you** (a question, an answer not seen yet, a failed step, a task stopped by the user or when wfm ended), **Running**, **Merge requests**, **Open** (seen, nothing waits), **Closed** (the newest 10, with Show all and Clear all). A row's own buttons (Stop, Close, Delete) show under the mouse. A step page puts its own list there: the review's sections, the implement page's agents.
- **The page** in the middle, and **the tool strip** on the right edge (below).

The pages:

- **Home**: "What do you want to do?" and the start box, like Claude Code's input (decided on 2026-12-31). Writing in it starts a chat. Under it: **Projects ▾** (all the user's projects, a checkbox each, and Add project), the AI and its model, the mode (normal, accept edits, plan) and **New worktree**. Later, with workflows, a workflow choice joins them. Under the box, the health box, only when there is a problem.
- **The chat page** looks like the user's own chat, in our design: the conversation; what the AI read and searched as one folded line; each command with the first lines of its output; file edits as a small diff; subagents under the message that started them; the to-do list; the plan with Approve and Keep planning; questions; and the same box at the bottom, with the `/` menu, the `@` file picker, Projects ▾, the model and the mode. A line at the bottom shows the model, tokens and context left.
- **A task opens where the user is needed**: a step page that waits for the user (diff, review) opens directly; otherwise the task's **overview**: its steps joined by a line, the one that runs or waits open as a card with a short preview, Stop while it runs and a button to its full page. Every step has its full page: Implement (a chat with the agent), Diff, Review, and so on.
- **Settings** (`05-config-and-extensions.md`): settings for all projects and for each project, among them **workflows** (with their editor) and **actions**. These are setup work on a full page, not something done next to a task.
- **Setup** when a project is added (`06-modules-and-folders.md`, "Setup").

| Approach | Trade-off | Decision |
|---|---|---|
| The task list on the left, a task's steps on its overview, crumbs to move between steps | what waits shows at a glance; each step gets the whole page | **chosen** |
| A steps bar under the top bar on every task page | always shows where the task is, but one more bar; the overview and the step crumb do the same | rejected |
| Task tabs under the top bar | one click between tasks, but crowded after about 6, and closing a tab vs ending a task is unclear | rejected |
| Home dashboard with cards | room for merge requests, but less clear than a list | rejected |

The final look is in `../ui/` (see "The design pages" below).

## Marks for states

One small round mark tells a state everywhere: a task in the list, a step, an agent, an action's run (`../ui/blocks/status/`).

- **Needs you**: an amber dot. **Failed**: a red dot. **Running**: a grey dot that breathes. **Done**: a still, fainter grey dot. **Stopped**: a grey square.
- Only needs you and failed have color, and only running moves, because the user waits for it. Every mark has a label for screen readers and as a tooltip.

## The tool strip

Like the tool window bar of a JetBrains IDE: a thin strip of icon buttons on the right edge of every page. An icon does nothing until clicked; then its panel opens next to the strip.

- **Actions**: run the project's actions in the project folder or a task's worktree, Stop what runs, read the logs of earlier runs, and add or change an action (a shortcut to Settings).
- **Memory**: look up, add and change notes. Memory as a whole is still to be rethought (vision section 8).
- **Tasks are not a panel**: they are in the side list. **Agents are not a panel**: they are on their step's page (Implement), where each one opens its own log.
- **A panel is its own kind of extension**: anyone can add one. Docked on the right, resized by dragging, maximized with F, one open at a time, never opening by itself: `06-modules-and-folders.md`, "Panels".

## When an agent asks a question

Calm by default: the app never pulls the user away from what they are doing.

- **A task the Auto lead leads** shows on its overview like any task: done steps, the current one, and the lead's plan as faded *planned* steps that can still change. Each step shows the lead's one-line reason, and each step's AI and model. The lead's own questions sit between the steps as their own item. A must-have step (the diff) carries an "Always" tag. Steps that run at the same time are simply several running steps one under another. The box at the bottom talks to the lead ("skip the tests, just show me the diff").
- **In the chat, a question takes the place of the message box** until it is answered (2027-01-01), and what was typed in the box is kept. The rows have numbers: a click, the number key, or the arrows and Enter answer. Several questions of the AI come one at a time.
- **In a workflow, a question sits in the step that asks**: on the Implement page in the log, right under the burst of work that led to it, and on the task's overview in the step's card. It stays until answered. Questions come only from steps where an agent changes things, never from reading pages like the diff. It shows exactly what the agent wants (the full command, or the file and its change) and why, in the agent's words. The answers follow the AI chat:
  - **Allow**,
  - in the chat, **the "don't ask again" choices the AI itself offers**, exactly as in its terminal (the AI saves them in its own settings; `02-agents-and-actions.md`); in a workflow step, **Allow for this task**, which ends with the task,
  - **Deny**, with an optional line telling the agent what to do instead. Hidden on Codex, which cannot receive it (`test-findings.md` section 1).
- **A question or a finished step in another task** never pops up, moves or counts. The task moves to Needs you in the side list. When the list is not on screen (on a step page), **one small still amber dot** sits on the task crumb. Someone who works on one task at a time never sees it.
- **Browser notifications**, so a task that needs the user is not missed while they work in another app:
  - **Only when no wfm tab is in front.** While the user looks at wfm, the side list and the dot are enough.
  - **One per event, not one per tab:** the tabs of a browser share one live connection (below), and the shared worker picks one tab to show it, so a click can bring that tab to the front.
  - **One per task:** a newer event of the same task replaces the older one (the task's id as the `tag`), with `renotify` so it pops up again when the task needs the user again. Several tasks at once become one: "3 tasks need you".
  - **The words:** the task's name (or the MR's title) and what happened in the app's own words ("Asks you something", "Finished", "New code arrived"). No code and no text from an MR's description or comments.
  - **A click** brings the wfm tab to the front and opens the task, at what waits for the user.
  - **Kinds**, in Settings › Notifications, **all on at first**; the user turns off what they don't want: a task asks you something, a task finished its answer, a task failed (these three are built; the others come with their features), an action you started finished, a merge request waits for your review, new comments on your merge requests, new code on a merge request you reviewed. A project can turn them all off.
  - **Permission is asked during setup** (the last setup page has Allow, which makes the browser ask). When the browser blocks it, Settings › Notifications says so and how to allow it.
  - The dot and the side list always show, whatever the settings.
- The tab title does not change.
- Questions are always answered on their own task's page, never from a list.

| Approach | Trade-off | Decision |
|---|---|---|
| The Needs you group in the side list, and one still dot on the task crumb when the list is hidden | calm; the user looks when they choose | **chosen** |
| A Tasks panel on the tool strip with a dot on its icon | calm too, but the task list is one click away instead of always in view | rejected |
| A "Waiting" button with a count in the top bar | always in view, but a number is made to pull the eye and breaks focus | rejected |
| Popups or slide-ins for other tasks | nothing is missed, but every one breaks focus | rejected |
| A count in the tab title | seen from other programs, but one more thing pulling at the user | rejected |

## The design pages

- **The final look lives in `docs/ui/`** as real HTML pages, built from the old review page's own colors, fonts and Font Awesome icons. Any agent reads the exact look from the code; anyone opens the pages in a browser. How to open them and every page with its states: `../ui/README.md`; every block, color, size and rule on one page: `../ui/book/book.html`. Artifacts and canvases are used only to choose between options.
- **Built close to the way the app will build pages**, but still look-only mocks (JavaScript templates: `ui.define` and `ui.use`; the app uses HTML templates and full names such as `wfm.blocks.code-view`, see below and `06-modules-and-folders.md`):
  - `theme/` (colors, fonts, sizes, icons), `core/` (safe templates, base styles, the design bar), `blocks/<name>/` (one block per folder: its script and its styles), `pages/` (one file per screen).
  - **Templates** escape all text; HTML comes only from templates.
  - **Ways to customize:** a theme (colors, fonts, logo), a module's own blocks, or replacing one block by defining it under the same name. Which layer may replace what is part of the extension contract (topic 5).
- **The first job of step 2 (the new base):** turn the design pages into the app's real page files: HTML template files, `wfm.` names and behaviors, as decided below. Until then they only show the look; nobody copies their way of building pages into the app.
- **The pages are redone one at a time with the project owner**, and each is confirmed before the next starts. Agents do not redesign a confirmed page on their own.
- **Redone before the chat is built** (2026-12-31): Home (Projects ▾ instead of the project switcher, the chat's choices) and the chat page, compared with Claude Code's and Codex's own screens so nothing feels moved or missing.
- **What is designed now:** Home with the health box, a task's overview, Implement, Diff, Review, Settings (with the workflow editor), the setup pages, the Actions and Memory panels, the page shown when wfm has stopped, notices and dialogs. Later modules get their design right before they are built (vision section 9).
- `docs/ui/` says how things look; the architecture documents say how they behave. When they disagree about behavior, the architecture documents win. The design is edited like code; tweaks are normal.

## Live updates

The page shows what happens as it happens: agent text, tool calls, approvals, logs, new merge requests.

- **One connection for all tabs of the app.** A small shared script in the browser (a SharedWorker) holds one stream of events (lines of JSON) to the app and hands every tab the events. It asks with a POST, so the same cookie and origin check guards it as every other API call.
- **An event says that something changed, not what.** The page then asks for its live parts as they are now and redraws only those that differ, so half-typed text stays. A part with an open menu waits until the menu is closed.
- Why not one stream per tab: without HTTP/2 a browser keeps at most 6 connections to one server, shared by all its tabs, and Python's built-in server has no HTTP/2. With about 6 tabs open, the app would freeze with no error.
- **Every event has a number.** After a lost connection or an app restart (an update), the page asks for everything after the last number it saw and catches up without a reload. If the gap is too old, the page loads the current state again.
- **While the app can't be reached,** the page shows a calm banner and keeps trying. When the app was stopped or crashed, an already open tab replaces its content with a small page of its own (it can't load a new one): the app is not running, the command to start it and `wfm logs` for the reason. It tries again every second, so there is no Try again button, and it comes back by itself, with everything typed on the page, when the app runs again. After Stop wfm it only says how to start it again; after Restart it waits and comes back where the user was (`docs/ui/pages/stopped.html`).
- A browser without SharedWorker falls back to asking every second. There each tab decides alone, so a notification can come from every tab that is not in front, and after Stop wfm a tab may say "not running" instead of "stopped". Every current desktop browser has SharedWorker.
- Modules never see which way is used: it sits in one small layer of the page, so it can change later.
- The shared stream reaches hidden tabs right away in Chrome and Edge, also after more than 5 minutes hidden, minimized or behind other apps: no event lost, under half a second late. Notifications from hidden tabs work in both. A notification that replaces an older one with the same tag pops up again only with `renotify`; without it, Edge only updates it quietly in the notification center. Firefox is not tested yet.

| Approach | Trade-off | Decision |
|---|---|---|
| One stream shared by all tabs, asking every second as fallback | real push, no tab limit; a small shared script to write | **chosen** |
| Asking every second (the old tool) | simplest, but hidden tabs may be slowed to once a minute | fallback only |
| One stream per tab | real push, but the app freezes at about 6 tabs | rejected |

## What the app draws and what the module draws

A task page has two layers.

- **The app draws the frame**, the same on every page:
  - the top bar, the side list, the tool strip and its panels, notices and dialogs,
  - **a task's overview** (its steps, and in each step what waits for the user),
  - **what waits for the user**, one shared block (`request`): a question, an error with Try again and Skip this step (and the raw error folded under Details, with Copy details), a step paused by the AI's plan limit or an expired login (`02-agents-and-actions.md`), the agent listening after Stop, the agent asking questions (one at a time with tabs (1) (2) (3), choices or a field, Send answers once all are answered), the agent needing the user to do something by hand (its words, an optional list, Done, Didn't work). It sits in the step it belongs to: in the step's card on the overview and, on an agent's page, in its log.
- **The module draws only its own step page**: its list on the left, the page content and Previous / Next. It builds them from the shared blocks, so a new module looks like review and diff without copying them.
- **Why:** questions, errors and Stop look and work the same in every module, including modules written by others. No module can hide them: the overview is always the app's own page.
- **Still customizable:** a module adds its own blocks, and replacing one block (for example the top bar) is still possible (who may do it: topic 5). The whole shell can be replaced too, if the new one keeps the required spots (`06-modules-and-folders.md`, "The shell").

| Approach | Trade-off | Decision |
|---|---|---|
| The app draws the frame, the module draws its step from shared blocks | one way to answer and stop everywhere; new modules get the frame for free | **chosen** |
| Each module draws its own frame | more freedom, but a different top bar and a different way to answer a question in every module | rejected |

## How parts come alive

Templates only draw. Anything a part does after it is drawn is a **behavior**, the way Phoenix LiveView hooks and Stimulus work.

- A template marks the behavior a part needs (`data-behavior="review.comment-box"`). The behavior is registered under the same kind of name and has up to three functions: `mounted` (start Monaco, listen to keys), `update` (take new data without redrawing) and `removed` (clean up).
- **Simple buttons need no script**: `data-action="task.finish"` is enough. The app sends the action to the server with the login cookie, which the server checks with the page's origin.
- **Live updates go to one part.** An event says "part X has new data". By default the app redraws only that part. If its behavior has `update`, the behavior gets the data instead, so the agent's text is added at the end and Monaco is not rebuilt.
- **Behaviors are replaced by name**, the same way as templates.

| Approach | Trade-off | Decision |
|---|---|---|
| Templates draw, named behaviors bring parts to life | keeps the templates; no outside code; most modules need almost no script | **chosen** |
| Web Components | built into the browser, but a name can be defined only once per page (no replacing) and Shadow DOM blocks the theme | rejected |
| A bundled framework (Preact, Lit) | strong, but outside code to keep updated and one more thing for module authors to learn | rejected |
| Redraw the whole page on every change | simplest, but Monaco, the cursor and half-typed text are lost | rejected |

## Templates, page data and a module's files

- **Templates are HTML files**, the way Knockout, Alpine and Vue do it: real HTML in a `<template name="...">` with a few `data-` attributes for the data: `data-text`, `data-if`, `data-each`, `data-part` (a child part), `data-attr`, `data-class` (a class from a field) and `data-icon` (an icon from the sprite). On a `<template>` element, `data-if`, `data-each` and `data-part` leave no element of their own around what they draw.
- **Texts come from language files.** No text the user sees is written in a template, a script or the Python that builds page data: it is looked up by key in the package's `locales/<language>.json`, so the page can be translated. The outer page (`src/wfm/core/page/page.html`) is a file too.
  - Behaviors find elements by `data-hook` names, never by a block's CSS classes.
  - The browser parses the HTML; the app only fills in plain text, so untrusted text can never become markup. Links starting with `javascript:` and `on...` attributes are refused.
  - Templates hold no logic. Anything decided ("done shows a check icon") comes already decided in the data.
  - A JavaScript template stays allowed for the rare part that really needs logic.
  - The server puts all templates a page needs into the page when it loads, so there are no extra requests.
- **The server builds the page data.** The module's Python side builds the tree of parts; the page only draws it and runs the behaviors. The server knows the task's state, so after a restart the page just asks again. Untrusted text is handled in one place, and modules are tested in Python without a browser.
- **A module's own blocks** sit in its own folder, for example `modules/review/blocks/`: per block a template (`.html`), its styles (`.css`) and, if needed, its behavior (`.js`). Every block, anywhere, has this shape (`06-modules-and-folders.md`).
- **Load order:** theme, shell, blocks, then the current module's files. Only the module of the current page is loaded. Everything is served by the app itself.
- **What loads later wins.** A project's own `wfm.shells.default.topbar` loads after the shell and replaces it (who may do that: topic 5).

| Approach | Trade-off | Decision |
|---|---|---|
| HTML template files with `data-` attributes | easy to read and edit, safe by build; a small filler to write | **chosen** |
| Templates written in JavaScript | full logic, but HTML hidden in code | only for the rare part that needs logic |
| The server builds the page data | one place for state and untrusted text; testable in Python | **chosen** |
| The page's script builds the layout from raw data (the old review tool) | more freedom on the page, but much JavaScript per module and layout logic split between two languages | rejected |

## Names and versions

- **A name is owner . kind . item, taken from the folders** (`06-modules-and-folders.md`, "Names"). Everything built into the app starts with `wfm.`: `wfm.shells.default.topbar`, `wfm.blocks.page-header`, `wfm.modules.review.blocks.comment-box`. An extension's parts start with its own name. So it is always clear what is built in and what is someone's own. A block's behavior has the block's name; page actions are named the same way (`wfm.task.finish`).
- **Replacing keeps the name**: a project's own top bar is the file `blocks/wfm.shells.default.topbar.html`. Nobody else may add new names under `wfm.`; the app refuses them.
- **Stable names**: everything under `wfm.shells.default.` and `wfm.blocks.` (blocks and behaviors) with their data fields, listed in one place. A module's own parts are internal unless the module marks one as stable.
- **Every stable block has a version.** Adding a field keeps it; removing or renaming something raises it. A replacement says which version it was made for. If it is older, the health box says so calmly ("your `wfm.shells.default.topbar` was made for version 2, now 3") and the page still works. A replacement of a name that no longer exists is reported the same way, never ignored silently. This is how WooCommerce handles shops' own copies of its templates.
