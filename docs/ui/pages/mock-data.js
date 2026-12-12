/*
 * Example data and clicks more than one design page shares, kept in one place. Design only.
 */
(function () {
  "use strict";

  /** Which side-list group a task goes to by its state. */
  const GROUP_OF_STATE = {
    "needs-you": "Needs you",
    "failed": "Needs you",
    "running": "Running",
    "done": "Done"
  };

  const projects = [
    { name: "MyGame", path: "C:/Projects/MyGame", current: true },
    { name: "ShaderLab", path: "C:/Projects/ShaderLab", waits: true },
    { name: "BuildTools", path: "D:/Work/BuildTools" },
    { name: "OldPrototype", path: "C:/Projects/OldPrototype", missing: true }
  ];

  const taskGroups = [
    { title: "Needs you", items: [
      { title: "Fix importer crash", detail: "Ready for your review", state: "needs-you", stateLabel: "Needs you", href: "task.html" },
      { title: "Add controller rumble", detail: "Asks to run a command", state: "needs-you", stateLabel: "Needs you" },
      { title: "Update the build script", detail: "Stopped when wfm restarted", state: "needs-you", stateLabel: "Needs you" }
    ] },
    { title: "Running", items: [
      { title: "Review !127 Garage capacity limit", detail: "Preparing the review", state: "running", stateLabel: "Running", href: "review.html?state=writing" }
    ] },
    { title: "Merge requests", items: [
      { title: "!124 Faster shader cache", detail: "Waits for your review", icon: "code-compare" },
      { title: "!119 Fix HUD scaling", detail: "3 new comments", icon: "code-compare" }
    ] },
    { title: "Done", more: "Show all 24", clearCount: 24, items: [
      { title: "Explain the asset loader", detail: "Yesterday", state: "done", stateLabel: "Done" },
      { title: "Rename save slots", detail: "2 days ago", state: "done", stateLabel: "Done" }
    ] }
  ];

  /**
   * The side list as a task page sees it: the open task is marked and sits in the group of its state.
   *   openTask  { title, detail, state, stateLabel }
   */
  function taskGroupsWithOpen(openTask) {
    const groups = taskGroups.map(function (group) {
      const items = group.items.filter(function (item) {
        return item.title !== openTask.title;
      });

      return Object.assign({}, group, { items: items });
    });
    const target = groups.find(function (group) {
      return group.title === GROUP_OF_STATE[openTask.state];
    });
    target.items.unshift(Object.assign({ href: "task.html", current: true }, openTask));

    return groups;
  }

  /** The project's open tasks as menu items, for the task crumb in the top bar. */
  function openTaskMenu(openTask) {
    const items = taskGroupsWithOpen(openTask)
      .filter(function (group) {
        return group.title === "Needs you" || group.title === "Running";
      })
      .reduce(function (all, group) {
        return all.concat(group.items);
      }, [])
      .map(function (task) {
        return {
          label: task.title,
          detail: task.detail,
          current: task.current,
          dot: task.state === "needs-you" || task.state === "failed",
          href: task.current ? undefined : task.href || "task.html"
        };
      });

    return items.concat([{ separator: true }, { label: "New task", icon: "plus", href: "home.html" }]);
  }

  /** Whether a task other than the open one needs the user: the dot on the task crumb of a step's page. */
  function othersNeedYou(openTask) {
    return taskGroups.some(function (group) {
      return group.items.some(function (task) {
        return task.title !== openTask.title && (task.state === "needs-you" || task.state === "failed");
      });
    });
  }

  /**
   * The steps of the open task, Fix importer crash: the built-in Fix a bug workflow. Its custom step is named Fix
   * (implement.html is a custom step's page). The details are how the steps stand when the diff waits.
   */
  const TASK_STEPS = [
    { label: "Fix", detail: "Done", href: "implement.html" },
    { label: "Try it yourself", detail: "Done", href: "try.html" },
    { label: "Diff", detail: "Needs you", href: "diff.html" }
  ];

  /**
   * A step crumb's menu: the task's overview, then its steps; the open one is marked.
   *   steps        [{ label, detail, href }]
   *   currentStep  the label of the open step
   *   details      { stepLabel: detail }, optional: the steps' states when they differ from steps
   */
  function stepsMenu(steps, currentStep, details) {
    const items = steps.map(function (step) {
      const isCurrent = step.label === currentStep;
      const detail = details && details[step.label] ? details[step.label] : step.detail;

      return { label: step.label, detail: detail, current: isCurrent, href: isCurrent ? undefined : step.href };
    });

    return [{ label: "Overview", icon: "list-check", href: "task.html" }, { separator: true }].concat(items);
  }

  /** The step crumb's menu of the open task (Fix a bug). */
  function taskStepsMenu(currentStep, details) {
    return stepsMenu(TASK_STEPS, currentStep, details);
  }

  /** What to try by hand in the game after the importer fix, on the Try it yourself step. */
  const TRY_ITEMS = [
    { text: "Leave the asset path empty and press Import. An error should show under the path field, and nothing should crash." },
    { text: "Type a path that is right and press Import. The asset should import as before." },
    { text: "Clear the path again. The Import button should turn grey until you type something." }
  ];

  /** What the user wrote on Try it yourself when the fix didn't work; it starts the next round of Fix. */
  const TRY_NOTE = "The error goes away when I click outside the path field, and then Import still crashes.";

  /** The raw error under Details when the AI's process quit: what it printed last. */
  const CRASH_DETAILS = "claude exited with code 1 after 4m 12s\n"
    + "Last lines:\n"
    + "  Error: socket hang up\n"
    + "  at TLSSocket.socketOnEnd (node:_http_client:524:23)\n"
    + "wfm 0.1.0 · Windows 11 · Claude Code 2.1\n"
    + "Full log: %LOCALAPPDATA%\\wfm\\logs\\wfm.log";

  /** Deny on a command opens this: what the agent should do instead, sent with Send. */
  const DENY_FOLLOW = {
    field: { label: "What should Claude do instead?", kind: "textarea", rows: 2, placeholder: "Optional" },
    buttons: [{ label: "Send", icon: "paper-plane", look: "primary" }]
  };

  /** How long the mock shows "Sending..." before it opens the next page. */
  const SEND_DELAY_MS = 800;

  /**
   * Claude needs the user to do something by hand: here, close the editor so the build can replace a file. Any agent
   * can ask this at any time (look at the screen, close a program, push). The answer goes back to the same agent,
   * in the same step. Checking a change by hand is its own step, Try it yourself, with its own words.
   *   doneHref  where Done goes on this page
   */
  function asksYouRequest(doneHref) {
    return {
      title: "The editor has Importer.dll open, so the build can't replace it. Please close the editor.",
      buttons: [
        { label: "Done", icon: "check", look: "primary", href: doneHref },
        { label: "Couldn't do it", follow: true }
      ],
      follow: {
        field: { label: "What happened?", kind: "textarea", rows: 2, placeholder: "What you did and what you saw" },
        buttons: [{ label: "Send to Claude", icon: "paper-plane", look: "primary" }]
      }
    };
  }

  /**
   * The box after Stop: the agent stopped and listens. The same on the task page and on the step's page.
   * The main button is last, as in every box whose buttons sit on the right.
   */
  function listeningComposer() {
    return {
      state: "needs-you",
      note: "Claude stopped and listens. Your message goes to Claude.",
      placeholder: "Tell Claude what to change",
      buttons: [
        { label: "Skip this step", look: "ghost" },
        { label: "Go on without a message" },
        { label: "Send", icon: "paper-plane", look: "primary" }
      ]
    };
  }

  /** The task menu "..." in the top bar of a task's pages. A done task can only be deleted. */
  function taskMenu(isDone) {
    const endItems = isDone ? [] : [{ label: "End the task now", icon: "flag-checkered" }, { separator: true }];

    return ui.use("dropdown", {
      button: { label: "Task menu", icon: "ellipsis", iconOnly: true },
      items: endItems.concat([{ label: "Delete the task", icon: "trash", danger: true }]),
      align: "end",
      width: 240
    });
  }

  // Delete in the task menu asks first.
  document.addEventListener("click", function (event) {
    if (!event.target.closest(".menu-item[data-value='Delete the task']")) {
      return;
    }
    // The first menu in the crumbs is the project switcher, the second one is the task.
    const taskCrumb = document.querySelectorAll(".topbar-crumbs > .dropdown")[1];
    const title = taskCrumb.querySelector(".button-label").textContent;
    ui.showDialog({
      title: "Delete " + title + "?",
      text: "The task and everything it made are deleted. This can't be undone.",
      buttons: [{ label: "Cancel", look: "ghost" }, { label: "Delete the task", look: "danger" }]
    });
  });

  window.mock = {
    taskMenu: taskMenu,
    asksYouRequest: asksYouRequest,
    listeningComposer: listeningComposer,
    tryItems: TRY_ITEMS,
    tryNote: TRY_NOTE,
    sendDelayMs: SEND_DELAY_MS,
    crashDetails: CRASH_DETAILS,
    denyFollow: DENY_FOLLOW,
    stepsMenu: stepsMenu,
    taskStepsMenu: taskStepsMenu,
    projects: projects,
    taskGroups: taskGroups,
    taskGroupsWithOpen: taskGroupsWithOpen,
    openTaskMenu: openTaskMenu,
    othersNeedYou: othersNeedYou,

    /**
     * The tool strip on every page. Tasks are in the side list and agents on their step's page, so neither is a tool.
     */
    tools: [
      { icon: "terminal", label: "Actions" },
      { icon: "note-sticky", label: "Memory" }
    ]
  };
}());
