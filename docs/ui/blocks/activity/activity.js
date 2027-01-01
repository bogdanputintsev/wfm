/*
 * What the agents did on a step, oldest first: the main agent's short messages and its work in bursts.
 * A burst is one row ("Read 3 files") that unfolds to every file read, edit, search and command.
 * Done bursts are folded; the one at work is open.
 *   items  [item], each one of:
 *     { message }  a short message from the main agent
 *     { you, body, fromAi }  what was sent to the agent, drawn by blocks/thread: you is its title, body its content
 *        (HTML, for example blocks/draft-list); fromAi: the main agent sent it to a helper (the AI's color and mark,
 *        not the user's)
 *     { work, state, stateLabel, agent, helper, time, open, actions, body }  a burst of work
 *        work: what it did, or what it does now; state: a blocks/status state;
 *        agent: a helper agent's name, shown before work; helper: a burst of a helper, a little in;
 *        actions: [{ kind: "read" | "edit" | "search" | "run", target, added, removed }];
 *        body: what waits for the user from this burst (HTML, usually blocks/request), right under its row;
 *        href: a helper's own log, for a helper's row in the main agent's log (the row is a link then)
 *     In a chat, close to how the AI's own terminal shows them: each message and action of the AI starts with a
 *     blocks/status dot, wfm's own lines have none:
 *     { sent }  the user's message
 *     { say }  the AI's words, already turned into HTML (blocks/prose)
 *     { command, state, stateLabel, time, lines, more }  a command with the first lines of its output;
 *        state: "running", "needs-you" (waits for a permission), "passed" or "failed";
 *        more: how many lines are behind "Show more"
 *     { change }  an edited file (blocks/code-view data)
 *     { mark, body }  a thin line across: the conversation was summarized, another AI goes on; body unfolds
 *     { now, time }  the last line while the AI works: what it does and for how long
 *     { html }  another block between them, for example blocks/card with what stopped the AI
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
          <span class="small-heading">${item.group}</span>
          ${item.text ? html`<span class="activity-group-text">${item.text}</span>` : ""}
          ${ui.icon("chevron-down", "activity-chevron")}
        </button>
        <div class="activity-fold"><ul class="activity">${item.items.map(entry)}</ul></div>
      </li>`;
  }

  function commandRun(item) {
    const lines = item.lines && item.lines.length
      ? html`<pre class="activity-output">${item.lines.join("\n")}</pre>`
      : "";
    const more = item.more ? html`<button class="activity-more" type="button">Show ${item.more} more lines</button>` : "";

    return html`
      <li class="activity-item activity-run">
        <div class="activity-head">
          ${ui.use("status", { state: item.state, label: item.stateLabel })}
          <code class="activity-title" data-tip-if-cut>${item.command}</code>
          ${item.time ? html`<span class="activity-time">${item.time}</span>` : ""}
        </div>
        ${lines || more ? html`<div class="activity-run-body">${lines}${more}</div>` : ""}
      </li>`;
  }

  function mark(item) {
    return item.body
      ? html`<li class="activity-item"><details class="activity-mark"><summary><span>${item.mark}</span></summary><div class="activity-mark-body">${item.body}</div></details></li>`
      : html`<li class="activity-item activity-mark"><span>${item.mark}</span></li>`;
  }

  function chatEntry(item) {
    if (item.sent) {
      return html`<li class="activity-item activity-sent"><p>${item.sent}</p></li>`;
    }
    if (item.say) {
      return html`<li class="activity-item activity-dotted">${ui.use("status", { state: "done", label: "Done" })}${ui.use("prose", { body: item.say })}</li>`;
    }
    if (item.command) {
      return commandRun(item);
    }
    if (item.change) {
      return html`
        <li class="activity-item activity-dotted is-change">
          ${ui.use("status", { state: "done", label: "Edited" })}
          ${ui.use("code-view", Object.assign({ edit: true }, item.change))}
        </li>`;
    }
    if (item.mark) {
      return mark(item);
    }
    if (item.now) {
      return html`<li class="activity-item activity-now" role="status"><span>${item.now}</span><span class="activity-time">${item.time}</span></li>`;
    }
    if (item.html) {
      return html`<li class="activity-item">${item.html}</li>`;
    }

    return null;
  }

  function entry(item) {
    const ofChat = chatEntry(item);
    if (ofChat) {
      return ofChat;
    }
    if (item.group) {
      return group(item);
    }
    if (item.message) {
      return html`<li class="activity-item activity-message">${ui.icon("robot", "activity-message-icon")}<p>${item.message}</p></li>`;
    }
    if (item.you) {
      const sent = ui.use("thread", { kind: "sent", title: item.you, body: item.body, fromAi: item.fromAi });

      return html`<li class="activity-item activity-you">${sent}</li>`;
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
