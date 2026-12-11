/*
 * A short look at what a task changed: the files with the most changed lines, then how many more there are.
 * The diff step's preview; the whole list is on the diff page. A click on a file opens it in the diff.
 *   files     [{ path, added, removed }]: all changed files, in any order
 *   href      the diff page
 *   limit     how many files to show (default 5); a diff of thousands of files still shows only these
 */
(function () {
  "use strict";

  const html = ui.html;
  const DEFAULT_LIMIT = 5;

  function changedLines(file) {
    return file.added + file.removed;
  }

  function row(file, href) {
    const slash = file.path.lastIndexOf("/");
    const folder = file.path.slice(0, slash + 1);
    const name = file.path.slice(slash + 1);

    return html`
      <li>
        <a class="changed-files-row" href="${href}">
          ${ui.icon("file", "changed-files-icon")}
          <span class="changed-files-path" data-tip-if-cut><b>${name}</b> <span class="muted">${folder}</span></span>
          <span class="changed-files-count">
            <span class="changed-files-added">${file.added ? "+" + file.added : ""}</span>
            <span class="changed-files-removed">${file.removed ? "−" + file.removed : ""}</span>
          </span>
        </a>
      </li>`;
  }

  ui.define("changed-files", function (data) {
    const files = (data.files || []).slice().sort(function (first, second) {
      return changedLines(second) - changedLines(first);
    });
    const limit = data.limit || DEFAULT_LIMIT;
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
