/*
 * What the message box offers while the user types "/" (commands and skills) or "@" (files), right above the box.
 * The arrows and Enter or Tab pick, Esc closes.
 *   items  [{ name, detail, from, current }]
 *          name: "/review" or a file's path; detail: what it does; from: where it comes from (a plugin, a project)
 */
(function () {
  "use strict";

  const html = ui.html;

  ui.define("suggestions", function (data) {
    return html`
      <ul class="suggestions" role="listbox">${data.items.map(function (item) {
        return html`
          <li class="suggestion${item.current ? " is-current" : ""}" role="option" aria-selected="${item.current ? "true" : "false"}">
            <code class="suggestion-name">${item.name}</code>
            <span class="suggestion-detail" data-tip-if-cut>${item.detail || ""}</span>
            ${item.from ? html`<span class="suggestion-from">${item.from}</span>` : ""}
          </li>`;
      })}</ul>`;
  });
}());
