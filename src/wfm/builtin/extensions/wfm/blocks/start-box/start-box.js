/* The message box's behavior, on Home and in a chat. Enter starts or sends, Shift+Enter starts a new line, Shift+Tab
 * switches the mode. "/" at the start offers commands and "@" offers files. In a chat a sent message leaves the box at
 * once, and comes back when it couldn't be sent. The form never submits by itself. */
(function () {
  "use strict";

  const SUGGESTIONS_URL = "/api/suggestions";
  const SUGGESTIONS_BLOCK = "wfm.blocks.suggestions";
  const LIST_ID = "start-box-suggestions";
  const COMMANDS = "commands";
  const FILES = "files";
  const TYPED_COMMAND = /^\/(\S*)$/;
  const TYPED_FILE = /(?:^|\s)@([^\s"]*)$/;
  const ASK_AFTER_MS = 120;
  const HAS_TEXT_CLASS = "has-text";
  const CURRENT_CLASS = "is-current";
  const SUGGESTION = "[data-hook='suggestion']";

  /** What the user is typing right before the cursor, when something can be offered for it. */
  function typedQuery(input) {
    if (input.selectionStart !== input.selectionEnd) {
      return null;
    }
    const before = input.value.slice(0, input.selectionStart);
    const command = TYPED_COMMAND.exec(before);
    if (command) {
      return { kind: COMMANDS, query: command[1], start: 0 };
    }
    const file = TYPED_FILE.exec(before);

    return file ? { kind: FILES, query: file[1], start: before.length - file[1].length - 1 } : null;
  }

  /** The list over the box. where: says which chat, or what is picked on Home. */
  function createSuggestions(frame, input, texts, where) {
    const slot = frame.querySelector("[data-hook='suggestions']");
    let typed = null;
    let listed = null;
    let items = [];
    let current = 0;
    let timer = null;
    let askedCount = 0;

    function close() {
      window.clearTimeout(timer);
      askedCount += 1;
      typed = null;
      listed = null;
      items = [];
      slot.replaceChildren();
      input.removeAttribute("aria-activedescendant");
      input.removeAttribute("aria-controls");
    }

    function showCurrent() {
      slot.querySelectorAll(SUGGESTION).forEach(function (row, index) {
        const isCurrent = index === current;
        row.classList.toggle(CURRENT_CLASS, isCurrent);
        row.setAttribute("aria-selected", isCurrent ? "true" : "false");
        if (isCurrent) {
          row.scrollIntoView({ block: "nearest" });
          input.setAttribute("aria-activedescendant", row.id);
        }
      });
    }

    function draw() {
      const rows = items.map(function (item, index) {
        return Object.assign({ id: LIST_ID + "-" + index }, item);
      });
      wfm.render(slot, { template: SUGGESTIONS_BLOCK, id: LIST_ID, items: rows, empty: items.length ? null : texts.empty });
      input.setAttribute("aria-controls", LIST_ID);
      current = 0;
      showCurrent();
    }

    /** False while the list still belongs to what was typed, or to where the cursor was, a moment ago. */
    function isListCurrent() {
      const now = typedQuery(input);

      return Boolean(now && listed) && ["kind", "query", "start"].every(function (name) {
        return now[name] === listed[name];
      });
    }

    async function ask() {
      askedCount += 1;
      const number = askedCount;
      const asked = typed;
      try {
        const answer = await wfm.post(SUGGESTIONS_URL, Object.assign({ kind: typed.kind, query: typed.query }, where()));
        if (number === askedCount && typed) {
          items = answer.items;
          listed = asked;
          draw();
        }
      } catch (error) {
        console.error(error);
        if (number === askedCount) {
          close();
        }
      }
    }

    function onType() {
      typed = typedQuery(input);
      if (!typed) {
        close();

        return;
      }
      window.clearTimeout(timer);
      timer = window.setTimeout(ask, ASK_AFTER_MS);
    }

    function pick(index) {
      if (!isListCurrent()) {
        return;
      }
      const inserted = items[index].insert + " ";
      input.setRangeText(inserted, listed.start, input.selectionStart, "end");
      close();
      input.dispatchEvent(new Event("input", { bubbles: true }));
    }

    /** True when the key was for the list. */
    function onKey(event) {
      if (!typed || !slot.firstElementChild) {
        return false;
      }
      if (event.key === "Escape") {
        close();

        return true;
      }
      if (!items.length) {
        return false;
      }
      if (event.key === "ArrowDown" || event.key === "ArrowUp") {
        const step = event.key === "ArrowDown" ? 1 : -1;
        current = (current + step + items.length) % items.length;
        showCurrent();

        return true;
      }
      const isPick = (event.key === "Enter" || event.key === "Tab") && !event.shiftKey;
      const isWholeCommand = typed.kind === COMMANDS && items[current].insert === input.value;
      if (isPick && !isListCurrent()) {
        return typed.kind === FILES || event.key === "Tab";
      }
      if (!isPick || (event.key === "Enter" && isWholeCommand)) {
        return false;
      }
      pick(current);

      return true;
    }

    slot.addEventListener("mousedown", function (event) {
      event.preventDefault();
    });
    slot.addEventListener("click", function (event) {
      const row = event.target.closest(SUGGESTION);
      if (row) {
        pick(Array.from(slot.querySelectorAll(SUGGESTION)).indexOf(row));
      }
    });
    input.addEventListener("blur", close);
    ["click", "keyup"].forEach(function (moved) {
      input.addEventListener(moved, function () {
        if (typed && !isListCurrent()) {
          onType();
        }
      });
    });

    return { onType: onType, onKey: onKey, close: close };
  }

  /** The next mode of the one menu of modes that shows. */
  function switchMode(form) {
    const menus = Array.from(form.querySelectorAll("[data-hook='dropdown'][data-name='mode']"));
    const menu = menus.find(function (candidate) {
      return !candidate.closest("[hidden]");
    });
    if (!menu) {
      return;
    }
    const rows = Array.from(menu.querySelectorAll("[data-hook='menu-item']"));
    const index = rows.findIndex(function (row) {
      return row.classList.contains(CURRENT_CLASS);
    });
    const next = rows[(index + 1) % rows.length];
    next.click();
    rows.forEach(function (row) {
      row.classList.toggle(CURRENT_CLASS, row === next);
    });
  }

  wfm.behavior(document.currentScript, {
    mounted: function (form, data) {
      const frame = form.parentElement;
      const input = form.querySelector("[data-hook='input']");
      const hint = frame.querySelector("[data-hook='hint']");
      const problem = frame.querySelector("[data-hook='problem']");
      const suggestions = createSuggestions(frame, input, { empty: data.noSuggestions }, function () {
        return data.chat ? { task: data.sendData.task }
          : { ai: form.querySelector("input[name='ai']").value, projects: form.querySelector("input[name='projects']").value };
      });

      /** In the hint's place; an empty text brings the hint back. */
      function showProblem(text) {
        problem.textContent = text;
        problem.hidden = !text;
        hint.hidden = Boolean(text);
      }

      function showSendOrStop() {
        form.classList.toggle(HAS_TEXT_CLASS, input.value.trim() !== "");
      }

      async function send() {
        const message = input.value;
        if (!message.trim()) {
          return;
        }
        input.value = "";
        showSendOrStop();
        try {
          await wfm.sendAction(data.sendAction, Object.assign({ text: message }, data.sendData));
        } catch (error) {
          input.value = input.value ? message + "\n" + input.value : message;
          showSendOrStop();
          if (error.isAboutText) {
            showProblem(error.message);
          } else {
            wfm.showError(error);
          }
        }
      }

      function submit() {
        suggestions.close();
        if (data.chat) {
          send();

          return;
        }
        const start = form.querySelector(".start-box-buttons [data-action]");
        if (input.value.trim() && start && !start.disabled) {
          start.click();
        }
      }

      form.addEventListener("submit", function (event) {
        event.preventDefault();
      });
      form.addEventListener("input", function () {
        showProblem("");
        showSendOrStop();
        suggestions.onType();
      });
      form.addEventListener("wfm-refused", function (event) {
        if (event.detail.isAboutText) {
          event.preventDefault();
          showProblem(event.detail.message);
          input.focus();
        }
      });
      form.addEventListener("click", function (event) {
        if (event.target.closest("[data-hook='send']")) {
          submit();
          input.focus();
        }
      });
      input.addEventListener("keydown", function (event) {
        if (event.isComposing) {
          return;
        }
        if (suggestions.onKey(event)) {
          event.preventDefault();
          event.stopPropagation();
        } else if (event.key === "Tab" && event.shiftKey) {
          event.preventDefault();
          switchMode(form);
        } else if (event.key === "Enter" && !event.shiftKey) {
          event.preventDefault();
          submit();
        }
      });
      input.focus({ preventScroll: true });
    }
  });
}());
