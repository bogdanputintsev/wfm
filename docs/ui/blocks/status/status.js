/*
 * The small round mark that tells a thing's state: a task in a list, a step of a task, a problem.
 *   state  "needs-you" | "running" | "current" | "done" | "passed" | "read" | "stopped" | "failed" | "todo" | "info"
 *          running: something runs and the user waits for it (a task, a step, an agent, an action): a grey dot that breathes;
 *          current: the one open on the page now (the section being read): a still ring with a dot;
 *          done: something that ran and finished (a task, a step, an agent, an action): a still, faint grey dot;
 *          passed: a command that ended well: a still green dot (one that ended badly is failed);
 *          read: a part of a review or an explanation the user went through: a check
 *   label  read by screen readers and shown as a tooltip
 * Only "needs-you", "failed" and "passed" have color. Only "running" moves, because the user waits for it.
 */
(function () {
  "use strict";

  const html = ui.html;
  const KNOWN_STATES = ["needs-you", "running", "current", "done", "passed", "read", "stopped", "failed", "todo", "info"];

  ui.define("status", function (data) {
    const state = KNOWN_STATES.includes(data.state) ? data.state : "todo";
    const label = data.label || state;
    const inner = state === "read" ? ui.icon("circle-check") : "";

    return html`<span class="status is-${state}" role="img" aria-label="${label}" data-tip="${label}">${inner}</span>`;
  });
}());
