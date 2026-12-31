/* The column's behavior: on a page that shows a health check, the check runs again when the user comes back
 * to the tab, so a login done in a terminal shows at once. */
(function () {
  "use strict";

  wfm.behavior(document.currentScript, {
    mounted: function (column, data) {
      if (!data.recheckAction) {
        return;
      }
      let isChecking = false;
      document.addEventListener("visibilitychange", function () {
        if (isChecking || document.visibilityState !== "visible" || !document.body.contains(column)) {
          return;
        }
        isChecking = true;
        wfm.sendAction(data.recheckAction, data.recheckData).catch(function (error) {
          console.error(error);
          isChecking = false;
        });
      });
    }
  });
}());
