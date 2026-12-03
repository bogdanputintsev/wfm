/*
 * The Settings page's own parts. Look: modules/settings/settings.css.
 * Behavior: docs/architecture/05-config-and-extensions.md ("The Settings page").
 */
(function () {
  "use strict";

  const html = wfm.html;
  const icon = wfm.icon;

  /**
   * The groups on the left, in two sections: the user's own settings and this project's.
   * sections  [{ heading, groups: [{ label, link, current }] }]
   */
  wfm.define("settings.groups", function (part) {
    const sections = (part.sections || []).map(function (section) {
      const groups = section.groups.map(function (group) {
        const itemClass = group.current ? "rail-item is-current" : "rail-item";

        return html`<li><a class="${itemClass}" href="${group.link || "#"}" ${group.current ? html`aria-current="page"` : ""}>${group.label}</a></li>`;
      });

      return html`
        <li class="settings-section">
          <p class="settings-section-heading">${section.heading}</p>
          <ol class="rail-list">${groups}</ol>
        </li>`;
    });

    return html`<ol class="rail-list settings-groups">${sections}</ol>`;
  });

  /**
   * Settings, one per row.
   * rows  [{ label, about, value, options, button }]
   *   options  the choices of a drop-down; value is the chosen one
   *   button   a button instead of a drop-down, for example "Stop trusting"
   */
  wfm.define("settings.rows", function (part) {
    const rows = (part.rows || []).map(function (row) {
      let control;

      if (row.button) {
        control = html`
          <span class="setting-control">
            <span class="setting-state">${row.value}</span>
            <button class="pill pill-quiet pill-small" type="button">${row.button}</button>
          </span>`;
      } else {
        const options = (row.options || [row.value]).map(function (option) {
          return html`<option ${option === row.value ? "selected" : ""}>${option}</option>`;
        });

        control = html`<select class="setting-select" aria-label="${row.label}">${options}</select>`;
      }

      return html`
        <li class="setting-row">
          <div class="setting-text">
            <span class="setting-label">${row.label}</span>
            ${row.about ? html`<span class="setting-about">${row.about}</span>` : ""}
          </div>
          ${control}
        </li>`;
    });

    return html`<ul class="setting-rows">${rows}</ul>`;
  });

  /** A workflow's steps in one line, with a small arrow icon between them. */
  function stepChain(steps) {
    const parts = steps.map(function (step, index) {
      const arrow = index > 0 ? icon("chevron-right", "step-arrow") : "";

      return html`${arrow}<span>${step}</span>`;
    });

    return html`<span class="settings-item-steps">${parts}</span>`;
  }

  /**
   * Workflows or actions, with who they belong to.
   * newLabel  the button on top, for example "New workflow"
   * items     [{ title, name, tag, steps, note, off, buttons: [label] }]
   *   tag     "built-in", "team" or "only me"
   *   steps   the workflow's steps: ["Plan", "Implement", "Diff"]
   *   off     turned off, or replaced by another copy: shown greyed out
   */
  wfm.define("settings.items", function (part) {
    const items = (part.items || []).map(function (item) {
      const itemClass = item.off ? "settings-item is-off" : "settings-item";
      const buttons = (item.buttons || []).map(function (label) {
        return html`<button class="pill pill-quiet pill-small" type="button">${label}</button>`;
      });

      return html`
        <li class="${itemClass}">
          <div class="settings-item-text">
            <div class="settings-item-title">
              <span>${item.title}</span>
              <span class="origin-tag">${item.tag}</span>
              <span class="settings-item-name code-text">${item.name}</span>
            </div>
            ${item.steps ? stepChain(item.steps) : ""}
            ${item.note ? html`<span class="settings-item-note">${item.note}</span>` : ""}
          </div>
          <div class="settings-item-buttons">${buttons}</div>
        </li>`;
    });

    return html`
      <div class="settings-items-top">
        <button class="pill pill-primary pill-small" type="button">${icon("plus")}<span>${part.newLabel}</span></button>
      </div>
      <ul class="settings-items">${items}</ul>`;
  });
}());
