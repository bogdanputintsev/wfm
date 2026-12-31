/* The command's behavior: Copy puts the command on the clipboard and shows whether it worked. */
(function () {
  "use strict";

  wfm.behavior(document.currentScript, {
    mounted: function (command, data) {
      const copy = command.querySelector("[data-hook='copy']");
      copy.addEventListener("click", function () {
        wfm.copyText(copy, data.text, data);
      });
    }
  });
}());
