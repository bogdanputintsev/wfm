/* The frame's behavior: the side list can be hidden; it and the panel can be dragged wider or narrower, and keep that. */
(function () {
  "use strict";

  const EDGES = [
    { edge: "[data-hook='sidebar-edge']", resized: "[data-hook='sidebar']", property: "--sidebar-width",
      key: "wfm-sidebar-width", min: 220, max: 440, isOnTheRight: false },
    { edge: "[data-hook='panel-edge']", resized: "[data-hook='side-panel']", property: "--panel-width",
      key: "wfm-panel-width", min: 320, max: 1100, isOnTheRight: true }
  ];

  /** Which edge the mouse is on: { edge (the element), kind }. */
  function edgeAt(event) {
    const kind = EDGES.find(function (candidate) {
      return event.target.closest(candidate.edge);
    });

    return kind ? { edge: event.target.closest(kind.edge), kind: kind } : null;
  }

  function onClick(event) {
    if (event.target.closest("[data-hook='sidebar-toggle']")) {
      event.currentTarget.classList.toggle("is-sidebar-hidden");
    }
  }

  function onDoubleClick(event) {
    const found = edgeAt(event);
    if (found) {
      event.currentTarget.style.removeProperty(found.kind.property);
      window.localStorage.removeItem(found.kind.key);
    }
  }

  function onPointerDown(event) {
    const found = edgeAt(event);
    if (!found) {
      return;
    }
    const edge = found.edge;
    const kind = found.kind;
    const frame = event.currentTarget;
    const box = frame.querySelector(kind.resized).getBoundingClientRect();
    edge.setPointerCapture(event.pointerId);
    edge.classList.add("is-dragged");
    frame.classList.add("is-resizing");

    function move(moveEvent) {
      const wanted = kind.isOnTheRight ? box.right - moveEvent.clientX : moveEvent.clientX - box.left;
      const width = Math.round(Math.max(kind.min, Math.min(kind.max, wanted)));
      frame.style.setProperty(kind.property, width + "px");
      window.localStorage.setItem(kind.key, String(width));
    }

    function stop() {
      frame.classList.remove("is-resizing");
      edge.classList.remove("is-dragged");
      edge.removeEventListener("pointermove", move);
      edge.removeEventListener("pointerup", stop);
    }

    edge.addEventListener("pointermove", move);
    edge.addEventListener("pointerup", stop);
  }

  wfm.behavior(document.currentScript, {
    mounted: function (frame) {
      EDGES.forEach(function (kind) {
        const width = Number(window.localStorage.getItem(kind.key));
        if (width) {
          frame.style.setProperty(kind.property, width + "px");
        }
      });
      frame.addEventListener("click", onClick);
      frame.addEventListener("dblclick", onDoubleClick);
      frame.addEventListener("pointerdown", onPointerDown);
    }
  });
}());
