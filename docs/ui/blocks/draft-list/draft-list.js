/*
 * The comments that will be published, one under another: where each one is, then its text.
 *   items  [{ location, text }]: location is blocks/location data
 *   empty  the line when there are none
 */
(function () {
  "use strict";

  const html = ui.html;

  ui.define("draft-list", function (data) {
    const items = data.items || [];
    if (!items.length) {
      return html`<p class="muted">${data.empty || "No comments yet. You can still send a verdict."}</p>`;
    }

    return html`
      <ul class="draft-list">
        ${items.map(function (item) {
          return html`<li class="draft-list-item">${ui.use("location", item.location)}<p>${item.text}</p></li>`;
        })}
      </ul>`;
  });
}());
