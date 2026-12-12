/*
 * The page's one calm column next to the side list: the task overview, a step page, the chat.
 *   body    what is in the column (HTML)
 *   bottom  a box that stays under the column, such as the composer (HTML, optional).
 *           With it the column scrolls on its own above the box, like a chat ([data-log] is the part that scrolls).
 *   jump    with bottom: the column stays at its newest end; scrolled up, "Jump to the latest" brings the user back
 */
(function () {
  "use strict";

  const html = ui.html;

  ui.define("column", function (data) {
    if (!data.bottom) {
      return html`<div class="column">${data.body}</div>`;
    }

    return html`
      <div class="column-page">
        <div class="column-scroll" data-log>
          <div class="column">${data.body}</div>
        </div>
        <div class="column-bottom">
          ${data.jump ? html`
            <span class="column-jump" data-jump hidden>
              ${ui.use("button", { label: "Jump to the latest", icon: "arrow-down", small: true, floating: true, attrs: html`data-jump-button` })}
            </span>` : ""}
          ${data.bottom}
        </div>
      </div>`;
  });

  /** How far from the end the user must scroll before Jump to the latest shows. */
  const JUMP_SHOW_PX = 120;

  function isNearEnd(scroller) {
    return scroller.scrollHeight - scroller.scrollTop - scroller.clientHeight < JUMP_SHOW_PX;
  }

  document.addEventListener("scroll", function (event) {
    const scroller = event.target;
    if (!scroller.matches || !scroller.matches(".column-scroll")) {
      return;
    }
    const jump = scroller.parentElement.querySelector("[data-jump]");
    if (jump) {
      jump.hidden = isNearEnd(scroller);
    }
  }, true);

  document.addEventListener("click", function (event) {
    const button = event.target.closest("[data-jump-button]");
    if (button) {
      const scroller = button.closest(".column-page").querySelector(".column-scroll");
      scroller.scrollTop = scroller.scrollHeight;
    }
  });
}());
