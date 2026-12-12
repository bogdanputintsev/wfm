/*
 * What the user should try by hand, as a short numbered list the AI wrote from the changes.
 *   items  [{ text, tag }]
 *          text: what to do and what should happen, one line;
 *          tag: blocks/tag data, optional ("New" on an item added after the user's note)
 */
(function () {
  "use strict";

  const html = ui.html;

  ui.define("try-list", function (data) {
    const items = data.items.map(function (item, index) {
      return html`
        <li class="try-list-item">
          <span class="try-list-number">${index + 1}</span>
          <p class="try-list-text">${item.text}${item.tag ? ui.use("tag", item.tag) : ""}</p>
        </li>`;
    });

    return html`<ol class="try-list">${items}</ol>`;
  });
}());
