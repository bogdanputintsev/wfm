/*
 * An on / off switch for one thing, for example one kind of notification.
 *   label   what it turns on, for screen readers and the tooltip
 *   on      it is on now
 *   locked  it can't be changed (a thing that is always on); greyed
 */
(function () {
  "use strict";

  const html = ui.html;

  ui.define("switch", function (data) {
    return html`
      <button class="switch" type="button" role="switch" aria-checked="${data.on ? "true" : "false"}" aria-label="${data.label}" data-tip="${data.label}"${data.locked ? html` disabled` : ""}>
        <span class="switch-knob"></span>
      </button>`;
  });

  // The mock turns it on and off.
  document.addEventListener("click", function (event) {
    const toggle = event.target.closest(".switch");
    if (toggle && !toggle.disabled) {
      toggle.setAttribute("aria-checked", toggle.getAttribute("aria-checked") === "true" ? "false" : "true");
    }
  });
}());
