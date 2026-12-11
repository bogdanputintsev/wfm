# UI design

How the app looks. Each page here is a look-only mock: nothing talks to a server and nothing is saved. Build the real pages to look and behave like these. When a page and `../architecture/` disagree about behavior, the architecture wins.

Pages are drawn one at a time: a page is drawn, the project owner checks it, and only then the next one starts. Fonts and icons and their licenses: `THIRD_PARTY.md`.

## Open it

Open `pages/home.html` in a browser. At the bottom, a dashed design bar (not part of the app) picks the page's state and the theme. **X** and **C** go to the previous and next screen of all pages.

## Folders

| Folder | Holds |
|---|---|
| `theme/` | fonts, colors (`colors.css`, dark and light), sizes, corners and shadows (`theme.css`), icons (`icons.svg`, Font Awesome Free, bundled) |
| `core/` | what every page needs: safe HTML templates and blocks by name (`core.js`), base styles, tooltips, the list of pages and states (`pages.js`), the design bar (`page.js`, `design.css`; design only) |
| `blocks/<name>/` | one block per folder: `<name>.js` draws it, `<name>.css` styles it |
| `pages/` | one HTML file per screen; its states are in `core/pages.js` |

## Blocks

| Block | What it is | Used on |
|---|---|---|
| `app-frame` | the frame: top bar, side list (its edge drags to resize), page, a tool's panel (docked between the page and the strip; one at a time; its edge drags to resize; F fills the page, Esc brings it back), tool strip, floating things | every page |
| `topbar` | the bar on top: the project switcher, where the page is (crumbs split by a small dot; a crumb can be a menu: the task crumb switches tasks, a step's crumb goes to the task's overview or another step; a still amber dot on the task crumb's corner when another task needs you and the task list is not on screen), the page's own buttons; on the right, Settings and then Stop wfm, which asks first | every page |
| `tool-strip` | the tool buttons on the right edge: Actions and Memory | every page |
| `panel` | a tool's panel: a head with its title (a back button in a view opened from its list), Fill the page and Close, and the running mark before the title while what it shows still runs; rows that do not scroll (where to run, search, filters); its content | Actions, Memory |
| `action-list` | the project's actions with Run; Edit shows under the mouse; one that came with an extension has Make a copy instead of Edit; one with parameters opens a small form first; one that runs now in the chosen place has Stop instead, and its name opens its log | Actions |
| `nav-list` | links in groups for the parts of one page; the open part is marked | Settings |
| `setting-list` | settings in a box under a small heading, one per row: name, a short line and an amber warning on the left, the control on the right; quiet rows (turned off, replaced); a small form or a command under a row; a `toggle` row opens its form with a click on its name (a workflow's steps) | Settings, setup |
| `run-list` | the runs of actions: Running (with Stop) and Earlier (Remove on the row under the mouse, Clear all; both ask first, because they delete logs from the user's computer); a row opens the run's log; each says who started it, when and where | Actions |
| `log` | a command's full log, never cut; important lines are marked and their count on top jumps to the next one | Actions (a run) |
| `note-list` | memory notes, newest first: title, the start of the text, one quiet line (kind, who decided it, when); a still dot on a note not opened yet, gone once it is opened; a click opens it in place with Edit and Delete | Memory |
| `search` | a search line with a magnifying glass, as tall as a small button | file tree, Memory |
| `button` | every button and button-like link | everywhere |
| `status` | the small round mark for a state. Things that run use dots of one size: running (grey, breathes), done (a still, fainter grey), needs you (amber), failed (red), stopped (a grey square). Reading uses rings: current (a still ring with a dot: the section open now), read (a check), not started (an empty ring) | task list, steps, agents, activity, runs, section list |
| `dropdown` | a button that opens a menu; stretched, it is a form field's pick from a list (the browser's own list can't take the theme) | project switcher, start box, task menu, `field` |
| `command` | a terminal command with a copy button | problems, request, Settings › AI, setup |
| `task-list` | tasks and merge requests in groups; the open task is marked; done tasks can be deleted one by one (under the mouse) or all at once (Clear all), both after a yes | the side list on Home and on a task |
| `start-box` | where a task starts: the text and three choices | Home |
| `problems` | problems with the setup, only when there are some; the title row folds the list | Home |
| `notices` | short notes about the app, stacked bottom left; they slide in one after another | any page |
| `dialog` | a choice over a dimmed page; `ui.confirm` asks before something is deleted (Cancel and a red button) | any page |
| `field` | one form field with its label: a line, a longer text or a pick from a list (a stretched `dropdown`) | request, task done, forms in panels, Settings |
| `switch` | an on / off switch for one thing; a locked one is greyed and can't change | Settings › Notifications, the workflow editor |
| `page-header` | a page's head: a small line, the title, a sentence, quiet facts in a row | task, Settings, setup |
| `facts` | a few facts as label and value | result |
| `steps` | a task's steps joined by a line; the running or waiting one is an open card with a short preview, the green running light on top, Stop while it runs, and a button to the step's full page | task |
| `progress-line` | a thin green light running along the top edge of something that runs now | the running step card |
| `agents` | the agents on a step and what each does now; helpers sit under the main agent; a question or an error from an agent sits right under its row, so the other agents stay visible; stacked with links, it is the implement page's side list | steps (Implement), implement |
| `changed-files` | the files with the most changed lines (5 at most) and how many more, so a diff of thousands of files stays short | steps (Diff) |
| `activity` | an agent's log, oldest first: its short messages and its work in bursts ("Read 3 files") that unfold to every file read, edit, search and command; a helper's row links to the helper's own log; what waits for the user sits right under its burst; what was sent to the agent (your diff comments, Claude's job for a helper); rounds fold | implement |
| `composer` | the box at the bottom to talk to the AI while it works, with a line that says who reads the message and what happens; Ask never stops the work, Stop does and then the box talks to Claude | implement |
| `request` | something that waits for the user inside a step: a question, an error, the agent listening after Stop | steps, implement |
| `choices` | pick one of a few ways to go on; the picked one opens its form | task done, setup |
| `result` | the end of something: a check that draws itself, a title, facts, what comes next | task done, review published |
| `section-list` | a page's sections on the left with their marks (read, reading now, not read, being written), numbers, steps a little in, groups that fold (rounds), an optional block on top (the Files / Explanation switch) and the drafts count at the bottom | review (diff and spec next) |
| `explain-offer` | the Explanation tab before the user asks for it: what Claude would write and one button, Explain it; nothing runs until it is clicked | review, diff |
| `skeleton` | a grey placeholder in the shape of the part the AI makes now (a heading, a callout, a paragraph, a file's changes) with a soft light running across it; the real part takes its place | review being written (spec next) |
| `ai-cursor` | where the AI writes now, like a co-editor in a shared document: a caret in the AI's color with a "Claude" flag; it blinks while the AI thinks and stays still while text arrives | review being written (spec next) |
| `pager` | Previous and Next at the bottom of the window | review |
| `tag` | a small quiet label: Outdated, Draft, a watch-out's level | section list, thread, watch-out |
| `card` | a titled box on a page | review (Brief, Finish) |
| `callout` | the one sentence to take away from a section | review step, setup (the trust warning) |
| `location` | where something is in the code, as a small chip | thread, watch-out |
| `code-view` | one file's changes with line numbers, colors and threads under lines (the thread area keeps the line's color); Side by side, Whole file and Comment on this file in its head; Comment and Ask Claude show on the line under the mouse | review step, review Files |
| `thread` | a comment thread with a title row (Discussion, Your comment, Claude · title) and a Hide button; each message is a soft box with its author on top; buttons under the messages. Kinds: your draft, a discussion from the merge request, a chat with Claude (in the AI's color), an empty box to write in | code view, review Brief |
| `watch-out` | a spot that deserves a closer look, with its level, plain words, technical details folded, and Go to code | review |
| `toggle-group` | a few pill buttons where one is picked | review (Files / Explanation, the verdict) |
| `file-tree` | changed files as a folder tree with a filter (blocks/search); folders fold; a file shows its drafts count | review Files |
| `draft-list` | the drafts that will be published, each with its place in the code | review Finish, diff Finish, implement (the comments sent from the diff) |

## Rules

- **Calm.** Less is more: no text the user doesn't need, no color without a reason. Things move only when the user waits for them (an agent at work, a lost connection) or as a short answer to something new (a notice arriving, a list folding).
- **Cut text** ends with "..." and shows in full in a tooltip (`data-tip-if-cut`).
- **One block, one place.** A thing that shows in two places is one block used twice. Never draw a block again inside another block or a page.
- **Colors with meaning only:** amber = waits for you, red = broken, green = the one main button. Everything else is neutral.
- **Three corner sizes**: `--radius-small` (fields, rows), `--radius-card` (cards, menus, dialogs), `--radius-pill` (buttons).
- **Spacing** is always one of `--space-1` to `--space-7`.
- **Scrollbars** are thin and quiet: a rounded thumb, no track, no arrows (`core/base.css`).
- **Dialogs only for a choice** the user must make before going on. Notes about the app go to `notices`; problems with the setup go to `problems` on Home.

## Pages

On every page, the Actions and Memory buttons on the right edge open their panels; inside, a run opens its log, New action and Edit open an action's form, and New note opens a form.

| Page | States | By clicking |
|---|---|---|
| `diff.html` | Files (opens here), Explanation not asked yet, Brief, A step with code, Finish with comments (after Files), Finish without comments (after the explanation) | Files / Explanation, the step crumb's menu (Overview, Implement, Diff), Comment and Ask Claude on a code line, typing a note on Finish (Looks good, finish becomes Send to Claude), Send to Claude (then the task fixes the comments) |
| `home.html` | Normal, Problems (the health box: one line per cause, each with its fix), Notices, New project | the project switcher, the start box's three choices (a workflow that can't run is greyed, its tip says why), Start (the "another task is changing files here" dialog), Restart on a notice |
| `implement.html` | Running (live), Scrolled up to older work, You asked (Claude keeps working), A helper's own log, Asks to run a command, Stopped (listens to you), Failed, Done (the diff waits), Fixing your diff comments | an agent in the side list (its own log), a helper's row in the log, a burst's row (unfold), Round 1 (unfold), Ask (an answer while Claude works), Stop (Claude listens), Jump to the latest, Deny, the step crumb's menu |
| `review.html` | Files (opens here), Explanation not asked yet, Being written (live), Brief, Watch out, A step with code, Finish (after Files), Finish (after the explanation), Published | Explain it (starts the explanation), the section list and Previous / Next, Files / Explanation on top of the list, folding Round 1, folders in the file tree, Comment and Ask Claude on a code line (hover the line), Save draft, Cancel and Hide on a thread, the verdict, Publish (then Published) |
| `settings.html` | one state per group: All projects › General, Notifications, AI, Tools, Workflows, Actions, Extensions; This project › Project, Git and hosts, Workflows, Actions, Extensions; the workflow editor: New workflow (all projects), Edit workflow (Fix a bug, with tests) | the groups on the left, the AI wfm uses (the rows below show only that AI), Change on the levels (a small form), the notification switches, turning an extension off and Remove (asks first and says what goes with it and what can't run without it), Add extension (asks for trust; it goes where the page is), a workflow's or an action's `...` menu (Edit, Make a copy, Delete, Turn off), New workflow, a workflow's Edit and Make a copy (the editor; the top bar shows Settings › Workflows › its name), in the editor: a step's name row (opens and closes its form), Runs (the form fits what it runs), Level, Prompt, the What it can use switches, Go back to, Move up / Move down / Remove the step, Add a step, Save (says what is missing) and Cancel; Turn off / on and Delete in a workflow's `...` menu. The mock keeps what was saved until the page is loaded again. Stop wfm (asks first) |
| `setup.html` | 1 Introduction and trust, 1 Not now on the first project, 2 Host picked from the remote, 2 Host not supported, 2 Not a git repository, 3 AI, 3 AI on a later project, 4 Host login missing, 4 Can't go on, 5 Look and language | Not now, Trust and continue, Back and Continue (they walk through the pages), a host or an AI, the theme (the page changes right away), Open MyGame (goes to Home) |
| `stopped.html` | Not running (crashed; comes back by itself), After Stop wfm, Restarting | Copy on the command, Try again |
| `task.html` | Running, Asks to run a command, Step failed, Diff waits for you, Fixing your diff comments, Done | Stop on the running step (the agent listens: send a message, go on, or skip the step), Deny, the task crumb's menu (switch task), the task menu `...` and Delete (dialog), the three choices on Done, Throw it away (dialog) |

Every module has its full page and a short preview of it on the task page (a step's card); the card's full page button and the step's name open the full page. Plan is a step the AI does for itself after the spec; the user never acts on it, so it has no request.

**Live sections** (review now, spec later). The AI writes a page section by section, and the user can read what is ready. The section being written has a breathing mark in the list and shows what is written so far. The part the AI makes now is a `skeleton` in its shape with the `ai-cursor` at its start; text then arrives word by word with the cursor at its end, and a file's changes slide in whole. The agents are not shown here; they are on the step's page (Implement). There is no start button while it runs; the only button is the one that asks for it. A spec uses the same frame: its categories are the sections, and the user talks with the agent in threads.

**Files or Explanation.** On top of the section list the user picks Files (the plain file tree and one file's code) or Explanation (the AI's walk-through). A review opens on Files and runs no AI, so no tokens are spent. The Explanation tab offers one button, Explain it; only that starts Claude. Files stays usable while the explanation is written. Ask Claude on a line still works in Files for a small, cheap question. Finish keeps the list the user came from (the file tree or the explanation).

**Setup.** The first time a project opens, five short pages in one narrow column, the same for every project: trust, git host, AI, health check, look and language. A small "2 of 5" line above the title says where the user is; Back is on the left, the main button on the right. Trust comes first, because the project's own files can run commands through the AI. wfm uses one AI (the same one Settings › AI shows); a task only picks its level. The health check checks only what was picked and gives the exact command for what is missing; Continue needs git and the AI, while a missing host login only turns reviews and merge requests off. On a later project the pages come prefilled, so it is mostly Continue; a change there is for that project only.

**Settings.** One page with the groups on the left. The side headings say where a setting applies: All projects, or This project. wfm keeps nothing in the repository: every setting, workflow, action and note is the user's own, on this computer (a project, or team, layer may come later). Sharing happens through extensions: a zip or a pip package with actions, workflows and more; adding one asks for trust, because it runs code. Workflows, Actions and Extensions have a page in each section, and each page shows only its own items: All projects for every project, This project only for MyGame (both on this computer). New workflow, New action and Add extension save where the page is. Notifications: a dot on the task's name always shows; each kind of event can also show a browser notification. AI shows only the AI wfm uses: its login, what agents may do without asking and its levels. Themes from extensions are picked in General with the built-in ones. All projects › Workflows has two small headings, Yours and Built-in (no tags on the rows); only your own can be edited, a built-in one can be copied, and a copy is a new workflow with its own name. A workflow that came with an extension is on the page of the section the extension was added in; it changes only with the extension, so it can be copied or turned off, not edited. A turned off one is greyed. A few settings may differ for this project and read "Same as all projects". Actions are listed like workflows (title, command quiet, the `...` menu); they run from the Actions panel. Memory has no group: notes are added and changed in its panel. **The workflow editor** is a page of the same section: the name, one line on when to use it (Auto on Home reads it), and the steps in a straight line. Each step is a row with an arrow, its number, its name and one quiet line of what is set; a click on the row opens its form under it and closes the one that was open; another click closes it. The form: an optional name (Fix, when Implement runs twice), what it runs, the level, an agent step's prompt (the usual one, or Find the root cause first, which Debug uses) and what it can use (Read, always on and locked; switches for Change files, Run commands and each action of the workflow's section, all on by default; what is off the agent doesn't get at all, and what is on still follows the user's own AI permissions), an action's parameters (Run tests: filter, Lint: file), where another round goes back to (only on Diff, Try it yourself and actions, which can send the work back, and only to an earlier step that made the changes), and when to skip it, in plain words (not on Talk or Review, which are the reason for their workflow). A new step starts at its usual level (Try it yourself: fast; Spec, Plan, Implement: strong). The row's `...` menu moves or removes the step; Add a step lists the steps and the actions. Save and Cancel go back to the list; Save first says if the name or a step is missing. The top bar shows where it is: Settings › Workflows › the workflow's name (or New workflow).

**Panels.** Actions are for the whole project: Run in picks where (the project folder, the default, or one task's worktree). An action that runs there has Stop instead of Run. Below: what runs now anywhere in the project (with Stop), then earlier runs, which can be removed one by one or cleared. New action and Edit open a form (title, command, parameters, important lines); they are a shortcut to what Settings › Actions lists. A new action made in the panel is saved for MyGame only, and the form says so. An action that came with an extension has Make a copy instead of Edit. Each run says who started it, when and where; it opens its full log. Memory has search and the kind of note (Rule, How it works, Decision, How to, Tech debt); memory as a whole is to be rethought and may be dropped (vision section 8). A note's author is whoever decided it should exist: a note Claude writes because the user asked is the user's. No panel opens by itself. Agents are not a panel: they are on their step's page.

**Implement** works like a chat. The log opens at its newest end and stays there while Claude works; scrolled up, Jump to the latest brings the user back. The side list shows the agents: Claude and the helpers it started; each one opens its own log. At the bottom, the user can Ask how it goes: the answer comes from the log and the work goes on (how this runs without stopping Claude is for the architecture to settle). Stop stops Claude and its helpers; then the same box talks to Claude (Send, Go on, Skip this step). A question or an error sits in the log under its burst. A fix round from the diff is a new round in the same log; the earlier round folds.

**Diff** works like the review, but its comments are for Claude, not for a merge request. Finish with comments (or a note) sends them as one round of fixes: Implement runs again, and then the same diff opens again with all the task's changes. Finish without comments ends the step.

A task opens where the user is needed: a step page that waits for the user (diff, review) opens directly; otherwise the task opens on its overview (`task.html`). A task in the project folder ends with "Commit" or "Leave the changes uncommitted" instead of the branch choices. A task stopped when wfm restarted shows a `request` with Continue in its step, the same way as the failed step.
