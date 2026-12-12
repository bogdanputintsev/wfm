/*
 * A button. The only way any block draws a button.
 *   label     the words; with iconOnly they become the tooltip and the accessible name
 *   icon      a Font Awesome name; iconAfter puts it after the words
 *   look      "primary" (one per screen at most) | "secondary" (default) | "ghost" | "danger"
 *   small     a smaller button, for rows and cards
 *   floating  it floats over the page (Jump to the latest, a code line's buttons): the panel's color and the floating shadow
 *   tint      "comment" | "ai": the icon in the color of your comments or of the AI (a code line's Comment and Ask)
 *   iconOnly  a round button with only the icon
 *   tip       a tooltip; for iconOnly buttons the label is used
 *   attrs     extra attributes, for example "data-close" (already safe HTML from ui.html)
 *   menu      the button opens a drop-down: a small arrow after the words (see blocks/dropdown)
 *   href      the button leads to another page: drawn as a link that looks like a button
 */
(function () {
  "use strict";

  const html = ui.html;

  ui.define("button", function (data) {
    const classes = ["button", "is-" + (data.look || "secondary")];
    if (data.small) {
      classes.push("is-small");
    }
    if (data.floating) {
      classes.push("is-floating");
    }
    if (data.tint) {
      classes.push("is-tint-" + data.tint);
    }
    const menuAttrs = data.menu ? html` aria-haspopup="menu" aria-expanded="false"` : "";
    if (data.iconOnly) {
      classes.push("is-icon-only");

      if (data.href) {
        return html`<a class="${classes.join(" ")}" href="${data.href}" aria-label="${data.label}" data-tip="${data.tip || data.label}" ${data.attrs}>${ui.icon(data.icon)}</a>`;
      }

      return html`<button class="${classes.join(" ")}" type="button" aria-label="${data.label}" data-tip="${data.tip || data.label}"${menuAttrs} ${data.attrs}>${ui.icon(data.icon)}</button>`;
    }
    const iconBefore = data.icon && !data.iconAfter ? ui.icon(data.icon) : "";
    const iconAfter = data.icon && data.iconAfter ? ui.icon(data.icon) : "";
    const tip = data.tip ? html` data-tip="${data.tip}"` : "";
    const menuArrow = data.menu ? ui.icon("chevron-down", "button-arrow") : "";

    const content = html`${iconBefore}<span class="button-label">${data.label}</span>${iconAfter}${menuArrow}`;
    if (data.href) {
      return html`<a class="${classes.join(" ")}" href="${data.href}"${tip} ${data.attrs}>${content}</a>`;
    }

    return html`<button class="${classes.join(" ")}" type="button"${tip}${menuAttrs} ${data.attrs}>${content}</button>`;
  });
}());
