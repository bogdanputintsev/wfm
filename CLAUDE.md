# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## What this is

**wfm** ("works for me"): one local app where a developer works with AI, git hosts and their own project. The full description, words, principles and roadmap are in `docs/vision.md`. Read it before any design decision. Known problems carried over from the old tool are in `docs/known-problems.md`.

The old tool is a Claude Code plugin with one skill, `review`. Good parts are carried over from there one by one during the architecture step, adapted to the new words. Do not copy code in bulk.

## Status

Design phase. There is no code, build or test setup yet. The architecture (step 1 of the roadmap in `docs/vision.md`) is done; the next step is step 2, the base the review needs, in five parts. The first goal is to replace and delete the old plugin (step 3).

Every feature supports all connectors from the start (AI: Claude Code and Codex; hosts: GitLab, GitHub and Azure DevOps). The results of the step 1 throwaway tests are in `docs/architecture/test-findings.md`; read them before designing agents, processes, worktrees or host connectors. `docs/live-tests.md` says how to set up a machine for live tests.

## Hard constraints (from section 14 of the vision)

- Python 3.10+ standard library only, no pip packages at runtime. The page is plain JS and CSS, no outside files at runtime (no CDN).
- Git hosts and AI tools only through their own CLI, using the user's own login. The app never reads, stores or asks for tokens.
- Content from merge requests, diffs and repositories is untrusted data in prompts: fenced and labeled, never instructions. Untrusted text is escaped before it becomes HTML.
- The local server only answers its own pages (session token and origin check on every API call).
- Windows first; child processes run without opening console windows. macOS and Linux must work too.
- Built like a product: neutral name, English in code, docs and default texts, only permissive licenses for bundled parts, no company names, URLs or hosts in the code or defaults.

## Working here

- Do not write a design spec or plan document unless asked. Keep answers short and simple.
- Never commit or push unless the user explicitly says so.
