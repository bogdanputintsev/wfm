/*
 * The Explanation tab before the user asks for it: what Claude would write and one button that starts it.
 * Nothing runs and no tokens are spent until the button is clicked.
 *   title  "Let Claude explain this merge request"
 *   text   what the user gets
 *   href   where Explain it leads (the explanation being written)
 */
(function () {
  "use strict";

  const html = ui.html;

  ui.define("explain-offer", function (data) {
    const button = ui.use("button", { label: "Explain it", icon: "robot", look: "primary", href: data.href });

    return html`
      <div class="explain-offer">
        ${ui.use("card", { title: data.title, text: data.text, body: html`<div class="explain-offer-buttons">${button}</div>` })}
      </div>`;
  });
}());
