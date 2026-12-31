/* A live part: the page redraws it when the server has something newer. */
(function () {
  "use strict";

  wfm.behavior(document.currentScript, {
    mounted: function (element, data) {
      wfm.addLivePart(element, data);
    }
  });
}());
