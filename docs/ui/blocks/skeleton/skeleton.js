/*
 * A placeholder in the shape of the part the AI makes right now, shown until the part is ready.
 * A soft light runs across it, so the user sees that something is on its way.
 *   shape   "heading" | "callout" | "lines" (a paragraph) | "code" (one file's changes)
 *   lines   how many lines for "lines" and "code"
 *   cursor  HTML right before the first bar, usually the ai-cursor
 */
(function () {
  "use strict";

  const html = ui.html;

  /** Line lengths in percent, used in turn, so a paragraph does not look like a grid. */
  const LINE_WIDTHS = [96, 88, 92, 64, 80, 72];
  const DEFAULT_LINES = { lines: 3, code: 6 };

  function bar(width, extraClass) {
    return html`<span class="skeleton-bar${extraClass ? " " + extraClass : ""}" style="width: ${width}%"></span>`;
  }

  /** The first bar of a shape; the cursor, if any, stands right before it, as at the start of a line. */
  function firstBar(width, extraClass, cursor) {
    if (!cursor) {
      return bar(width, extraClass);
    }

    return html`<span class="skeleton-row">${cursor}${bar(width, extraClass)}</span>`;
  }

  function lines(count, cursor) {
    const result = [firstBar(LINE_WIDTHS[0], "", cursor)];
    for (let index = 1; index < count; index += 1) {
      result.push(bar(LINE_WIDTHS[index % LINE_WIDTHS.length]));
    }

    return result;
  }

  function codeRows(count) {
    const result = [];
    for (let index = 0; index < count; index += 1) {
      const width = LINE_WIDTHS[(index + 2) % LINE_WIDTHS.length] / 2;
      result.push(html`<span class="skeleton-code-row">${bar(100)}${bar(width)}</span>`);
    }

    return result;
  }

  const SHAPES = {
    heading: function (count, cursor) {
      return html`${firstBar(18, "is-small", cursor)}${bar(42, "is-title")}`;
    },
    callout: function (count, cursor) {
      return html`<span class="skeleton-callout">${firstBar(58, "", cursor)}</span>`;
    },
    lines: function (count, cursor) {
      return lines(count, cursor);
    },
    code: function (count, cursor) {
      return html`
        <span class="skeleton-code">
          <span class="skeleton-code-head">${firstBar(28, "", cursor)}</span>
          <span class="skeleton-code-lines">${codeRows(count)}</span>
        </span>`;
    }
  };

  ui.define("skeleton", function (data) {
    const shape = data.shape || "lines";
    const count = data.lines || DEFAULT_LINES[shape];

    return html`
      <div class="skeleton is-${shape}" aria-label="Being written">${SHAPES[shape](count, data.cursor)}</div>`;
  });
}());
