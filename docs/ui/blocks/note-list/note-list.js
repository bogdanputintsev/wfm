/*
 * Memory notes, newest first. A note shows its title, the start of its text and one quiet line:
 * its kind, who wrote it and when. The notes are the user's own, on this computer. A click opens it in place with its full text and buttons.
 *   notes  [{ title, text, kind, author, when, isNew }]
 *          kind: "Rule" | "How it works" | "Decision" | "How to" | "Tech debt";
 *          author: "You" or the AI ("Claude"): whoever decided the note should exist;
 *          isNew: not opened yet, a small still dot that goes away when the note is opened
 *   empty  the line when no note matches
 * Each note carries data-kind and data-text, so a page can filter the list.
 */
(function () {
  "use strict";

  const html = ui.html;

  function note(item) {
    const buttons = [
      ui.use("button", { label: "Edit", icon: "pen", small: true }),
      ui.use("button", { label: "Delete", icon: "trash", small: true, look: "ghost" })
    ];
    const searchText = (item.title + " " + item.text).toLowerCase();

    return html`
      <li class="note-list-item" data-kind="${item.kind}" data-text="${searchText}">
        <button class="note-list-head" type="button" aria-expanded="false" data-note-toggle>
          <span class="note-list-title">
            ${item.isNew ? html`<span class="note-list-new" role="img" aria-label="New" data-tip="New, not opened yet"></span>` : ""}
            ${item.title}
          </span>
          <span class="note-list-text">${item.text}</span>
          <span class="note-list-meta">${item.kind} · ${item.author} · ${item.when}</span>
        </button>
        <div class="note-list-buttons">${buttons}</div>
      </li>`;
  }

  ui.define("note-list", function (data) {
    return html`
      <ul class="note-list">${(data.notes || []).map(note)}</ul>
      <p class="note-list-empty muted" hidden>${data.empty || "No notes match."}</p>`;
  });

  // Opening a note shows all of it; the first time, its "new" dot goes away.
  document.addEventListener("click", function (event) {
    const head = event.target.closest("[data-note-toggle]");
    if (!head) {
      return;
    }
    const isOpen = head.parentElement.classList.toggle("is-open");
    head.setAttribute("aria-expanded", isOpen ? "true" : "false");
    const newDot = head.querySelector(".note-list-new");
    if (isOpen && newDot) {
      newDot.classList.add("is-seen");
      newDot.addEventListener("animationend", function () {
        newDot.remove();
      });
    }
  });
}());
