/* The start box's behavior: Ctrl+Enter in the box presses Start, and the form never submits by itself. */
(function () {
  "use strict";

  wfm.behavior(document.currentScript, {
    mounted: function (form) {
      form.addEventListener("submit", function (event) {
        event.preventDefault();
      });
      form.addEventListener("keydown", function (event) {
        if (event.ctrlKey && event.key === "Enter" && event.target.dataset.hook === "input") {
          const start = form.querySelector("[data-hook='start']");
          if (start && !start.disabled) {
            start.click();
          }
        }
      });
    }
  });
}());
