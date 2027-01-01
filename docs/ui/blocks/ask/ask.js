/*
 * What the AI waits for, in the place of the message box: a permission, its own questions, or a plan to approve.
 * The answers are numbered rows, as in the AI's own terminal: a click, the number key, or the arrows and Enter.
 *   questions  [{ title, text, body, options }], one at a time; the answer to the last one sends them all
 *              title: what the AI wants, in one line; text: why, in the AI's own words;
 *              body: exactly what it is about (HTML: blocks/command, blocks/code-view);
 *              options: [{ label, detail, write, many }]
 *                write: a click opens a field for the user's own words; it is the field's hint;
 *                many: a checkbox, several can be picked
 *   footer     a muted line at the bottom, for example that more questions wait
 */
(function () {
  "use strict";

  const html = ui.html;

  function option(item, index) {
    const mark = item.many
      ? html`<span class="ask-check">${ui.icon("check")}</span>`
      : html`<span class="ask-number">${index + 1}</span>`;
    const write = item.write
      ? html`
        <div class="ask-write" hidden>
          ${ui.use("field", { kind: "textarea", rows: 2, placeholder: item.write })}
          ${ui.use("button", { label: "Send", icon: "paper-plane", small: true, look: "primary", attrs: html`data-ask-send` })}
        </div>`
      : "";

    return html`
      <li>
        <button class="ask-option${index === 0 ? " is-active" : ""}" type="button"${item.write ? html` data-ask-write` : ""}${item.many ? html` data-ask-many aria-pressed="false"` : ""}>
          ${mark}
          <span class="ask-option-text">
            <span class="ask-option-label">${item.label}</span>
            ${item.detail ? html`<span class="ask-option-detail">${item.detail}</span>` : ""}
          </span>
        </button>
        ${write}
      </li>`;
  }

  function question(item, index, count) {
    const isMany = item.options.some(function (one) {
      return one.many;
    });
    const back = index > 0
      ? ui.use("button", { label: "Back", icon: "chevron-left", iconOnly: true, small: true, attrs: html`data-ask-back` })
      : "";

    return html`
      <div class="ask-question" data-ask-question ${index === 0 ? "" : html`hidden`}>
        <header class="ask-head">
          ${ui.use("status", { state: "needs-you", label: "Waits for you" })}
          <span class="ask-title">${item.title}</span>
          ${count > 1 ? html`<span class="ask-count">${back}${index + 1} of ${count}</span>` : ""}
        </header>
        ${item.text ? html`<p class="ask-text">${item.text}</p>` : ""}
        ${item.body}
        <ol class="ask-options">${item.options.map(option)}</ol>
        ${isMany ? html`<div>${ui.use("button", { label: index === count - 1 ? "Send" : "Next", small: true, look: "primary", attrs: html`data-ask-send` })}</div>` : ""}
      </div>`;
  }

  ui.define("ask", function (data) {
    return html`
      <section class="ask" data-ask>
        ${data.questions.map(function (item, index) {
          return question(item, index, data.questions.length);
        })}
        ${data.footer ? html`<p class="ask-footer">${data.footer}</p>` : ""}
      </section>`;
  });

  // --- the mock's clicks and keys; the page hears "ask-answered" once everything is answered ---

  function openQuestion(ask) {
    return ask.querySelector("[data-ask-question]:not([hidden])");
  }

  function goTo(ask, step) {
    const questions = Array.from(ask.querySelectorAll("[data-ask-question]"));
    const current = questions.indexOf(openQuestion(ask));
    const next = questions[current + step];
    if (!next) {
      ask.dispatchEvent(new CustomEvent("ask-answered", { bubbles: true }));

      return;
    }
    questions[current].hidden = true;
    next.hidden = false;
  }

  function activate(question, option) {
    question.querySelectorAll(".ask-option").forEach(function (other) {
      other.classList.toggle("is-active", other === option);
    });
  }

  function pick(ask, option) {
    activate(openQuestion(ask), option);
    if (option.hasAttribute("data-ask-many")) {
      const isPicked = option.getAttribute("aria-pressed") === "true";
      option.setAttribute("aria-pressed", isPicked ? "false" : "true");

      return;
    }
    if (option.hasAttribute("data-ask-write")) {
      const write = option.parentElement.querySelector(".ask-write");
      write.hidden = false;
      write.querySelector("textarea").focus();

      return;
    }
    goTo(ask, 1);
  }

  document.addEventListener("click", function (event) {
    const ask = event.target.closest("[data-ask]");
    if (!ask) {
      return;
    }
    const option = event.target.closest(".ask-option");
    if (option) {
      pick(ask, option);
    } else if (event.target.closest("[data-ask-send]")) {
      goTo(ask, 1);
    } else if (event.target.closest("[data-ask-back]")) {
      goTo(ask, -1);
    }
  });

  document.addEventListener("keydown", function (event) {
    const ask = document.querySelector("[data-ask]");
    if (!ask || event.ctrlKey || event.altKey || event.metaKey || event.target.matches("input, textarea, select")) {
      return;
    }
    const options = Array.from(openQuestion(ask).querySelectorAll(".ask-option"));
    const active = options.findIndex(function (option) {
      return option.classList.contains("is-active");
    });
    const byNumber = options[Number(event.key) - 1];
    if (byNumber) {
      event.preventDefault();
      pick(ask, byNumber);
    } else if (event.key === "ArrowDown" || event.key === "ArrowUp") {
      event.preventDefault();
      const step = event.key === "ArrowDown" ? 1 : options.length - 1;
      activate(openQuestion(ask), options[(active + step) % options.length]);
    } else if (event.key === "Enter" && !event.target.closest("button, a")) {
      event.preventDefault();
      pick(ask, options[active]);
    }
  });
}());
