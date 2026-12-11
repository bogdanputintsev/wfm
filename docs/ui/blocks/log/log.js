/*
 * A command's full log in a fixed-width font, never cut. Important lines (an action's "Error|FAILED") are marked,
 * and their count on top jumps from one to the next.
 *   lines  [{ text, important }]
 */
(function () {
  "use strict";

  const html = ui.html;

  ui.define("log", function (data) {
    const lines = data.lines || [];
    const importantCount = lines.filter(function (line) {
      return line.important;
    }).length;
    const summary = importantCount
      ? html`<button class="log-summary" type="button" data-log-next>${ui.icon("circle-exclamation")}${importantCount} important ${importantCount === 1 ? "line" : "lines"}${ui.icon("arrow-down", "log-summary-arrow")}</button>`
      : "";

    return html`
      <div class="log">
        ${summary}
        <pre class="log-lines">${lines.map(function (line) {
          return html`<span class="log-line${line.important ? " is-important" : ""}">${line.text}</span>`;
        })}</pre>
      </div>`;
  });

  // The count on top goes to the next important line, and around again.
  document.addEventListener("click", function (event) {
    const summary = event.target.closest("[data-log-next]");
    if (!summary) {
      return;
    }
    const log = summary.closest(".log");
    const important = Array.from(log.querySelectorAll(".log-line.is-important"));
    const index = Number(log.dataset.nextImportant || 0) % important.length;
    important.forEach(function (line) {
      line.classList.remove("is-shown");
    });
    important[index].classList.add("is-shown");
    important[index].scrollIntoView({ block: "center", behavior: "smooth" });
    log.dataset.nextImportant = String(index + 1);
  });
}());
