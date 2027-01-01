/*
 * Tasks and merge requests in groups: the side list on Home and on a task's pages.
 *   groups  [{ title, items: [{ title, detail, state, icon, href, current }], more, clearCount }]
 *           state: a blocks/status state; icon instead of a state (a merge request);
 *           more: a link under the group, for example "Show all 24";
 *           tags: the names of its projects;
 *           current: the task open on this page;
 *           clearCount: the group's tasks can be deleted (Done): Clear all in its heading deletes all of them
 *           (this many, shown or not), and each row has a remove button under the mouse. Both ask first.
 *   empty   the line when there are no items at all
 */
(function () {
  "use strict";

  const html = ui.html;

  function row(item, canRemove) {
    const mark = item.icon
      ? html`<span class="task-list-icon">${ui.icon(item.icon)}</span>`
      : ui.use("status", { state: item.state, label: item.stateLabel });

    return html`
      <li>
        <a class="task-list-row${item.current ? " is-current" : ""}" href="${item.href || "#"}"${item.current ? html` aria-current="page"` : ""}>
          ${mark}
          <span class="task-list-text">
            <span class="task-list-title" data-tip-if-cut>${item.title}</span>
            ${item.detail ? html`<span class="task-list-detail" data-tip-if-cut>${item.detail}</span>` : ""}
            ${item.tags ? html`<span class="task-list-tags">${item.tags.map(function (tag) {
              return ui.use("tag", { label: tag, name: true });
            })}</span>` : ""}
          </span>
        </a>
        ${canRemove ? ui.use("button", { label: "Delete the task", icon: "xmark", iconOnly: true, small: true, look: "ghost", attrs: html`data-task-remove` }) : ""}
      </li>`;
  }

  ui.define("task-list", function (data) {
    const groups = (data.groups || []).filter(function (group) {
      return group.items.length;
    });
    if (!groups.length) {
      return html`<p class="task-list-empty">${data.empty || "No tasks yet."}</p>`;
    }

    return groups.map(function (group) {
      const clear = group.clearCount
        ? ui.use("button", { label: "Clear all", small: true, look: "ghost", attrs: html`data-task-clear="${group.clearCount}"` })
        : "";

      return html`
        <section class="task-list-group">
          <h2 class="task-list-heading small-heading"><span>${group.title}</span>${clear}</h2>
          <ul class="task-list-items">${group.items.map(function (item) {
            return row(item, Boolean(group.clearCount));
          })}</ul>
          ${group.more ? html`<a class="task-list-more" href="#">${group.more}</a>` : ""}
        </section>`;
    });
  });

  const DELETE_TEXT = "Their history and logs are deleted from your computer. Branches, commits and merge requests are not touched.";

  // Deleting done tasks asks first. The design mock takes the rows off the page; an empty group goes away.
  document.addEventListener("click", function (event) {
    const remove = event.target.closest("[data-task-remove]");
    const clear = event.target.closest("[data-task-clear]");
    const group = (remove || clear) ? (remove || clear).closest(".task-list-group") : null;
    if (!group) {
      return;
    }
    if (remove) {
      const item = remove.closest("li");
      ui.confirm({
        title: "Delete " + item.querySelector(".task-list-title").textContent.trim() + "?",
        text: "Its history and logs are deleted from your computer. Branches, commits and merge requests are not touched.",
        yes: "Delete"
      }, function () {
        item.remove();
        if (!group.querySelector(".task-list-items li")) {
          group.remove();
        }
      });

      return;
    }
    ui.confirm({
      title: "Delete all " + clear.dataset.taskClear + " done tasks?",
      text: DELETE_TEXT,
      yes: "Delete all"
    }, function () {
      group.remove();
    });
  });
}());
