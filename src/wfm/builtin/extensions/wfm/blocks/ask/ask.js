/* The question box's behavior: one question at a time; a click, the number key, or the arrows and Enter pick an answer.
 * The answer to the last question sends them all. When it interrupts a half-written message, no answer is picked and
 * keys count only after an arrow or a click. */
(function () {
  "use strict";

  const ACTIVE_CLASS = "is-active";
  const QUESTION = "[data-hook='question']";
  const OPTION = "[data-hook='option']";
  const WRITE = "[data-hook='write']";
  const PRESSED = "aria-pressed";
  const TYPING = "input, textarea, select";
  /** The AI's own questions have picks, not a choice. */
  const NO_CHOICE = "";
  /** Someone who is typing when a question appears must not answer it by accident, so keys count after a short pause. */
  const KEY_PAUSE_MS = 800;
  /** The second click of a double-click must not answer the next question. */
  const CLICK_PAUSE_MS = 500;
  const MESSAGE_BOX = "[data-hook='input']";
  const ARROWS = ["ArrowDown", "ArrowUp"];

  function openQuestion(ask) {
    return ask.querySelector(QUESTION + ":not([hidden])");
  }

  function options(question) {
    return Array.from(question.querySelectorAll(OPTION));
  }

  function activate(question, option) {
    options(question).forEach(function (other) {
      other.classList.toggle(ACTIVE_CLASS, other === option);
    });
  }

  function openWriting(option) {
    const write = option.parentElement.querySelector(WRITE);
    write.hidden = false;
    write.querySelector("textarea").focus();
  }

  /** What was picked and written, under the names the server expects. */
  function answers(ask, choice) {
    const values = { choice: choice };
    ask.querySelectorAll("textarea[name]").forEach(function (field) {
      values[field.name] = field.value;
    });
    ask.querySelectorAll(QUESTION).forEach(function (question) {
      const name = question.dataset.picked;
      if (name) {
        values[name] = options(question).filter(function (option) {
          return option.dataset.isPicked === "true" || option.getAttribute(PRESSED) === "true";
        }).map(function (option) {
          return option.dataset.value;
        });
      }
    });

    return values;
  }

  async function goOn(ask, data, choice) {
    const questions = Array.from(ask.querySelectorAll(QUESTION));
    const current = questions.indexOf(openQuestion(ask));
    const next = questions[current + 1];
    if (next) {
      questions[current].hidden = true;
      next.hidden = false;
      ask.wfmPause();
      ask.focus();

      return;
    }
    if (ask.inert) {
      return;
    }
    ask.inert = true;
    try {
      await wfm.sendAction(data.action, Object.assign(answers(ask, choice), data.send));
    } catch (error) {
      wfm.showError(error);
    } finally {
      ask.inert = false;
    }
  }

  function goBack(ask) {
    const question = openQuestion(ask);
    question.hidden = true;
    question.previousElementSibling.hidden = false;
  }

  function pick(ask, data, option) {
    const question = openQuestion(ask);
    activate(question, option);
    if (option.hasAttribute(PRESSED)) {
      option.setAttribute(PRESSED, option.getAttribute(PRESSED) === "true" ? "false" : "true");
    } else if (option.parentElement.querySelector(WRITE)) {
      openWriting(option);
    } else {
      options(question).forEach(function (other) {
        other.dataset.isPicked = other === option ? "true" : "false";
      });
      question.querySelectorAll("textarea").forEach(function (field) {
        field.value = "";
      });
      goOn(ask, data, data.questions[0].picked ? NO_CHOICE : option.dataset.value);
    }
  }

  /** Next or Send: the user's own words replace a single choice, and add to several. */
  function onNext(ask, data, button) {
    const write = button.closest(WRITE);
    const option = write ? write.parentElement.querySelector(OPTION) : null;
    const hasWords = write && write.querySelector("textarea").value.trim() !== "";
    if (hasWords) {
      options(openQuestion(ask)).forEach(function (other) {
        other.dataset.isPicked = "false";
      });
    }
    goOn(ask, data, option && option.dataset.value ? option.dataset.value : NO_CHOICE);
  }

  function isForAsk(event) {
    const isElsewhere = event.target.matches(TYPING) || document.querySelector("dialog[open]")
      || event.target.closest("[data-hook='dropdown']");

    return !event.ctrlKey && !event.altKey && !event.metaKey && !isElsewhere;
  }

  function onKey(ask, data, event) {
    const question = openQuestion(ask);
    const all = options(question);
    const active = all.findIndex(function (option) {
      return option.classList.contains(ACTIVE_CLASS);
    });
    const byNumber = all[Number(event.key) - 1];
    if (byNumber) {
      event.preventDefault();
      pick(ask, data, byNumber);
    } else if (event.key === "ArrowDown" || event.key === "ArrowUp") {
      event.preventDefault();
      const step = event.key === "ArrowDown" ? 1 : -1;
      const next = active < 0 ? 0 : (active + step + all.length) % all.length;
      activate(question, all[next]);
    } else if (event.key === "Enter" && active >= 0 && !event.target.closest("button, a, summary")) {
      event.preventDefault();
      pick(ask, data, all[active]);
    }
  }

  wfm.behavior(document.currentScript, {
    mounted: function (ask, data) {
      let appearedAt = Date.now();
      const messageBox = document.querySelector(MESSAGE_BOX);
      let quietSince = appearedAt;
      let isMidMessage = messageBox !== null && messageBox.value.trim() !== "";
      ask.tabIndex = -1;
      ask.wfmPause = function () {
        appearedAt = Date.now();
      };
      ask.querySelectorAll(QUESTION).forEach(function (question, index) {
        activate(question, isMidMessage ? null : options(question)[0]);
        data.questions[index].options.forEach(function (option, optionIndex) {
          if (option.write && option.write.isOpen) {
            options(question)[optionIndex].parentElement.querySelector(WRITE).hidden = false;
          }
        });
      });
      ask.addEventListener("click", function (event) {
        if (Date.now() - appearedAt < CLICK_PAUSE_MS) {
          return;
        }
        isMidMessage = false;
        const option = event.target.closest(OPTION);
        const button = event.target.closest("[data-hook='next']");
        if (option) {
          pick(ask, data, option);
        } else if (button) {
          onNext(ask, data, button);
        } else if (event.target.closest("[data-hook='back']")) {
          goBack(ask);
        }
      });
      ask.addEventListener("keydown", function (event) {
        if (event.key === "Enter" && !event.shiftKey && !event.isComposing && event.target.matches("textarea")) {
          event.preventDefault();
          event.stopPropagation();
          event.target.closest(WRITE).querySelector("[data-hook='next']").click();
        }
      });
      ask.wfmOnKey = function (event) {
        if (!isForAsk(event)) {
          return;
        }
        if (event.repeat && !ARROWS.includes(event.key)) {
          return;
        }
        const isTypingOn = Date.now() - quietSince < KEY_PAUSE_MS;
        if (isTypingOn) {
          quietSince = Date.now();
          event.preventDefault();

          return;
        }
        if (isMidMessage && !ARROWS.includes(event.key)) {
          return;
        }
        isMidMessage = false;
        onKey(ask, data, event);
      };
      document.addEventListener("keydown", ask.wfmOnKey);
    },
    removed: function (ask) {
      document.removeEventListener("keydown", ask.wfmOnKey);
    }
  });
}());
