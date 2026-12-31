/* The health box's behavior: the title row folds the list away and back. */
(function () {
  "use strict";

  const FOLDED_CLASS = "is-folded";

  wfm.behavior(document.currentScript, {
    mounted: function (section) {
      section.addEventListener("click", function (event) {
        if (!event.target.closest("[data-hook='toggle']")) {
          return;
        }
        const isFolded = section.classList.toggle(FOLDED_CLASS);
        section.querySelector(".problems-toggle").setAttribute("aria-expanded", isFolded ? "false" : "true");
      });
    }
  });
}());
