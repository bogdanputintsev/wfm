/*
 * Settings in a box, one per row: the name and a short line on the left, the control on the right.
 * Also lists things that are set up one by one: workflows, extensions, tools.
 *   title    a small heading above the box (optional)
 *   control  HTML on the right of the heading, above the box: the list's own button (New workflow, Check again)
 *   items    [{ title, code, tags, text, warning, control, status, quiet, body }]
 *          title: the name; code: the name is a file or package name (fixed-width font);
 *          tags: [blocks/tag data] after the name; text: one muted line under it (text or HTML);
 *          warning: a line that says what is wrong, in amber;
 *          control: HTML on the right (a dropdown, a field, buttons);
 *          status: { state, label } on the right instead of a control: a settled state (blocks/status and its label);
 *          quiet: greyed (turned off, or replaced by your own copy);
 *          body: HTML under the row, shown by a [data-setting-open] button in the row (a small form), hidden again by
 *          [data-setting-close]; open: the body shows from the start (what to do to fix the row);
 *          toggle: a click on the row's name opens and closes the body, with a small arrow before it (a workflow's step);
 *          one at a time: opening one closes the other open one in the same list
 */
(function () {
  "use strict";

  const html = ui.html;

  function control(item) {
    if (item.status) {
      return html`<div class="setting-list-control">${ui.use("status", item.status)}${item.status.label}</div>`;
    }

    return item.control ? html`<div class="setting-list-control">${item.control}</div>` : "";
  }

  function row(item) {
    const tags = (item.tags || []).map(function (tag) {
      return ui.use("tag", tag);
    });
    const name = item.code ? html`<code class="setting-list-code">${item.title}</code>` : item.title;
    const classes = ["setting-list-item"];
    if (item.quiet) {
      classes.push("is-quiet");
    }

    const text = html`
      <span class="setting-list-title">${name}${tags}</span>
      ${item.text ? html`<span class="setting-list-detail">${item.text}</span>` : ""}
      ${item.warning ? html`<span class="setting-list-warning">${ui.icon("circle-exclamation")}${item.warning}</span>` : ""}`;
    const head = item.toggle
      ? html`
        <button class="setting-list-toggle" type="button" aria-expanded="${item.open ? "true" : "false"}" data-setting-toggle>
          ${ui.icon("chevron-right", "setting-list-arrow")}
          <span class="setting-list-text">${text}</span>
        </button>`
      : html`<div class="setting-list-text">${text}</div>`;

    return html`
      <li class="${classes.join(" ")}">
        <div class="setting-list-row">
          ${head}
          ${control(item)}
        </div>
        ${item.body ? html`<div class="setting-list-body"${item.open ? "" : html` hidden`}>${item.body}</div>` : ""}
      </li>`;
  }

  ui.define("setting-list", function (data) {
    const head = data.title || data.control
      ? html`
        <div class="setting-list-head">
          ${data.title ? html`<h2 class="setting-list-heading small-heading">${data.title}</h2>` : ""}
          ${data.control ? html`<div class="setting-list-head-control">${data.control}</div>` : ""}
        </div>`
      : "";

    return html`
      <section class="setting-list">
        ${head}
        <ul class="setting-list-items">${(data.items || []).map(row)}</ul>
      </section>`;
  });

  // A row's small form opens under it and closes again.
  document.addEventListener("click", function (event) {
    const toggle = event.target.closest("[data-setting-toggle]");
    if (toggle) {
      const willOpen = toggle.getAttribute("aria-expanded") !== "true";
      toggle.closest(".setting-list-items").querySelectorAll("[data-setting-toggle]").forEach(function (other) {
        const isOpen = other === toggle && willOpen;
        other.closest(".setting-list-item").querySelector(".setting-list-body").hidden = !isOpen;
        other.setAttribute("aria-expanded", isOpen ? "true" : "false");
      });

      return;
    }
    const open = event.target.closest("[data-setting-open]");
    const close = event.target.closest("[data-setting-close]");
    const item = (open || close) ? (open || close).closest(".setting-list-item") : null;
    if (!item) {
      return;
    }
    const body = item.querySelector(".setting-list-body");
    if (body) {
      body.hidden = Boolean(close) || !body.hidden;
    }
  });
}());
