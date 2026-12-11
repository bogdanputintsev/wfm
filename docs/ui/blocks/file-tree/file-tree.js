/*
 * Changed files as a tree with a filter on top. Made for any size: thousands of files stay a tree the user filters.
 *   files    [{ path, drafts, href }]: drafts = the user's draft comments on the file
 *   current  the path of the open file
 */
(function () {
  "use strict";

  const html = ui.html;

  /** Turns paths into folders and files: { folders: { name: node }, files: [file] }. */
  function buildTree(files) {
    const root = { folders: {}, files: [] };
    files.forEach(function (file) {
      const parts = file.path.split("/");
      let node = root;
      parts.slice(0, -1).forEach(function (part) {
        node.folders[part] = node.folders[part] || { folders: {}, files: [] };
        node = node.folders[part];
      });
      node.files.push(Object.assign({ name: parts[parts.length - 1] }, file));
    });

    return root;
  }

  function fileRow(file, current, depth) {
    const drafts = file.drafts
      ? html`<span class="file-tree-drafts" data-tip="${file.drafts} draft comments">${ui.icon("comment")}${file.drafts}</span>`
      : "";

    return html`
      <li>
        <a class="file-tree-row${file.path === current ? " is-current" : ""}" href="${file.href || "#"}" style="--depth: ${depth}">
          ${ui.icon("file", "file-tree-icon")}
          <span class="file-tree-name" data-tip-if-cut>${file.name}</span>
          ${drafts}
        </a>
      </li>`;
  }

  function nodeRows(node, current, depth) {
    const folders = Object.keys(node.folders).sort().map(function (name) {
      return html`
        <li>
          <button class="file-tree-row is-folder" type="button" style="--depth: ${depth}" data-tree-folder>
            ${ui.icon("chevron-down", "file-tree-chevron")}
            <span class="file-tree-name">${name}</span>
          </button>
          <ul class="file-tree-list">${nodeRows(node.folders[name], current, depth + 1)}</ul>
        </li>`;
    });
    const files = node.files.map(function (file) {
      return fileRow(file, current, depth);
    });

    return [folders, files];
  }

  ui.define("file-tree", function (data) {
    const files = data.files || [];

    return html`
      <div class="file-tree">
        ${ui.use("search", { placeholder: "Filter " + files.length + " files", label: "Filter files" })}
        <ul class="file-tree-list">${nodeRows(buildTree(files), data.current, 0)}</ul>
      </div>`;
  });

  // Folding a folder.
  document.addEventListener("click", function (event) {
    const folder = event.target.closest("[data-tree-folder]");
    if (folder) {
      folder.parentElement.classList.toggle("is-folded");
    }
  });
}());
