/*
 * Pick one of a few ways to go on. The picked one opens and shows what it needs (a form, a button).
 *   items  [{ title, text, icon, selected, body, danger }]
 *          text: one line under the title; body: HTML shown when this one is picked; danger: it destroys something
 */
(function () {
  "use strict";

  const html = ui.html;

  ui.define("choices", function (data) {
    const items = (data.items || []).map(function (item) {
      const classes = ["choice"];
      if (item.selected) {
        classes.push("is-selected");
      }
      if (item.danger) {
        classes.push("is-danger");
      }

      return html`
        <li class="${classes.join(" ")}">
          <button class="choice-head" type="button" aria-pressed="${item.selected ? "true" : "false"}" data-choice>
            <span class="choice-radio" aria-hidden="true"></span>
            ${item.icon ? ui.icon(item.icon, "choice-icon") : ""}
            <span class="choice-text">
              <span class="choice-title">${item.title}</span>
              ${item.text ? html`<span class="choice-detail">${item.text}</span>` : ""}
            </span>
          </button>
          ${item.body ? html`<div class="choice-body">${item.body}</div>` : ""}
        </li>`;
    });

    return html`<ul class="choices">${items}</ul>`;
  });

  document.addEventListener("click", function (event) {
    const head = event.target.closest("[data-choice]");
    if (!head) {
      return;
    }
    const picked = head.closest(".choice");
    picked.parentElement.querySelectorAll(".choice").forEach(function (choice) {
      const isPicked = choice === picked;
      choice.classList.toggle("is-selected", isPicked);
      choice.querySelector("[data-choice]").setAttribute("aria-pressed", isPicked ? "true" : "false");
    });
  });
}());
