/*
 * A row of buttons: under a form, in a request, in a dialog. The one way to put buttons side by side.
 * The main button sits at the outer edge: first in a row on the left, last in a row on the right (end).
 *   buttons  [blocks/button data], in the order they show
 *   end      the row sits on the right (a dialog, the composer)
 *   small    every button is small (rows in cards and steps)
 *   attrs    extra attributes on the row (already safe HTML from ui.html)
 */
(function () {
  "use strict";

  const html = ui.html;

  ui.define("button-row", function (data) {
    const buttons = (data.buttons || []).map(function (button) {
      return ui.use("button", data.small ? Object.assign({ small: true }, button) : button);
    });

    return html`<div class="button-row${data.end ? " is-end" : ""}"${data.attrs ? html` ${data.attrs}` : ""}>${buttons}</div>`;
  });
}());
