/*
 * A tool's panel, docked on the right next to the page (opened from the tool strip): a head with its title
 * and buttons, then its content. It makes the page narrower and never covers it.
 *   title  the panel's name, or the name of what it shows now (a run's log)
 *   back   { label, view }: the way back to the panel's list, for a view opened from it
 *   note   one muted line under the head, for example where actions run
 *   bar    [HTML]: rows under the head that do not scroll, for example search and New note, then the filters
 *   body   the content (HTML)
 *   foot   what stays in sight under the content (HTML), for example the buttons that close a chat
 *   running  true while what the panel shows still runs: the running mark before the title (blocks/status)
 * The head's buttons maximize the panel over the page (or F) and close it. Esc brings a maximized panel back.
 */
(function () {
  "use strict";

  const html = ui.html;

  ui.define("panel", function (data) {
    const back = data.back
      ? ui.use("button", { label: data.back.label, icon: "chevron-left", iconOnly: true, small: true, attrs: html`data-panel-view="${data.back.view}"` })
      : "";

    return html`
      <section class="panel" aria-label="${data.title}">
        <header class="panel-head">
          ${back}
          ${data.running ? ui.use("status", { state: "running", label: "Running" }) : ""}
          <h2 class="panel-title" data-tip-if-cut>${data.title}</h2>
          ${ui.use("button", { label: "Fill the page (F)", icon: "expand", iconOnly: true, small: true, look: "ghost", attrs: html`data-panel-maximize` })}
          ${ui.use("button", { label: "Close", icon: "xmark", iconOnly: true, small: true, look: "ghost", attrs: html`data-panel-close` })}
        </header>
        ${data.note ? html`<p class="panel-note">${data.note}</p>` : ""}
        ${data.bar ? html`<div class="panel-bar">${data.bar.map(function (row) {
          return html`<div class="panel-bar-row">${row}</div>`;
        })}</div>` : ""}
        <div class="panel-body">${data.body}</div>
        ${data.foot ? html`<div class="panel-foot">${data.foot}</div>` : ""}
      </section>`;
  });
}());
