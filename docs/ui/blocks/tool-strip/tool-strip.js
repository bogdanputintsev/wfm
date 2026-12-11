/*
 * The thin strip of tool buttons on the right edge. Each opens its panel next to the page.
 *   tools  [{ icon, label, open, dot }]: open = its panel is shown; dot = something there waits for the user
 */
(function () {
  "use strict";

  const html = ui.html;

  ui.define("tool-strip", function (data) {
    const buttons = (data.tools || []).map(function (tool) {
      return html`
        <button class="tool-strip-button${tool.open ? " is-open" : ""}" type="button" aria-label="${tool.label}" aria-pressed="${tool.open ? "true" : "false"}" data-tip="${tool.label}">
          ${ui.icon(tool.icon)}
          ${tool.dot ? html`<span class="tool-strip-dot"></span>` : ""}
        </button>`;
    });

    return html`<nav class="tool-strip" aria-label="Tools">${buttons}</nav>`;
  });
}());
