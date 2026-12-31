# wfm

WFM (works for me): one local app for AI-assisted development. Review, explain and debug with any AI tool and git host.

**Status:** early version: you can add projects, set them up and change settings; the chat comes next. Everything is described in [docs/vision.md](docs/vision.md).

## Principles

1. **Flexibility**: set up the workflow that suits your project; the defaults are already great.
2. **Deterministic where possible**: what code can decide, code decides; only what can't goes to the AI.
3. **Token efficiency**: wasting tokens is unacceptable.
4. **Satisfaction**: the app makes work easier, never more complicated.

Contributing: see [docs/development.md](docs/development.md).

## Try it from source

You need Python 3.10 or newer, git and [pipx](https://pipx.pypa.io). In this repository's folder:

```
pipx install --editable .
```

Then:

- `wfm` in a project's folder opens wfm in the browser and offers to add the project. The app keeps running in the background; stop it with the power button on the page.
- `wfm logs` shows the latest lines of the app's log.

After a change in the code, stop wfm and run it again. wfm keeps its files in `~/.wfm`; set `WFM_HOME` to use another folder, for example for testing.

## Install (planned)

The app will be a Python command-line tool, published on PyPI as `wfm-app` (the name is reserved). The command will be `wfm`:

```
pipx install wfm-app
wfm
```

Until the first working version, the package on PyPI is an empty placeholder and does nothing.

## License

Apache-2.0, see [LICENSE](LICENSE) and [NOTICE](NOTICE). Copyright 2026 Bogdan Putintsev.
