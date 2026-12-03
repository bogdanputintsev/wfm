# Design

How the app looks. These pages are the reference for anyone, people or agents, who builds the page side of wfm. How things behave is in `../architecture/`; when the two disagree about behavior, the architecture documents win.

## Open it

Open `pages/home.html` in a browser. The logo, the project name and the task rows link between the pages.

If fonts or icons do not show (some browsers limit pages opened from disk), serve the folder instead:

```
python -m http.server 8000 --directory docs/design
```

and open `http://localhost:8000/pages/home.html`. To see the light theme, change `data-theme="dark"` to `data-theme="light"` at the top of a page.

## Pages

| Page | Shows |
|---|---|
| `pages/home.html` | the home page: task list on the left, the start box, the tool strip with a dot on Tasks |
| `pages/review.html` | a review task (one step, no steps bar): today's review look with the new top bar |
| `pages/diff.html` | the diff step of a task with five steps, with the Tasks panel open |
| `pages/settings.html` | Settings, Me › General: the user's own settings for all projects |
| `pages/settings-project.html` | Settings, MyGame › Project: settings for this project, with trust and "Same as all projects" |
| `pages/settings-workflows.html` | Settings, MyGame › Workflows: built-in, team and own workflows in one list |

## How it is built

The same way the app will build its pages, so these files can become the app's real ones.

| Folder | Holds | Who may change it |
|---|---|---|
| `theme/` | fonts, colors (`default-colors.css`), sizes and color roles (`theme.css`), icons (`icons.svg`) | a theme replaces the files and keeps the variable names |
| `shell/` | the frame every page sits in: top bar, steps bar, message spot, pager, tool strip, panels | the app |
| `blocks/` | shared building blocks: the numbered list on the left, page header, facts panel, code view, task list | the app; every module uses them |
| `modules/<name>/` | a module's own parts (here only `hub`, the home page) | the module |
| `pages/` | example pages: only data, no HTML of their own | |

**A page is data.** Each page holds one JSON tree of parts. Every part names its template, for example `{ "template": "blocks.page-header", "title": "Brief" }`, and the templates turn the tree into HTML (`shell/templates.js`). In the app the same tree comes from the server.

**Templates are small JavaScript functions** with a prefix: `shell.` for the frame, `blocks.` for shared parts, `<module>.` for a module's own. All text is escaped; HTML only comes from a template, never from data.

These pages only show the look. The app will build pages differently: HTML template files, names starting with `wfm.` and behaviors (`../architecture/04-page.md`). The design pages are not rebuilt for that now. **Turning them into HTML template files is the first job of step 2**; do not copy their JavaScript templates into the app.

**Ways to make it your own,** from small to large:

1. **A theme** changes colors, fonts, sizes and the logo. A company look (for example Green:Code) is just a theme.
2. **A module's own parts**: a module defines templates under its prefix and puts them into the frame's slots (see `modules/hub/`).
3. **Replacing one part**: defining a template under a name that already exists replaces it, for example a project's own `shell.topbar`.

## Rules

- **Review and diff keep today's look**, the old review page's. Agents do not redesign them; only the project owner asks for changes.
- **The shell owns the frame**: top bar, steps bar, message spot, tool strip and panels. A module draws only its own step (list on the left, content, pager) and never its own top bar, so questions, errors and Stop look and work the same everywhere.
- **Icons are Font Awesome only** (`theme/icons.svg`), never text symbols.
- **An open panel makes the page narrower; it never covers it**, and the layout must not break.
- **Calm:** nothing moves, counts or pops up unless the user caused it. The only sign that another task needs the user is a small still dot on the Tasks icon.
- Design pages show plain code lines where the app shows Monaco.

## Changing the icons

Add the icon from Font Awesome Free 6.7.2 to `theme/icons.svg`, then generate `theme/icons.js` again (it puts the sprite into the page, so icons work from disk too).
