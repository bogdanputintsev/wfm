/*
 * The end of something: a task is done, a review is published. A check that draws itself, a title,
 * one sentence, a few facts, and what comes next.
 *   title  "Fix importer crash is done"
 *   text   one sentence
 *   facts  blocks/facts data
 *   body   what comes next (HTML), for example blocks/choices
 */
(function () {
  "use strict";

  const html = ui.html;

  ui.define("result", function (data) {
    return html`
      <section class="result">
        <svg class="result-check" viewBox="0 0 52 52" aria-hidden="true">
          <circle class="result-check-circle" cx="26" cy="26" r="24"></circle>
          <path class="result-check-mark" d="M15 27 l7 7 l15 -16"></path>
        </svg>
        <h1>${data.title}</h1>
        ${data.text ? html`<p class="result-text">${data.text}</p>` : ""}
        ${data.facts ? html`<div class="result-facts">${ui.use("facts", data.facts)}</div>` : ""}
        ${data.body ? html`<div class="result-body">${data.body}</div>` : ""}
      </section>`;
  });
}());
