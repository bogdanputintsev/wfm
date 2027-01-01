/* The work bar's behavior: an unfolded to-do list stays unfolded when the bar is drawn again. */
(function () {
  "use strict";

  let isTodoOpen = false;

  wfm.behavior(document.currentScript, {
    mounted: function (bar) {
      const todo = bar.querySelector("[data-hook='todo']");
      if (!todo) {
        return;
      }
      todo.open = isTodoOpen;
      todo.addEventListener("toggle", function () {
        isTodoOpen = todo.isConnected ? todo.open : isTodoOpen;
      });
    }
  });
}());
