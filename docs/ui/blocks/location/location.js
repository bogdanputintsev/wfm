/*
 * Where something is in the code, as a small code chip: "src/Garage.cpp:12".
 *   path  the file
 *   line  the line, if any
 *   note  a word after it in brackets, for example "older version"
 */
(function () {
  "use strict";

  const html = ui.html;

  ui.define("location", function (data) {
    const line = data.line ? ":" + data.line : "";

    return html`<code class="location">${data.path}${line}${data.note ? html` <span class="location-note">(${data.note})</span>` : ""}</code>`;
  });
}());
