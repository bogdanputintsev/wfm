/* The choices of a new task: the efforts are those of the picked model, the modes those of its AI, a project brings its
 * own AI until the user picks one, a worktree is offered only for an AI that can work in one, and what the user picked stays picked when an AI says its models later. */
(function () {
  "use strict";

  const DROPDOWN_SELECTOR = "[data-hook='dropdown']";
  /** In the order they are picked again: the AI decides which efforts and modes there are. */
  const FIELDS = ["projects", "ai", "effort", "mode", "place"];
  /** By field: what the user picked. */
  const userPicks = new Map();

  function field(choices, name) {
    return choices.querySelector("input[name='" + name + "']:enabled");
  }

  function showThoseOfAi(choices) {
    const picked = field(choices, "ai").value;
    choices.querySelectorAll("[data-hook='by-ai']").forEach(function (part) {
      const isPicked = part.dataset.picks.split(" ").includes(picked);
      part.hidden = !isPicked;
      part.querySelector("input").disabled = !isPicked;
    });
  }

  wfm.behavior(document.currentScript, {
    mounted: function (choices, data) {
      let isPickingByItself = false;

      function pickByItself(name, value) {
        const input = field(choices, name);
        if (input && input.value !== value) {
          isPickingByItself = true;
          input.closest(DROPDOWN_SELECTOR).wfmPick(value);
          isPickingByItself = false;
        }
      }

      showThoseOfAi(choices);
      choices.addEventListener("wfm-picked", function (event) {
        const name = event.target.name;
        if (!isPickingByItself) {
          userPicks.set(name, event.target.value);
        }
        if (name === "ai") {
          showThoseOfAi(choices);
        } else if (name === "projects" && !userPicks.has("ai")) {
          pickByItself("ai", data.projectAis[event.target.value.split(" ")[0]]);
        }
      });
      FIELDS.forEach(function (name) {
        if (userPicks.has(name)) {
          pickByItself(name, userPicks.get(name));
        }
      });
    }
  });
}());
