/*
 * Previous and Next at the bottom of a page that is read section by section (review, diff).
 * It stays at the bottom of the window while the page scrolls.
 *   previous  { label, href } the section before, or none on the first one
 *   next      { label, href } the section after, or none on the last one
 * The buttons say only Previous and Next; the section's name is in the tooltip.
 */
(function () {
  "use strict";

  const html = ui.html;

  function pagerButton(target, label, icon, isAfter) {
    const button = { label: label, icon: icon, iconAfter: isAfter, href: target ? target.href : undefined, tip: target ? target.label : "" };
    if (!target) {
      button.attrs = html`aria-disabled="true"`;
    }

    return ui.use("button", button);
  }

  ui.define("pager", function (data) {
    return html`
      <nav class="pager" aria-label="Sections">
        ${pagerButton(data.previous, "Previous", "chevron-left", false)}
        ${pagerButton(data.next, "Next", "chevron-right", true)}
      </nav>`;
  });
}());
