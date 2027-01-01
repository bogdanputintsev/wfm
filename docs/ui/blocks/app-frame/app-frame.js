/*
 * The frame of every page: the top bar, the side list on the left, the page in the middle,
 * the tool strip on the right, and things that float over the page (notices, a dialog).
 *   topbar    blocks/topbar data
 *   sidebar   what the side list shows (HTML from a block); none: no side list
 *   main      the page itself (HTML)
 *   strip     blocks/tool-strip data; none: no strip
 *   floating  HTML that floats over the page (blocks/notices, blocks/dialog)
 * The side list's right edge can be dragged to make it wider or narrower; a double click puts it back.
 * A tool strip button opens its panel between the page and the strip (one at a time; its button again closes it).
 * What a panel shows comes from ui.panels[label](view), which returns blocks/panel data; a [data-panel-view]
 * click inside the panel shows another view of it. A panel can also open from a button of the page:
 * [data-panel-open="<label>"]; such a panel needs no button on the strip.
 */
(function () {
  "use strict";

  const html = ui.html;
  const WIDTH_KEY = "wfm-sidebar-width";
  const MIN_WIDTH_PX = 220;
  const MAX_WIDTH_PX = 440;

  function savedWidth() {
    const width = Number(window.localStorage.getItem(WIDTH_KEY));

    return width ? html` style="--sidebar-width: ${width}px"` : "";
  }

  ui.define("app-frame", function (data) {
    const sidebar = data.sidebar
      ? html`<aside class="app-sidebar">${data.sidebar}</aside><div class="app-sidebar-edge" role="separator" aria-orientation="vertical" aria-label="Resize the side list"></div>`
      : "";
    const strip = data.strip ? ui.use("tool-strip", data.strip) : "";

    return html`
      <div class="app-frame${data.sidebar ? "" : " has-no-sidebar"}"${savedWidth()}>
        ${ui.use("topbar", Object.assign({ noSidebar: !data.sidebar }, data.topbar))}
        <div class="app-body">
          ${sidebar}
          <main class="app-main">${data.main}</main>
          ${strip}
        </div>
        ${data.floating}
      </div>`;
  });

  // Dragging the side list's edge.
  document.addEventListener("pointerdown", function (event) {
    const edge = event.target.closest(".app-sidebar-edge");
    if (!edge) {
      return;
    }
    const frame = edge.closest(".app-frame");
    const sidebar = frame.querySelector(".app-sidebar");
    const left = sidebar.getBoundingClientRect().left;
    edge.setPointerCapture(event.pointerId);
    frame.classList.add("is-resizing");

    function move(moveEvent) {
      const width = Math.round(Math.max(MIN_WIDTH_PX, Math.min(MAX_WIDTH_PX, moveEvent.clientX - left)));
      frame.style.setProperty("--sidebar-width", width + "px");
      window.localStorage.setItem(WIDTH_KEY, String(width));
    }

    function stop() {
      frame.classList.remove("is-resizing");
      edge.removeEventListener("pointermove", move);
      edge.removeEventListener("pointerup", stop);
    }

    edge.addEventListener("pointermove", move);
    edge.addEventListener("pointerup", stop);
  });

  document.addEventListener("dblclick", function (event) {
    const edge = event.target.closest(".app-sidebar-edge");
    if (edge) {
      edge.closest(".app-frame").style.removeProperty("--sidebar-width");
      window.localStorage.removeItem(WIDTH_KEY);
    }
  });

  // The menu button in the top bar hides or shows the side list.
  document.addEventListener("click", function (event) {
    if (event.target.closest("[data-sidebar-toggle]")) {
      document.querySelector(".app-frame").classList.toggle("is-sidebar-hidden");
    }
  });
}());

// --- panels ---
(function () {
  "use strict";

  const html = ui.html;
  const PANEL_WIDTH_KEY = "wfm-panel-width";
  const PANEL_MIN_WIDTH_PX = 300;
  const PANEL_MAX_WIDTH_PX = 720;
  const VIEW_LINK_PREFIX = "#view:";

  /** What each tool's panel shows, by the tool's label: function (view) returning blocks/panel data. */
  ui.panels = ui.panels || {};

  function frame() {
    return document.querySelector(".app-frame");
  }

  function closePanel() {
    const panelFrame = frame();
    panelFrame.querySelectorAll(".app-panel, .app-panel-edge").forEach(function (element) {
      element.remove();
    });
    panelFrame.classList.remove("is-panel-maximized");
    panelFrame.querySelectorAll(".tool-strip-button").forEach(function (button) {
      button.classList.remove("is-open");
      button.setAttribute("aria-pressed", "false");
    });
  }

  function openPanel(label, view) {
    const draw = ui.panels[label];
    if (!draw) {
      return;
    }
    const panelFrame = frame();
    const wasMaximized = panelFrame.classList.contains("is-panel-maximized");
    closePanel();
    const width = Number(window.localStorage.getItem(PANEL_WIDTH_KEY));
    const style = width ? html` style="width: ${width}px"` : "";
    const panelData = draw(view || "");
    const panel = html`
      <div class="app-panel-edge" role="separator" aria-orientation="vertical" aria-label="Resize the panel"></div>
      <aside class="app-panel${panelData.wide ? " is-wide" : ""}" data-panel-label="${label}"${panelData.wide ? "" : style}>${ui.use("panel", panelData)}</aside>`;
    panelFrame.querySelector(".tool-strip").insertAdjacentHTML("beforebegin", panel.toString());
    panelFrame.classList.toggle("is-panel-maximized", wasMaximized);
    const button = panelFrame.querySelector(".tool-strip-button[aria-label='" + label + "']");
    if (button) {
      button.classList.add("is-open");
      button.setAttribute("aria-pressed", "true");
    }
  }

  ui.openPanel = openPanel;

  /** Shows a view of the open panel again, for example after its data changed. */
  ui.showPanelView = function (view) {
    if (openLabel()) {
      openPanel(openLabel(), view);
    }
  };

  function openLabel() {
    const panel = document.querySelector(".app-panel");

    return panel ? panel.dataset.panelLabel : "";
  }

  function toggleMaximized(force) {
    if (openLabel()) {
      frame().classList.toggle("is-panel-maximized", force);
    }
  }

  document.addEventListener("click", function (event) {
    const toolButton = event.target.closest(".tool-strip-button");
    if (toolButton) {
      const label = toolButton.getAttribute("aria-label");
      if (label === openLabel()) {
        closePanel();
      } else {
        openPanel(label, "");
      }
      return;
    }
    const opener = event.target.closest("[data-panel-open]");
    if (opener) {
      if (opener.dataset.panelOpen === openLabel()) {
        closePanel();
      } else {
        openPanel(opener.dataset.panelOpen, "");
      }
      return;
    }
    if (!event.target.closest(".app-panel")) {
      return;
    }
    // A view is opened by a button with data-panel-view or a link to "#view:<name>" (a row of blocks/task-list).
    const viewLink = event.target.closest("[data-panel-view], a[href^='#view:']");
    if (viewLink) {
      event.preventDefault();
      const view = viewLink.dataset.panelView !== undefined ? viewLink.dataset.panelView : viewLink.getAttribute("href").slice(VIEW_LINK_PREFIX.length);
      openPanel(openLabel(), view);
    }
    if (event.target.closest("[data-panel-close]")) {
      closePanel();
    }
    if (event.target.closest("[data-panel-maximize]")) {
      toggleMaximized();
    }
  });

  // F fills the page with the open panel, Esc brings it back.
  document.addEventListener("keydown", function (event) {
    if (event.target.matches("input, textarea, select") || event.ctrlKey || event.metaKey || event.altKey) {
      return;
    }
    if (event.key === "f" || event.key === "F") {
      toggleMaximized();
    }
    if (event.key === "Escape") {
      toggleMaximized(false);
    }
  });

  // Dragging the panel's left edge; the width is kept for next time.
  document.addEventListener("pointerdown", function (event) {
    const edge = event.target.closest(".app-panel-edge");
    if (!edge) {
      return;
    }
    const panelFrame = frame();
    const panel = panelFrame.querySelector(".app-panel");
    const right = panel.getBoundingClientRect().right;
    edge.setPointerCapture(event.pointerId);
    panelFrame.classList.add("is-resizing");

    function move(moveEvent) {
      const width = Math.round(Math.max(PANEL_MIN_WIDTH_PX, Math.min(PANEL_MAX_WIDTH_PX, right - moveEvent.clientX)));
      panel.style.width = width + "px";
      window.localStorage.setItem(PANEL_WIDTH_KEY, String(width));
    }

    function stop() {
      panelFrame.classList.remove("is-resizing");
      edge.removeEventListener("pointermove", move);
      edge.removeEventListener("pointerup", stop);
    }

    edge.addEventListener("pointermove", move);
    edge.addEventListener("pointerup", stop);
  });
}());
