# wfm

WFM (works for me): one local app for AI-assisted development. Review, explain and debug with any AI tool and git host.

**Status:** early skeleton: the app starts and shows its home page, but does nothing useful yet. Everything is described in [docs/vision.md](docs/vision.md).

## Principles

1. **Flexibility**: set up the workflow that suits your project; the defaults are already great.
2. **Deterministic where possible**: what code can decide, code decides; only what can't goes to the AI.
3. **Token efficiency**: wasting tokens is unacceptable.
4. **Satisfaction**: the app makes work easier, never more complicated.

Contributing: see [docs/development.md](docs/development.md).

## Install (planned)

The app will be a Python command-line tool, published on PyPI as `wfm-app` (the name is reserved). The command will be `wfm`:

```
pipx install wfm-app
wfm
```

Until the first working version, the package on PyPI is an empty placeholder and does nothing.

## License

Apache-2.0, see [LICENSE](LICENSE) and [NOTICE](NOTICE). Copyright 2026 Bogdan Putintsev.
