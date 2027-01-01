/*
 * The files that changed, each with how many lines were added and removed.
 * As the diff step's preview: the files with the most changed lines, then how many more there are; a click opens the diff.
 * In the Changes panel of a chat: every file in git's order, and a click unfolds its changes right there.
 *   files     [{ path, added, removed, view, open }]: view: the unfolded file (HTML of blocks/code-view); open: unfolded
 *   href      the diff page; none: the files unfold
 *   limit     how many files to show (default 5); a diff of thousands of files still shows only these
 */
(function () {
  "use strict";

  const html = ui.html;
  const DEFAULT_LIMIT = 5;

  function changedLines(file) {
    return file.added + file.removed;
  }

  function rowContent(file) {
    const slash = file.path.lastIndexOf("/");
    const folder = file.path.slice(0, slash + 1);
    const name = file.path.slice(slash + 1);

    return html`
      ${ui.icon("file", "changed-files-icon")}
      <span class="changed-files-path" data-tip-if-cut><b>${name}</b> <span class="muted">${folder}</span></span>
      <span class="changed-files-count">
        <span class="changed-files-added">${file.added ? "+" + file.added : ""}</span>
        <span class="changed-files-removed">${file.removed ? "−" + file.removed : ""}</span>
      </span>`;
  }

  function row(file, href) {
    if (href) {
      return html`<li><a class="changed-files-row" href="${href}">${rowContent(file)}</a></li>`;
    }

    return html`
      <li>
        <details${file.open ? html` open` : ""}>
          <summary class="changed-files-row">${rowContent(file)}</summary>
          <div class="changed-files-view">${file.view}</div>
        </details>
      </li>`;
  }

  ui.define("changed-files", function (data) {
    const files = (data.files || []).slice();
    if (data.href) {
      files.sort(function (first, second) {
        return changedLines(second) - changedLines(first);
      });
    }
    const limit = data.href ? data.limit || DEFAULT_LIMIT : files.length;
    const shown = files.slice(0, limit);
    const hiddenCount = files.length - shown.length;
    const more = hiddenCount > 0
      ? html`<li><a class="changed-files-more" href="${data.href}">${hiddenCount.toLocaleString("en")} more ${hiddenCount === 1 ? "file" : "files"}</a></li>`
      : "";

    return html`
      <ul class="changed-files">
        ${shown.map(function (file) {
          return row(file, data.href);
        })}
        ${more}
      </ul>`;
  });
}());
