/*
 * Short notes about the app itself, stacked in the bottom left corner: wfm needs a restart,
 * the connection to wfm was lost. The same look for every kind; new ones go on top.
 * A notice slides in from below with a small bounce; several come one after another. Closing slides it out.
 *   items  [{ icon, text, waiting, buttons }]
 *          waiting: wfm is busy with it (a slow pulse instead of the icon, no close button);
 *          buttons: [blocks/button data]
 */
(function () {
  "use strict";

  const html = ui.html;
  // The first notice comes a moment after the page, the next ones a little later each.
  const FIRST_DELAY_MS = 400;
  const NEXT_DELAY_MS = 180;

  function notice(item, index) {
    const mark = item.waiting
      ? html`<span class="notice-pulse" aria-hidden="true"></span>`
      : ui.icon(item.icon || "circle-info", "notice-icon");
    const buttons = (item.buttons || []).map(function (button) {
      return ui.use("button", Object.assign({ small: true }, button));
    });
    const close = item.waiting
      ? ""
      : ui.use("button", { label: "Close", icon: "xmark", iconOnly: true, small: true, attrs: html`data-notice-close` });

    return html`
      <li class="notice" role="status" style="animation-delay: ${FIRST_DELAY_MS + index * NEXT_DELAY_MS}ms">
        ${mark}
        <div class="notice-body">
          <p>${item.text}</p>
          ${buttons.length ? html`<div class="notice-buttons">${buttons}</div>` : ""}
        </div>
        ${close}
      </li>`;
  }

  ui.define("notices", function (data) {
    return html`<ul class="notices" aria-label="Notices">${(data.items || []).map(notice)}</ul>`;
  });

  document.addEventListener("click", function (event) {
    const close = event.target.closest("[data-notice-close]");
    if (close) {
      const closing = close.closest(".notice");
      closing.style.animationDelay = "0ms";
      closing.classList.add("is-leaving");
      closing.addEventListener("animationend", function () {
        closing.remove();
      });
    }
  });
}());
