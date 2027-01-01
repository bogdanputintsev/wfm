/*
 * Where the user writes to the AI, the same box on Home and in a chat: the text, and the choices under it.
 *   placeholder  the hint in the empty box
 *   label        the box's name for screen readers, when it isn't Home's question
 *   text         what is typed already
 *   rows         how high the empty box is (default 3); it grows with the text
 *   choices      [blocks/dropdown data]: the projects, the AI's model, its effort, the mode
 *   suggestions  blocks/suggestions data: the list for "/" or "@", over the box
 *   chat         in a chat: a round Send instead of Start
 *   stop         the AI works: Stop takes Send's place until something is typed
 *   hint         a muted line under the box, on the left; facts: one on the right, with factsTip
 *   problem      why the typed text wasn't sent, in the hint's place until the text changes
 * Enter sends, Shift+Enter starts a new line.
 */
(function () {
  "use strict";

  const html = ui.html;
  const DEFAULT_ROWS = 3;

  function submitButtons(data) {
    if (!data.chat) {
      return ui.use("button", { label: "Start", icon: "arrow-right", iconAfter: true, look: "primary", tip: "Enter", attrs: html`data-start` });
    }
    const stop = data.stop
      ? html`<span data-stop-slot>${ui.use("button", { label: "Stop", tip: "Stop (Esc)", icon: "stop", iconOnly: true, attrs: html`data-stop` })}</span>`
      : "";

    return html`
      ${stop}
      <span class="start-box-send" data-send-slot ${data.stop && !data.text ? html`hidden` : ""}>
        ${ui.use("button", { label: "Send", tip: "Send (Enter)", icon: "arrow-up", iconOnly: true, attrs: html`data-send` })}
      </span>`;
  }

  ui.define("start-box", function (data) {
    const choices = (data.choices || []).map(function (choice) {
      return ui.use("dropdown", Object.assign({ choose: true, up: data.chat }, choice));
    });
    const footer = data.hint || data.problem || data.facts
      ? html`
        <p class="start-box-footer">
          ${data.problem ? html`<span class="start-box-problem" role="alert">${data.problem}</span>` : html`<span>${data.hint}</span>`}
          <span${data.factsTip ? html` data-tip="${data.factsTip}"` : ""}>${data.facts}</span>
        </p>`
      : "";

    return html`
      <div class="start-box-frame">
        ${data.suggestions ? html`<div class="start-box-suggestions">${ui.use("suggestions", data.suggestions)}</div>` : ""}
        <form class="start-box${data.chat ? " is-chat" : ""}" onsubmit="return false">
          <textarea class="start-box-input" rows="${data.rows || DEFAULT_ROWS}" placeholder="${data.placeholder}" aria-label="${data.label || "What do you want to do?"}">${data.text}</textarea>
          <div class="start-box-bar">
            <span class="start-box-choices">${choices}</span>
            <span class="start-box-buttons">${submitButtons(data)}</span>
          </div>
        </form>
        ${footer}
      </div>`;
  });

  // While the AI works, Stop turns into Send as soon as there is something to send.
  document.addEventListener("input", function (event) {
    const box = event.target.closest(".start-box");
    const stopSlot = box ? box.querySelector("[data-stop-slot]") : null;
    if (!stopSlot) {
      return;
    }
    const hasText = event.target.value.trim() !== "";
    stopSlot.hidden = hasText;
    box.querySelector("[data-send-slot]").hidden = !hasText;
  });

  document.addEventListener("keydown", function (event) {
    if (event.key !== "Enter" || event.shiftKey || event.isComposing || !event.target.matches(".start-box-input")) {
      return;
    }
    event.preventDefault();
    const button = event.target.closest(".start-box").querySelector("[data-start], [data-send]");
    if (event.target.value.trim()) {
      button.click();
    }
  });
}());
