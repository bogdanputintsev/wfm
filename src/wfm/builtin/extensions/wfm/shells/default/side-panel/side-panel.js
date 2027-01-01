/* The Changes panel of a chat: opens from its button, from "/diff" and when the chat is closed (the address then ends
 * with its hash), and shows what is new while the AI works. What is unfolded stays unfolded. */
(function () {
  "use strict";

  const CHANGES_URL = "/api/changes";
  const TRY_AGAIN_MS = 2000;

  function createPanel(panel, data) {
    const content = panel.querySelector("[data-hook='panel-content']");
    const opened = new Set();
    const whole = new Set();
    let isClosing = false;
    let shown = "";
    let isAsking = false;
    let isAskingWanted = false;
    let isFreshWanted = false;
    let tryAgainTimer = null;

    function draw(part) {
      const json = JSON.stringify(part);
      if (json === shown) {
        return;
      }
      const body = content.querySelector("[data-hook='panel-body']");
      const top = body ? body.scrollTop : 0;
      const focusedKey = content.contains(document.activeElement) ? document.activeElement.dataset.key : null;
      wfm.render(content, part);
      shown = json;
      content.querySelector("[data-hook='panel-body']").scrollTop = top;
      const focused = focusedKey && Array.from(content.querySelectorAll("[data-hook='file']")).find(function (row) {
        return row.dataset.key === focusedKey;
      });
      if (focused) {
        focused.focus({ preventScroll: true });
      }
    }

    function showProblem(sentence) {
      const problem = document.createElement("p");
      problem.className = "panel-body panel-empty";
      problem.textContent = sentence;
      content.replaceChildren(problem);
      shown = "";
    }

    /** Only one question at a time is on its way; what comes meanwhile is asked for right after. */
    async function load(isFresh) {
      isFreshWanted = isFreshWanted || isFresh;
      if (panel.hidden) {
        return;
      }
      if (isAsking) {
        isAskingWanted = true;

        return;
      }
      isAsking = true;
      const question = { task: data.task, opened: Array.from(opened), whole: Array.from(whole), closing: isClosing, fresh: isFreshWanted };
      isFreshWanted = false;
      window.clearTimeout(tryAgainTimer);
      try {
        draw((await wfm.post(CHANGES_URL, question)).panel);
      } catch (error) {
        console.error(error);
        if (error.isAnswer) {
          showProblem(error.message);
        } else {
          tryAgainTimer = window.setTimeout(load, TRY_AGAIN_MS, false);
        }
      } finally {
        isAsking = false;
        if (isAskingWanted) {
          isAskingWanted = false;
          load(false);
        }
      }
    }

    function open(isClosingNow) {
      isClosing = isClosingNow;
      panel.hidden = false;
      load(true);
    }

    function close() {
      panel.hidden = true;
      isClosing = false;
    }

    /** The hash leaves the address at once, so the same button works again and a reload shows only the chat. */
    function openFromAddress() {
      const hash = window.location.hash.slice(1);
      if (hash === data.openHash || hash === data.closingHash) {
        window.history.replaceState(null, "", window.location.pathname);
        open(hash === data.closingHash);
      }
    }

    function toggle(keys, key) {
      if (!keys.delete(key)) {
        keys.add(key);
      }
      load(false);
    }

    panel.addEventListener("click", function (event) {
      const button = event.target.closest("[data-hook]");
      const hook = button ? button.dataset.hook : "";
      if (hook === "close-panel") {
        close();
      } else if (hook === "maximize") {
        panel.classList.toggle("is-maximized");
      } else if (hook === "file") {
        toggle(opened, button.dataset.key);
      } else if (hook === "whole") {
        toggle(whole, button.closest("[data-key]").dataset.key);
      }
    });
    document.addEventListener("click", function (event) {
      if (!event.target.closest("[data-hook='" + data.openHook + "']")) {
        return;
      }
      if (panel.hidden) {
        open(false);
      } else {
        close();
      }
    });
    window.addEventListener("hashchange", openFromAddress);
    window.addEventListener("focus", function () {
      load(true);
    });
    wfm.onChatChanged(function (task) {
      if (task === null || task === data.task) {
        load(false);
      }
    });
    openFromAddress();
  }

  wfm.behavior(document.currentScript, {
    mounted: createPanel
  });
}());
