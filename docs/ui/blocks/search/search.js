/*
 * A search line with a magnifying glass: filters a list as the user types. As tall as a small button,
 * so it sits next to one in a row.
 *   placeholder  the hint inside, for example "Filter 3 files"
 *   label        its name for screen readers
 *   attrs        extra attributes on the input (already safe HTML), for a page's own filtering
 */
(function () {
  "use strict";

  const html = ui.html;

  ui.define("search", function (data) {
    return html`
      <label class="search">
        ${ui.icon("magnifying-glass")}
        <input type="search" placeholder="${data.placeholder || ""}" aria-label="${data.label || data.placeholder || "Search"}" ${data.attrs || ""}>
      </label>`;
  });
}());
