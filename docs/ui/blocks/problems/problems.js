/*
 * Things that stop wfm from working fully: a tool not logged in, an AI not found.
 * Shown on Home under the start box, only when there is something. The title row folds the list away.
 *   items   [{ level: "error" | "info", text, command, action }]
 *           error: something can't work until it is fixed; info: good to know, nothing is broken;
 *           command: a command to run in a terminal (blocks/command); action: one button under the text (blocks/button)
 *   folded  only the title row shows
 */
(function () {
  "use strict";

  const html = ui.html;
  const STATE_OF_LEVEL = { error: "failed", info: "info" };

  function problem(item) {
    const command = item.command ? ui.use("command", { text: item.command }) : "";

    return html`
      <li class="problems-item">
        ${ui.use("status", { state: STATE_OF_LEVEL[item.level] || "info", label: item.level === "error" ? "Needs fixing" : "Good to know" })}
        <div class="problems-body">
          <p>${item.text}</p>
          ${command}
          ${item.action ? html`<span>${ui.use("button", Object.assign({ small: true }, item.action))}</span>` : ""}
        </div>
      </li>`;
  }

  /** "2 to fix · 1 note": what is in the list, so the folded title still says enough. */
  function summary(items) {
    const errorCount = items.filter(function (item) {
      return item.level === "error";
    }).length;
    const noteCount = items.length - errorCount;
    const parts = [];
    if (errorCount) {
      parts.push(errorCount + " to fix");
    }
    if (noteCount) {
      parts.push(noteCount + (noteCount === 1 ? " note" : " notes"));
    }

    return parts.join(" · ");
  }

  ui.define("problems", function (data) {
    const items = data.items || [];
    if (!items.length) {
      return "";
    }

    return html`
      <section class="problems${data.folded ? " is-folded" : ""}" aria-label="Problems">
        <div class="problems-title-row">
          <button class="problems-toggle" type="button" aria-expanded="${data.folded ? "false" : "true"}" data-problems-toggle>
            <span class="problems-title">Problems</span>
            <span class="problems-summary">${summary(items)}</span>
          </button>
          ${ui.use("button", { label: "Check again", icon: "arrows-rotate", iconOnly: true, small: true })}
          ${ui.use("button", { label: "Show or hide", icon: "chevron-down", iconOnly: true, small: true, attrs: html`data-problems-toggle` })}
        </div>
        <div class="problems-content">
          <ul class="problems-list">${items.map(problem)}</ul>
        </div>
      </section>`;
  });

  document.addEventListener("click", function (event) {
    const toggle = event.target.closest("[data-problems-toggle]");
    if (!toggle) {
      return;
    }
    const section = toggle.closest(".problems");
    const isFolded = section.classList.toggle("is-folded");
    section.querySelector(".problems-toggle").setAttribute("aria-expanded", isFolded ? "false" : "true");
  });
}());
