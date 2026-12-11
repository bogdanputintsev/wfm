/*
 * Where a task starts: what the user wants, in their words, and three choices under it.
 *   placeholder  the hint in the empty box
 *   choices      [blocks/dropdown data]: the workflow, the AI and its level, the folder
 * Start (or Ctrl+Enter) starts the task.
 */
(function () {
  "use strict";

  const html = ui.html;

  ui.define("start-box", function (data) {
    const choices = (data.choices || []).map(function (choice) {
      return ui.use("dropdown", Object.assign({ choose: true }, choice));
    });

    return html`
      <form class="start-box" onsubmit="return false">
        <textarea class="start-box-input" rows="3" placeholder="${data.placeholder}" aria-label="What do you want to do?"></textarea>
        <div class="start-box-bar">
          <span class="start-box-choices">${choices}</span>
          ${ui.use("button", { label: "Start", icon: "arrow-right", iconAfter: true, look: "primary", tip: "Ctrl+Enter", attrs: html`data-start` })}
        </div>
      </form>`;
  });
}());
