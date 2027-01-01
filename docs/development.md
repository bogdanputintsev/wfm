# Development rules

For everyone who writes code here, people and AI alike.

## Principles

Every decision follows the four principles of `vision.md` (section 2):

1. **Flexibility**: users can change almost everything, and the defaults are already great.
2. **Deterministic where possible**: what code can decide, code decides; only what can't goes to the AI.
3. **Token efficiency**: wasting tokens is unacceptable.
4. **Satisfaction**: the app makes work easier, never more complicated.

The architecture documents (`docs/architecture/`) decide how things behave, and `docs/ui/` how they look. When code and docs disagree, fix the code, or update the doc line when the change was on purpose.

## Every part is isolated

Holds for every kind of part: AI and host connectors, modules, panels, services, blocks, shells, themes, languages and packages (`architecture/06-modules-and-folders.md`).

- **Adding a part means adding its folder, never editing the common code.** The same goes for changing, replacing or removing one.
- Everything that is special about a part lives in that part: its names, commands, texts, defaults, checks and workarounds.
- The common code knows only the contract. It never names a part or asks which one it has (`if ai == "claude"`); it asks what the part can do, and the part answers.
- Parts never reach into each other or into the app's inner code; they use the contract.
- When a part needs something the contract lacks, extend the contract for all parts of that kind, never with a special case for one.
- The user's choice of a default part is a setting, so a default may name a part.
- Each kind of part has a test that adds a made-up one without touching the common code.

## Less code

- Every line costs money: to write, to read, to keep. The best change is the smallest one that works.
- Simple and readable beats clever. Reuse a block, a service or a helper before writing a new one.
- No machinery for problems nobody has seen yet. Take the simple path; if a limit might exist, log it or say it.
- Clear, full names (`buffer`, not `bf`). A named constant instead of a magic number. A named boolean instead of a comment that explains a condition.
- Put each file in the folder of what it is, not of who uses it. Important functions first; a helper right after the function that calls it.

## Texts

- Every text the user sees in the browser comes from the language file (`locales/en.json` in the built-in package) by its key: `text("home.start")`. Never a string in Python, a template or a script; a script gets its texts in the part's data.
- Logs, terminal output, code and docs are English and never translated.

## Comments

Comments are almost always useless. Rename instead.

- The only good comment is a short description of a module, class or function: what it does for the caller, written for someone who sees it for the first time and is very tired.
- Never implementation details, never why a line was changed, never what the code already says.
- No comments inside functions, except for a real workaround that can't be made readable.

## Never silent

Write defensive code, and never hide a problem.

- Expect things to fail: a missing file, broken JSON, a killed process, a lost login, a full disk. Handle it and keep the app alive.
- For every guard, decide which kind it is. Something that must never happen is logged as an error. Something that is a normal case is a plain return.
- Never swallow an error. Every `except` either tells the user or logs with enough context to fix it.
- Log normal work too (start, stop, actions), not only errors.
- Every user action gets an answer on the page: it worked, or a plain sentence saying what went wrong and what to do.
- Each function checks what it needs itself. Never rely on how some other code happens to work today.

## Tests

The 80/20 rule (`vision.md` section 12).

- Write as many tests as you like while building. Before a commit, keep only those that guard a contract (file formats, names, the extension API), a promise (security, "every changed line is on the page"), or a bug we once had. Delete the rest.
- One-time checks (a screenshot, a script, a browser run) never go into the repository.
- Security checks always stay: when one breaks, the app still seems to work, so only a test notices.
- **Quick suite**, every time, under a minute: `python -m pytest -m "not slow"`.
- **Slow tests** (real processes, git, worktrees) are marked `@pytest.mark.slow`; run them before a merge: `python -m pytest`. GitHub Actions runs everything.
- **Live tests** against real hosts and AI tools run only on demand (`docs/live-tests.md`).

## Working with an AI agent

- Never commit or push unless the owner says so. Commit messages are one short sentence about the whole change, with no AI co-author line.
- No design specs or plan documents unless asked.
- Say so when you disagree, and argue it.
- When a part of the roadmap is done, mark it in `vision.md` and move what was left to the part that will do it.
