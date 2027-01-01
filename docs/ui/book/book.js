/*
 * The design book: every color, size, rule and block of the app on one page, each block drawn by its own code.
 * Design only. When the book and a page differ, the book shows how it should look, and the page is fixed.
 */
(function () {
  "use strict";

  const html = ui.html;
  const THEME_KEY = "wfm-design-theme";

  // --- small helpers ---

  /**
   * One example of a block.
   *   label  what the example shows
   *   body   the block (HTML)
   *   look   words, any of: "half" (two in a row), "narrow" (as wide as the side list), "window" (a fixed height that
   *          blocks fixed to the window or filling it stay inside), "tall" (a taller window)
   */
  function example(label, body, look) {
    const looks = (look || "").split(" ");
    const has = function (word) {
      return looks.indexOf(word) !== -1;
    };
    const exampleClass = has("half") ? " is-half" : has("narrow") ? " is-narrow" : "";
    const stageClass = has("window") ? " is-window" + (has("tall") ? " is-tall" : "") : "";

    return html`
      <div class="book-example${exampleClass}">
        <span class="book-example-label">${label}</span>
        <div class="book-stage${stageClass}">${body}</div>
      </div>`;
  }

  function row(items) {
    return html`<div class="book-row">${items}</div>`;
  }

  function cssValue(name) {
    return window.getComputedStyle(document.documentElement).getPropertyValue(name).trim();
  }

  // --- example data, shared by several blocks ---

  const TRY_ITEMS = mock.tryItems;

  const STEP_PREVIEW = ui.use("agents", {
    items: [
      { name: "Claude", doing: "Editing Source/Import/Importer.cpp", state: "running", stateLabel: "Working" },
      { name: "Explore", helper: true, doing: "Looking for other callers of LoadAsset", state: "running", stateLabel: "Working" },
      { name: "Explore", helper: true, doing: "Read the import dialog and its tests", state: "done", stateLabel: "Done" }
    ]
  });

  const CHANGED = [
    { path: "Source/Import/Importer.cpp", added: 28, removed: 5 },
    { path: "Source/UI/ImportDialog.cpp", added: 9, removed: 2 },
    { path: "Tests/ImporterTests.cpp", added: 5, removed: 0 },
    { path: "Source/UI/Strings.h", added: 2, removed: 0 },
    { path: "Source/Core/AssetPath.h", added: 1, removed: 1 },
    { path: "Docs/Importer.md", added: 3, removed: 0 },
    { path: "Source/Import/Importer.h", added: 1, removed: 0 }
  ];

  const ERROR_DETAILS = "claude exited with code 1 after 4m 12s\n"
    + "Last lines:\n"
    + "  Error: socket hang up\n"
    + "wfm 0.1.0 · Windows 11 · Claude Code 2.1";

  const DENY_FOLLOW = mock.denyFollow;

  function garageLines(withThreads) {
    const threads = withThreads
      ? html`
        ${ui.use("thread", {
          kind: "draft",
          messages: [{ author: "You", tag: "Draft", text: "Can the message name the garage? A level can have several." }],
          buttons: [{ label: "Edit", icon: "pen", iconOnly: true }, { label: "Delete", icon: "trash", iconOnly: true }]
        })}`
      : "";

    return [
      { type: "gap", code: "9 lines" },
      { old: 10, new: 10, code: "void Garage::Park(Car& car)" },
      { old: 11, new: 11, code: "{" },
      { old: 12, new: 12, code: "    if (IsFull())" },
      { old: 13, new: 13, code: "    {" },
      { old: 14, type: "removed", code: "        return;" },
      { new: 14, type: "added", code: "        throw std::runtime_error(\"The garage is full\");", threads: threads },
      { old: 15, new: 15, code: "    }" },
      { old: 16, new: 16, code: "    Cars.push_back(car);" },
      { old: 17, new: 17, code: "}" }
    ];
  }

  // --- foundations ---

  const COLORS = [
    { group: "Surfaces", items: [
      { name: "--bg", meaning: "the page" },
      { name: "--panel", meaning: "cards, boxes, the side list" },
      { name: "--panel-border", meaning: "lines and borders" },
      { name: "--selected-bg", meaning: "the open row" },
      { name: "--button-border", meaning: "buttons, scrollbars" }
    ] },
    { group: "Text", items: [
      { name: "--text", meaning: "text" },
      { name: "--text-muted", meaning: "quiet text" },
      { name: "--link", meaning: "links" },
      { name: "--highlight", meaning: "a merge request's number" }
    ] },
    { group: "Meaning", items: [
      { name: "--primary-bg", meaning: "the one main button" },
      { name: "--accent", meaning: "the app's own green: focus, the eyebrow, the running light" },
      { name: "--warning", meaning: "needs your attention: waits for you, a warning" },
      { name: "--danger", meaning: "broken, deletes" },
      { name: "--ok", meaning: "it worked" }
    ] },
    { group: "The AI", items: [
      { name: "--ai", meaning: "the AI's words and cursor" },
      { name: "--ai-bg", meaning: "a chat with the AI" }
    ] },
    { group: "Changes", items: [
      { name: "--added-gutter", meaning: "an added line" },
      { name: "--added-bg", meaning: "an added line's background" },
      { name: "--removed-gutter", meaning: "a removed line" },
      { name: "--removed-bg", meaning: "a removed line's background" },
      { name: "--comment", meaning: "your comments on the code" }
    ] },
    { group: "Code", items: [
      { name: "--syn-keyword", meaning: "keywords" },
      { name: "--syn-string", meaning: "strings" },
      { name: "--syn-comment", meaning: "comments" },
      { name: "--syn-number", meaning: "numbers" },
      { name: "--syn-type", meaning: "types" },
      { name: "--syn-function", meaning: "functions" }
    ] }
  ];

  function colorsSection() {
    return COLORS.map(function (group) {
      return example(group.group, html`
        <div class="book-swatches">
          ${group.items.map(function (color) {
            return html`
              <div class="book-swatch">
                <span class="book-swatch-color" style="background: var(${color.name})"></span>
                <span class="book-swatch-text">
                  <code>${color.name}</code>
                  <span class="book-swatch-meaning">${color.meaning} · ${cssValue(color.name)}</span>
                </span>
              </div>`;
          })}
        </div>`);
    });
  }

  /** The text styles the blocks use today, biggest first. */
  const TYPE = [
    { name: "Home's question · 30", style: "font-family: var(--font-heading); font-size: 30px; font-weight: 600", text: "What do you want to do?" },
    { name: "Page title · 28", style: "font-family: var(--font-heading); font-size: 28px; font-weight: 600", text: "Fix importer crash" },
    { name: "Card title · 18", style: "font-family: var(--font-heading); font-size: 18px; font-weight: 600", text: "About this merge request" },
    { name: "Text · 15", style: "font-size: 15px", text: "The importer crashes when the asset path is empty." },
    { name: "Row text · 14", style: "font-size: 14px", text: "Add controller rumble" },
    { name: "Quiet line · 13", style: "font-size: 13px; color: var(--text-muted)", text: "Asks to run a command" },
    { name: "Small · 12.5", style: "font-size: 12.5px; color: var(--text-muted)", text: "Started 12 min ago" },
    { name: "Eyebrow · 12", style: "font-size: 12px; font-weight: 600; letter-spacing: 0.08em; text-transform: uppercase; color: var(--accent)", text: "Fix a bug" },
    { name: "Small heading · 11 (.small-heading)", style: "font-size: 11px; font-weight: 600; letter-spacing: 0.08em; text-transform: uppercase; color: var(--text-muted)", text: "Needs you" },
    { name: "Code · 13", style: "font-family: var(--font-code); font-size: 13px", text: "Source/Import/Importer.cpp" }
  ];

  function typeSection() {
    return [
      example("Fonts", html`
        <div class="book-type-row"><span class="book-type-name">Headings</span><span style="font-family: var(--font-heading); font-weight: 600">Montserrat</span></div>
        <div class="book-type-row"><span class="book-type-name">Text</span><span>Albert Sans</span></div>
        <div class="book-type-row"><span class="book-type-name">Code</span><code>Cascadia Mono, Consolas</code></div>`),
      example("Sizes in use", TYPE.map(function (type) {
        return html`<div class="book-type-row"><span class="book-type-name">${type.name}</span><span style="${type.style}">${type.text}</span></div>`;
      }))
    ];
  }

  function spacingSection() {
    const spaces = [1, 2, 3, 4, 5, 6, 7].map(function (step) {
      const name = "--space-" + step;

      return html`
        <div class="book-space-row">
          <code>${name} · ${cssValue(name)}</code>
          <span class="book-space-bar" style="width: var(${name})"></span>
        </div>`;
    });

    return example("Spacing is always one of these", spaces);
  }

  function shapeSection() {
    const corners = ["--radius-small", "--radius-card", "--radius-pill"].map(function (name) {
      return html`<span class="book-box" style="border-radius: var(${name})"><code>${name}</code></span>`;
    });

    return [
      example("Three corner sizes: fields and rows, cards and menus, buttons", row(corners)),
      example("One shadow, for what floats over the page", row(html`<span class="book-box" style="border-radius: var(--radius-card); box-shadow: var(--shadow-float)"><code>--shadow-float</code></span>`)),
      example("Motion", html`
        <div class="book-type-row"><code>--motion-fast · ${cssValue("--motion-fast")}</code><span class="muted">a short answer to a click: hover, a press, a tooltip</span></div>
        <div class="book-type-row"><code>--motion-normal · ${cssValue("--motion-normal")}</code><span class="muted">something opens or arrives: a panel, a notice</span></div>`)
    ];
  }

  function iconsSection() {
    const names = Array.prototype.map.call(document.querySelectorAll("symbol[id^='fa-']"), function (symbol) {
      return symbol.id.slice(3);
    }).sort();

    return example("Font Awesome Free, bundled in theme/icons.svg", html`
      <div class="book-icons">
        ${names.map(function (name) {
          return html`<span class="book-icon">${ui.icon(name)}${name}</span>`;
        })}
      </div>`);
  }

  const RULES = [
    "Calm. Less is more: no text the user doesn't need, no color without a reason. Things move only when the user waits for them (an agent at work, a lost connection) or as a short answer to something new (a notice arriving, a list folding).",
    "Cut text ends with \"...\" and shows in full in a tooltip (data-tip-if-cut).",
    "One block, one place. A thing that shows in two places is one block used twice. Never draw a block again inside another block or a page.",
    "Colors with meaning only. Amber = needs your attention (waits for you, a warning). Red = broken, or deletes. Green = the main button and the app's own accent (focus, the eyebrow, the running light). The comment color marks your comments on the code. Everything else is neutral; something that runs is a grey dot that breathes.",
    "Three corner sizes: --radius-small (fields, rows), --radius-card (cards, menus, dialogs), --radius-pill (buttons).",
    "Space between things (gaps, margins, the padding of a page, a card or a box) is always one of --space-1 to --space-7. Only a control's own inner padding (a button, a field, a menu row) may have its own size.",
    "One small heading: the .small-heading class (core/base.css), for group titles in lists, menus and panels.",
    "Scrollbars are thin and quiet: a rounded thumb, no track, no arrows (core/base.css).",
    "Button order: the main button sits at the outer edge of its row. In a row that starts on the left (a request in a step, a card, a form) it comes first; in a row on the right (a dialog, the composer, a setup page's Back and Continue) it comes last.",
    "Dialogs only for a choice the user must make before going on. Notes about the app go to notices; problems with the setup go to problems on Home."
  ];

  function rulesSection() {
    return html`<ol class="book-rules">${RULES.map(function (rule) {
      return html`<li>${rule}</li>`;
    })}</ol>`;
  }

  // --- the blocks, by chapter ---

  const CHAPTERS = [
    {
      title: "Foundations",
      sections: [
        { id: "rules", name: "Rules", draw: rulesSection },
        { id: "colors", name: "Colors", text: "Dark and light, in theme/colors.css. A theme replaces that file and keeps the names.", draw: colorsSection },
        { id: "type", name: "Type", draw: typeSection },
        { id: "spacing", name: "Spacing", draw: spacingSection },
        { id: "shapes", name: "Corners, shadow and motion", draw: shapeSection },
        { id: "icons", name: "Icons", draw: iconsSection }
      ]
    },
    {
      title: "The frame",
      sections: [
        {
          block: "app-frame",
          text: "The frame: top bar, side list (its edge drags to resize), page, a tool's panel (docked between the page and the strip; one at a time; its edge drags to resize; F fills the page, Esc brings it back), tool strip, floating things.",
          draw: function () {
            return example("Every page. Try the side list's edge and the tool strip.", ui.use("app-frame", {
              topbar: { projects: mock.projects, crumbs: [{ label: "Fix importer crash" }] },
              sidebar: ui.use("task-list", { groups: mock.taskGroups }),
              main: ui.use("column", { body: ui.use("page-header", { eyebrow: "Fix a bug", title: "Fix importer crash", text: "The importer crashes when the asset path is empty." }) }),
              strip: { tools: mock.tools }
            }), "window tall");
          }
        },
        {
          block: "topbar",
          text: "The bar on top: the project switcher, where the page is (crumbs split by a small dot; a crumb can be a menu), the page's own buttons; on the right, Settings and then Stop wfm, which asks first. A still amber dot on the task crumb when another task needs you and the task list is not on screen.",
          draw: function () {
            return [
              example("Home", ui.use("topbar", { projects: mock.projects })),
              example("A step's page: the task crumb and the step crumb are menus", ui.use("topbar", {
                projects: mock.projects,
                crumbs: [
                  { label: "Fix importer crash", menu: mock.openTaskMenu({ title: "Fix importer crash", state: "running", stateLabel: "Running" }), tip: "Switch task", dot: true },
                  { label: "Fix", menu: mock.taskStepsMenu("Fix"), tip: "Go to another step" }
                ],
                actions: [mock.taskMenu(false)]
              })),
              example("A merge request: the number in the highlight color, the author quiet", ui.use("topbar", {
                projects: mock.projects,
                crumbs: [{ label: "Garage capacity limit", number: "!127", note: "author.one" }]
              }))
            ];
          }
        },
        {
          block: "tool-strip",
          text: "The tool buttons on the right edge: Actions and Memory. A dot when something there waits for the user.",
          draw: function () {
            return [
              example("Closed", ui.use("tool-strip", { tools: mock.tools }), "half"),
              example("Actions open, a dot on Memory", ui.use("tool-strip", { tools: [{ icon: "terminal", label: "Actions", open: true }, { icon: "note-sticky", label: "Memory", dot: true }] }), "half")
            ];
          }
        },
        {
          block: "panel",
          text: "A tool's panel: a head with its title (a back button in a view opened from its list), Fill the page and Close, and the running mark while what it shows still runs; rows that do not scroll (where to run, search, filters); its content.",
          draw: function () {
            return [
              example("Actions", ui.use("panel", ui.panels.Actions("")), "half window"),
              example("Memory", ui.use("panel", ui.panels.Memory("")), "half window")
            ];
          }
        },
        {
          block: "column",
          text: "The page's one calm column next to the side list. With a box under it (the composer), the column scrolls on its own above the box, like a chat. With jump, Jump to the latest floats over the box once the user scrolls up.",
          draw: function () {
            return example("With a box under it", ui.use("column", {
              body: ui.use("activity", { items: [
                { message: "The importer is in Source/Import. Assets are loaded by LoadAsset." },
                { work: "Read 3 files and searched the code", state: "done", stateLabel: "Done", time: "1 min", actions: [{ kind: "read", target: "Source/Import/Importer.cpp" }] },
                { message: "The crash is in LoadAsset: it opens the path without checking it." }
              ] }),
              bottom: ui.use("composer", { note: "Ask how it goes. Claude keeps working while you ask.", placeholder: "Ask about the work", buttons: [{ label: "Stop", icon: "stop" }, { label: "Ask", icon: "paper-plane", look: "primary" }] })
            }), "window");
          }
        },
        {
          block: "page-header",
          text: "A page's head: a small line, the title, a sentence, quiet facts in a row; a thin line under it on pages read section by section.",
          draw: function () {
            return [
              example("A task", ui.use("page-header", {
                eyebrow: "Fix a bug", title: "Fix importer crash",
                text: "The importer crashes when the asset path is empty. It should show an error instead.",
                meta: [{ icon: "robot", text: "Claude · balanced", tip: "The AI and its level" }, { icon: "code-branch", text: "wfm/fix-importer-crash" }, { icon: "clock", text: "Started 12 min ago" }]
              })),
              example("A section, with the line under it", ui.use("page-header", { eyebrow: "Section 1", title: "Brief", divider: true }))
            ];
          }
        },
        {
          block: "nav-list",
          text: "Links in groups for the parts of one page; the open part is marked.",
          draw: function () {
            return example("Settings", ui.use("nav-list", { groups: [
              { title: "All projects", items: [{ label: "General", href: "#", current: true }, { label: "Notifications", href: "#" }, { label: "AI", href: "#" }, { label: "Workflows", href: "#" }] },
              { title: "This project", items: [{ label: "Project", href: "#" }, { label: "Git and hosts", href: "#" }] }
            ] }), "narrow");
          }
        }
      ]
    },
    {
      title: "Buttons and fields",
      sections: [
        {
          block: "button",
          text: "Every button and button-like link. One primary button per screen at most.",
          draw: function () {
            return [
              example("Looks", row([
                ui.use("button", { label: "Start", icon: "arrow-right", iconAfter: true, look: "primary" }),
                ui.use("button", { label: "Continue" }),
                ui.use("button", { label: "Cancel", look: "ghost" }),
                ui.use("button", { label: "Delete the task", icon: "trash", look: "danger" })
              ])),
              example("Small, for rows and cards", row([
                ui.use("button", { label: "Allow", look: "primary", small: true }),
                ui.use("button", { label: "Allow for this task", small: true }),
                ui.use("button", { label: "Deny", look: "ghost", small: true })
              ])),
              example("Only an icon (the label is the tooltip), with a menu, and a link", row([
                ui.use("button", { label: "Settings", icon: "gear", iconOnly: true }),
                ui.use("button", { label: "Task menu", icon: "ellipsis", iconOnly: true }),
                ui.use("button", { label: "Claude · balanced", icon: "robot", look: "ghost", small: true, menu: true }),
                ui.use("button", { label: "Open the diff", icon: "arrow-right", iconAfter: true, href: "#" })
              ])),
              example("Floating over the content, and tinted for a code line's Comment and Ask", row([
                ui.use("button", { label: "Jump to the latest", icon: "arrow-down", small: true, floating: true }),
                ui.use("button", { label: "Comment on this line", icon: "comment", iconOnly: true, small: true, floating: true, tint: "comment" }),
                ui.use("button", { label: "Ask Claude about this line", icon: "robot", iconOnly: true, small: true, floating: true, tint: "ai" })
              ]))
            ];
          }
        },
        {
          block: "button-row",
          text: "The one way to put buttons side by side; they wrap when the place is narrow. The main button sits at the outer edge: first in a row on the left, last in a row on the right.",
          draw: function () {
            return [
              example("On the left: a request, a card, a form", ui.use("button-row", { small: true, buttons: [
                { label: "Try again", icon: "rotate-right", look: "primary" },
                { label: "Skip this step" }
              ] }), "half"),
              example("On the right: a dialog, the composer", ui.use("button-row", { end: true, buttons: [
                { label: "Cancel", look: "ghost" },
                { label: "Throw it away", look: "danger" }
              ] }), "half")
            ];
          }
        },
        {
          block: "dropdown",
          text: "A button that opens a menu; stretched, it is a form field's pick from a list (the browser's own list can't take the theme).",
          draw: function () {
            return [
              example("A menu: details, a heading, a greyed item with its reason, a separator, a link", ui.use("dropdown", {
                button: { label: "Auto", icon: "wand-magic-sparkles", look: "ghost", small: true },
                width: 380,
                choose: true,
                items: [
                  { label: "Auto", detail: "Talk first; it starts a workflow, or leads the work itself", current: true },
                  { separator: true },
                  { label: "Fix a bug", detail: "Fix (strong) · Try it yourself · Diff" },
                  { label: "New feature", detail: "Questions (balanced) · Spec (strong) · Implement (strong) · Diff" },
                  { label: "Small tweak", detail: "Implement (balanced) · Diff" },
                  { label: "Look at my changes", detail: "Diff" },
                  { label: "Release check", detail: "Release check (fast)", disabled: true, tip: "Can't run: Static analysis needs pvs-studio." },
                  { separator: true },
                  { label: "Manage workflows", icon: "gear", href: "#" }
                ]
              }), "half"),
              example("Stretched, as a form field", ui.use("dropdown", {
                button: { label: "Balanced" }, stretch: true, choose: true,
                items: [{ label: "Fast" }, { label: "Balanced", current: true }, { label: "Strong" }]
              }), "half")
            ];
          }
        },
        {
          block: "field",
          text: "One form field with its label: a line, a longer text, a pick from a list (a stretched dropdown, each option may have a line under it), or a few switches. An amber warning under it says what is missing.",
          draw: function () {
            return [
              example("A line, with a hint", ui.use("field", { label: "Title", placeholder: "Run tests", hint: "What the Actions panel shows." }), "half"),
              example("Code", ui.use("field", { label: "Command", value: "Scripts/RunTests.bat {filter}", code: true }), "half"),
              example("A longer text", ui.use("field", { label: "What happened?", kind: "textarea", rows: 2, placeholder: "What you did and what you saw" }), "half"),
              example("A pick from a list", ui.use("field", { label: "Level", kind: "select", value: "Balanced", options: ["Fast", "Balanced", "Strong"] }), "half"),
              example("A pick with a line under each option", ui.use("field", { label: "Kind", kind: "select", value: "Diff", options: [
                { label: "Custom", detail: "An agent does what you write" },
                { label: "Diff", detail: "You read the changes and comment" }
              ] }), "half"),
              example("What is missing, instead of the hint", ui.use("field", { label: "Name", placeholder: "For example: Fix a bug", warning: "Give it a name." }), "half"),
              example("A few switches", ui.use("field", { label: "What it can use", kind: "switches", switches: [
                { label: "Read", on: true, locked: true },
                { label: "Change files", on: true },
                { label: "Run commands" }
              ] }), "half")
            ];
          }
        },
        {
          block: "field-group",
          text: "A few fields that belong together, in a thin box under a small title: one parameter of an action.",
          draw: function () {
            return example("An action's parameter", ui.use("field-group", {
              title: html`Parameter <code>{filter}</code>`,
              body: html`
                ${ui.use("field", { label: "What it is", value: "Which tests to run" })}
                ${ui.use("field", { label: "Allowed", kind: "select", value: "Letters, digits and _ - . / *", options: ["Letters, digits and _ - . / *", "One of a list"] })}`
            }), "half");
          }
        },
        {
          block: "switch",
          text: "An on / off switch for one thing; a locked one is greyed and can't change.",
          draw: function () {
            return example("On, off, locked", row([
              ui.use("switch", { label: "On", on: true }),
              ui.use("switch", { label: "Off" }),
              ui.use("switch", { label: "Read is always on", on: true, locked: true })
            ]));
          }
        },
        {
          block: "toggle-group",
          text: "A few pill buttons where one is picked.",
          draw: function () {
            return [
              example("Small: how to read a review", ui.use("toggle-group", { label: "How to read", small: true, items: [{ label: "Files", pressed: true }, { label: "Explanation" }] }), "half"),
              example("The verdict", ui.use("toggle-group", { label: "Verdict", items: [{ label: "Approve", icon: "check", pressed: true }, { label: "Request changes" }, { label: "Comment only" }] }), "half")
            ];
          }
        },
        {
          block: "search",
          text: "A search line with a magnifying glass, as tall as a small button.",
          draw: function () {
            return example("Filter a list", ui.use("search", { placeholder: "Filter 3 files", label: "Filter files" }), "narrow");
          }
        },
        {
          block: "command",
          text: "A terminal command with a copy button.",
          draw: function () {
            return example("Copy shows a check for a moment", ui.use("command", { text: "glab auth login --hostname gitlab.example.com" }));
          }
        },
        {
          block: "choices",
          text: "Pick one of a few ways to go on; the picked one opens its form.",
          draw: function () {
            return example("The end of a task in a worktree", ui.use("choices", { items: [
              { title: "Push and open a merge request", text: "The branch goes to the host, with a merge request into main.", icon: "cloud-arrow-up", selected: true,
                body: row(ui.use("button", { label: "Push and open", look: "primary", small: true })) },
              { title: "Keep the branch", text: "The worktree goes away, the branch stays.", icon: "code-branch" },
              { title: "Throw it away", text: "The branch and its changes are deleted.", icon: "trash", danger: true }
            ] }));
          }
        }
      ]
    },
    {
      title: "Marks and labels",
      sections: [
        {
          block: "status",
          text: "The small round mark for a state. Only needs you, failed and passed (a command that ended well) have color; only running moves, because the user waits for it.",
          draw: function () {
            const states = [
              ["running", "Running"], ["done", "Done"], ["passed", "Passed"], ["needs-you", "Needs you"], ["failed", "Failed"], ["stopped", "Stopped"],
              ["current", "Reading now"], ["read", "Read"], ["todo", "Not started"], ["info", "Good to know"]
            ];

            return example("Every state", row(states.map(function (state) {
              return html`<span class="book-row">${ui.use("status", { state: state[0], label: state[1] })}<span class="muted">${state[1]}</span></span>`;
            })));
          }
        },
        {
          block: "tag",
          text: "A small quiet label: Outdated, Draft, a watch-out's level. Filled, it sits inside a line of text, next to a comment's author.",
          draw: function () {
            return example("Grey, warning, danger, plain, filled", row([
              ui.use("tag", { label: "Outdated" }),
              ui.use("tag", { label: "Draft" }),
              ui.use("tag", { label: "Always" }),
              ui.use("tag", { label: "medium", look: "warning", icon: "triangle-exclamation", plain: true }),
              ui.use("tag", { label: "high", look: "danger", icon: "triangle-exclamation", plain: true }),
              ui.use("tag", { label: "Draft", filled: true })
            ]));
          }
        },
        {
          block: "location",
          text: "Where something is in the code, as a small chip.",
          draw: function () {
            return example("A line, and a line of an older version", row([
              ui.use("location", { path: "Source/Garage/Garage.cpp", line: 12 }),
              ui.use("location", { path: "Source/Garage/Garage.cpp", line: 12, note: "older version" })
            ]));
          }
        },
        {
          block: "progress-line",
          text: "A thin green light running along the top edge of something that runs now.",
          draw: function () {
            return example("On a running step", html`<div class="book-progress">${ui.use("progress-line")}</div>`);
          }
        },
        {
          block: "facts",
          text: "A few facts as label and value.",
          draw: function () {
            return example("About a merge request", ui.use("facts", { items: [
              { label: "Author", value: "author.one" },
              { label: "Branches", value: "feature/garage-capacity into main", code: true },
              { label: "Took", value: "11 min" }
            ] }));
          }
        }
      ]
    },
    {
      title: "Lists",
      sections: [
        {
          block: "task-list",
          text: "Tasks and merge requests in groups; the open task is marked; done tasks can be deleted one by one (under the mouse) or all at once (Clear all), both after a yes.",
          draw: function () {
            return [
              example("The side list", ui.use("task-list", { groups: mock.taskGroupsWithOpen({ title: "Fix importer crash", detail: "Fixing", state: "running", stateLabel: "Running" }) }), "narrow"),
              example("No tasks yet", ui.use("task-list", { groups: [], empty: "No tasks yet." }), "narrow")
            ];
          }
        },
        {
          block: "setting-list",
          text: "Settings in a box under a small heading, one per row: name, a short line and an amber warning on the left, the control on the right; quiet rows (turned off); a small form under a row; a toggle row opens its form with a click on its name. A button next to the heading adds one (New workflow); a status row says a state (Allowed).",
          draw: function () {
            return [
              example("Rows with controls, a warning and a quiet row", ui.use("setting-list", { title: "Notify me when", items: [
                { title: "A task needs you", text: "A question, a command to allow, a diff to look at", control: ui.use("switch", { label: "A task needs you", on: true }) },
                { title: "A task is done", control: ui.use("switch", { label: "A task is done", on: true }) },
                { title: "pvs-studio", code: true, text: "Static analysis", warning: "Not found. Set where it is.", control: ui.use("button", { label: "Set", small: true }) },
                { title: "Release check", tags: [{ label: "release-kit" }], text: "Turned off", quiet: true, control: ui.use("button", { label: "More", icon: "ellipsis", iconOnly: true, small: true }) }
              ] })),
              example("The list's own button next to the heading, a settled state, a path field in a row", ui.use("setting-list", {
                title: "Yours",
                control: ui.use("button", { label: "New workflow", look: "primary", small: true }),
                items: [
                  { title: "This browser", text: "Allows notifications from wfm", status: { state: "done", label: "Allowed" } },
                  { title: "clang-tidy", code: true, text: "Used by the Lint action",
                    control: ui.use("field", { value: "C:/Program Files/LLVM/bin/clang-tidy.exe", code: true, inline: true }) }
                ]
              }))
            ];
          }
        },
        {
          block: "action-list",
          text: "The project's actions with Run; Edit shows under the mouse; one that came with an extension has Make a copy instead; one with parameters opens a small form first; one that runs now has Stop instead, and its name opens its log.",
          draw: function () {
            return example("In the Actions panel", ui.use("action-list", { items: [
              { title: "Run tests", command: "Scripts/RunTests.bat {filter}", parameters: [{ label: "Filter", placeholder: "Importer" }] },
              { title: "Run the game", command: "Scripts/RunGame.bat", running: "You · 12 min", logHref: "#" },
              { title: "Package the game", from: "release-kit", command: "Scripts/Package.bat Shipping" }
            ] }), "half");
          }
        },
        {
          block: "run-list",
          text: "The runs of actions: Running (with Stop) and Earlier (Remove under the mouse, Clear all; both ask first, because they delete logs); each says who started it, when and where.",
          draw: function () {
            return example("In the Actions panel", ui.use("run-list", { groups: [
              { title: "Running", items: [{ title: "Run the game", detail: "You · 12 min · Project folder", state: "running", stateLabel: "Running", href: "#", button: { label: "Stop", icon: "stop" } }] },
              { title: "Earlier", clear: true, items: [
                { title: "Run tests · Importer", detail: "Claude · 10:42 · Fix importer crash", state: "failed", stateLabel: "Failed", href: "#", button: { label: "Remove", icon: "xmark", iconOnly: true } },
                { title: "Build", detail: "You · 09:15 · Project folder", state: "done", stateLabel: "Done", href: "#", button: { label: "Remove", icon: "xmark", iconOnly: true } }
              ] }
            ] }), "half");
          }
        },
        {
          block: "log",
          text: "A command's full log, never cut; important lines are marked and their count on top jumps to the next one.",
          draw: function () {
            return example("A test run", ui.use("log", { lines: [
              { text: "Running 14 tests in Importer" },
              { text: "[ OK ] Importer.LoadsTexture" },
              { text: "[FAILED] Importer.EmptyPathShowsError", important: true },
              { text: "  Expected an error, got a crash" },
              { text: "13 passed, 1 failed" }
            ] }));
          }
        },
        {
          block: "note-list",
          text: "Memory notes, newest first: title, the start of the text, one quiet line (kind, who decided it, when); a still dot on a note not opened yet; a click opens it in place with Edit and Delete.",
          draw: function () {
            return example("In the Memory panel", ui.use("note-list", { notes: [
              { title: "Tests run with RunTests.bat", text: "Use Scripts/RunTests.bat with a filter, never the IDE's runner.", kind: "How to", author: "You", when: "Today", isNew: true },
              { title: "No exceptions in the editor", text: "The editor code catches every error at the tool's edge.", kind: "Rule", author: "Claude", when: "Yesterday" }
            ] }), "half");
          }
        },
        {
          block: "try-list",
          text: "What to try by hand, numbered, one line each; an item can have a tag.",
          draw: function () {
            return example("Try it yourself", ui.use("try-list", { items: TRY_ITEMS.slice(0, 2).concat([{ text: "Import a level with 200 assets. It should take under 10 s.", tag: { label: "New" } }]) }));
          }
        },
        {
          block: "draft-list",
          text: "The drafts that will be published or sent, each with its place in the code.",
          draw: function () {
            return [
              example("Two drafts", ui.use("draft-list", { items: [
                { location: { path: "Source/Garage/Garage.cpp", line: 14 }, text: "Can the message name the garage? A level can have several." },
                { location: { path: "Tools/GarageEditor.cpp", line: 48 }, text: "This needs a try block now." }
              ] }), "half"),
              example("None", ui.use("draft-list", { items: [], empty: "No comments yet." }), "half")
            ];
          }
        },
        {
          block: "changed-files",
          text: "The files with the most changed lines (5 at most) and how many more, so a diff of thousands of files stays short. In a chat's Changes panel every file, each unfolds into its changes.",
          draw: function () {
            const view = ui.use("code-view", { edit: true, lines: [{ old: 23, type: "removed", code: "    return ReadAsset(path);" }, { new: 23, type: "added", code: "    return Fail(path);" }] });
            const unfolding = CHANGED.map(function (file, index) {
              return Object.assign({ view: view, open: index === 0 }, file);
            });

            return [
              example("The Diff step's preview", ui.use("changed-files", { files: CHANGED, href: "#" }), "half"),
              example("In a chat's Changes panel", ui.use("changed-files", { files: unfolding }), "half")
            ];
          }
        },
        {
          block: "file-tree",
          text: "Changed files as a folder tree with a filter; folders fold; a file shows its drafts count.",
          draw: function () {
            return example("Review Files", ui.use("file-tree", { current: "Source/Import/Importer.cpp", files: CHANGED.map(function (file, index) {
              return { path: file.path, href: "#", drafts: index === 0 ? 2 : 0 };
            }) }), "narrow");
          }
        },
        {
          block: "section-list",
          text: "A page's sections with their marks (read, reading now, not read, being written), numbers, steps a little in, groups that fold (rounds), the switch between Files and the AI's Explanation on top (with Files, the file tree in place of the sections) and the drafts count at the bottom.",
          draw: function () {
            return [
              example("A review being written", ui.use("section-list", {
                views: { current: "explanation", filesHref: "#", explanationHref: "#" },
                ai: "Claude",
                drafts: 2,
                draftsHref: "#",
                entries: [
                  { number: "1", label: "Brief", state: "done", href: "#" },
                  { number: "2", label: "Watch out", count: 1, state: "current", href: "#" },
                  { group: "Round 2", entries: [
                    { number: "1", label: "What's new", state: "todo", href: "#" },
                    { number: "2", label: "A full garage says so", state: "writing", href: "#", children: [{ number: "2.1", label: "Park throws when full", state: "todo", href: "#" }] }
                  ] },
                  { group: "Round 1", tag: "Outdated", muted: true, folded: true, entries: [{ number: "1", label: "Capacity limit", state: "todo" }] },
                  { number: "3", label: "Finish", state: "todo", href: "#" }
                ]
              }), "narrow"),
              example("Files: the changed files under the switch", ui.use("section-list", {
                views: { current: "files", filesHref: "#", explanationHref: "#" },
                files: { current: "Source/Import/Importer.cpp", files: CHANGED.slice(0, 3) },
                ai: "Claude",
                drafts: 2,
                draftsHref: "#"
              }), "narrow")
            ];
          }
        }
      ]
    },
    {
      title: "Tasks and agents",
      sections: [
        {
          block: "start-box",
          text: "Where the user writes to the AI, the same box on Home and in a chat: the text and the choices under it. Enter sends, Shift+Enter starts a new line. While the AI works, Stop takes Send's place until something is typed.",
          draw: function () {
            const choices = [mock.chat.projectChoice(["MyGame"]), mock.chat.modelChoice("Opus"), mock.chat.effortChoice, mock.chat.modeChoice("claude", "Manual")];

            return [
              example("Home", ui.use("start-box", { placeholder: "Describe a bug, a feature or a question", choices: choices.concat([mock.chat.worktreeChoice]) })),
              example("In a chat", ui.use("start-box", { chat: true, rows: 1, placeholder: "Reply to Claude", label: "Message", choices: choices, hint: "/ for commands, @ for files", facts: "38% of context used" })),
              example("In a chat, while the AI works", ui.use("start-box", { chat: true, rows: 1, stop: true, placeholder: "Reply to Claude", label: "Message", choices: choices })),
              example("After a command that can't work here", ui.use("start-box", { chat: true, rows: 1, text: "/theme", label: "Message", choices: choices, problem: "/theme works only in Claude Code's own terminal.", facts: "38% of context used" }))
            ];
          }
        },
        {
          block: "suggestions",
          text: "What the message box offers after / (commands and skills) or @ (files of the chat's projects), right above the box.",
          draw: function () {
            return example("After /", ui.use("suggestions", { items: [
              { name: "/compact", detail: "Summarize the conversation to free space", current: true },
              { name: "/brainstorming", detail: "Think an idea through before building it", from: "superpowers" }
            ] }));
          }
        },
        {
          block: "work-bar",
          text: "What a chat keeps in sight right above its box: the AI's to-do list, and the commands it left running, each with Stop.",
          draw: function () {
            return example("A to-do list and a dev server", ui.use("work-bar", {
              todo: { now: "Run the importer tests", done: 1, count: 2, items: [{ text: "Refuse an empty path", state: "done" }, { text: "Run the importer tests", state: "running" }] },
              running: [{ text: "npm run dev", time: "12 min" }]
            }));
          }
        },
        {
          block: "ask",
          text: "What the AI waits for in a chat, in the place of the message box: a permission, its questions, a plan. The answers are numbered rows, as in the AI's own terminal; the number keys, the arrows and Enter work too.",
          draw: function () {
            return [
              example("A permission", ui.use("ask", { questions: [{
                title: "Claude wants to run a command", text: "Run the importer tests to check the fix",
                body: ui.use("command", { text: "Scripts/RunTests.bat Importer" }),
                options: [{ label: "Yes" }, { label: "Yes, and don't ask again for Scripts/RunTests.bat in MyGame" }, { label: "No, and tell Claude what to do instead", write: "What should Claude do instead?" }]
              }] })),
              example("Several answers", ui.use("ask", { questions: [{
                title: "What else should I check?", options: [{ label: "The path exists", many: true }, { label: "The file type is right", many: true }]
              }] }))
            ];
          }
        },
        {
          block: "steps",
          text: "A task's steps joined by a line; the running or waiting one is an open card with a short preview, the running light, Stop while it runs, and a button to the step's full page. With the Auto lead: its reason under a step, planned steps faded with a dashed line, a tag such as Always.",
          draw: function () {
            return [
              example("Fix a bug, running", ui.use("steps", { steps: [
                { name: "Fix", state: "running", stateLabel: "Running", time: "6 min", page: "#", preview: STEP_PREVIEW },
                { name: "Try it yourself", state: "todo", stateLabel: "Not started" },
                { name: "Diff", state: "todo", stateLabel: "Not started" }
              ] })),
              example("Led by the Auto lead", ui.use("steps", { steps: [
                { name: "Measure", state: "done", stateLabel: "Done", time: "fast · 3 min", summary: "Level_Big imports in 48 s; 31 s of it is resolving dependencies.", reason: "First see where the time goes, before changing anything." },
                { name: "Speed up dependencies", state: "needs-you", stateLabel: "Needs you", time: "strong · 9 min", summary: "Wants to run a command", page: "#",
                  body: ui.use("request", { command: "Scripts/RunTests.bat Dependencies", buttons: [{ label: "Allow", look: "primary" }, { label: "Allow for this task" }, { label: "Deny", look: "ghost", follow: true }], follow: DENY_FOLLOW }) },
                { name: "Diff", state: "todo", stateLabel: "Planned", planned: true, tag: { label: "Always" }, reason: "You see every change before the task ends." }
              ] }))
            ];
          }
        },
        {
          block: "agents",
          text: "The agents on a step and what each does now; helpers sit under the main agent; a question or an error sits right under its row, so the other agents stay visible. In a narrow place what each does goes under its name by itself; with a title and links, it is the step page's side list.",
          draw: function () {
            return [
              example("In a step's card", STEP_PREVIEW, "half"),
              example("As a side list, with a title", ui.use("agents", { title: "Agents", items: [
                { name: "Claude", doing: "Showing the error in the import dialog", state: "running", stateLabel: "Working", href: "#", current: true },
                { name: "Explore", helper: true, doing: "Looking for other callers of LoadAsset", state: "running", stateLabel: "Working", href: "#" }
              ] }), "narrow")
            ];
          }
        },
        {
          block: "activity",
          text: "An agent's log, oldest first: its short messages and its work in bursts that unfold to every file read, edit, search and command; a helper's row links to its own log; what waits for the user sits under its burst; what was sent to the agent; rounds fold.",
          draw: function () {
            const steps = example("A step's log", ui.use("activity", { items: [
              { group: "Round 1", text: "Fixed the crash", folded: true, items: [{ message: "The crash is in LoadAsset." }] },
              { you: "Your diff comments", body: ui.use("draft-list", { items: [{ location: { path: "Source/UI/ImportDialog.cpp", line: 31 }, text: "Grey out Import while the path is empty." }] }) },
              { message: "I'll grey out Import while the path is empty." },
              { work: "Read 2 files", state: "done", stateLabel: "Done", time: "1 min", actions: [{ kind: "read", target: "Source/UI/ImportDialog.cpp" }, { kind: "search", target: "SetEnabled(" }] },
              { agent: "Explore", helper: true, work: "Read the strings in Strings.h", state: "done", stateLabel: "Done", href: "#" },
              { work: "Editing the import dialog", state: "running", stateLabel: "Working", open: true, actions: [{ kind: "edit", target: "Source/UI/ImportDialog.cpp", added: 4, removed: 1 }, { kind: "run", target: "Scripts/RunTests.bat Importer" }] }
            ] }));
            const chat = example("A chat: a dot starts each message and action of the AI; wfm's own lines have none", ui.use("activity", { items: [
              { sent: "Fix the crash on an empty path." },
              { work: "Read 2 files", state: "done", stateLabel: "Done", actions: [{ kind: "read", target: "Source/Import/Importer.cpp" }] },
              { say: html`<p>The crash is in <code>LoadAsset</code>. I'll return early there.</p>` },
              { change: { path: "Source/Import/Importer.cpp", added: 1, removed: 1, lines: [{ old: 23, type: "removed", code: "return ReadAsset(path);" }, { new: 23, type: "added", code: "return path.empty() ? Fail() : ReadAsset(path);" }] } },
              { command: "Scripts/RunTests.bat Importer", state: "passed", stateLabel: "Passed", time: "34 s", lines: ["14 passed, 0 failed"], more: 21 },
              { mark: "Codex goes on from here" },
              { work: "Reading Importer.cpp", state: "running", stateLabel: "Running" },
              { now: "Working", time: "6 s" }
            ] }));

            return [steps, chat];
          }
        },
        {
          block: "composer",
          text: "The box at the bottom of a workflow step (a chat has start-box) to talk to the AI while it works, with a line that says who reads the message and what happens.",
          draw: function () {
            return [
              example("While Claude works: Ask never stops the work, Stop does", ui.use("composer", { note: "Ask how it goes. Claude keeps working while you ask.", placeholder: "Ask about the work", buttons: [{ label: "Stop", icon: "stop" }, { label: "Ask", icon: "paper-plane", look: "primary" }] })),
              example("After Stop: Claude listens (on the task page too)", ui.use("composer", mock.listeningComposer()))
            ];
          }
        },
        {
          block: "request",
          text: "Something that waits for the user inside a step: a command to allow, an error (the raw error folded under Details, with Copy details), a pause by the AI's limit or an expired login, the agent needing you to do something by hand.",
          draw: function () {
            return [
              example("Asks to run a command (Deny opens a field)", ui.use("request", {
                title: "Claude wants to run a command",
                command: "Scripts/RunTests.bat Importer",
                buttons: [{ label: "Allow", look: "primary" }, { label: "Allow for this task" }, { label: "Deny", look: "ghost", follow: true }],
                follow: DENY_FOLLOW
              }), "half"),
              example("An error", ui.use("request", {
                title: "Fix stopped with an error",
                text: "Claude Code quit after 4 minutes. Try again picks up the same conversation and tells Claude what happened.",
                details: ERROR_DETAILS,
                buttons: [{ label: "Try again", icon: "rotate-right", look: "primary" }, { label: "Skip this step" }]
              }), "half"),
              example("Paused: the AI's usage limit", ui.use("request", {
                title: "Paused: Claude's limit is used up",
                text: "The limit resets at 15:40, and Claude goes on by itself then. Or go on now with Codex: it starts fresh with a short summary of the work so far.",
                buttons: [{ label: "Continue with Codex" }, { label: "Stop the task", look: "ghost" }]
              }), "half"),
              example("Paused: the login expired", ui.use("request", {
                title: "Paused: Claude's login expired",
                text: "Log in again in a terminal, then check again. Claude goes on where it stopped.",
                command: "claude auth login",
                buttons: [{ label: "Check again", icon: "rotate-right", look: "primary" }, { label: "Stop the task", look: "ghost" }]
              }), "half"),
              example("Asks you to do something by hand", ui.use("request", mock.asksYouRequest("#")))
            ];
          }
        },
        {
          block: "question-list",
          text: "Questions the AI asks, one at a time: tabs on top (a check once answered), choices to pick one (with Other, which opens a field) or a field to write in; Send answers shows only when all are answered.",
          draw: function () {
            return example("Questions", ui.use("question-list", {
              items: [
                { text: "When should the controller rumble?", choices: ["On every hit", "Only on hard hits", "On hits and on hard landings"] },
                { text: "How strong should it be?", choices: ["Soft", "Medium", "Strong"] },
                { text: "Anything else Claude should know?", placeholder: "Optional" }
              ],
              send: { label: "Send answers", icon: "paper-plane", look: "primary" },
              buttons: [{ label: "Skip the questions", look: "ghost" }]
            }));
          }
        },
        {
          block: "result",
          text: "The end of something: a check that draws itself, a title, facts, what comes next.",
          draw: function () {
            return example("A task is done", ui.use("result", {
              title: "Fix importer crash is done",
              text: "Claude changed 3 files. Pick what happens to the branch.",
              facts: { items: [{ label: "Branch", value: "wfm/fix-importer-crash", code: true }, { label: "Took", value: "11 min" }] }
            }));
          }
        }
      ]
    },
    {
      title: "Review and diff",
      sections: [
        {
          block: "card",
          text: "A titled box on a page.",
          draw: function () {
            return example("About this merge request", ui.use("card", { title: "About this merge request", text: "From the host.", body: ui.use("facts", { items: [{ label: "Author", value: "author.one" }] }) }));
          }
        },
        {
          block: "callout",
          text: "The one sentence to take away from a section.",
          draw: function () {
            return example("A review step", ui.use("callout", { text: "The garage now refuses a car loudly when it is full." }));
          }
        },
        {
          block: "code-view",
          text: "One file's changes with line numbers, colors and threads under lines; Side by side, Whole file and Comment on this file in its head; Comment and Ask the AI show on the line under the mouse.",
          draw: function () {
            return example("With a draft under a line", ui.use("code-view", { path: "Source/Garage/Garage.cpp", comments: true, ai: "Claude", lines: garageLines(true) }));
          }
        },
        {
          block: "thread",
          text: "A comment thread with a title row and a Hide button; each message is a soft box with its author on top; buttons under the messages. A chat with the AI has a box and Ask for the next question. What was sent to an agent (in its log) is a thread too: a title and what was sent, no Hide.",
          draw: function () {
            return [
              example("A discussion from the merge request", ui.use("thread", { kind: "discussion", location: { path: "Source/Garage/Garage.cpp", line: 12 }, messages: [{ author: "reviewer.one", text: "Should a full garage report an error instead of ignoring the car?" }], buttons: [{ label: "Reply", icon: "comment" }] }), "half"),
              example("Your draft", ui.use("thread", { kind: "draft", messages: [{ author: "You", tag: "Draft", text: "Can the message name the garage?" }], buttons: [{ label: "Edit", icon: "pen", iconOnly: true }, { label: "Delete", icon: "trash", iconOnly: true }] }), "half"),
              example("A chat with Claude, in the AI's color", ui.use("thread", { kind: "ai", ai: "Claude", title: "Watch out: the editor can close", messages: [{ author: "Claude", text: "Park now throws on a full garage. Nothing in the garage editor catches it." }, { author: "You", text: "Does anything else call Park?" }], ask: "Ask Claude about this line", buttons: [{ label: "Turn into comment", icon: "comment" }] }), "half"),
              example("New comment, and a question to Claude", html`${ui.use("thread", { kind: "new" })}${ui.use("thread", { kind: "ask", ai: "Claude" })}`, "half"),
              example("Sent to an agent: your message", ui.use("thread", { kind: "sent", title: "You", body: html`<p>How far are you? Anything risky so far?</p>` }), "half"),
              example("Sent by the main agent to a helper", ui.use("thread", { kind: "sent", fromAi: true, title: "Claude asked", body: html`<p>Find every caller of LoadAsset outside the importer.</p>` }), "half")
            ];
          }
        },
        {
          block: "watch-out",
          text: "A spot that deserves a closer look, with its level, plain words, technical details folded, and Go to code.",
          draw: function () {
            return example("Review", ui.use("watch-out", {
              level: { label: "medium", look: "warning" },
              title: "The garage editor can close on a full garage",
              text: "Park now throws when the garage is full. The garage editor calls Park without catching it.",
              details: "Garage::Park throws std::runtime_error. Both calls in Tools/GarageEditor.cpp run outside any try block.",
              location: { path: "Tools/GarageEditor.cpp", line: 48 },
              href: "#"
            }));
          }
        },
        {
          block: "explain-offer",
          text: "The Explanation tab before the user asks for it: what the AI would write and one button, Explain it; nothing runs until it is clicked.",
          draw: function () {
            return example("Review", ui.use("explain-offer", { title: "Let Claude explain this merge request", text: "A short brief, what to watch out for, and a walk through the 10 changed files, step by step.", href: "#" }));
          }
        },
        {
          block: "skeleton",
          text: "A grey placeholder in the shape of the part the AI makes now, with a soft light running across it.",
          draw: function () {
            return [
              example("A heading and a paragraph, with the AI's cursor", html`${ui.use("skeleton", { shape: "heading", cursor: ui.use("ai-cursor", { name: "Claude" }) })}${ui.use("skeleton", { shape: "lines", lines: 3 })}`, "half"),
              example("A callout and a file's changes", html`${ui.use("skeleton", { shape: "callout" })}${ui.use("skeleton", { shape: "code", lines: 4 })}`, "half")
            ];
          }
        },
        {
          block: "ai-cursor",
          text: "Where the AI writes now, like a co-editor in a shared document: a caret in the AI's color with a name flag; it blinks while the AI thinks and stays still while text arrives.",
          draw: function () {
            return example("Thinking, then typing", row([
              html`<span>The garage now${ui.use("ai-cursor", { name: "Claude" })}</span>`,
              html`<span>The garage now refuses${ui.use("ai-cursor", { name: "Claude", typing: true })}</span>`
            ]));
          }
        },
        {
          block: "pager",
          text: "Previous and Next at the bottom of the window; the section's name is in the tooltip.",
          draw: function () {
            return example("Review", ui.use("pager", { previous: { label: "Brief", href: "#" }, next: { label: "Park throws when full", href: "#" } }));
          }
        },
        {
          block: "section-page",
          text: "A page read section by section next to the section-list (the review, the diff); the section takes the whole width, Previous and Next stay at the bottom.",
          draw: function () {
            return example("A review's section", ui.use("section-page", {
              body: ui.use("prose", { paragraphs: [html`Instead of returning quietly, <code>Park</code> throws an error when the garage is full.`] }),
              pager: { previous: { label: "Brief", href: "#" }, next: { label: "Park throws when full", href: "#" } }
            }));
          }
        },
        {
          block: "prose",
          text: "The AI's plain words in a section: a few short paragraphs, code words as small chips; lead is the larger text that opens the Brief.",
          draw: function () {
            return [
              example("Lead, as in the Brief", ui.use("prose", { lead: true, paragraphs: ["The garage gets a size limit, and parking in a full garage now fails loudly."] }), "half"),
              example("Paragraphs", ui.use("prose", { paragraphs: [
                html`Instead of returning quietly, <code>Park</code> throws an error when the garage is full.`,
                html`Example: with capacity 2, the third <code>Park</code> call was ignored.`
              ] }), "half")
            ];
          }
        }
      ]
    },
    {
      title: "Messages",
      sections: [
        {
          block: "problems",
          text: "Problems with the setup, only when there are some; the title row folds the list.",
          draw: function () {
            return example("Home", ui.use("problems", { items: [
              { level: "error", text: "glab isn't logged in to gitlab.example.com, so merge requests are off.", command: "glab auth login --hostname gitlab.example.com" },
              { level: "error", text: "Claude Code isn't found on this computer.", action: { label: "AI settings", href: "#" } },
              { level: "info", text: "Git LFS isn't installed, so pictures stored with LFS show as text in diffs." }
            ] }));
          }
        },
        {
          block: "notices",
          text: "Short notes about the app, stacked bottom left; they slide in one after another.",
          draw: function () {
            return example("Any page", ui.use("notices", { items: [
              { text: "Lost the connection to wfm. Trying again...", waiting: true },
              { icon: "arrows-rotate", text: "An extension was updated. Restart wfm to use it.", buttons: [{ label: "Restart" }] }
            ] }), "window");
          }
        },
        {
          block: "dialog",
          text: "A choice over a dimmed page, only for a choice the user must make before going on. ui.confirm asks before something is deleted: Cancel and a red button.",
          draw: function () {
            return example("ui.confirm", html`<div inert>${ui.use("dialog", {
              title: "Delete Fix importer crash?",
              text: "The task and everything it made are deleted. This can't be undone.",
              buttons: [{ label: "Cancel", look: "ghost" }, { label: "Delete the task", look: "danger" }]
            })}</div>`, "window");
          }
        }
      ]
    }
  ];

  // --- the page ---

  function idOf(section) {
    return section.id || section.block;
  }

  function nav() {
    return ui.use("nav-list", { groups: CHAPTERS.map(function (chapter) {
      return {
        title: chapter.title,
        items: chapter.sections.map(function (section) {
          return { label: section.name || section.block, href: "#" + idOf(section) };
        })
      };
    }) });
  }

  function sectionHtml(section) {
    const title = section.block ? html`<code>${section.block}</code>` : section.name;

    return html`
      <section class="book-section" id="${idOf(section)}">
        <h3 class="book-section-title">${title}</h3>
        ${section.text ? html`<p class="book-section-text">${section.text}</p>` : ""}
        <div class="book-examples">${section.draw()}</div>
      </section>`;
  }

  /** Wide shows each block as wide as the book; Narrow puts it in a panel-wide column, to see how it fits there. */
  let isNarrow = window.location.search.indexOf("narrow") !== -1;

  function widthSwitch() {
    return html`
      <span class="book-width">
        ${ui.use("toggle-group", { label: "Width of the examples", small: true, items: [
          { label: "Wide", pressed: !isNarrow },
          { label: "Narrow", pressed: isNarrow, tip: "As wide as a panel" }
        ] })}
      </span>`;
  }

  function themeButton() {
    const isDark = document.documentElement.dataset.theme === "dark";

    return ui.use("button", { label: isDark ? "Light theme" : "Dark theme", icon: isDark ? "sun" : "moon", iconOnly: true, attrs: html`data-book-theme` });
  }

  function bookPage() {
    return html`
      <div class="book${isNarrow ? " is-narrow" : ""}">
        <aside class="book-nav">${nav()}</aside>
        <main class="book-main">
          <div class="book-head">
            ${ui.use("page-header", {
              eyebrow: "Design only",
              title: "Design book",
              text: "Every color, size, rule and block of wfm on one page, each block drawn by its own code. When a page and the book differ, the book is right and the page is fixed."
            })}
            ${widthSwitch()}
            ${themeButton()}
          </div>
          ${CHAPTERS.map(function (chapter) {
            return html`
              <section class="book-chapter">
                <h2 class="book-chapter-title">${chapter.title}</h2>
                ${chapter.sections.map(sectionHtml)}
              </section>`;
          })}
        </main>
      </div>`;
  }

  function applyTheme(theme) {
    document.documentElement.dataset.theme = theme;
    window.localStorage.setItem(THEME_KEY, theme);
  }

  function draw() {
    document.getElementById("app").innerHTML = bookPage().toString();
  }

  const savedTheme = window.localStorage.getItem(THEME_KEY);
  applyTheme(savedTheme || (window.matchMedia("(prefers-color-scheme: dark)").matches ? "dark" : "light"));
  draw();

  // The theme button draws the book again, so the color values in the swatches follow the theme.
  document.addEventListener("click", function (event) {
    const widthPill = event.target.closest(".book-width [data-toggle]");
    if (widthPill) {
      isNarrow = widthPill.textContent.trim() === "Narrow";
      document.querySelector(".book").classList.toggle("is-narrow", isNarrow);
    }
    if (event.target.closest("[data-book-theme]")) {
      applyTheme(document.documentElement.dataset.theme === "dark" ? "light" : "dark");
      const scroll = window.scrollY;
      draw();
      window.scrollTo(0, scroll);
    }
  });
}());
