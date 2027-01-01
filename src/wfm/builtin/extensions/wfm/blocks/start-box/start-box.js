/* The start box's behavior: Enter starts or sends, Shift+Enter starts a new line. In a chat a sent message leaves the box
 * at once, and comes back when it couldn't be sent. The form never submits by itself. */
(function () {
  "use strict";

  const HAS_TEXT_CLASS = "has-text";

  function showSendOrStop(form, input) {
    form.classList.toggle(HAS_TEXT_CLASS, input.value.trim() !== "");
  }

  async function send(form, input, data) {
    const message = input.value;
    if (!message.trim()) {
      return;
    }
    input.value = "";
    showSendOrStop(form, input);
    try {
      await wfm.sendAction(data.sendAction, Object.assign({ text: message }, data.sendData));
    } catch (error) {
      input.value = input.value ? message + "\n" + input.value : message;
      showSendOrStop(form, input);
      wfm.showError(error);
    }
  }

  wfm.behavior(document.currentScript, {
    mounted: function (form, data) {
      const input = form.querySelector("[data-hook='input']");

      function submit() {
        if (data.chat) {
          send(form, input, data);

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
        showSendOrStop(form, input);
      });
      form.addEventListener("click", function (event) {
        if (event.target.closest("[data-hook='send']")) {
          send(form, input, data);
          input.focus();
        }
      });
      input.addEventListener("keydown", function (event) {
        if (event.key === "Enter" && !event.shiftKey && !event.isComposing) {
          event.preventDefault();
          submit();
        }
      });
      input.focus({ preventScroll: true });
    }
  });
}());
