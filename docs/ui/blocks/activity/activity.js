/*
 * What the agents did on a step, oldest first: the main agent's short messages and its work in bursts.
 * A burst is one row ("Read 3 files") that unfolds to every file read, edit, search and command.
 * Done bursts are folded; the one at work is open.
 *   items  [item], each one of:
 *     { message }  a short message from the main agent
 *     { you, body, fromAi }  what was sent to the agent: you is its title, body its content (HTML, for example
 *        blocks/draft-list); fromAi: the main agent sent it to a helper (the AI's color and mark, not the user's)
 *     { work, state, stateLabel, agent, helper, time, open, actions, body }  a burst of work
 *        work: what it did, or what it does now; state: a blocks/status state;
 *        agent: a helper agent's name, shown before work; helper: a burst of a helper, a little in;
 *        actions: [{ kind: "read" | "edit" | "search" | "run", target, added, removed }];
 *        body: what waits for the user from this burst (HTML, usually blocks/request), right under its row;
 *        href: a helper's own log, for a helper's row in the main agent's log (the row is a link then)
 *     { group, text, folded, items }  a round: its items fold under its title
 */
(function () {
  "use strict";

  const html = ui.html;

  const ACTION_ICONS = { read: "file-lines", edit: "pen", search: "magnifying-glass", run: "terminal" };
  const ACTION_LABELS = { read: "Read", edit: "Edited", search: "Searched for", run: "Ran" };

  /** One file read, edit, search or command inside a burst. */
  function action(item) {
    const counts = item.added || item.removed
      ? html`<span class="activity-counts"><span class="activity-added">${item.added ? "+" + item.added : ""}</span><span class="activity-removed">${item.removed ? "−" + item.removed : ""}</span></span>`
      : "";

    return html`
      <li class="activity-action">
        ${ui.icon(ACTION_ICONS[item.kind] || "circle-dot", "activity-action-icon")}
        <span class="activity-action-text" data-tip-if-cut>${ACTION_LABELS[item.kind] || ""} <code>${item.target}</code></span>
        ${counts}
      </li>`;
  }

  function work(item) {
    const classes = ["activity-item", "activity-work"];
    if (item.helper) {
      classes.push("is-helper");
    }
    if (item.state === "done" || item.state === "stopped") {
      classes.push("is-quiet");
    }
    const hasActions = (item.actions || []).length > 0;
    if (hasActions && !item.open) {
      classes.push("is-folded");
    }
    const head = html`
      ${ui.use("status", { state: item.state, label: item.stateLabel || item.state })}
      ${item.agent ? html`<span class="activity-agent">${item.agent}</span>` : ""}
      <span class="activity-title" data-tip-if-cut>${item.work}</span>
      ${item.time ? html`<span class="activity-time">${item.time}</span>` : ""}`;

    if (item.href) {
      return html`
        <li class="${classes.join(" ")}">
          <a class="activity-head" href="${item.href}">${head}${ui.icon("chevron-right", "activity-chevron")}</a>
        </li>`;
    }

    return html`
      <li class="${classes.join(" ")}">
        ${hasActions
          ? html`<button class="activity-head" type="button" aria-expanded="${item.open ? "true" : "false"}" data-activity-fold>${head}${ui.icon("chevron-down", "activity-chevron")}</button>`
          : html`<div class="activity-head">${head}</div>`}
        ${hasActions ? html`<ul class="activity-actions">${item.actions.map(action)}</ul>` : ""}
        ${item.body ? html`<div class="activity-body">${item.body}</div>` : ""}
      </li>`;
  }

  function group(item) {
    return html`
      <li class="activity-group${item.folded ? " is-folded" : ""}">
        <button class="activity-group-head" type="button" aria-expanded="${item.folded ? "false" : "true"}" data-activity-group>
          <span class="activity-group-title">${item.group}</span>
          ${item.text ? html`<span class="activity-group-text">${item.text}</span>` : ""}
          ${ui.icon("chevron-down", "activity-chevron")}
        </button>
        <div class="activity-fold"><ul class="activity">${item.items.map(entry)}</ul></div>
      </li>`;
  }

  function entry(item) {
    if (item.group) {
      return group(item);
    }
    if (item.message) {
      return html`<li class="activity-item activity-message">${ui.icon("robot", "activity-message-icon")}<p>${item.message}</p></li>`;
    }
    if (item.you) {
      return html`
        <li class="activity-item activity-you${item.fromAi ? " is-ai" : ""}">
          <p class="activity-you-title">${ui.icon(item.fromAi ? "robot" : "user")}${item.you}</p>
          ${item.body}
        </li>`;
    }

    return work(item);
  }

  ui.define("activity", function (data) {
    return html`<ul class="activity">${(data.items || []).map(entry)}</ul>`;
  });

  // Opening and folding a burst or a round.
  document.addEventListener("click", function (event) {
    const head = event.target.closest("[data-activity-fold], [data-activity-group]");
    if (!head) {
      return;
    }
    const item = head.parentElement;
    const isFolded = item.classList.toggle("is-folded");
    head.setAttribute("aria-expanded", isFolded ? "false" : "true");
  });
}());
