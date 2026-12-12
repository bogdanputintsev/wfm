/*
 * One form field with its label: a line of text, a longer text, a pick from a list, or a few on / off switches.
 *   label        the field's name
 *   kind         "text" (default) | "textarea" | "select" | "switches"
 *   value        what is in it now
 *   options      for "select": [label, or { label, detail }]; detail: one quiet line under the option in the list
 *   switches     for "switches": [{ label, on, locked, attrs }], one row each: the name, then its switch (blocks/switch);
 *                attrs: extra attributes on the row (already safe HTML from ui.html)
 *   placeholder  the hint inside an empty field
 *   hint         one short line under the field
 *   warning      what is wrong with it, in amber, instead of the hint (a form that can't be saved yet)
 *   rows         for "textarea": its height in lines (default 3)
 *   code         the value is code or a path: a fixed-width font
 *   inline       the field sits in a row's control (blocks/setting-list): a fixed width
 */
(function () {
  "use strict";

  const html = ui.html;
  const DEFAULT_ROWS = 3;
  let fieldCount = 0;

  function optionOf(option) {
    return typeof option === "string" ? { label: option } : option;
  }

  function switchRow(item) {
    return html`
      <li class="field-switch"${item.attrs ? html` ${item.attrs}` : ""}>
        <span>${item.label}</span>
        ${ui.use("switch", { label: item.label, on: item.on, locked: item.locked })}
      </li>`;
  }

  function control(data, id) {
    const classes = "field-control" + (data.code ? " is-code" : "");
    if (data.kind === "textarea") {
      return html`<textarea class="${classes}" id="${id}" rows="${data.rows || DEFAULT_ROWS}" placeholder="${data.placeholder || ""}">${data.value || ""}</textarea>`;
    }
    if (data.kind === "select") {
      return ui.use("dropdown", {
        button: { label: data.value },
        items: (data.options || []).map(function (option) {
          const item = optionOf(option);

          return { label: item.label, detail: item.detail, current: item.label === data.value };
        }),
        choose: true,
        stretch: true
      });
    }
    if (data.kind === "switches") {
      return html`<ul class="field-switches">${(data.switches || []).map(switchRow)}</ul>`;
    }

    return html`<input class="${classes}" id="${id}" type="text" value="${data.value || ""}" placeholder="${data.placeholder || ""}">`;
  }

  /** The line under the field: what is wrong, or else the hint. */
  function note(data) {
    if (data.warning) {
      return html`<p class="field-warning">${ui.icon("circle-exclamation")}${data.warning}</p>`;
    }

    return data.hint ? html`<p class="field-hint">${data.hint}</p>` : "";
  }

  ui.define("field", function (data) {
    fieldCount += 1;
    const id = "field-" + fieldCount;
    // A select and a list of switches are not one input, so their label points at nothing.
    const labelFor = data.kind === "select" || data.kind === "switches" ? "" : html` for="${id}"`;

    return html`
      <div class="field${data.inline ? " is-inline" : ""}">
        ${data.label ? html`<label class="field-label"${labelFor}>${data.label}</label>` : ""}
        ${control(data, id)}
        ${note(data)}
      </div>`;
  });
}());
