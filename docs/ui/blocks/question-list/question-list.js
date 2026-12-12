/*
 * Questions the AI asks the user, one at a time, like a short form. The same block in the Questions step and when
 * an agent asks during its work.
 *   On top, a tab per question: (1) (2) (3); an answered one gets a check. Only the open question shows.
 *   Picking a choice answers it and opens the next one without an answer. Send shows only when all are answered.
 *   items    [{ text, choices, picked, answer, placeholder }]
 *            text: the question, one line;
 *            choices: answers to pick from (one), and Other, which opens a field for the user's own words;
 *            no choices: a field to write in, with Next (Skip while it is empty, if placeholder says it is optional);
 *            picked: the choice picked from the start; answer: text written from the start
 *   send     blocks/button data of the button that sends the answers (Send answers)
 *   buttons  [blocks/button data] shown all the time next to it (Skip the questions), optional
 */
(function () {
  "use strict";

  const html = ui.html;
  const OTHER = "Other";
  /** How long a picked choice stays in sight before the next question opens. */
  const NEXT_QUESTION_MS = 250;

  function isAnswered(item) {
    return item.picked !== undefined || Boolean(item.answer);
  }

  function tab(item, index, current) {
    const answered = isAnswered(item);

    return html`
      <button class="question-list-tab${answered ? " is-answered" : ""}" type="button"
        aria-current="${index === current ? "step" : "false"}" data-question-tab="${index}">
        ${answered ? ui.icon("check") : index + 1}
      </button>`;
  }

  function choiceAnswer(item) {
    const pills = item.choices.concat([OTHER]).map(function (choice, index) {
      return { label: choice, pressed: index === item.picked };
    });

    return html`
      ${ui.use("toggle-group", { label: item.text, small: true, items: pills })}
      <div class="question-list-own" hidden>
        ${ui.use("field", { placeholder: "Say it in your words" })}
        ${ui.use("button", { label: "Next", small: true, attrs: html`data-question-next` })}
      </div>`;
  }

  function textAnswer(item) {
    return html`
      <div class="question-list-own">
        ${ui.use("field", { kind: "textarea", rows: 2, placeholder: item.placeholder, value: item.answer })}
        ${ui.use("button", { label: item.placeholder ? "Skip" : "Next", small: true, attrs: html`data-question-next data-optional="${item.placeholder ? "true" : "false"}"` })}
      </div>`;
  }

  ui.define("question-list", function (data) {
    const firstOpen = data.items.findIndex(function (item) {
      return !isAnswered(item);
    });
    const current = firstOpen === -1 ? 0 : firstOpen;
    const questions = data.items.map(function (item, index) {
      return html`
        <div class="question-list-question" data-question="${index}" data-answered="${isAnswered(item) ? "true" : "false"}"
          ${index === current ? "" : html`hidden`}>
          <p class="question-list-text">${item.text}</p>
          ${item.choices ? choiceAnswer(item) : textAnswer(item)}
        </div>`;
    });
    const allAnswered = firstOpen === -1;
    const send = ui.use("button", Object.assign({}, data.send, { small: true }));
    const others = (data.buttons || []).map(function (button) {
      return ui.use("button", Object.assign({ small: true }, button));
    });

    return html`
      <div class="question-list">
        <div class="question-list-tabs">${data.items.map(function (item, index) {
          return tab(item, index, current);
        })}</div>
        ${questions}
        <div class="question-list-buttons">
          <span class="question-list-send" ${allAnswered ? "" : html`hidden`}>${send}</span>
          ${others}
        </div>
      </div>`;
  });

  // --- moving through the questions (the mock keeps the answers on the page only) ---

  function open(list, index) {
    list.querySelectorAll("[data-question]").forEach(function (question) {
      question.hidden = Number(question.dataset.question) !== index;
    });
    list.querySelectorAll("[data-question-tab]").forEach(function (tabButton) {
      tabButton.setAttribute("aria-current", Number(tabButton.dataset.questionTab) === index ? "step" : "false");
    });
  }

  function markAnswered(list, question) {
    question.dataset.answered = "true";
    const index = Number(question.dataset.question);
    const tabButton = list.querySelector('[data-question-tab="' + index + '"]');
    tabButton.classList.add("is-answered");
    tabButton.innerHTML = String(ui.icon("check"));
  }

  /** Opens the next question without an answer, or shows Send when there is none. */
  function goOn(list) {
    const questions = Array.from(list.querySelectorAll("[data-question]"));
    const next = questions.find(function (question) {
      return question.dataset.answered !== "true";
    });
    if (next) {
      window.setTimeout(function () {
        open(list, Number(next.dataset.question));
      }, NEXT_QUESTION_MS);

      return;
    }
    list.querySelector(".question-list-send").hidden = false;
  }

  document.addEventListener("click", function (event) {
    const list = event.target.closest(".question-list");
    if (!list) {
      return;
    }
    const tabButton = event.target.closest("[data-question-tab]");
    if (tabButton) {
      open(list, Number(tabButton.dataset.questionTab));

      return;
    }
    const question = event.target.closest("[data-question]");
    const pill = event.target.closest("[data-toggle]");
    if (question && pill) {
      const own = question.querySelector(".question-list-own");
      const isOther = pill.textContent.trim() === OTHER;
      own.hidden = !isOther;
      if (isOther) {
        own.querySelector(".field-control").focus();

        return;
      }
      markAnswered(list, question);
      goOn(list);

      return;
    }
    if (question && event.target.closest("[data-question-next]")) {
      markAnswered(list, question);
      goOn(list);
    }
  });

  // An optional question's Skip becomes Next once something is written.
  document.addEventListener("input", function (event) {
    const own = event.target.closest(".question-list-own");
    const next = own ? own.querySelector('[data-optional="true"] .button-label') : null;
    if (next) {
      next.textContent = event.target.value.trim() ? "Next" : "Skip";
    }
  });
}());
