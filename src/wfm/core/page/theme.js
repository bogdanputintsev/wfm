/* "Like the system": picks dark or light before the page is drawn, and follows the system when it changes. */
(function () {
  "use strict";

  const SYSTEM_THEME = "system";
  const root = document.documentElement;
  if (root.dataset.theme !== SYSTEM_THEME) {
    return;
  }
  const prefersDark = window.matchMedia("(prefers-color-scheme: dark)");

  function follow() {
    root.dataset.theme = prefersDark.matches ? "dark" : "light";
  }

  follow();
  prefersDark.addEventListener("change", follow);
}());
