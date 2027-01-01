/*
 * What a chat keeps in sight right above the message box, one quiet row each:
 *   todo     { now, done, count, items: [{ text, state }] }  the AI's to-do list: what it is at, and how far; unfolds
 *            state: "done" | "running" | "todo"
 *   running  [{ text, time }]  commands the AI left running (a dev server, a monitor), each with Stop
 * Nothing shows when there is neither.
 */
(function () {
  "use strict";

  const html = ui.html;

  function todoItem(item) {
    const mark = item.state === "done"
      ? ui.icon("check", "work-bar-icon")
      : item.state === "running"
        ? ui.use("status", { state: "running", label: "Now" })
        : html`<span class="work-bar-empty"></span>`;

    return html`<li class="work-bar-item is-${item.state}">${mark}<span>${item.text}</span></li>`;
  }

  function todo(data) {
    return html`
      <details class="work-bar-todo">
        <summary class="work-bar-row">
          ${ui.icon("list-check", "work-bar-icon")}
          <span class="work-bar-text">${data.now}</span>
          <span class="work-bar-time">${data.done} of ${data.count}</span>
          ${ui.icon("chevron-down", "work-bar-chevron")}
        </summary>
        <ul class="work-bar-items">${data.items.map(todoItem)}</ul>
      </details>`;
  }

  function running(item) {
    return html`
      <div class="work-bar-row">
        ${ui.use("status", { state: "running", label: "Still running" })}
        <code class="work-bar-text" data-tip-if-cut>${item.text}</code>
        <span class="work-bar-time">${item.time}</span>
        ${ui.use("button", { label: "Stop this command", icon: "stop", iconOnly: true, small: true, attrs: html`data-work-stop` })}
      </div>`;
  }

  ui.define("work-bar", function (data) {
    const rows = (data.running || []).map(running);
    if (!data.todo && !rows.length) {
      return "";
    }

    return html`<div class="work-bar">${data.todo ? todo(data.todo) : ""}${rows}</div>`;
  });

  document.addEventListener("click", function (event) {
    const stop = event.target.closest("[data-work-stop]");
    if (!stop) {
      return;
    }
    const bar = stop.closest(".work-bar");
    stop.closest(".work-bar-row").remove();
    if (!bar.children.length) {
      bar.remove();
    }
  });
}());
