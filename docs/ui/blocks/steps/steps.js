/*
 * The steps of a task, top to bottom, joined by a thin line. The overview of a task.
 *   steps  [{ name, state, stateLabel, summary, time, page, preview, body }]
 *          state: a blocks/status state; summary: one line of what happened;
 *          page: the step's full page (the plan, the diff), opened by its name or the full page button;
 *          preview: a short look at the step (HTML: blocks/agents, blocks/changed-files);
 *          body: what waits for the user in this step (HTML, usually blocks/request)
 * A step that runs or waits for the user is open as a card; the others are one line each.
 * A running step has Stop: the agent stops and listens, and the user can tell it something or skip the step.
 */
(function () {
  "use strict";

  const html = ui.html;
  const OPEN_STATES = ["running", "needs-you", "failed"];

  function stepName(step) {
    return step.page
      ? html`<a class="steps-name" href="${step.page}">${step.name}</a>`
      : html`<span class="steps-name">${step.name}</span>`;
  }

  function cardButtons(step) {
    const stop = step.state === "running"
      ? ui.use("button", { label: "Stop", tip: "Stop the agent to tell it something or skip this step", icon: "stop", iconOnly: true, small: true, attrs: html`data-stop-step` })
      : "";
    const fullPage = step.page
      ? ui.use("button", { label: "Open the full page", icon: "expand", iconOnly: true, small: true, href: step.page })
      : "";

    return stop || fullPage ? html`<span class="steps-card-buttons">${stop}${fullPage}</span>` : "";
  }

  function openStep(step) {
    return html`
      <li class="steps-item is-open is-${step.state}">
        ${ui.use("status", { state: step.state, label: step.stateLabel })}
        <div class="steps-card">
          ${step.state === "running" ? ui.use("progress-line") : ""}
          <div class="steps-card-head">
            ${stepName(step)}
            ${step.time ? html`<span class="steps-time">${step.time}</span>` : ""}
            ${cardButtons(step)}
          </div>
          ${step.summary ? html`<p class="steps-summary">${step.summary}</p>` : ""}
          ${step.preview ? html`<div class="steps-preview">${step.preview}</div>` : ""}
          ${step.body ? html`<div class="steps-body">${step.body}</div>` : ""}
        </div>
      </li>`;
  }

  function closedStep(step) {
    return html`
      <li class="steps-item is-${step.state}">
        ${ui.use("status", { state: step.state, label: step.stateLabel })}
        <div class="steps-line">
          <span class="steps-line-head">
            ${stepName(step)}
            ${step.time ? html`<span class="steps-time">${step.time}</span>` : ""}
          </span>
          ${step.summary ? html`<p class="steps-summary">${step.summary}</p>` : ""}
        </div>
      </li>`;
  }

  ui.define("steps", function (data) {
    const items = (data.steps || []).map(function (step) {
      return OPEN_STATES.includes(step.state) ? openStep(step) : closedStep(step);
    });

    return html`<ol class="steps">${items}</ol>`;
  });
}());
