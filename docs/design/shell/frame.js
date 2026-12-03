/*
 * The shell's templates: the frame every page sits in.
 * Look: shell/frame.css. A module fills the frame's slots; it never draws its own frame.
 */
(function () {
  "use strict";

  const html = wfm.html;
  const icon = wfm.icon;

  /**
   * The whole page.
   * topbar   the top bar part (shell.topbar)
   * steps    the steps bar part (shell.steps), only for tasks with more than one step
   * message  what needs the user on this task: an agent's question or an error
   * rail     the list on the left (a part with a "label" for screen readers)
   * content  the page itself: one part or a list of parts
   * pager    the Previous / Next bar (shell.pager)
   * panel    the open tool panel (shell.panel), if any
   * strip    the tool strip (shell.tool-strip)
   */
  wfm.define("shell.frame", function (part) {
    const rail = part.rail
      ? html`<nav class="rail" aria-label="${part.rail.label}">${part.rail}</nav>`
      : "";
    const message = part.message
      ? html`<div class="message-spot">${part.message}</div>`
      : "";

    return html`
      ${part.topbar}
      ${part.steps}
      <div class="layout">
        ${rail}
        <main class="content">
          ${message}
          <article class="page">${part.content}</article>
          ${part.pager}
        </main>
        ${part.panel}
        ${part.strip}
      </div>`;
  });

  /**
   * The top bar.
   * railToggle  label of the button that hides the list on the left; no button without it
   * logo        image of a custom theme; without it the "wfm" wordmark
   * homeLink    where the logo and the project name lead
   * heading     { project, number, title, author }: number and author are optional (a review shows "Review !123")
   * mainButton  { label, icon }: the module's main action, for example Finish
   * settingsLink  where the Settings button leads
   */
  wfm.define("shell.topbar", function (part) {
    const heading = part.heading || {};
    const homeLink = part.homeLink || "#";
    const railToggle = part.railToggle
      ? html`<button class="icon-button" type="button" aria-label="${part.railToggle}">${icon("bars")}</button>`
      : "";
    const logo = part.logo
      ? html`<a href="${homeLink}"><img class="logo" src="${part.logo}" alt="Home"></a>`
      : html`<a class="wordmark" href="${homeLink}">wfm</a>`;
    const hasTask = Boolean(heading.number || heading.title);
    const mainButton = part.mainButton
      ? html`<button class="pill pill-primary" type="button">${icon(part.mainButton.icon)}<span>${part.mainButton.label}</span></button>`
      : "";

    return html`
      <header class="topbar">
        ${railToggle}
        ${logo}
        <div class="task-heading">
          <a class="project-crumb" href="${homeLink}">${heading.project}</a>
          ${hasTask ? html`<span class="crumb-separator">/</span>` : ""}
          ${heading.number ? html`<span class="task-number">${heading.number}</span>` : ""}
          ${heading.title ? html`<span class="task-title">${heading.title}</span>` : ""}
          ${heading.author ? html`<span class="task-author">· ${heading.author}</span>` : ""}
        </div>
        <a class="icon-button" href="${part.settingsLink || "#"}" aria-label="Settings" title="Settings">${icon("gear")}</a>
        ${mainButton}
      </header>`;
  });

  /**
   * The workflow's steps under the top bar.
   * steps   [{ label, state: "done" | "current" | "todo" }]
   * status  what the agent does right now; only while it works
   */
  wfm.define("shell.steps", function (part) {
    const items = (part.steps || []).map(function (step, index) {
      const separator = index > 0 ? html`<span class="steps-separator"></span>` : "";

      return html`${separator}<span class="steps-item is-${step.state}">${wfm.use("blocks.mark", { state: step.state })}<span>${step.label}</span></span>`;
    });
    const status = part.status
      ? html`<span class="steps-status">${part.status}</span>`
      : "";

    return html`<div class="steps-bar" aria-label="Workflow steps">${items}${status}</div>`;
  });

  /** The Previous / Next bar at the bottom of the page. */
  wfm.define("shell.pager", function () {
    return html`
      <footer class="pager">
        <button class="pill" type="button">${icon("chevron-left")}<span>Previous</span></button>
        <button class="pill" type="button"><span>Next</span>${icon("chevron-right")}</button>
      </footer>`;
  });

  /**
   * The thin strip of tool buttons on the right edge.
   * tools  [{ icon, label, open, dot }]: open = its panel is shown; dot = another task needs the user
   */
  wfm.define("shell.tool-strip", function (part) {
    const buttons = (part.tools || []).map(function (tool) {
      const buttonClass = tool.open ? "tool-button is-open" : "tool-button";
      const label = tool.dot ? tool.label + ", a task needs you" : tool.label;
      const dot = tool.dot ? html`<span class="tool-dot"></span>` : "";

      return html`<button class="${buttonClass}" type="button" aria-label="${label}" title="${tool.label}" aria-pressed="${tool.open ? "true" : "false"}">${icon(tool.icon)}${dot}</button>`;
    });

    return html`<nav class="tool-strip" aria-label="Tool panels">${buttons}</nav>`;
  });

  /**
   * An open tool panel, next to the strip.
   * title  the panel's name
   * body   its content: one part or a list of parts
   */
  wfm.define("shell.panel", function (part) {
    return html`
      <section class="tool-panel" aria-label="${part.title}">
        <header class="tool-panel-header">
          <h2>${part.title}</h2>
          <button class="icon-button is-small" type="button" aria-label="Close the panel">${icon("xmark")}</button>
        </header>
        <div class="tool-panel-body">${part.body}</div>
      </section>`;
  });
}());
