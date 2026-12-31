"""Builds a page: the page file filled with the theme, every block, the icons and the page data."""

from __future__ import annotations

import html
import json
import secrets
from dataclasses import dataclass
from pathlib import Path
from string import Template

from wfm import __version__
from wfm.core import texts
from wfm.core.blocks import Block, find_blocks
from wfm.core.paths import BUILTIN_PACKAGE_FOLDER, PAGE_RUNTIME_FOLDER

BUILTIN_OWNER = "wfm"
BUILTIN_STATIC_PREFIX = "/static/builtin/"
CORE_STATIC_PREFIX = "/static/core/"
PAGE_FILE = "page.html"
THEME_STYLES = ("theme/colors.css", "theme/theme.css")
ICONS_FILE = "theme/icons.svg"
CORE_STYLE = "base.css"
THEME_SCRIPT = "theme.js"
PAGE_SCRIPT = "wfm.js"
LIVE_SCRIPT = "live.js"
EVENTS_SCRIPT = "events.js"
VERSION_BYTES = 4
JSON_ESCAPES = {"<": "\\u003c", ">": "\\u003e", "&": "\\u0026", "\u2028": "\\u2028", "\u2029": "\\u2029"}


def page_json(data) -> str:
    """JSON that is safe inside a <script type="application/json"> element, whatever text it holds."""
    text = json.dumps(data, ensure_ascii=False)
    for character, escape in JSON_ESCAPES.items():
        text = text.replace(character, escape)

    return text


@dataclass(frozen=True)
class PageAssets:
    """The page file, blocks and icons every page is built from, read once when the app starts.
    version is new on every start: the browser keeps the static files until wfm starts again."""

    page: Template
    blocks: list[Block]
    icons: str
    version: str

    @classmethod
    def load(cls, package_folder: Path = BUILTIN_PACKAGE_FOLDER) -> PageAssets:
        return cls(
            page=Template((PAGE_RUNTIME_FOLDER / PAGE_FILE).read_text(encoding="utf-8")),
            blocks=find_blocks(package_folder, BUILTIN_OWNER),
            icons=(package_folder / ICONS_FILE).read_text(encoding="utf-8"),
            version=secrets.token_hex(VERSION_BYTES),
        )

    def block_names(self) -> set[str]:
        return {block.name for block in self.blocks}

    def version_query(self) -> str:
        """What every static file link ends with; a request that carries it may be kept by the browser."""
        return f"v={self.version}"

    def url(self, path: str) -> str:
        return html.escape(f"{path}?{self.version_query()}")


def render_page(assets: PageAssets, title: str, page_data: dict, theme: str) -> str:
    style_paths = [BUILTIN_STATIC_PREFIX + path for path in THEME_STYLES] + [CORE_STATIC_PREFIX + CORE_STYLE]
    style_paths += [BUILTIN_STATIC_PREFIX + block.style_path for block in assets.blocks if block.style_path]
    styles = [f'<link rel="stylesheet" href="{assets.url(path)}">' for path in style_paths]
    templates = [
        f'<template data-block="{html.escape(block.name)}">{block.template}</template>' for block in assets.blocks
    ]
    behaviors = [
        f'<script src="{assets.url(BUILTIN_STATIC_PREFIX + block.behavior_path)}" '
        f'data-block="{html.escape(block.name)}"></script>'
        for block in assets.blocks
        if block.behavior_path
    ]

    return assets.page.substitute(
        language=html.escape(texts.current_language()),
        theme=html.escape(theme),
        title=html.escape(title),
        theme_script=assets.url(CORE_STATIC_PREFIX + THEME_SCRIPT),
        page_script=assets.url(CORE_STATIC_PREFIX + PAGE_SCRIPT),
        live_script=assets.url(CORE_STATIC_PREFIX + LIVE_SCRIPT),
        events_script=html.escape(f"{CORE_STATIC_PREFIX}{EVENTS_SCRIPT}?v={__version__}"),
        styles="\n".join(styles),
        icons=assets.icons,
        templates="\n".join(templates),
        page_data=page_json(page_data),
        draw_failed=html.escape(texts.text("page.drawFailed")),
        behaviors="\n".join(behaviors),
    )
