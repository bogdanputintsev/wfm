/*
 * Shared building blocks: parts every module can use, so a new module looks like review and diff without copying them.
 * Look: blocks/blocks.css.
 */
(function () {
  "use strict";

  const html = wfm.html;
  const icon = wfm.icon;

  /** How each task state looks: its own icon shape and color, and words for screen readers. */
  const TASK_STATES = {
    waiting: { icon: "circle-question", className: "is-warning", label: "Waiting for you" },
    running: { icon: "circle-dot", className: "is-running", label: "Running" },
    interrupted: { icon: "circle-exclamation", className: "is-danger", label: "Interrupted" },
    done: { icon: "circle-check", className: "is-ok", label: "Done" },
    "merge-request": { icon: "code-compare", className: "is-muted", label: "Merge request" }
  };

  /** The mark in front of a step: a check when done, a ring with a dot when current, an empty ring to do. */
  wfm.define("blocks.mark", function (part) {
    if (part.state === "done") {
      return icon("circle-check", "mark mark-done");
    }

    return html`<span class="mark mark-${part.state}"></span>`;
  });

  function railItem(item, extraClass) {
    const itemClass = "rail-item is-" + item.state + (extraClass ? " " + extraClass : "");
    const current = item.state === "current" && extraClass !== "rail-group-item";
    const labelClass = item.code ? "rail-label code-text" : "rail-label";

    return html`
      <button class="${itemClass}" type="button" ${current ? html`aria-current="step"` : ""}>
        ${wfm.use("blocks.mark", { state: item.state })}
        <span class="rail-number">${item.number}</span>
        <span class="${labelClass}">${item.label}</span>
        ${item.draft ? icon("comment", "rail-draft") : ""}
      </button>`;
  }

  /**
   * The numbered list on the left, as in today's review.
   * label   name of the list for screen readers
   * items   [{ number, label, state, code, draft, children }]: children make a group (a review feature with its steps)
   * footer  { icon, text }, for example the drafts count
   */
  wfm.define("blocks.rail", function (part) {
    const items = (part.items || []).map(function (item) {
      if (!item.children) {
        return html`<li>${railItem(item)}</li>`;
      }

      const children = item.children.map(function (child) {
        return html`<li>${railItem(child, "rail-step")}</li>`;
      });

      return html`<li class="rail-group">${railItem(item, "rail-group-item")}<ol class="rail-sublist">${children}</ol></li>`;
    });
    const footer = part.footer
      ? html`<div class="rail-footer">${icon(part.footer.icon)}<span>${part.footer.text}</span></div>`
      : "";

    return html`<ol class="rail-list">${items}</ol>${footer}`;
  });

  /** eyebrow, title, lead (optional). */
  wfm.define("blocks.page-header", function (part) {
    return html`
      <header class="page-header">
        <p class="eyebrow">${part.eyebrow}</p>
        <h1>${part.title}</h1>
        ${part.lead ? html`<p class="lead">${part.lead}</p>` : ""}
      </header>`;
  });

  /** Paragraphs of text. className: "lead-prose" for the larger text at the top of a page. */
  wfm.define("blocks.prose", function (part) {
    const paragraphs = (part.paragraphs || []).map(function (paragraph) {
      return html`<p>${paragraph}</p>`;
    });

    return html`<div class="prose ${part.className || ""}">${paragraphs}</div>`;
  });

  /** A panel with a title and a list of facts: [{ label, value }]. */
  wfm.define("blocks.facts-panel", function (part) {
    const facts = (part.facts || []).map(function (fact) {
      return html`<dt>${fact.label}</dt><dd>${fact.value}</dd>`;
    });

    return html`<section class="panel"><h2>${part.title}</h2><dl class="facts">${facts}</dl></section>`;
  });

  /**
   * One file's code. In the app this frame holds Monaco; design pages show plain lines.
   * file, stats, lines: [{ number, kind: "added" | "removed" | "same", text }]
   */
  wfm.define("blocks.code-view", function (part) {
    const lines = (part.lines || []).map(function (line) {
      return html`<div class="code-line is-${line.kind}"><span class="code-line-number">${line.number}</span><span>${line.text}</span></div>`;
    });

    return html`
      <section class="code-view">
        <header class="code-view-header">
          <span class="code-view-file code-text">${part.file}</span>
          <span class="muted">${part.stats}</span>
        </header>
        <div class="code-lines">${lines}</div>
      </section>`;
  });

  /** The icon of a task state (see TASK_STATES). */
  wfm.define("blocks.task-state", function (part) {
    const look = TASK_STATES[part.state] || TASK_STATES.running;

    return html`<span class="task-state ${look.className}" role="img" aria-label="${look.label}">${icon(look.icon)}</span>`;
  });

  /**
   * Tasks, optionally in groups. Used by the home page's list and the Tasks panel.
   * groups  [{ label, tasks: [{ state, title, detail, link, here }] }]
   */
  wfm.define("blocks.task-list", function (part) {
    return (part.groups || []).map(function (group) {
      const rows = group.tasks.map(function (task) {
        const rowClass = task.here ? "task-row is-here" : "task-row";
        const here = task.here ? html` <span class="task-here">you are here</span>` : "";

        return html`
          <li>
            <a class="${rowClass}" href="${task.link || "#"}">
              ${wfm.use("blocks.task-state", { state: task.state })}
              <span class="task-text">
                <span class="task-name">${task.title}${here}</span>
                ${task.detail ? html`<span class="task-detail">${task.detail}</span>` : ""}
              </span>
            </a>
          </li>`;
      });
      const label = group.label ? html`<p class="task-group-label">${group.label}</p>` : "";

      return html`${label}<ul class="task-list">${rows}</ul>`;
    });
  });
}());
