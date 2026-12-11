/*
 * Draws a design page and the design bar under it. Design only, not part of the app.
 *   ui.page(draw)  draw(stateId) returns the page's HTML for one state ("" is the normal state).
 * The state is in the address (?state=problems). The design bar picks the state and the theme;
 * X / C open the previous / next state of all design pages (core/pages.js).
 */
(function () {
  "use strict";

  const html = ui.html;
  const THEME_KEY = "wfm-design-theme";
  const PREVIOUS_KEY = "x";
  const NEXT_KEY = "c";

  function currentFile() {
    return window.location.pathname.split("/").pop();
  }

  function currentStateId() {
    return new URLSearchParams(window.location.search).get("state") || "";
  }

  /** Every state of every page in one list: [{ file, title, id, label }]. */
  function allScreens() {
    const screens = [];
    ui.pages.forEach(function (page) {
      page.states.forEach(function (state) {
        screens.push({ file: page.file, title: page.title, id: state.id, label: state.label });
      });
    });

    return screens;
  }

  function addressOf(screen) {
    return screen.file + (screen.id ? "?state=" + screen.id : "");
  }

  function applyTheme(theme) {
    document.documentElement.dataset.theme = theme;
    window.localStorage.setItem(THEME_KEY, theme);
  }

  function startTheme() {
    const saved = window.localStorage.getItem(THEME_KEY);
    const prefersDark = window.matchMedia("(prefers-color-scheme: dark)").matches;
    applyTheme(saved || (prefersDark ? "dark" : "light"));
  }

  function designBar() {
    const page = ui.pages.find(function (candidate) {
      return candidate.file === currentFile();
    });
    if (!page) {
      return "";
    }
    const stateId = currentStateId();
    const options = page.states.map(function (state) {
      return html`<option value="${state.id}" ${state.id === stateId ? "selected" : ""}>${state.label}</option>`;
    });
    const isDark = document.documentElement.dataset.theme === "dark";

    return html`
      <div class="design-bar" aria-label="Design bar, not part of the app">
        <b>${page.title}</b>
        <select class="design-bar-states" aria-label="State">${options}</select>
        <button class="design-bar-button design-bar-theme" type="button" data-tip="Light or dark theme">${ui.icon(isDark ? "sun" : "moon")}</button>
        <span class="design-bar-keys">X / C: previous / next screen</span>
      </div>`;
  }

  function moveScreen(direction) {
    const screens = allScreens();
    const index = screens.findIndex(function (screen) {
      return screen.file === currentFile() && screen.id === currentStateId();
    });
    const next = screens[index + direction];
    if (next) {
      window.location.href = addressOf(next);
    }
  }

  function isTyping(target) {
    return target.matches("input, textarea, select, [contenteditable='true']");
  }

  /**
   * ui.page(draw) draws the page in the state from the address.
   * ui.redraw(stateId) draws it again in another state without leaving the page: a mock's click that changes
   * the page (Stop on a running step) uses it for a state that is only reached by clicking, not listed in the design bar.
   */
  ui.page = function (draw) {
    startTheme();
    const app = document.getElementById("app");
    ui.redraw = function (stateId) {
      app.innerHTML = draw(stateId).toString();
    };
    ui.redraw(currentStateId());
    document.body.insertAdjacentHTML("beforeend", designBar().toString());

    document.addEventListener("change", function (event) {
      if (event.target.classList.contains("design-bar-states")) {
        window.location.href = addressOf({ file: currentFile(), id: event.target.value });
      }
    });
    document.addEventListener("click", function (event) {
      const themeButton = event.target.closest(".design-bar-theme");
      if (themeButton) {
        const isDark = document.documentElement.dataset.theme === "dark";
        applyTheme(isDark ? "light" : "dark");
        themeButton.innerHTML = ui.icon(isDark ? "moon" : "sun").toString();
      }
    });
    document.addEventListener("keydown", function (event) {
      if (event.ctrlKey || event.altKey || event.metaKey || isTyping(event.target)) {
        return;
      }
      const key = event.key.toLowerCase();
      if (key === PREVIOUS_KEY || key === NEXT_KEY) {
        moveScreen(key === NEXT_KEY ? 1 : -1);
      }
    });
  };
}());
