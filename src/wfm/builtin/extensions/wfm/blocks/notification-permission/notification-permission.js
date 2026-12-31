/* Shows whether this browser lets wfm show notifications, and asks for it on Allow. */
(function () {
  "use strict";

  const HOOK_OF_PERMISSION = { granted: "allowed", denied: "blocked", default: "ask" };

  function show(element) {
    const shownHook = "Notification" in window ? HOOK_OF_PERMISSION[Notification.permission] : "unsupported";
    Array.from(element.children).forEach(function (child) {
      child.hidden = child.dataset.hook !== shownHook;
    });
  }

  wfm.behavior(document.currentScript, {
    mounted: function (element) {
      show(element);
      element.querySelector("[data-hook='allow']").addEventListener("click", async function () {
        try {
          await Notification.requestPermission();
        } catch (error) {
          console.error(error);
        }
        show(element);
      });
      window.addEventListener("focus", function () {
        show(element);
      });
    }
  });
}());
