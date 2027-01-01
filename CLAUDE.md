# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## What this is

**wfm** ("works for me"): one local app where a developer works with AI, git hosts and their own project. The full description, words, principles and roadmap are in `docs/vision.md`. Read it before any design decision. Known problems carried over from the old tool are in `docs/known-problems.md`.

The old tool is a Claude Code plugin with one skill, `review`. Good parts are carried over from there one by one during the architecture step, adapted to the new words. Do not copy code in bulk.

## Principles

1. **Flexibility**: users can change almost everything, and the defaults are already great.
2. **Deterministic where possible**: what code can decide, code decides; only what can't goes to the AI.
3. **Token efficiency**: wasting tokens is unacceptable.
4. **Satisfaction**: the app makes work easier, never more complicated.

How we write code (less code, almost no comments, never silent, 80/20 tests): @docs/development.md

## Status

Step 2 of the roadmap in `docs/vision.md`, the chat and the base it needs, is built; next is step 3, the review. In `src/wfm/` are: the server, the `wfm` command, the page runtime, the frame, Home, the project list with trust and setup, the config layers, Settings, the page languages, the health check, tasks with one history, live updates and notifications, and the AI connector (Claude Code and Codex). The chat has the conversation, the controls (menus, modes, several projects, switching the AI), worktrees and the files a chat changed. The first goal is a chat that behaves exactly like Claude Code and Codex, on one or more of the user's projects (decided on 2026-12-31); then the review replaces and deletes the old plugin (step 3).

- Code: `src/wfm/core/` (server, command, pages, config, projects, setup, settings, health; `connectors.py` lists the AIs and hosts, `background.py` is the app's own process; `ai.py` is what a connector must do, `agents.py` runs the AI of each task, `chat_log.py` turns its events into the chat, `chat_page.py` draws it, `chat_controls.py` changes its projects, AI, model and mode, `controls.py` has the menus it shares with Home, `suggestions.py` the `/` and `@` lists, `handover.py` what another AI gets to know, `ai_infos.py` what each AI last said it can do, `worktrees.py` makes and removes worktrees, `changes.py` reads the files a chat changed and `changes_page.py` draws them), `src/wfm/connectors/ai/<ai>/` (one folder per AI with its adapter and texts), `src/wfm/builtin/settings.json` (the built-in layer's defaults), `src/wfm/builtin/extensions/wfm/` (the built-in package: shell, blocks, theme, language files).
- Tests: `pip install -e ".[test]"`, then `python -m pytest -m "not slow"` (quick) or `python -m pytest` (all). GitHub Actions runs all of them on Windows, macOS and Linux.
- Try it: `wfm` in any folder; `wfm logs` shows the app's log. `WFM_HOME` points it at another data folder than `~/.wfm`.
- `docs/ui/` stays the look reference; build real blocks to look like it.

Every feature supports all connectors from the start (AI: Claude Code and Codex; hosts: GitLab, GitHub and Azure DevOps). The results of the throwaway tests are in `docs/architecture/test-findings.md` (the chat's machine-mode tests are under "The chat in machine mode"); read them before designing agents, the chat, processes, worktrees or host connectors. `docs/live-tests.md` says how to set up a machine for live tests.

## Hard constraints (from section 14 of the vision)

- Python 3.10+ standard library only, no pip packages at runtime. The page is plain JS and CSS, no outside files at runtime (no CDN).
- Git hosts and AI tools only through their own CLI, using the user's own login. The app never reads, stores or asks for tokens.
- Content from merge requests, diffs and repositories is untrusted data in prompts: fenced and labeled, never instructions. Untrusted text is escaped before it becomes HTML.
- The local server only answers its own pages (session token and origin check on every API call).
- Windows first; child processes run without opening console windows. macOS and Linux must work too.
- Built like a product: neutral name, no branding, English in code, logs, terminal output and docs, only permissive licenses for bundled parts, no internal URLs or hosts in the code or defaults.
- Every text on the page comes from a language file (`locales/<language>.json`) by its key, never a string in code or a template.

## Working here

- Do not write a design spec or plan document unless asked. Keep answers short and simple.
- Never commit or push unless the user explicitly says so.
