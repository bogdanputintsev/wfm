/* The command's behavior: Copy puts the command on the clipboard and shows whether it worked. */
(function () {
  "use strict";

  const RESULT_SHOWN_MS = 1500;

  function showResult(copy, icon, tip, defaultTip) {
    const iconElement = copy.querySelector("use");
    iconElement.setAttribute("href", "#fa-" + icon);
    copy.dataset.tip = tip;
    window.setTimeout(function () {
      iconElement.setAttribute("href", "#fa-copy");
      copy.dataset.tip = defaultTip;
    }, RESULT_SHOWN_MS);
  }

  wfm.behavior(document.currentScript, {
    mounted: function (command, data) {
      const copy = command.querySelector("[data-hook='copy']");
      copy.addEventListener("click", async function () {
        try {
          await navigator.clipboard.writeText(data.text);
          showResult(copy, "check", data.copiedTip, data.copy.tip);
        } catch (error) {
          console.error(error);
          showResult(copy, "xmark", data.copyFailedTip, data.copy.tip);
        }
      });
    }
  });
}());
