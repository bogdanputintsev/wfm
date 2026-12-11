/*
 * A comment thread: under a code line, on a whole file, or in a card (Brief). The old review tool's look:
 * a title row, each message in its own soft box with its author on top, the buttons under the messages.
 *   kind      "discussion" a thread that is already on the merge request ("Discussion")
 *             "draft"      the user's own comment, not published yet ("Your comment")
 *             "ai"         a chat with the AI about a line ("Claude"), in the AI's color
 *             "new"        an empty comment box (Save draft, Cancel)
 *             "ask"        an empty box to ask the AI (Ask, Cancel)
 *   title     what follows the kind's name: "Claude · Watch out: a full garage drops the car"
 *   location  blocks/location data, for a thread shown away from its line (Brief)
 *   messages  [{ author, tag, text }]: tag is a small label after the author ("Draft")
 *   buttons   [blocks/button data] under the messages (Reply, Edit, Delete, Turn into comment)
 *   ask       for "ai": the box at the bottom to ask the next question
 * The x in the title row hides the thread; the line keeps a mark so it can be shown again.
 */
(function () {
  "use strict";

  const html = ui.html;
  const KINDS = {
    discussion: { icon: "comments", name: "Discussion" },
    draft: { icon: "comment", name: "Your comment" },
    ai: { icon: "robot", name: "Claude" },
    new: { icon: "comment", name: "Your comment" },
    ask: { icon: "robot", name: "Ask Claude" }
  };

  function head(data) {
    const kind = KINDS[data.kind] || KINDS.discussion;
    const title = data.title ? kind.name + " · " + data.title : kind.name;

    return html`
      <header class="thread-head">
        ${ui.icon(kind.icon, "thread-icon")}
        <span class="thread-title">${title}</span>
        ${data.location ? ui.use("location", data.location) : ""}
        ${ui.use("button", { label: "Hide", icon: "xmark", iconOnly: true, small: true, attrs: html`data-thread-hide` })}
      </header>`;
  }

  function message(item) {
    const tag = item.tag ? ui.use("tag", { label: item.tag }) : "";
    const author = item.author ? html`<p class="thread-message-author">${item.author}${tag}</p>` : "";

    return html`<div class="thread-message">${author}<p>${item.text}</p></div>`;
  }

  function buttonRow(buttons) {
    if (!buttons || !buttons.length) {
      return "";
    }

    return html`<div class="thread-buttons">${buttons.map(function (button) {
      return ui.use("button", Object.assign({ small: true }, button));
    })}</div>`;
  }

  function writingBox(data) {
    const isAsk = data.kind === "ask";
    const field = ui.use("field", { kind: "textarea", rows: 3, placeholder: isAsk ? "Ask Claude about this line" : "Write a comment" });
    const main = isAsk
      ? { label: "Ask", icon: "paper-plane", look: "primary" }
      : { label: "Save draft", look: "primary", attrs: html`data-thread-save` };

    return html`
      <article class="thread is-${data.kind}">
        ${head(data)}
        ${field}
        ${buttonRow([main, { label: "Cancel", look: "ghost", attrs: html`data-thread-cancel` }])}
      </article>`;
  }

  ui.define("thread", function (data) {
    if (data.kind === "new" || data.kind === "ask") {
      return writingBox(data);
    }
    const ask = data.ask ? ui.use("field", { kind: "textarea", rows: 2, placeholder: data.ask }) : "";

    return html`
      <article class="thread is-${data.kind}">
        ${head(data)}
        <div class="thread-messages">${(data.messages || []).map(message)}</div>
        ${ask}
        ${buttonRow(data.buttons)}
      </article>`;
  });

  // --- the mock's clicks: Cancel and x close, Save draft turns the box into a draft ---

  document.addEventListener("click", function (event) {
    const thread = event.target.closest(".thread");
    if (!thread) {
      return;
    }
    if (event.target.closest("[data-thread-cancel], [data-thread-hide]")) {
      thread.remove();

      return;
    }
    if (!event.target.closest("[data-thread-save]")) {
      return;
    }
    const textArea = thread.querySelector("textarea");
    const text = textArea.value.trim();
    if (!text) {
      textArea.focus();

      return;
    }
    thread.outerHTML = ui.use("thread", {
      kind: "draft",
      messages: [{ author: "You", tag: "Draft", text: text }],
      buttons: [{ label: "Edit", icon: "pen", iconOnly: true }, { label: "Delete", icon: "trash", iconOnly: true }]
    }).toString();
  });
}());
