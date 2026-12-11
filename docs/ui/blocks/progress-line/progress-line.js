/*
 * A thin green light that runs along the top edge of something that runs now: a running step, a running action's log.
 * The parent needs position: relative (and overflow: hidden if its corners are round).
 * No data.
 */
(function () {
  "use strict";

  const html = ui.html;

  ui.define("progress-line", function () {
    return html`<span class="progress-line" aria-hidden="true"></span>`;
  });
}());
