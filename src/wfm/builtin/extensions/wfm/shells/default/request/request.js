/* A request's behavior: Copy details puts the raw error on the clipboard and says whether it worked. */
(function () {
  "use strict";

  wfm.behavior(document.currentScript, {
    mounted: function (request, data) {
      const copy = request.querySelector("[data-hook='copy']");
      if (copy && data.details) {
        copy.addEventListener("click", function () {
          wfm.copyText(copy, data.details, data);
        });
      }
    }
  });
}());
