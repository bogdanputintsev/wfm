/*
 * The head of a page: a small line above the title, the title, a sentence, and quiet facts in one row.
 *   eyebrow  the small line above the title, for example the workflow ("Fix a bug") or where a section is ("Round 2 · Step 3.1")
 *   title    the page's title
 *   text     one or two sentences under the title, for example what the user asked for
 *   meta     [{ icon, text, tip }]: short facts in one muted row (the AI, the branch, when it started)
 *   divider  a thin line under the header, before the section's content (review, diff)
 */
(function () {
  "use strict";

  const html = ui.html;

  ui.define("page-header", function (data) {
    const meta = (data.meta || []).map(function (item) {
      const tip = item.tip ? html` data-tip="${item.tip}"` : "";

      return html`<span class="page-header-meta-item"${tip}>${item.icon ? ui.icon(item.icon) : ""}${item.text}</span>`;
    });

    return html`
      <header class="page-header${data.divider ? " has-divider" : ""}">
        ${data.eyebrow ? html`<p class="page-header-eyebrow">${data.eyebrow}</p>` : ""}
        <h1>${data.title}</h1>
        ${data.text ? html`<p class="page-header-text">${data.text}</p>` : ""}
        ${meta.length ? html`<p class="page-header-meta">${meta}</p>` : ""}
      </header>`;
  });
}());
