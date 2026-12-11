/*
 * Where the user talks to the AI while it works, at the bottom of the page like a chat.
 *   note         one short line above the box: who reads the message and what happens then
 *   state        a blocks/status state before the note, optional ("needs-you" while the AI listens)
 *   placeholder  the hint in the empty box
 *   buttons      [blocks/button data] in the box's corner, the main one last
 */
(function () {
  "use strict";

  const html = ui.html;

  ui.define("composer", function (data) {
    const buttons = (data.buttons || []).map(function (button) {
      return ui.use("button", Object.assign({ small: true }, button));
    });

    return html`
      <div class="composer">
        ${data.note ? html`<p class="composer-note">${data.state ? ui.use("status", { state: data.state, label: data.note }) : ""}${data.note}</p>` : ""}
        <div class="composer-box">
          <textarea class="composer-input" rows="2" placeholder="${data.placeholder || ""}" aria-label="${data.placeholder || "Message"}"></textarea>
          <div class="composer-buttons">${buttons}</div>
        </div>
      </div>`;
  });
}());
