/*
 * The project's actions (from its config), each with Run. An action with parameters opens a small form first.
 * An action that runs now in the chosen place has Stop instead of Run, and its name opens its log.
 *   items  [{ title, from, command, parameters, runAttrs, editAttrs, running, logHref, stopAttrs }]
 *          from: the extension it came with; it can't be edited, only copied;
 *          command: the command line, shown quiet; parameters: [blocks/field data];
 *          editAttrs: attributes for the Edit button (Make a copy for one from an extension), shown under the mouse;
 *          runAttrs: attributes for the Run button (the mock opens the run's log);
 *          running: what shows instead of the command while it runs ("Running for 12 min");
 *          logHref: its log; stopAttrs: attributes for Stop
 */
(function () {
  "use strict";

  const html = ui.html;

  function form(item) {
    return html`
      <div class="action-list-form" hidden>
        ${item.parameters.map(function (parameter) {
          return ui.use("field", parameter);
        })}
        <div class="action-list-buttons">
          ${ui.use("button", { label: "Run", icon: "play", look: "primary", small: true, attrs: item.runAttrs })}
          ${ui.use("button", { label: "Cancel", look: "ghost", small: true, attrs: html`data-action-cancel` })}
        </div>
      </div>`;
  }

  function editButton(item) {
    if (!item.editAttrs) {
      return "";
    }

    const label = item.from ? "Make a copy" : "Edit";
    const icon = item.from ? "copy" : "pen";

    return ui.use("button", { label: label, icon: icon, iconOnly: true, small: true, look: "ghost", attrs: item.editAttrs });
  }

  function row(item) {
    if (item.running) {
      return html`
        <li class="action-list-item is-running">
          <div class="action-list-row">
            <a class="action-list-text" href="${item.logHref || "#"}">
              <span class="action-list-title">${item.title}</span>
              <span class="action-list-detail" data-tip-if-cut>${item.running}</span>
            </a>
            ${ui.use("button", { label: "Stop", icon: "stop", small: true, attrs: item.stopAttrs })}
          </div>
        </li>`;
    }
    const hasForm = (item.parameters || []).length > 0;
    const runAttrs = hasForm ? html`data-action-form` : item.runAttrs;

    return html`
      <li class="action-list-item">
        <div class="action-list-row">
          <span class="action-list-text">
            <span class="action-list-title">${item.title}</span>
            <code class="action-list-command" data-tip-if-cut>${item.command}</code>
          </span>
          ${editButton(item)}
          ${ui.use("button", { label: "Run", icon: "play", small: true, attrs: runAttrs })}
        </div>
        ${hasForm ? form(item) : ""}
      </li>`;
  }

  ui.define("action-list", function (data) {
    return html`<ul class="action-list">${(data.items || []).map(row)}</ul>`;
  });

  // Run on an action with parameters opens its form; Cancel closes it.
  document.addEventListener("click", function (event) {
    const opener = event.target.closest("[data-action-form]");
    const cancel = event.target.closest("[data-action-cancel]");
    const item = (opener || cancel) ? (opener || cancel).closest(".action-list-item") : null;
    if (!item) {
      return;
    }
    item.querySelector(".action-list-form").hidden = Boolean(cancel);
    item.querySelector("[data-action-form]").hidden = !cancel;
    if (opener) {
      item.querySelector(".field-control").focus();
    }
  });
}());
