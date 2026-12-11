/*
 * A few pill buttons of which one is on: the review's verdict, the review's way of reading (explained or files).
 *   label  what the group picks, for screen readers
 *   items  [{ label, icon, pressed, href, tip }]: href makes the pill a link to another view
 *   small  smaller pills
 */
(function () {
  "use strict";

  const html = ui.html;

  ui.define("toggle-group", function (data) {
    const pills = (data.items || []).map(function (item) {
      return ui.use("button", {
        label: item.label,
        icon: item.icon,
        href: item.href,
        tip: item.tip,
        small: data.small,
        attrs: html`aria-pressed="${item.pressed ? "true" : "false"}" data-toggle`
      });
    });

    return html`<div class="toggle-group" role="group" aria-label="${data.label}">${pills}</div>`;
  });

  // Picking a pill that is not a link turns it on and the others off.
  document.addEventListener("click", function (event) {
    const pill = event.target.closest("[data-toggle]");
    if (!pill || pill.tagName === "A") {
      return;
    }
    pill.closest(".toggle-group").querySelectorAll("[data-toggle]").forEach(function (other) {
      other.setAttribute("aria-pressed", other === pill ? "true" : "false");
    });
  });
}());
