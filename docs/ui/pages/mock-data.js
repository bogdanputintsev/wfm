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

  /** The steps of the open task (Fix a bug) and where each one's page is. */
  const TASK_STEPS = [
    { label: "Implement", detail: "Done", href: "implement.html" },
    { label: "Diff", detail: "Needs you", href: "diff.html" }
  ];

  /**
   * The step crumb's menu on a step's page: the task's overview, then its steps; the open one is marked.
   *   details  { stepLabel: detail }, optional: the steps' states when they differ from TASK_STEPS
   */
  function taskStepsMenu(currentStep, details) {
    const steps = TASK_STEPS.map(function (step) {
      const isCurrent = step.label === currentStep;
      const detail = details && details[step.label] ? details[step.label] : step.detail;

      return { label: step.label, detail: detail, current: isCurrent, href: isCurrent ? undefined : step.href };
    });

    return [{ label: "Overview", icon: "list-check", href: "task.html" }, { separator: true }].concat(steps);
  }

  /** What to try by hand in the game after the importer fix: in Claude's request and on the Try it yourself step. */
  const TRY_ITEMS = [
    { text: "Leave the asset path empty and press Import. An error should show under the path field, and nothing should crash." },
    { text: "Type a path that is right and press Import. The asset should import as before." },
    { text: "Clear the path again. The Import button should turn grey until you type something." }
  ];

  /**
   * Claude needs the user to do something by hand: here, try the fix in the game it started. Any agent can ask this
   * at any time (look at the screen, close a program, push). The answer goes back to the same agent, in the same step.
   *   doneHref  where Done goes on this page
   */
  function asksYouRequest(doneHref) {
    return {
      title: "The fix is in and the game is running. Please try it:",
      body: ui.use("try-list", { items: TRY_ITEMS }),
      buttons: [
        { label: "Done", icon: "check", look: "primary", href: doneHref },
        { label: "Didn't work", follow: true }
      ],
      follow: {
        field: { label: "What happened?", kind: "textarea", rows: 2, placeholder: "What you did and what you saw" },
        buttons: [{ label: "Send to Claude", icon: "paper-plane", look: "primary" }]
      }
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
    tryItems: TRY_ITEMS,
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
