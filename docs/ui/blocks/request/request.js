/*
 * Something in a task waits for the user: the agent asks to run a command or asks the user to try its changes, a step stopped with an error,
 * a task stopped when wfm restarted. (After Stop the agent listens in blocks/composer, not here.) It sits inside the step it belongs to.
 *   title    what waits, in one sentence; none when the row above already says it (an agent's row in blocks/agents)
 *   text     one more sentence, optional
 *   command  a command it is about (blocks/command)
 *   body     more content before the buttons (HTML), for example what to try (blocks/try-list)
 *   field    a field to write in (blocks/field), for example the message after Stop
 *   details  the raw error, folded under "Details", with Copy details (the user sees what is copied)
 *   buttons  [blocks/button data], the main one first; a button with "follow" opens the follow-up instead
 *   follow   what a "follow" button opens in place of the buttons: { field, buttons }
 *            (Deny opens "What should Claude do instead?" and Send)
 */
(function () {
  "use strict";

  const html = ui.html;

  function buttonRow(buttons, rowAttrs) {
    const shown = (buttons || []).map(function (button) {
      return Object.assign({}, button, { attrs: button.follow ? html`data-request-follow` : button.attrs });
    });

    return ui.use("button-row", { buttons: shown, small: true, attrs: rowAttrs });
  }

  function details(text) {
    return html`
      <details class="request-details">
        <summary>Details</summary>
        <pre class="request-details-text">${text}</pre>
        ${ui.use("button", { label: "Copy details", icon: "copy", small: true, look: "ghost" })}
      </details>`;
  }

  ui.define("request", function (data) {
    const follow = data.follow
      ? html`
        <div class="request-follow" hidden>
          ${ui.use("field", data.follow.field)}
          ${buttonRow(data.follow.buttons)}
        </div>`
      : "";

    return html`
      <div class="request">
        ${data.title ? html`<p class="request-title">${data.title}</p>` : ""}
        ${data.text ? html`<p class="request-text">${data.text}</p>` : ""}
        ${data.command ? ui.use("command", { text: data.command }) : ""}
        ${data.body || ""}
        ${data.details ? details(data.details) : ""}
        ${data.field ? ui.use("field", data.field) : ""}
        ${buttonRow(data.buttons, html`data-request-main`)}
        ${follow}
      </div>`;
  });

  document.addEventListener("click", function (event) {
    const opener = event.target.closest("[data-request-follow]");
    if (!opener) {
      return;
    }
    const request = opener.closest(".request");
    request.querySelector("[data-request-main]").hidden = true;
    const follow = request.querySelector(".request-follow");
    follow.hidden = false;
    follow.querySelector(".field-control").focus();
  });
}());
