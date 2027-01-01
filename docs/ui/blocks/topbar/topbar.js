/*
 * The bar on top of every page.
 *   projects  none on Home and in a chat: a chat picks its projects itself. The project switcher of the older pages;
 *             its rows: [{ name, path, current, waits, missing }]
 *             current: the open project, with a button to its settings; waits: a task there needs the user;
 *             missing: its folder is gone, greyed, with a button to remove it from the list
 *   crumbs    where the page is, after the project: [{ label, href, menu, tip, number, note }]; the last one is the open page and has no link.
 *             number: shown before the label in the highlight color ("!127"); note: a muted word after it ("author.one").
 *             menu: blocks/dropdown items, so the crumb also switches to a neighbour (the task crumb lists the project's tasks).
 *             dot: another task needs the user; a small still dot after the task crumb, where the task list is not on screen.
 *             None on Home. A task's step: [{ label: "Fix importer crash", href: "task.html", menu }, { label: "Diff" }]
 *   actions   [HTML of blocks] on the right, before Settings: a task's menu, a step's main button
 *   noSidebar the page has no side list, so there is no button to show or hide it
 * On the right, always: Settings, then Stop wfm. Stop wfm (here or anywhere with [data-stop-app]) asks first.
 */
(function () {
  "use strict";

  const html = ui.html;
  const HOME = "home.html";
  const SETTINGS = "settings.html";

  function projectItems(projects) {
    return projects.map(function (project) {
      const item = { label: project.name, detail: project.path, current: project.current, dot: project.waits };
      if (project.current) {
        item.action = { icon: "gear", label: "Project settings" };
      }
      if (project.missing) {
        item.disabled = true;
        item.detail = "Folder not found";
        item.action = { icon: "xmark", label: "Remove from the list" };
      }

      return item;
    });
  }

  function crumbLabel(crumb) {
    if (crumb.menu) {
      return ui.use("dropdown", {
        button: { label: crumb.label, look: "ghost", tip: crumb.tip },
        items: crumb.menu,
        width: 320
      });
    }

    return crumb.href
      ? html`<a class="topbar-crumb" href="${crumb.href}">${crumb.label}</a>`
      : html`<span class="topbar-crumb is-current">${crumb.label}</span>`;
  }

  /** How many tasks run now, in the design mock. */
  const RUNNING_TASKS = 2;

  document.addEventListener("click", function (event) {
    if (event.target.closest("[data-stop-app]")) {
      ui.confirm({
        title: "Stop wfm?",
        text: "The " + RUNNING_TASKS + " running tasks stop too. They go on from where they were when wfm starts again.",
        yes: "Stop wfm"
      }, function () {});
    }
  });

  ui.define("topbar", function (data) {
    const projects = data.projects || [];
    const current = projects.find(function (project) {
      return project.current;
    }) || { name: "" };
    const switcher = !projects.length ? "" : ui.use("dropdown", {
      button: { label: current.name, look: "ghost", tip: "Switch project" },
      items: projectItems(projects),
      width: 320
    });
    const crumbs = (data.crumbs || []).map(function (crumb, index) {
      const number = crumb.number ? html`<span class="topbar-number">${crumb.number}</span>` : "";
      const note = crumb.note ? html`<span class="topbar-note">· ${crumb.note}</span>` : "";

      const dot = crumb.dot
        ? html`<span class="topbar-dot" role="img" aria-label="Another task needs you" data-tip="Another task needs you"></span>`
        : "";

      const label = crumb.dot ? html`<span class="topbar-crumb-marked">${crumbLabel(crumb)}${dot}</span>` : crumbLabel(crumb);

      const separator = switcher || index > 0 ? html`<span class="topbar-separator" aria-hidden="true"></span>` : "";

      return html`${separator}${number}${label}${note}`;
    });
    const sidebarToggle = data.noSidebar
      ? ""
      : ui.use("button", { label: "Show or hide the side list", icon: "bars", iconOnly: true, attrs: html`data-sidebar-toggle` });

    return html`
      <header class="topbar">
        ${sidebarToggle}
        <a class="topbar-wordmark" href="${HOME}">wfm</a>
        <span class="topbar-crumbs">
          ${switcher}
          ${crumbs}
        </span>
        <span class="topbar-actions">
          ${data.actions}
          ${ui.use("button", { label: "Settings", icon: "gear", iconOnly: true, href: SETTINGS })}
          ${ui.use("button", { label: "Stop wfm", icon: "power-off", iconOnly: true, attrs: html`data-stop-app` })}
        </span>
      </header>`;
  });
}());
