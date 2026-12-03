# 4. The page

Part of the architecture (step 1 of the roadmap in `../vision.md`). Agreed with the project owner on 2026-12-02. Builds on `01-core-model.md` to `03-git-and-hosts.md`.

## Layout

Each browser tab shows one project (`01-core-model.md`). Inside a tab:

- **Home page** (the hub): a top bar, a list on the left and the input box in the middle.
  - The list holds the project's tasks grouped as waiting for you, running, interrupted and done, plus the merge requests. "New task" sits on top.
  - The input box has the workflow (auto by default), the AI and level, and where the task works (project folder or worktree). Quick starts below it: fix a bug, new feature, small tweak, review an MR, just talk.
- **Task page**: the module's own page, with the shell's top on it.
  - **Review and diff stay as they are today**: the list of steps on the left with its marks and numbers, the page header, the drafts count, Previous and Next.
  - **The top bar**: hide-the-list button, the logo, then "project / task" (the review keeps its own heading: "Review !123 · title · author"). The logo and the project name lead home; there is no separate back button. On the right: the **Settings** button and the module's main button (Finish, Publish). Light or dark is a user setting, not a button.
  - **A thin bar under the top bar** shows the workflow's steps with the current one marked. It appears only when the task has more than one step. While an agent works, the agent's status shows on its right (what it does, tokens, time); when no agent works, there is no status.
- **Settings** (a page, designed later): user and project settings, among them **creating and editing workflows** and **defining actions**. These are setup work on a full page, not something done next to a task.

| Approach | Trade-off | Decision |
|---|---|---|
| A's home (task list on the left) with today's review and a new top | review stays as it is; the home list shows what waits at a glance | **chosen** |
| One side list that changes with the page (A) | one structure everywhere, but the review's list moves one level deeper | home page only |
| Task tabs under the top bar (B) | one click between tasks, but crowded after about 6, and closing a tab vs ending a task is unclear | rejected |
| Home dashboard with cards (C) | room for merge requests, but less clear than a list | top bar and steps bar only |

The final look is in `../design/` (see "The design folder" below).

## The tool strip

Like the tool window bar of a JetBrains IDE: a thin strip of icon buttons on the right edge of every page. An icon does nothing until clicked; then its panel opens next to the strip.

- **Tasks** is the first panel: every task of the project with its state, and a click opens the task. The panel is only a list; nothing is answered there.
- Each state has its own color **and its own shape**, so it reads without color too: waiting for you (yellow, "?"), running (teal ring), interrupted (red, "!"), done (green check).
- **Memory** and **Actions** are panels too, because they are used next to a task: look up a note, run the tests, read a log. **Agent activity** shows what the agent does in full. What each panel holds is decided with its module or service.

## When an agent asks a question

Calm by default: the app never pulls the user away from what they are doing.

- **The question of the task the user is looking at** shows as a card at the top of the page of the step that asks, and stays until answered. Questions come only from steps where the agent changes things (implement, a fix round), never from reading pages like the diff. The card's look will still change. It shows exactly what the agent wants (the full command, or the file and its change) and why, in the agent's words. The answers follow the AI chat:
  - **Allow**,
  - **Allow for this task** (like the chat's "don't ask again", but it ends with the task, because the app never writes to Claude's or Codex's settings),
  - **Deny**, with an optional line telling the agent what to do instead. Hidden on Codex, which cannot receive it (`test-findings.md` section 1).
- **A question or a finished step in another task** never pops up, moves or counts. The only sign is **one small still dot on the Tasks icon**, and only when another task needs the user. Someone who works on one task at a time never sees it.
- **The user chooses** in the user settings: the dot (default), the dot plus a browser notification while the tab is hidden, or nothing.
- The tab title does not change.
- Questions are always answered on their own task's page, never from a list.

| Approach | Trade-off | Decision |
|---|---|---|
| Tool strip with a Tasks panel, one still dot | calm; the user looks when they choose | **chosen** |
| A "Waiting" button with a count in the top bar | always in view, but a number is made to pull the eye and breaks focus | rejected |
| Popups or slide-ins for other tasks | nothing is missed, but every one breaks focus | rejected |
| A count in the tab title | seen from other programs, but one more thing pulling at the user | rejected |

## The design folder

- **The final look lives in `docs/design/`** as real HTML pages, built from the old review page's own stylesheet, colors, fonts and Font Awesome icons, so the current look is kept. Any agent reads the exact look from the code; anyone opens the pages in a browser. Artifacts and canvases are used only to choose between options.
- **Built close to the way the app will build pages** (they still use JavaScript templates and short names; the app uses HTML templates and `wfm.` names, see below):
  - `theme/` (colors, fonts, sizes, icons), `shell/` (the frame), `blocks/` (shared building blocks), `modules/<name>/` (a module's own parts).
  - **A page is data**: a tree of parts, each naming its template. **Templates** have a prefix (`shell.`, `blocks.`, `<module>.`); how they are written: "Templates, page data and a module's files" below. All text is escaped; HTML comes only from templates.
  - **Ways to customize:** a theme (colors, fonts, logo; a company look such as Green:Code is just a theme), a module's own templates in the frame's slots, or replacing one template by defining it under the same name. Which layer may replace what is part of the extension contract (topic 5).
- **The first job of step 2 (the new base):** turn the design pages into the app's real page files: HTML template files, `wfm.` names and behaviors, as decided below. Until then they stay JavaScript templates and show only the look; nobody copies their way of building pages into the app.
- **Review and diff keep today's look.** Agents do not redesign them; only the project owner asks for changes.
- **Shells only:** home, the task frame, panels, the question card, settings, setup pages, the health line, empty states. Later modules get their design right before they are built (vision section 9).
- `docs/design/` says how things look; the architecture documents say how they behave. When they disagree about behavior, the architecture documents win. The design is edited like code; tweaks are normal.

## Live updates

The page shows what happens as it happens: agent text, tool calls, approvals, logs, new merge requests.

- **One connection for all tabs of the app.** A small shared script in the browser (a SharedWorker) holds one Server-Sent Events stream to the app and hands each tab the events of its own project.
- Why not one stream per tab: without HTTP/2 a browser keeps at most 6 connections to one server, shared by all its tabs, and Python's built-in server has no HTTP/2. With about 6 tabs open, the app would freeze with no error.
- **Every event has a number.** After a lost connection or an app restart (an update), the page asks for everything after the last number it saw and catches up without a reload. If the gap is too old, the page loads the current state again.
- A browser without SharedWorker falls back to asking every second.
- Modules never see which way is used: it sits in one small layer of the page, so it can change later.
- **Open test:** does the shared stream reach hidden tabs right away in Chrome, Edge and Firefox (the dot and the notification without delay)?

| Approach | Trade-off | Decision |
|---|---|---|
| One stream shared by all tabs, asking every second as fallback | real push, no tab limit; a small shared script to write | **chosen** |
| Asking every second (the old tool) | simplest, but hidden tabs may be slowed to once a minute | fallback only |
| One stream per tab | real push, but the app freezes at about 6 tabs | rejected |

## What the app draws and what the module draws

A task page has two layers.

- **The app draws the frame**, the same on every task page:
  - the top bar,
  - the steps bar (it belongs to the task's workflow and spans several modules, because each step runs its own module),
  - one message spot at the top of the page for whatever needs the user: the agent's question card, or an error with Retry, Skip and Stop,
  - the tool strip and its panels.
- **The module draws only its own step**: the list on the left, the page content and Previous / Next. It builds them from the shared blocks, so a new module looks like review and diff without copying them.
- **Why:** questions, errors and Stop look and work the same in every module, including modules written by others. No module can hide them.
- **Still customizable:** a module adds its own templates, and replacing one template (for example the top bar) is still possible (who may do it: topic 5).

| Approach | Trade-off | Decision |
|---|---|---|
| The app draws the frame, the module draws its step from shared blocks | one way to answer and stop everywhere; new modules get the frame for free | **chosen** |
| Each module draws its own frame | more freedom, but a different top bar and a different way to answer a question in every module | rejected |

## How parts come alive

Templates only draw. Anything a part does after it is drawn is a **behavior**, the way Phoenix LiveView hooks and Stimulus work.

- A template marks the behavior a part needs (`data-behavior="review.comment-box"`). The behavior is registered under the same kind of name and has up to three functions: `mounted` (start Monaco, listen to keys), `update` (take new data without redrawing) and `removed` (clean up).
- **Simple buttons need no script**: `data-action="task.finish"` is enough. The app sends the action to the server with the session token.
- **Live updates go to one part.** An event says "part X has new data". By default the app redraws only that part. If its behavior has `update`, the behavior gets the data instead, so the agent's text is added at the end and Monaco is not rebuilt.
- **Behaviors are replaced by name**, the same way as templates.

| Approach | Trade-off | Decision |
|---|---|---|
| Templates draw, named behaviors bring parts to life | keeps the templates; no outside code; most modules need almost no script | **chosen** |
| Web Components | built into the browser, but a name can be defined only once per page (no replacing) and Shadow DOM blocks the theme | rejected |
| A bundled framework (Preact, Lit) | strong, but outside code to keep updated and one more thing for module authors to learn | rejected |
| Redraw the whole page on every change | simplest, but Monaco, the cursor and half-typed text are lost | rejected |

## Templates, page data and a module's files

- **Templates are HTML files**, the way Knockout, Alpine and Vue do it: real HTML in a `<template name="...">` with a few `data-` attributes for the data: `data-text`, `data-if`, `data-each`, `data-part` (a child part) and `data-attr`.
  - The browser parses the HTML; the app only fills in plain text, so untrusted text can never become markup. Links starting with `javascript:` and `on...` attributes are refused.
  - Templates hold no logic. Anything decided ("done shows a check icon") comes already decided in the data.
  - A JavaScript template stays allowed for the rare part that really needs logic.
  - The server puts all templates a page needs into the page when it loads, so there are no extra requests.
- **The server builds the page data.** The module's Python side builds the tree of parts; the page only draws it and runs the behaviors. The server knows the task's state, so after a restart the page just asks again. Untrusted text is handled in one place, and modules are tested in Python without a browser.
- **A module's page files** sit in its own folder, for example `modules/review/page/`: its templates (`.html`), its behaviors (`behaviors.js`) and its styles (`review.css`).
- **Load order:** theme, shell, blocks, then the current module's files. Only the module of the current page is loaded. Everything is served by the app itself.
- **What loads later wins.** A project's own `shell.topbar` loads after the shell and replaces it (who may do that: topic 5).

| Approach | Trade-off | Decision |
|---|---|---|
| HTML template files with `data-` attributes | easy to read and edit, safe by build; a small filler to write | **chosen** |
| Templates written in JavaScript | full logic, but HTML hidden in code | only for the rare part that needs logic |
| The server builds the page data | one place for state and untrusted text; testable in Python | **chosen** |
| The page's script builds the layout from raw data (the old review tool) | more freedom on the page, but much JavaScript per module and layout logic split between two languages | rejected |

## Names and versions

- **A name starts with its owner.** Everything built into the app starts with `wfm.`: `wfm.shell.topbar`, `wfm.blocks.page-header`, `wfm.review.comment-box`. An extension's parts start with its own name. So it is always clear what is built in and what is someone's own. The same rule covers templates, behaviors and actions (`wfm.task.finish`).
- **Replacing keeps the name**: a project's own top bar is defined as `wfm.shell.topbar`. Nobody else may add new names under `wfm.`; the app refuses them.
- **Stable names**: everything under `wfm.shell.` and `wfm.blocks.` (templates and behaviors) with their data fields, listed in one place. A module's own parts are internal unless the module marks one as stable.
- **Every stable template has a version.** Adding a field keeps it; removing or renaming something raises it. A replacement says which version it was made for. If it is older, the health line says so calmly ("your `wfm.shell.topbar` was made for version 2, now 3") and the page still works. A replacement of a name that no longer exists is reported the same way, never ignored silently. This is how WooCommerce handles shops' own copies of its templates.

## Left for later

- Vision: add SIL OFL 1.1 (fonts) and CC BY 4.0 (Font Awesome icons) to the allowed licenses; both are permissive and already used by the old tool.
