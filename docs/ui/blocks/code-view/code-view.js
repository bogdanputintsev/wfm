/*
 * One file's changes: a header with the path and its buttons, then the lines with both line numbers,
 * added and removed lines in their colors, and comment threads under the lines they belong to.
 *   path      the file
 *   lines     [{ old, new, type, code, threads }]
 *             type: "same" | "added" | "removed" | "gap" (lines not shown; code says how many);
 *             threads: HTML under the line (blocks/thread)
 *   comments  the lines can be commented on and asked about: two small buttons show on the line under the mouse
 *   edit      an edit in a chat: only the path and how many lines changed on top, then the changed lines;
 *             added, removed: the counts; more: how many lines are not shown, behind "Show all"
 *   ai        the AI's name ("Claude"), for the button that asks it about a line
 * The real app draws the code with its code editor; this mock draws plain lines with a few syntax colors.
 */
(function () {
  "use strict";

  const html = ui.html;
  /** Used when a page does not say which AI it is. */
  const DEFAULT_AI_NAME = "the AI";
  const SIGN_OF = { added: "+", removed: "−", same: "", gap: "" };
  // A few C++ words, enough for the mock's syntax colors.
  const TOKEN_PATTERN = /(\/\/.*$)|("(?:[^"\\]|\\.)*")|\b(\d+)\b|\b(if|else|return|void|int|bool|const|class|public|private|throw|auto|for|while|struct|true|false|nullptr|std|static_cast)\b/g;
  const TOKEN_CLASSES = ["syn-comment", "syn-string", "syn-number", "syn-keyword"];

  function highlight(code) {
    const parts = [];
    let lastIndex = 0;
    let match;
    TOKEN_PATTERN.lastIndex = 0;
    while ((match = TOKEN_PATTERN.exec(code)) !== null) {
      parts.push(code.slice(lastIndex, match.index));
      const groupIndex = match.slice(1).findIndex(function (group) {
        return group !== undefined;
      });
      parts.push(html`<span class="${TOKEN_CLASSES[groupIndex]}">${match[0]}</span>`);
      lastIndex = match.index + match[0].length;
    }
    parts.push(code.slice(lastIndex));

    return parts;
  }

  function lineActions(aiName) {
    return html`
      <span class="code-line-actions">
        ${ui.use("button", { label: "Comment on this line", icon: "comment", iconOnly: true, small: true, floating: true, tint: "comment", attrs: html`data-line-comment` })}
        ${ui.use("button", { label: "Ask " + aiName + " about this line", icon: "robot", iconOnly: true, small: true, floating: true, tint: "ai", attrs: html`data-line-ask` })}
      </span>`;
  }

  function line(codeLine, data) {
    if (codeLine.type === "gap") {
      return html`<div class="code-gap">${ui.icon("ellipsis")}<span>${codeLine.code}</span></div>`;
    }
    const threads = codeLine.threads ? html`<div class="code-threads is-${codeLine.type || "same"}">${codeLine.threads}</div>` : "";

    return html`
      <div class="code-line is-${codeLine.type || "same"}">
        ${data.edit ? "" : html`<span class="code-number">${codeLine.old || ""}</span>`}
        <span class="code-number">${codeLine.new || (data.edit ? codeLine.old : "") || ""}</span>
        <span class="code-sign">${SIGN_OF[codeLine.type || "same"]}</span>
        <span class="code-text">${highlight(codeLine.code)}</span>
        ${data.comments ? lineActions(data.ai || DEFAULT_AI_NAME) : ""}
      </div>
      ${threads}`;
  }

  function editHeader(data) {
    return html`
      <div class="code-view-header">
        <code class="code-view-path" data-tip-if-cut>${data.path}</code>
        <span class="code-view-counts">
          ${data.added ? html`<span class="code-view-added">+${data.added}</span>` : ""}
          ${data.removed ? html`<span class="code-view-removed">−${data.removed}</span>` : ""}
        </span>
      </div>`;
  }

  function header(data) {
    return html`
      <div class="code-view-header">
        <code class="code-view-path" data-tip-if-cut>${data.path}</code>
        <span class="code-view-buttons">
          ${ui.use("button", { label: "Side by side", icon: "table-columns", small: true })}
          ${ui.use("button", { label: "Whole file", tip: "F", icon: "expand", small: true })}
          ${data.comments ? html`<span class="code-view-file-actions">${ui.use("button", { label: "Comment on this file", icon: "comment", iconOnly: true, small: true })}</span>` : ""}
        </span>
      </div>`;
  }

  ui.define("code-view", function (data) {
    const lines = (data.lines || []).map(function (codeLine) {
      return line(codeLine, data);
    });

    return html`
      <section class="code-view${data.edit ? " is-edit" : ""}" data-ai="${data.ai || ""}">
        ${data.edit ? editHeader(data) : header(data)}
        <div class="code-view-lines">${lines}</div>
        ${data.more ? html`<button class="code-view-more" type="button">Show ${data.more} more lines</button>` : ""}
      </section>`;
  });

  // --- the mock's clicks: a comment box opens under the line ---

  function threadsUnder(codeLine) {
    const next = codeLine.nextElementSibling;
    if (next && next.classList.contains("code-threads")) {
      return next;
    }
    const lineType = ["added", "removed"].find(function (type) {
      return codeLine.classList.contains("is-" + type);
    });
    const threads = document.createElement("div");
    threads.className = "code-threads is-" + (lineType || "same");
    codeLine.after(threads);

    return threads;
  }

  document.addEventListener("click", function (event) {
    const commentButton = event.target.closest("[data-line-comment]");
    const askButton = event.target.closest("[data-line-ask]");
    if (!commentButton && !askButton) {
      return;
    }
    const threads = threadsUnder(event.target.closest(".code-line"));
    const kind = commentButton ? "new" : "ask";
    const aiName = event.target.closest(".code-view").dataset.ai;
    threads.insertAdjacentHTML("beforeend", ui.use("thread", { kind: kind, ai: aiName }).toString());
    threads.lastElementChild.querySelector("textarea").focus();
  });
}());
