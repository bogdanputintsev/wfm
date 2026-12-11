/*
 * A titled box on a page: "About this merge request", "Comments that will be sent".
 *   title  the card's title
 *   text   one muted line under the title
 *   body   what is inside (HTML)
 */
(function () {
  "use strict";

  const html = ui.html;

  ui.define("card", function (data) {
    return html`
      <section class="card">
        ${data.title ? html`<h2 class="card-title">${data.title}</h2>` : ""}
        ${data.text ? html`<p class="card-text">${data.text}</p>` : ""}
        ${data.body ? html`<div class="card-body">${data.body}</div>` : ""}
      </section>`;
  });
}());
