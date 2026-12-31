/* The frame's behavior: the side list can be hidden, and dragged wider or narrower; the width is kept. */
(function () {
  "use strict";

  const WIDTH_KEY = "wfm-sidebar-width";
  const MIN_WIDTH_PX = 220;
  const MAX_WIDTH_PX = 440;
  const WIDTH_PROPERTY = "--sidebar-width";
  const SIDEBAR_SELECTOR = "[data-hook='sidebar']";
  const EDGE_SELECTOR = "[data-hook='sidebar-edge']";

  function onClick(event) {
    if (event.target.closest("[data-hook='sidebar-toggle']")) {
      event.currentTarget.classList.toggle("is-sidebar-hidden");
    }
  }

  function onDoubleClick(event) {
    if (event.target.closest(EDGE_SELECTOR)) {
      event.currentTarget.style.removeProperty(WIDTH_PROPERTY);
      window.localStorage.removeItem(WIDTH_KEY);
    }
  }

  function onPointerDown(event) {
    const edge = event.target.closest(EDGE_SELECTOR);
    if (!edge) {
      return;
    }
    const frame = event.currentTarget;
    const left = frame.querySelector(SIDEBAR_SELECTOR).getBoundingClientRect().left;
    edge.setPointerCapture(event.pointerId);
    frame.classList.add("is-resizing");

    function move(moveEvent) {
      const width = Math.round(Math.max(MIN_WIDTH_PX, Math.min(MAX_WIDTH_PX, moveEvent.clientX - left)));
      frame.style.setProperty(WIDTH_PROPERTY, width + "px");
      window.localStorage.setItem(WIDTH_KEY, String(width));
    }

    function stop() {
      frame.classList.remove("is-resizing");
      edge.removeEventListener("pointermove", move);
      edge.removeEventListener("pointerup", stop);
    }

    edge.addEventListener("pointermove", move);
    edge.addEventListener("pointerup", stop);
  }

  wfm.behavior(document.currentScript, {
    mounted: function (frame) {
      const width = Number(window.localStorage.getItem(WIDTH_KEY));
      if (width) {
        frame.style.setProperty(WIDTH_PROPERTY, width + "px");
      }
      frame.addEventListener("click", onClick);
      frame.addEventListener("dblclick", onDoubleClick);
      frame.addEventListener("pointerdown", onPointerDown);
    }
  });
}());
