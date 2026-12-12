/*
 * The agents working on a step and what each one does right now. The main agent comes first;
 * helper agents it started sit under it, a little in.
 *   items    [{ name, doing, state, stateLabel, helper, body, href, current }]
 *            state: "running" | "needs-you" | "failed" | "stopped" | "done" (blocks/status);
 *            doing: what it does now, or what it did when it is done;
 *            helper: an agent the main agent started;
 *            body: what waits for the user from this agent (HTML, usually blocks/request), right under its row;
 *            href: the agent's own log (the row is a link); current: the agent whose log is open
 *   title    a small heading over the list ("Agents" in the implement page's side list)
 * In a narrow place (the side list) what each agent does goes under its name by itself.
 * An agent that asks something or fails keeps its place in the list, so the others stay visible.
 */
(function () {
  "use strict";

  const html = ui.html;

  function row(agent) {
    const classes = ["agents-item"];
    if (agent.helper) {
      classes.push("is-helper");
    }
    if (agent.state === "done" || agent.state === "stopped") {
      classes.push("is-quiet");
    }

    const text = html`
      <span class="agents-name">${agent.name}</span>
      <span class="agents-doing" data-tip-if-cut>${agent.doing}</span>`;
    const inside = html`
      ${ui.use("status", { state: agent.state, label: agent.stateLabel || agent.state })}
      <span class="agents-text">${text}</span>`;
    const line = agent.href
      ? html`<a class="agents-row${agent.current ? " is-current" : ""}" href="${agent.href}"${agent.current ? html` aria-current="page"` : ""}>${inside}</a>`
      : html`<div class="agents-row">${inside}</div>`;

    return html`
      <li class="${classes.join(" ")}">
        ${line}
        ${agent.body ? html`<div class="agents-body">${agent.body}</div>` : ""}
      </li>`;
  }

  ui.define("agents", function (data) {
    const rows = (data.items || []).map(row);

    return html`
      <div class="agents-frame">
        ${data.title ? html`<h2 class="agents-title small-heading">${data.title}</h2>` : ""}
        <ul class="agents">${rows}</ul>
      </div>`;
  });
}());
