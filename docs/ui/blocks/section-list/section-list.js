/*
 * The list of a page's sections on the left, read top to bottom: the review's and the diff's side list,
 * and later the spec's. Sections can arrive while the user reads: the AI writes them one by one, live.
 *   entries  [section or group]
 *            section: { number, label, count, state, href, children: [section] }
 *              state: "done" | "current" | "todo" | "writing" (the AI writes it now: a grey breathing mark);
 *              count: a number after the label ("Watch out (1)"); open: it is the open one, whatever its state;
 *              children: its steps, a little in
 *            group:   { group, tag, muted, folded, entries: [section] }: a heading over a run of sections
 *              (a round of the review); tag: a small label ("Outdated"); muted: greyed, an older record;
 *              folded: only the heading shows until it is opened
 *   top      HTML above the sections, for example the switch between the explained review and plain files
 *   drafts   the number of draft comments, shown at the bottom; a click goes to Finish
 *   draftsHref  where the drafts line leads
 */
(function () {
  "use strict";

  const html = ui.html;
  const STATUS_OF = {
    done: { state: "read", label: "Read" },
    current: { state: "current", label: "Reading now" },
    todo: { state: "todo", label: "Not read yet" },
    writing: { state: "running", label: "Claude writes it now" }
  };

  function sectionRow(section, isChild) {
    const status = STATUS_OF[section.state] || STATUS_OF.todo;
    const count = section.count !== undefined ? html` <span class="section-list-count">(${section.count})</span>` : "";
    const classes = ["section-list-row"];
    if (section.state === "current" || section.open) {
      classes.push("is-current");
    }
    if (section.state === "writing") {
      classes.push("is-writing");
    }
    if (isChild) {
      classes.push("is-child");
    }
    const children = (section.children || []).map(function (child) {
      return sectionRow(child, true);
    });

    return html`
      <li>
        <a class="${classes.join(" ")}" href="${section.href || "#"}"${section.state === "current" ? html` aria-current="page"` : ""}>
          ${ui.use("status", status)}
          <span class="section-list-number">${section.number}</span>
          <span class="section-list-label" data-tip-if-cut>${section.label}${count}</span>
        </a>
        ${children.length ? html`<ul class="section-list-children">${children}</ul>` : ""}
      </li>`;
  }

  function group(entry) {
    const classes = ["section-list-group"];
    if (entry.muted) {
      classes.push("is-muted");
    }
    if (entry.folded) {
      classes.push("is-folded");
    }
    const rows = entry.entries.map(function (section) {
      return sectionRow(section, false);
    });

    return html`
      <li class="${classes.join(" ")}">
        <button class="section-list-heading" type="button" aria-expanded="${entry.folded ? "false" : "true"}" data-section-group>
          <span>${entry.group}</span>
          ${entry.tag ? ui.use("tag", { label: entry.tag }) : ""}
          ${ui.icon("chevron-down", "section-list-chevron")}
        </button>
        <div class="section-list-fold"><ul class="section-list-rows">${rows}</ul></div>
      </li>`;
  }

  ui.define("section-list", function (data) {
    const entries = (data.entries || []).map(function (entry) {
      return entry.group ? group(entry) : sectionRow(entry, false);
    });
    const drafts = data.drafts !== undefined
      ? html`<a class="section-list-drafts" href="${data.draftsHref || "#"}">${ui.icon("pen")}Drafts: ${data.drafts}</a>`
      : "";

    return html`
      <nav class="section-list" aria-label="Sections">
        ${data.top ? html`<div class="section-list-top">${data.top}</div>` : ""}
        <ul class="section-list-rows">${entries}</ul>
        ${drafts}
      </nav>`;
  });

  // Opening and folding a group.
  document.addEventListener("click", function (event) {
    const heading = event.target.closest("[data-section-group]");
    if (!heading) {
      return;
    }
    const groupItem = heading.closest(".section-list-group");
    const isFolded = groupItem.classList.toggle("is-folded");
    heading.setAttribute("aria-expanded", isFolded ? "false" : "true");
  });
}());
