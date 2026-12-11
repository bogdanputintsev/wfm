/*
 * Tooltips: any element with data-tip="..." shows it after a short pause, below the element
 * (above it when there is no room). One tooltip for the whole page, so it is never cut off by a scrolling box.
 * An element with data-tip-if-cut shows its own text, but only when the text is cut off ("Review !123 Save slo...").
 */
(function () {
  "use strict";

  const SHOW_DELAY_MS = 350;
  const GAP_PX = 6;
  const EDGE_PX = 8;

  const tooltip = document.createElement("div");
  tooltip.className = "tooltip";
  tooltip.setAttribute("role", "tooltip");
  document.body.appendChild(tooltip);

  let showTimer = null;

  function place(target) {
    const box = target.getBoundingClientRect();
    const tipBox = tooltip.getBoundingClientRect();
    let top = box.bottom + GAP_PX;
    if (top + tipBox.height > window.innerHeight - EDGE_PX) {
      top = box.top - tipBox.height - GAP_PX;
    }
    let left = box.left + box.width / 2 - tipBox.width / 2;
    left = Math.max(EDGE_PX, Math.min(left, window.innerWidth - tipBox.width - EDGE_PX));
    tooltip.style.top = top + "px";
    tooltip.style.left = left + "px";
  }

  function hide() {
    window.clearTimeout(showTimer);
    tooltip.classList.remove("is-visible");
  }

  function tipOf(target) {
    if (target.dataset.tip) {
      return target.dataset.tip;
    }
    const isCut = target.scrollWidth > target.clientWidth;

    return isCut ? target.textContent.trim() : "";
  }

  document.addEventListener("mouseover", function (event) {
    const target = event.target.closest("[data-tip], [data-tip-if-cut]");
    const tip = target ? tipOf(target) : "";
    if (!tip) {
      hide();

      return;
    }
    window.clearTimeout(showTimer);
    showTimer = window.setTimeout(function () {
      tooltip.textContent = tip;
      place(target);
      tooltip.classList.add("is-visible");
    }, SHOW_DELAY_MS);
  });

  document.addEventListener("mousedown", hide);
  document.addEventListener("scroll", hide, true);
}());
