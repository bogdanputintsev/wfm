/*
 * A command for the user to run in a terminal, with a copy button. Copy shows a check for a moment.
 *   text  the command
 */
(function () {
  "use strict";

  const html = ui.html;
  const COPIED_MS = 1500;

  ui.define("command", function (data) {
    return html`
      <div class="command">
        <code>${data.text}</code>
        ${ui.use("button", { label: "Copy", icon: "copy", iconOnly: true, small: true, attrs: html`data-copy` })}
      </div>`;
  });

  document.addEventListener("click", function (event) {
    const copy = event.target.closest("[data-copy]");
    if (!copy) {
      return;
    }
    const iconUse = copy.querySelector("use");
    iconUse.setAttribute("href", "#fa-check");
    copy.dataset.tip = "Copied";
    window.setTimeout(function () {
      iconUse.setAttribute("href", "#fa-copy");
      copy.dataset.tip = "Copy";
    }, COPIED_MS);
  });
}());
