/* The choices of a new task: the efforts are those of the picked model, a project brings its own AI until the user picks
 * one, and what the user picked stays picked when an AI says its models later. */
(function () {
  "use strict";

  const ITEM_SELECTOR = "[data-hook='menu-item']";
  /** By field: what the user picked. */
  const userPicks = new Map();

  function field(choices, name) {
    return choices.querySelector("input[name='" + name + "']:enabled");
  }

  function showEfforts(choices) {
    const picked = field(choices, "ai").value;
    choices.querySelectorAll("[data-hook='effort']").forEach(function (effort) {
      const isPicked = effort.dataset.ai === picked;
      effort.hidden = !isPicked;
      effort.querySelector("input").disabled = !isPicked;
    });
  }

  function pick(choices, name, value) {
    const input = field(choices, name);
    const items = input ? Array.from(input.parentElement.querySelectorAll(ITEM_SELECTOR)) : [];
    const item = items.find(function (candidate) {
      return (candidate.dataset.pick || "") === value;
    });
    if (item && input.value !== value) {
      item.click();
    }
  }

  wfm.behavior(document.currentScript, {
    mounted: function (choices, data) {
      let isPickingByItself = false;

      function pickByItself(name, value) {
        isPickingByItself = true;
        pick(choices, name, value);
        isPickingByItself = false;
      }

      showEfforts(choices);
      choices.addEventListener("wfm-picked", function (event) {
        const name = event.target.name;
        if (!isPickingByItself) {
          userPicks.set(name, event.target.value);
        }
        if (name === "ai") {
          showEfforts(choices);
        } else if (name === "project" && !userPicks.has("ai")) {
          pickByItself("ai", data.projectAis[event.target.value]);
        }
      });
      ["project", "ai", "effort"].forEach(function (name) {
        if (userPicks.has(name)) {
          pickByItself(name, userPicks.get(name));
        }
      });
    }
  });
}());
