/*
 * Draws a design page from its data: the JSON in <script type="application/json" id="page-data">.
 * In the app, the same data comes from the server, and live updates re-render the parts that changed.
 */
(function () {
  "use strict";

  const pageData = JSON.parse(document.getElementById("page-data").textContent);
  const app = document.getElementById("app");

  app.innerHTML = wfm.render(pageData);
}());
