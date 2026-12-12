/*
 * A comment thread: under a code line, on a whole file, or in a card (Brief); and what was sent to an agent,
 * in its log. The old review tool's look: a title row, each message in its own soft box with its author on top,
 * the buttons under the messages.
 *   kind      "discussion" a thread that is already on the merge request ("Discussion")
 *             "draft"      the user's own comment, not published yet ("Your comment")
 *             "ai"         a chat with the AI about a line (the AI's name), in the AI's color
 *             "new"        an empty comment box (Save draft, Cancel)
 *             "ask"        an empty box to ask the AI (Ask, Cancel)
 *             "sent"       what was sent to an agent: the user's message, the diff comments; only a title and a body,
 *                          and it can't be hidden
 *   ai        the AI's name ("Claude"), for "ai" and "ask"
 *   fromAi    for "sent": the main agent sent it to a helper (the AI's color and mark, not the user's)
 *   title     what follows the kind's name: "Claude · Watch out: a full garage drops the car"; for "sent" the whole title
 *   location  blocks/location data, for a thread shown away from its line (Brief)
 *   messages  [{ author, tag, text }]: tag is a small label after the author ("Draft")
 *   body      for "sent": what was sent (HTML, for example a paragraph or blocks/draft-list)
 *   buttons   [blocks/button data] under the messages (Reply, Edit, Delete, Turn into comment)
 *   ask       for "ai": the placeholder of the box at the bottom to ask the next question; Ask sends it
 * The x in the title row hides the thread; the line keeps a mark so it can be shown again.
 */
(function () {
  "use strict";

  const html = ui.html;
  /** Used when a page does not say which AI it is. */
  const DEFAULT_AI_NAME = "the AI";
  const KIND_ICONS = { discussion: "comments", draft: "comment", ai: "robot", new: "comment", ask: "robot" };
  const KIND_NAMES = { discussion: "Discussion", draft: "Your comment", new: "Your comment" };

  function aiName(data) {
    return data.ai || DEFAULT_AI_NAME;
  }

  function kindIcon(data) {
    if (data.kind === "sent") {
      return data.fromAi ? "robot" : "user";
    }

    return KIND_ICONS[data.kind] || KIND_ICONS.discussion;
  }

  function title(data) {
    if (data.kind === "sent") {
      return data.title;
    }
    const names = { ai: aiName(data), ask: "Ask " + aiName(data) };
    const kindName = names[data.kind] || KIND_NAMES[data.kind] || KIND_NAMES.discussion;

    return data.title ? kindName + " · " + data.title : kindName;
  }

  function head(data) {
    const hide = data.kind === "sent"
      ? ""
      : ui.use("button", { label: "Hide", icon: "xmark", iconOnly: true, small: true, attrs: html`data-thread-hide` });

    return html`
      <header class="thread-head">
        ${ui.icon(kindIcon(data), "thread-icon")}
        <span class="thread-title">${title(data)}</span>
        ${data.location ? ui.use("location", data.location) : ""}
        ${hide}
      </header>`;
  }

  function message(item) {
    const tag = item.tag ? ui.use("tag", { label: item.tag, filled: true }) : "";
    const author = item.author ? html`<p class="thread-message-author">${item.author}${tag}</p>` : "";

    return html`<div class="thread-message">${author}<p>${item.text}</p></div>`;
  }

  function buttonRow(buttons) {
    if (!buttons || !buttons.length) {
      return "";
    }

    return ui.use("button-row", { buttons: buttons, small: true });
  }

  function threadClasses(data) {
    return "thread is-" + data.kind + (data.kind === "sent" && data.fromAi ? " is-from-ai" : "");
  }

  function writingBox(data) {
    const isAsk = data.kind === "ask";
    const placeholder = isAsk ? "Ask " + aiName(data) + " about this line" : "Write a comment";
    const field = ui.use("field", { kind: "textarea", rows: 3, placeholder: placeholder });
    const main = isAsk
      ? { label: "Ask", icon: "paper-plane", look: "primary" }
      : { label: "Save draft", look: "primary", attrs: html`data-thread-save` };

    return html`
      <article class="${threadClasses(data)}">
        ${head(data)}
        ${field}
        ${buttonRow([main, { label: "Cancel", look: "ghost", attrs: html`data-thread-cancel` }])}
      </article>`;
  }

  function sentMessage(data) {
    return html`
      <article class="${threadClasses(data)}">
        ${head(data)}
        <div class="thread-body">${data.body}</div>
      </article>`;
  }

  /**
   * A thread of messages. A chat with the AI has a box for the next question; its Ask stays on the page,
   * so it is not the page's main button.
   */
  function messageThread(data) {
    const ask = data.ask ? ui.use("field", { kind: "textarea", rows: 2, placeholder: data.ask }) : "";
    const buttons = data.ask ? [{ label: "Ask", icon: "paper-plane" }].concat(data.buttons || []) : data.buttons;

    return html`
      <article class="${threadClasses(data)}">
        ${head(data)}
        <div class="thread-messages">${(data.messages || []).map(message)}</div>
        ${ask}
        ${buttonRow(buttons)}
      </article>`;
  }

  ui.define("thread", function (data) {
    if (data.kind === "new" || data.kind === "ask") {
      return writingBox(data);
    }
    if (data.kind === "sent") {
      return sentMessage(data);
    }

    return messageThread(data);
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
