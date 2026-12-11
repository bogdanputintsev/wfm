/*
 * One spot the AI thinks deserves a closer look, in plain words, with a way to the code.
 *   level     { label, look }: how much it matters, as a blocks/tag ("medium", look "warning")
 *   title     what can go wrong, in one line
 *   text      what the user would notice, in plain words
 *   details   the technical part, folded under "Technical details"
 *   location  blocks/location data
 *   href      where "Go to code" leads
 */
(function () {
  "use strict";

  const html = ui.html;

  ui.define("watch-out", function (data) {
    const details = data.details
      ? html`<details class="watch-out-details"><summary>Technical details</summary><p>${data.details}</p></details>`
      : "";

    return html`
      <article class="watch-out">
        <header class="watch-out-head">
          ${data.level ? ui.use("tag", { label: data.level.label, look: data.level.look, icon: "triangle-exclamation", plain: true }) : ""}
          <h3 class="watch-out-title">${data.title}</h3>
        </header>
        <p class="watch-out-text">${data.text}</p>
        ${details}
        <footer class="watch-out-foot">
          ${ui.use("location", data.location)}
          ${ui.use("button", { label: "Go to code", icon: "code-compare", small: true, href: data.href })}
        </footer>
      </article>`;
  });
}());
