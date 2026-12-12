/*
 * The runs of actions: what runs now, then the earlier ones. A row opens the run's log; its button stops a run
 * or removes an earlier one from the list. Earlier runs can all be cleared at once.
 *   groups  [{ title, clear, items: [{ title, detail, state, stateLabel, href, button }] }]
 *           detail: who started it, when, where it runs; href: the run's log;
 *           button: blocks/button data at the end of the row (Stop, Remove); clear: the group has Clear all
 *   empty   the line when a cleared group has nothing left
 * Remove and Clear all delete logs from the user's computer, so both ask first (blocks/dialog).
 */
(function () {
  "use strict";

  const html = ui.html;

  function row(item) {
    return html`
      <li class="run-list-item">
        <a class="run-list-row" href="${item.href || "#"}">
          ${ui.use("status", { state: item.state, label: item.stateLabel })}
          <span class="run-list-text">
            <span class="run-list-title" data-tip-if-cut>${item.title}</span>
            <span class="run-list-detail" data-tip-if-cut>${item.detail}</span>
          </span>
        </a>
        ${item.button ? ui.use("button", Object.assign({ iconOnly: true, small: true, look: "ghost" }, item.button)) : ""}
      </li>`;
  }

  ui.define("run-list", function (data) {
    return html`${(data.groups || []).map(function (group) {
      if (!group.items.length) {
        return "";
      }
      const clear = group.clear
        ? ui.use("button", { label: "Clear all", small: true, look: "ghost", attrs: html`data-run-clear` })
        : "";

      return html`
        <section class="run-list-group">
          <h3 class="run-list-heading small-heading"><span>${group.title}</span>${clear}</h3>
          <ul class="run-list">${group.items.map(row)}</ul>
          <p class="run-list-empty muted" hidden>${data.empty || "No earlier runs."}</p>
        </section>`;
    })}`;
  });

  /** Takes the rows off the page (design mock); an empty group says so. */
  function removeRows(group, items) {
    items.forEach(function (item) {
      item.remove();
    });
    if (!group.querySelector(".run-list-item")) {
      group.querySelector(".run-list-empty").hidden = false;
      const clearButton = group.querySelector("[data-run-clear]");
      if (clearButton) {
        clearButton.hidden = true;
      }
    }
  }

  document.addEventListener("click", function (event) {
    const remove = event.target.closest("[data-run-remove]");
    const clear = event.target.closest("[data-run-clear]");
    const group = (remove || clear) ? (remove || clear).closest(".run-list-group") : null;
    if (!group) {
      return;
    }
    if (remove) {
      const item = remove.closest(".run-list-item");
      ui.confirm({
        title: "Remove " + item.querySelector(".run-list-title").textContent.trim() + " from the list?",
        text: "Its log is deleted from your computer. This can't be undone.",
        yes: "Remove"
      }, function () {
        removeRows(group, [item]);
      });

      return;
    }
    const items = Array.from(group.querySelectorAll(".run-list-item"));
    ui.confirm({
      title: "Clear all " + items.length + " earlier runs?",
      text: "Their logs are deleted from your computer. This can't be undone.",
      yes: "Clear all"
    }, function () {
      removeRows(group, items);
    });
  });
}());
