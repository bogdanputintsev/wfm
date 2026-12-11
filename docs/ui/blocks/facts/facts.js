/*
 * A few facts as label and value, one per row: what changed, which branch, how long it took.
 *   items  [{ label, value, link, code }]: link = { label, href } after the value; code = the value is code or a path
 */
(function () {
  "use strict";

  const html = ui.html;

  ui.define("facts", function (data) {
    const rows = (data.items || []).map(function (item) {
      const value = item.code ? html`<code>${item.value}</code>` : item.value;
      const link = item.link ? html`<a href="${item.link.href}">${item.link.label}</a>` : "";

      return html`<dt>${item.label}</dt><dd>${value}${link}</dd>`;
    });

    return html`<dl class="facts">${rows}</dl>`;
  });
}());
