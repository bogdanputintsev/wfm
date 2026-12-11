/*
 * The small core every design page uses. Design only: the app builds its own.
 *   ui.html     a tagged template; every value is escaped unless it is already HTML from ui.html
 *   ui.define   registers a block by name; ui.use draws it with its data
 *   ui.icon     a Font Awesome icon from theme/icons.svg
 * Blocks live in blocks/<name>/ (one JS and one CSS file each) and are drawn only through ui.use,
 * so every place that shows a block shows the same one.
 */
(function () {
  "use strict";

  /** Text that is already safe HTML. */
  class SafeHtml {
    constructor(text) {
      this.text = text;
    }

    toString() {
      return this.text;
    }
  }

  const ESCAPES = { "&": "&amp;", "<": "&lt;", ">": "&gt;", "\"": "&quot;", "'": "&#39;" };

  function escapeText(value) {
    return String(value).replace(/[&<>"']/g, function (character) {
      return ESCAPES[character];
    });
  }

  function toHtml(value) {
    if (value === null || value === undefined || value === false) {
      return "";
    }
    if (Array.isArray(value)) {
      return value.map(toHtml).join("");
    }
    if (value instanceof SafeHtml) {
      return value.text;
    }

    return escapeText(value);
  }

  function html(strings) {
    let text = strings[0];
    for (let index = 1; index < strings.length; index += 1) {
      text += toHtml(arguments[index]) + strings[index];
    }

    return new SafeHtml(text);
  }

  const blocks = {};

  function define(name, draw) {
    blocks[name] = draw;
  }

  function use(name, data) {
    if (!blocks[name]) {
      throw new Error("No block named " + name + ". Is blocks/" + name + "/" + name + ".js loaded?");
    }

    return blocks[name](data || {});
  }

  function icon(name, className) {
    return html`<svg class="icon${className ? " " + className : ""}" aria-hidden="true"><use href="#fa-${name}"></use></svg>`;
  }

  window.ui = { html: html, define: define, use: use, icon: icon };
}());
