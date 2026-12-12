/*
 * A page read section by section, next to the section-list: the review and the diff (later the spec).
 * The section takes the whole width; Previous and Next stay at the bottom of the window.
 *   body   the section (HTML)
 *   pager  blocks/pager data, or none for a page without Previous and Next
 */
(function () {
  "use strict";

  const html = ui.html;

  ui.define("section-page", function (data) {
    return html`
      <div class="section-page">
        <div class="section-page-body">${data.body}</div>
        ${data.pager ? ui.use("pager", data.pager) : ""}
      </div>`;
  });
}());
