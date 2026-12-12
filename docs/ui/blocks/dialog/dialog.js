/*
 * A dialog over a dimmed page. Only for a choice the user must make before going on.
 *   title    one short question or statement
 *   text     one or two sentences, optional
 *   buttons  [blocks/button data], the main one last; every button closes the dialog in this mock
 * ui.showDialog(data) opens one; Esc, a click on the dimmed page or any button closes it.
 * ui.confirm({ title, text, yes }, onYes) asks before something is deleted: Cancel, and a red button named yes
 * that calls onYes.
 */
(function () {
  "use strict";

  const html = ui.html;

  ui.define("dialog", function (data) {
    const buttons = (data.buttons || []).map(function (button) {
      return Object.assign({ attrs: html`data-dialog-close` }, button);
    });

    return html`
      <div class="dialog-scrim" data-dialog-close>
        <section class="dialog" role="dialog" aria-modal="true" aria-labelledby="dialog-title">
          <h2 id="dialog-title">${data.title}</h2>
          ${data.text ? html`<p class="dialog-text">${data.text}</p>` : ""}
          <div class="dialog-buttons">${ui.use("button-row", { buttons: buttons, end: true })}</div>
        </section>
      </div>`;
  });

  function close() {
    const scrim = document.querySelector(".dialog-scrim");
    if (scrim) {
      scrim.remove();
    }
  }

  ui.showDialog = function (data) {
    close();
    document.body.insertAdjacentHTML("beforeend", ui.use("dialog", data).toString());
    const lastButton = document.querySelector(".dialog-buttons .button:last-child");
    if (lastButton) {
      lastButton.focus();
    }
  };

  /** What the red button of the open confirmation does. */
  let onConfirm = null;

  ui.confirm = function (data, onYes) {
    onConfirm = onYes;
    ui.showDialog({
      title: data.title,
      text: data.text,
      buttons: [
        { label: "Cancel", look: "ghost" },
        { label: data.yes, look: "danger", attrs: html`data-dialog-close data-dialog-confirm` }
      ]
    });
  };

  document.addEventListener("click", function (event) {
    if (event.target.closest("[data-dialog-confirm]") && onConfirm) {
      const confirmed = onConfirm;
      onConfirm = null;
      confirmed();
    }
    const closer = event.target.closest("[data-dialog-close]");
    const insideDialog = event.target.closest(".dialog");
    if (closer && (!insideDialog || closer !== event.target.closest(".dialog-scrim"))) {
      close();
    }
  });

  document.addEventListener("keydown", function (event) {
    if (event.key === "Escape") {
      close();
    }
  });
}());
