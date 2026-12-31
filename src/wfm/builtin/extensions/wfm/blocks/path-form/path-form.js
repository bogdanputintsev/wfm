/* The path form's behavior: Enter in the field presses its button. */
(function () {
  "use strict";

  wfm.behavior(document.currentScript, {
    mounted: function (form) {
      form.addEventListener("keydown", function (event) {
        if (event.key === "Enter" && event.target.dataset.hook === "input") {
          event.preventDefault();
          const button = form.querySelector("[data-action]");
          if (button && !button.disabled) {
            button.click();
          }
        }
      });
    }
  });
}());
