/*
 * A small quiet label: "Outdated" next to an old round, "Draft" on a comment, "medium" on a watch-out.
 *   label  the text
 *   look   "" (grey) | "warning" (amber, it asks for care) | "danger" (red)
 *   icon   an icon before the text
 *   plain  lower case and a little larger: a word, not a label ("medium" on a watch-out)
 *   filled a small tag with a soft fill and no border, inside a line of text ("Draft" next to a comment's author)
 */
(function () {
  "use strict";

  const html = ui.html;

  ui.define("tag", function (data) {
    const look = (data.look ? " is-" + data.look : "") + (data.plain ? " is-plain" : "") + (data.filled ? " is-filled" : "");

    return html`<span class="tag${look}">${data.icon ? ui.icon(data.icon) : ""}${data.label}</span>`;
  });
}());
