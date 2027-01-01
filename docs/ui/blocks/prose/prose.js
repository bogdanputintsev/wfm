/*
 * The AI's plain words in a section: a few short paragraphs, code words as small chips.
 *   paragraphs  [text or HTML], one per paragraph
 *   body        what the AI wrote in a chat, already turned into HTML (lists, code), instead of paragraphs
 *   lead        the larger text that opens a section (the Brief)
 */
(function () {
  "use strict";

  const html = ui.html;

  ui.define("prose", function (data) {
    const paragraphs = (data.paragraphs || []).map(function (paragraph) {
      return html`<p>${paragraph}</p>`;
    });

    return html`<div class="prose${data.lead ? " is-lead" : ""}">${paragraphs}${data.body}</div>`;
  });
}());
