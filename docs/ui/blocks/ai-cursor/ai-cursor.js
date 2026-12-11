/*
 * Where the AI writes right now, like a co-editor's cursor in a shared document:
 * a thin caret in the AI's color with a small name flag above it.
 *   name    who writes ("Claude")
 *   typing  true while text arrives: the caret stays still; otherwise it blinks softly
 */
(function () {
  "use strict";

  const html = ui.html;

  ui.define("ai-cursor", function (data) {
    return html`
      <span class="ai-cursor${data.typing ? " is-typing" : ""}" role="img" aria-label="${data.name} writes here">
        <span class="ai-cursor-flag">${ui.icon("robot")}${data.name}</span>
      </span>`;
  });
}());
