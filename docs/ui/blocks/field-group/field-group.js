/*
 * A few fields that belong together, in a thin box under a small title: one parameter of an action.
 *   title  what the fields are about (text or HTML, for example a parameter's name in code)
 *   body   the fields (blocks/field)
 */
(function () {
  "use strict";

  const html = ui.html;

  ui.define("field-group", function (data) {
    return html`
      <fieldset class="field-group">
        <legend class="field-group-title">${data.title}</legend>
        ${data.body}
      </fieldset>`;
  });
}());
