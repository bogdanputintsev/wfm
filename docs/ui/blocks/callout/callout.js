/*
 * The one sentence to take away from a section, set apart from the text around it.
 *   text  the sentence (text or HTML)
 */
(function () {
  "use strict";

  const html = ui.html;

  ui.define("callout", function (data) {
    return html`<p class="callout">${data.text}</p>`;
  });
}());
