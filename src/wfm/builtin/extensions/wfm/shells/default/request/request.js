/* A request's behavior: Copy details puts the raw error on the clipboard and says whether it worked; Deny opens a field
 * for the reason in place of the buttons. */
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
      const follow = request.querySelector("[data-hook='follow']");
      if (follow) {
        follow.addEventListener("click", function () {
          const followUp = request.querySelector("[data-hook='follow-up']");
          request.querySelector("[data-hook='answers']").hidden = true;
          followUp.hidden = false;
          followUp.querySelector("textarea").focus();
        });
      }
    }
  });
}());
