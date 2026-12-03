/*
 * Templates: small functions that turn data into HTML.
 *
 * A page is a tree of parts. Each part is plain data with the name of its template, for example
 *   { "template": "blocks.page-header", "eyebrow": "Section 1", "title": "Brief" }.
 * A template renders the parts it holds, so a whole page is one tree.
 *
 * Template names have a prefix:
 *   "shell."     the app's frame (top bar, steps bar, tool strip, panels),
 *   "blocks."    shared building blocks every module can use (list on the left, page header, pager, cards),
 *   "<module>."  a module's own parts (for example "hub.start").
 *
 * Defining a template under a name that already exists replaces it. This is how a theme, a project
 * or a module changes one part of the page without touching the rest.
 *
 * All text is escaped. HTML only comes from html`...` in a template, never from data.
 */
(function () {
  "use strict";

  const templates = new Map();

  const HTML_ESCAPES = {
    "&": "&amp;",
    "<": "&lt;",
    ">": "&gt;",
    "\"": "&quot;",
    "'": "&#39;"
  };

  /** HTML made by a template; everything else is text and gets escaped. */
  class SafeHtml {
    constructor(text) {
      this.text = text;
    }
  }

  function escapeText(value) {
    return String(value).replace(/[&<>"']/g, function (character) {
      return HTML_ESCAPES[character];
    });
  }

  function isPart(value) {
    return Boolean(value) && typeof value === "object" && typeof value.template === "string";
  }

  /** Turns any value into HTML: parts are rendered, lists joined, HTML from templates kept, everything else escaped. */
  function render(value) {
    if (value === null || value === undefined || value === false) {
      return "";
    }

    if (value instanceof SafeHtml) {
      return value.text;
    }

    if (Array.isArray(value)) {
      return value.map(render).join("");
    }

    if (isPart(value)) {
      return render(use(value.template, value));
    }

    return escapeText(value);
  }

  /** The tag for templates: html`<p>${text}</p>`. Every value is escaped unless it is HTML from a template. */
  function html(strings, ...values) {
    let result = strings[0];

    values.forEach(function (value, index) {
      result += render(value) + strings[index + 1];
    });

    return new SafeHtml(result);
  }

  /** Adds a template, or replaces the one with the same name. */
  function define(name, template) {
    templates.set(name, template);
  }

  /** Renders the named template with the given data. */
  function use(name, data) {
    const template = templates.get(name);

    if (!template) {
      return html`<p class="muted">Missing template: ${name}</p>`;
    }

    return template(data || {});
  }

  /** A Font Awesome icon from theme/icons.svg. */
  function icon(name, extraClass) {
    return html`<svg class="icon ${extraClass || ""}" aria-hidden="true"><use href="#fa-${name}"></use></svg>`;
  }

  window.wfm = { define, use, html, render, icon };
}());
