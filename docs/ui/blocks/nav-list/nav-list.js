/*
 * Links in groups, for moving between the parts of one page: the groups of Settings.
 *   groups  [{ title, items: [{ label, href, current }] }]
 *           current: the part open now
 */
(function () {
  "use strict";

  const html = ui.html;

  function link(item) {
    return html`
      <li>
        <a class="nav-list-link${item.current ? " is-current" : ""}" href="${item.href}"${item.current ? html` aria-current="page"` : ""}>${item.label}</a>
      </li>`;
  }

  ui.define("nav-list", function (data) {
    return html`
      <nav class="nav-list">
        ${(data.groups || []).map(function (group) {
          return html`
            <section class="nav-list-group">
              <h2 class="nav-list-heading small-heading">${group.title}</h2>
              <ul class="nav-list-items">${group.items.map(link)}</ul>
            </section>`;
        })}
      </nav>`;
  });
}());
