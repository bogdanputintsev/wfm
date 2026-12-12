/*
 * The steps of a task, top to bottom, joined by a thin line. The overview of a task.
 *   steps  [{ name, state, stateLabel, summary, time, page, preview, body, reason, planned, tag }]
 *          state: a blocks/status state; summary: one line of what happened;
 *          page: the step's full page (the plan, the diff), opened by its name or the full page button;
 *          preview: a short look at the step (HTML: blocks/agents, blocks/changed-files);
 *          body: what waits for the user in this step (HTML, usually blocks/request);
 *          reason: why the Auto lead picked this step, one line in its words;
 *          planned: the lead's plan, not started and may still change (faded, a dashed line to it);
 *          tag: blocks/tag data after the name ("Always" on the diff no task can skip)
 * A step that runs or waits for the user is open as a card; the others are one line each.
 * Steps the Auto lead runs at the same time are simply several running steps in a row.
 * A running step has Stop: the agent stops and listens, and the user can tell it something or skip the step.
 */
(function () {
  "use strict";

  const html = ui.html;
  const OPEN_STATES = ["running", "needs-you", "failed"];

  function stepName(step) {
    const name = step.page
      ? html`<a class="steps-name" href="${step.page}">${step.name}</a>`
      : html`<span class="steps-name">${step.name}</span>`;

    return step.tag ? html`${name}${ui.use("tag", step.tag)}` : name;
  }

  function reasonLine(step) {
    return step.reason ? html`<p class="steps-reason">${ui.icon("robot")}<span>${step.reason}</span></p>` : "";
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
        ${card(step)}
      </li>`;
  }

  function card(step) {
    return html`
        <div class="steps-card is-${step.state}">
          ${step.state === "running" ? ui.use("progress-line") : ""}
          <div class="steps-card-head">
            ${stepName(step)}
            ${step.time ? html`<span class="steps-time">${step.time}</span>` : ""}
            ${cardButtons(step)}
          </div>
          ${step.summary ? html`<p class="steps-summary">${step.summary}</p>` : ""}
          ${reasonLine(step)}
          ${step.preview ? html`<div class="steps-preview">${step.preview}</div>` : ""}
          ${step.body ? html`<div class="steps-body">${step.body}</div>` : ""}
        </div>`;
  }

  function closedStep(step) {
    return html`
      <li class="steps-item is-${step.state}${step.planned ? " is-planned" : ""}">
        ${ui.use("status", { state: step.state, label: step.stateLabel })}
        <div class="steps-line">
          <span class="steps-line-head">
            ${stepName(step)}
            ${step.time ? html`<span class="steps-time">${step.time}</span>` : ""}
          </span>
          ${step.summary ? html`<p class="steps-summary">${step.summary}</p>` : ""}
          ${reasonLine(step)}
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
