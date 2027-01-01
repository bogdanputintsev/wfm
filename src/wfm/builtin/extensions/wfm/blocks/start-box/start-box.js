/* The start box's behavior: Ctrl+Enter in the box presses Start, the efforts are those of the picked model, and a
 * project brings its own AI until the user picks one. The form never submits by itself. */
(function () {
  "use strict";

  const AI_FIELD = "input[name='ai']";
  const ITEM_SELECTOR = "[data-hook='menu-item']";

  function showEfforts(form) {
    const picked = form.querySelector(AI_FIELD).value;
    form.querySelectorAll("[data-hook='effort']").forEach(function (effort) {
      const isPicked = effort.dataset.ai === picked;
      effort.hidden = !isPicked;
      effort.querySelector("input").disabled = !isPicked;
    });
  }

  function pickAi(form, ai) {
    const items = form.querySelector(AI_FIELD).parentElement.querySelectorAll(ITEM_SELECTOR);
    const item = Array.from(items).find(function (candidate) {
      return candidate.dataset.pick === ai;
    });
    if (item) {
      item.click();
    }
  }

  wfm.behavior(document.currentScript, {
    mounted: function (form, data) {
      let hasUserPickedAi = false;
      let isPickingForProject = false;
      showEfforts(form);
      form.addEventListener("wfm-picked", function (event) {
        if (event.target.name === "ai") {
          hasUserPickedAi = hasUserPickedAi || !isPickingForProject;
          showEfforts(form);
        } else if (event.target.name === "project" && !hasUserPickedAi) {
          isPickingForProject = true;
          pickAi(form, data.projectAis[event.target.value]);
          isPickingForProject = false;
        }
      });
      form.addEventListener("submit", function (event) {
        event.preventDefault();
      });
      form.addEventListener("keydown", function (event) {
        if (event.ctrlKey && event.key === "Enter" && event.target.dataset.hook === "input") {
          const start = form.querySelector("[data-action]");
          if (start && !start.disabled) {
            start.click();
          }
        }
      });
    }
  });
}());
