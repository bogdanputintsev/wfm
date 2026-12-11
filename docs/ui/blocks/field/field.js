/*
 * One form field with its label: a line of text, a longer text, or a pick from a list.
 *   label        the field's name
 *   kind         "text" (default) | "textarea" | "select"
 *   value        what is in it now
 *   options      for "select": [label]
 *   placeholder  the hint inside an empty field
 *   hint         one short line under the field
 *   rows         for "textarea": its height in lines (default 3)
 *   code         the value is code or a path: a fixed-width font
 */
(function () {
  "use strict";

  const html = ui.html;
  const DEFAULT_ROWS = 3;
  let fieldCount = 0;

  function control(data, id) {
    const classes = "field-control" + (data.code ? " is-code" : "");
    if (data.kind === "textarea") {
      return html`<textarea class="${classes}" id="${id}" rows="${data.rows || DEFAULT_ROWS}" placeholder="${data.placeholder || ""}">${data.value || ""}</textarea>`;
    }
    if (data.kind === "select") {
      return ui.use("dropdown", {
        button: { label: data.value },
        items: (data.options || []).map(function (option) {
          return { label: option, current: option === data.value };
        }),
        choose: true,
        stretch: true
      });
    }

    return html`<input class="${classes}" id="${id}" type="text" value="${data.value || ""}" placeholder="${data.placeholder || ""}">`;
  }

  ui.define("field", function (data) {
    fieldCount += 1;
    const id = "field-" + fieldCount;

    return html`
      <div class="field">
        ${data.label ? html`<label class="field-label"${data.kind === "select" ? "" : html` for="${id}"`}>${data.label}</label>` : ""}
        ${control(data, id)}
        ${data.hint ? html`<p class="field-hint">${data.hint}</p>` : ""}
      </div>`;
  });
}());
