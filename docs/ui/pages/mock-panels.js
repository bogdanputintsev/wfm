/*
 * What the Actions and Memory panels show in the design pages. Design only: example data and views.
 * A panel opens by its button on the tool strip (blocks/app-frame); its views open by clicks inside it.
 */
(function () {
  "use strict";

  const html = ui.html;

  // --- Actions ---

  /** Where an action runs: the project folder, or the worktree of one of the project's tasks. */
  const PLACES = {
    project: { label: "Project folder", detail: "C:/Projects/MyGame" },
    importer: { label: "Fix importer crash", detail: "Its worktree" },
    rumble: { label: "Add controller rumble", detail: "Its worktree" }
  };

  /** The mock's state: the chosen place, and which runs the user stopped. */
  const actionsState = { place: "project", stopped: {} };

  /** What runs now, by place: the run's id, who started it and since when. */
  const RUNNING = [
    { id: "game", action: "Run the game", title: "Run the game", place: "project", who: "You", since: "12 min" },
    { id: "tests-live", action: "Run tests", title: "Run tests · Importer", place: "importer", who: "Claude", since: "1 min" }
  ];

  function isRunning(run) {
    return !actionsState.stopped[run.id];
  }

  function runningHere(actionTitle) {
    return RUNNING.find(function (run) {
      return run.action === actionTitle && run.place === actionsState.place && isRunning(run);
    });
  }

  function actionItem(item) {
    const run = runningHere(item.title);
    if (!run) {
      const view = (item.from ? "copy:" : "edit:") + item.id;

      return Object.assign({}, item, { editAttrs: html`data-action-edit data-panel-view="${view}"` });
    }

    return Object.assign({}, item, {
      running: run.who + " · " + run.since,
      logHref: "#view:" + run.id,
      stopAttrs: html`data-run-stop="${run.id}"`
    });
  }

  const ACTIONS = [
    {
      id: "tests", title: "Run tests", command: "Scripts/RunTests.bat {filter}", runAttrs: html`data-panel-view="tests-live"`,
      parameters: [{ label: "Filter", placeholder: "Importer", hint: "Which tests to run. Empty runs all." }]
    },
    { id: "build", title: "Build", command: "Scripts/Build.bat Development", runAttrs: html`data-panel-view="build"` },
    { id: "game", title: "Run the game", command: "Scripts/RunGame.bat", runAttrs: html`data-panel-view="game"` },
    { id: "package", title: "Package the game", from: "release-kit", command: "Scripts/Package.bat Shipping" }
  ];

  /** The form for a new action, for changing one, or for a copy of one that came with an extension. */
  function actionEditor(action, isCopy) {
    const parameter = action && action.parameters ? action.parameters[0] : null;
    const title = isCopy ? "Copy of " + action.title : (action ? "Edit " + action.title : "New action");

    const isNew = !action || isCopy;

    return {
      title: title,
      back: { label: "Back to the actions", view: "" },
      note: isNew ? "Saved for MyGame only. Actions for every project are in Settings › All projects › Actions." : "",
      body: html`
        ${ui.use("field", { label: "Title", value: action ? action.title + (isCopy ? " (copy)" : "") : "", placeholder: "Run tests" })}
        ${ui.use("field", { label: "Command", value: action ? action.command : "", placeholder: "Scripts/RunTests.bat {filter}", code: true,
          hint: "A path with / starts in the project folder. A word in {} is a parameter." })}
        ${parameter ? html`
          <div class="panel-group">
            <span class="panel-group-title">Parameter <code>{filter}</code></span>
            ${ui.use("field", { label: "What it is", value: parameter.hint })}
            ${ui.use("field", { label: "Allowed", kind: "select", value: "Letters, digits and _ - . / *",
              options: ["Letters, digits and _ - . / *", "One of a list", "A path inside the task's folder"] })}
          </div>` : ""}
        ${ui.use("field", { label: "Important lines", value: action ? "Error|FAILED" : "", placeholder: "Error|FAILED", code: true,
          hint: "Log lines that match are marked, so you can jump to them." })}
        <div class="panel-buttons">
          ${ui.use("button", { label: "Save", look: "primary", small: true, attrs: html`data-panel-view=""` })}
          ${action && !isCopy ? ui.use("button", { label: "Delete", icon: "trash", look: "ghost", small: true, attrs: html`data-action-delete="${action.title}"` }) : ""}
        </div>`
    };
  }

  function placeMenu() {
    const item = function (key) {
      return { label: PLACES[key].label, value: key, detail: PLACES[key].detail, current: actionsState.place === key };
    };

    return html`
      <span class="panel-bar-label">Run in</span>
      <span data-run-in>
        ${ui.use("dropdown", {
          button: { label: PLACES[actionsState.place].label, look: "ghost", small: true },
          items: [item("project"), { heading: "A task's worktree" }, item("importer"), item("rumble")],
          choose: true,
          width: 280
        })}
      </span>`;
  }

  function runRows() {
    const running = RUNNING.filter(isRunning).map(function (run) {
      return {
        title: run.title, detail: run.who + " · " + run.since + " · " + PLACES[run.place].label,
        state: "running", stateLabel: "Running", href: "#view:" + run.id,
        button: { label: "Stop", icon: "stop", attrs: html`data-run-stop="${run.id}"` }
      };
    });
    const stopped = RUNNING.filter(function (run) {
      return !isRunning(run);
    }).map(function (run) {
      return {
        title: run.title, detail: run.who + " · stopped just now · " + PLACES[run.place].label,
        state: "stopped", stateLabel: "Stopped", href: "#view:" + run.id,
        button: { label: "Remove from the list", icon: "xmark", attrs: html`data-run-remove` }
      };
    });
    const remove = { label: "Remove from the list", icon: "xmark", attrs: html`data-run-remove` };
    const earlier = stopped.concat([
      { title: "Run tests · Importer", detail: "Claude · 4 min ago · Fix importer crash", state: "failed", stateLabel: "Failed", href: "#view:tests", button: remove },
      { title: "Build", detail: "The workflow · 20 min ago · Fix importer crash", state: "done", stateLabel: "Done", href: "#view:build", button: remove },
      { title: "Build", detail: "You · yesterday · Project folder", state: "done", stateLabel: "Done", href: "#view:build", button: remove }
    ]);

    return ui.use("run-list", {
      groups: [{ title: "Running", items: running }, { title: "Earlier", clear: true, items: earlier }]
    });
  }

  const TESTS_LOG = [
    { text: "Running 14 tests matching \"Importer\"" },
    { text: "[ OK ] Importer.LoadsTexture (12 ms)" },
    { text: "[ OK ] Importer.LoadsMesh (31 ms)" },
    { text: "[ OK ] Importer.KeepsFolderLayout (8 ms)" },
    { text: "[FAIL] Importer.RefusesEmptyPath", important: true },
    { text: "       Expected: ShowError(\"Choose a file to import first.\")" },
    { text: "       Actual:   ShowError(\"\")" },
    { text: "[ OK ] Importer.ReadsSettings (5 ms)" },
    { text: "[ OK ] Importer.SkipsHiddenFiles (4 ms)" },
    { text: "Error: 1 of 14 tests FAILED", important: true },
    { text: "Exit code 1" }
  ];

  const RUN_VIEWS = {
    tests: {
      title: "Run tests · Importer",
      facts: [
        { label: "Result", value: "Failed, exit code 1" },
        { label: "Started by", value: "Claude, 4 min ago" },
        { label: "Ran in", value: "Fix importer crash" },
        { label: "Took", value: "38 s" }
      ],
      lines: TESTS_LOG
    },
    "tests-live": {
      id: "tests-live",
      title: "Run tests · Importer",
      facts: [
        { label: "Result", value: "Running" },
        { label: "Started by", value: "Claude, 1 min ago" },
        { label: "Runs in", value: "Fix importer crash" }
      ],
      lines: TESTS_LOG.slice(0, 4)
    },
    build: {
      title: "Build",
      facts: [
        { label: "Result", value: "Done" },
        { label: "Started by", value: "The workflow, 20 min ago" },
        { label: "Ran in", value: "Fix importer crash" },
        { label: "Took", value: "1 min 12 s" }
      ],
      lines: [
        { text: "Building MyGame (Development, Win64)" },
        { text: "Compiling 3 changed files" },
        { text: "Linking MyGame.exe" },
        { text: "Build succeeded in 1 min 12 s" }
      ]
    },
    game: {
      id: "game",
      title: "Run the game",
      facts: [
        { label: "Result", value: "Running" },
        { label: "Started by", value: "You, 12 min ago" },
        { label: "Runs in", value: "Project folder" }
      ],
      lines: [
        { text: "Starting MyGame (Development)" },
        { text: "Loading level Garage_01" },
        { text: "Ready in 18.4 s, listening on port 7777" },
        { text: "Player connected" }
      ]
    }
  };

  function runPanel(view) {
    const run = RUN_VIEWS[view];
    const isLive = Boolean(run.id) && !actionsState.stopped[run.id];
    const button = isLive
      ? ui.use("button", { label: "Stop", icon: "stop", small: true, attrs: html`data-run-stop="${run.id}"` })
      : ui.use("button", { label: "Run again", icon: "rotate-right", small: true });
    const facts = isLive || !run.id ? run.facts : [{ label: "Result", value: "Stopped by you" }].concat(run.facts.slice(1));

    return {
      title: run.title,
      back: { label: "Back to the actions", view: "" },
      running: isLive,
      body: html`
        ${ui.use("facts", { items: facts })}
        <div>${button}</div>
        ${ui.use("log", { lines: run.lines })}`
    };
  }

  ui.panels.Actions = function (view) {
    if (RUN_VIEWS[view]) {
      return runPanel(view);
    }
    if (view === "new-action") {
      return actionEditor(null);
    }
    if (view.indexOf("edit:") === 0 || view.indexOf("copy:") === 0) {
      const id = view.slice(view.indexOf(":") + 1);

      return actionEditor(ACTIONS.find(function (action) {
        return action.id === id;
      }), view.indexOf("copy:") === 0);
    }

    return {
      title: "Actions",
      bar: [html`
        ${placeMenu()}
        <span class="panel-bar-end">${ui.use("button", { label: "New action", icon: "plus", small: true, attrs: html`data-panel-view="new-action"` })}</span>`],
      body: html`
        ${ui.use("action-list", { items: ACTIONS.map(actionItem) })}
        ${runRows()}`
    };
  };

  document.addEventListener("click", function (event) {
    if (!event.target.closest(".app-panel")) {
      return;
    }
    const stop = event.target.closest("[data-run-stop]");
    if (stop) {
      actionsState.stopped[stop.dataset.runStop] = true;
      const isLogOpen = Boolean(document.querySelector(".app-panel .panel-head [data-panel-view]"));
      ui.showPanelView(isLogOpen ? stop.dataset.runStop : "");
    }
    const remove = event.target.closest("[data-action-delete]");
    if (remove) {
      ui.confirm({
        title: "Delete " + remove.dataset.actionDelete + "?",
        text: "Workflow steps that run it will stop with an error until they get another action.",
        yes: "Delete"
      }, function () {
        ui.showPanelView("");
      });
    }
    const place = event.target.closest("[data-run-in] .menu-item");
    if (place) {
      actionsState.place = place.dataset.value;
      ui.showPanelView("");
    }
  });

  // --- Memory ---

  const KINDS = ["Rule", "How it works", "Decision", "How to", "Tech debt"];
  const ALL_KINDS = "All kinds";

  const NOTES = [
    {
      title: "Strings.h holds every text the user sees", kind: "How it works", author: "Claude", when: "5 min ago", isNew: true,
      text: "Every text shown to the user comes from Source/UI/Strings.h, so it can be translated. Never write a text straight into the code."
    },
    {
      title: "My quick test level is Garage_Test", kind: "How to", author: "You", when: "yesterday",
      text: "Open Content/Maps/Garage_Test to check garage changes quickly. It loads in 3 seconds instead of 40."
    },
    {
      title: "Run the importer tests with a filter", kind: "How to", author: "You", when: "3 days ago",
      text: "Scripts/RunTests.bat takes a filter, for example Importer. The full run takes 9 minutes, so run only the tests that matter first."
    },
    {
      title: "Import paths are relative to Content/", kind: "Rule", author: "You", when: "2 weeks ago",
      text: "The importer gets paths relative to the Content folder. Never pass a full path: LoadAsset adds the Content root itself."
    },
    {
      title: "The asset browser loads on the UI thread", kind: "Tech debt", author: "You", when: "last month",
      text: "Opening a folder with many assets freezes the editor for a few seconds. Move the loading to a worker when we touch the browser next time."
    },
    {
      title: "No exceptions in gameplay code", kind: "Rule", author: "You", when: "last month",
      text: "Gameplay code returns error codes. Exceptions are allowed only in tools, where a crash costs nothing."
    },
    {
      title: "Saves are JSON, not binary", kind: "Decision", author: "You", when: "2 months ago",
      text: "We keep save files as JSON so QA can read and edit them. The size is fine while a save stays under 1 MB."
    }
  ];

  function memoryFilters() {
    const kinds = [{ label: ALL_KINDS, current: true }, { separator: true }].concat(KINDS.map(function (kind) {
      return { label: kind };
    }));

    return html`
      <span data-note-kind>${ui.use("dropdown", { button: { label: ALL_KINDS, look: "ghost", small: true }, items: kinds, choose: true, width: 200 })}</span>`;
  }

  function newNotePanel() {
    return {
      title: "New note",
      back: { label: "Back to the notes", view: "" },
      body: html`
        ${ui.use("field", { label: "Title", placeholder: "What the note is about" })}
        ${ui.use("field", { label: "Note", kind: "textarea", rows: 6, placeholder: "What Claude should know" })}
        ${ui.use("field", { label: "Kind", kind: "select", value: "Rule", options: KINDS })}
        <div>${ui.use("button", { label: "Save", look: "primary", small: true, attrs: html`data-panel-view=""` })}</div>`
    };
  }

  ui.panels.Memory = function (view) {
    if (view === "new") {
      return newNotePanel();
    }

    return {
      title: "Memory",
      bar: [
        html`
          ${ui.use("search", { placeholder: "Search notes", attrs: html`data-note-search` })}
          ${memoryFilters()}
          ${ui.use("button", { label: "New note", icon: "plus", small: true, attrs: html`data-panel-view="new"` })}`
      ],
      body: ui.use("note-list", { notes: NOTES })
    };
  };

  /** Shows the notes that match the search and the kind. */
  function filterNotes() {
    const panel = document.querySelector(".app-panel");
    const search = panel.querySelector("[data-note-search]");
    if (!search) {
      return;
    }
    const words = search.value.trim().toLowerCase();
    const kind = panel.querySelector("[data-note-kind] .button-label").textContent.trim();
    let shownCount = 0;
    panel.querySelectorAll(".note-list-item").forEach(function (note) {
      const isShown = (kind === ALL_KINDS || note.dataset.kind === kind)
        && (!words || note.dataset.text.indexOf(words) !== -1);
      note.hidden = !isShown;
      shownCount += isShown ? 1 : 0;
    });
    panel.querySelector(".note-list-empty").hidden = shownCount > 0;
  }

  document.addEventListener("input", function (event) {
    if (event.target.matches("[data-note-search]")) {
      filterNotes();
    }
  });

  document.addEventListener("click", function (event) {
    if (event.target.closest("[data-note-kind] .menu-item")) {
      // After the menu has shown the new choice.
      window.setTimeout(filterNotes);
    }
  });
}());
