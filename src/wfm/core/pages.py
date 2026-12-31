"""Builds a page: the page file filled with the theme, every block, the icons and the page data."""

from __future__ import annotations

import html
import json
from dataclasses import dataclass
from pathlib import Path
from string import Template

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
DEFAULT_THEME = "dark"
JSON_ESCAPES = {"<": "\\u003c", ">": "\\u003e", "&": "\\u0026", "\u2028": "\\u2028", "\u2029": "\\u2029"}


def page_json(data) -> str:
    """JSON that is safe inside a <script type="application/json"> element, whatever text it holds."""
    text = json.dumps(data, ensure_ascii=False)
    for character, escape in JSON_ESCAPES.items():
        text = text.replace(character, escape)

    return text


@dataclass(frozen=True)
class PageAssets:
    """The page file, blocks and icons every page is built from, read once when the app starts."""

    page: Template
    blocks: list[Block]
    icons: str

    @classmethod
    def load(cls, package_folder: Path = BUILTIN_PACKAGE_FOLDER) -> PageAssets:
        return cls(
            page=Template((PAGE_RUNTIME_FOLDER / PAGE_FILE).read_text(encoding="utf-8")),
            blocks=find_blocks(package_folder, BUILTIN_OWNER),
            icons=(package_folder / ICONS_FILE).read_text(encoding="utf-8"),
        )

    def block_names(self) -> set[str]:
        return {block.name for block in self.blocks}


def _style_link(url: str) -> str:
    return f'<link rel="stylesheet" href="{html.escape(url)}">'


def render_page(assets: PageAssets, title: str, page_data: dict, theme: str = DEFAULT_THEME) -> str:
    styles = [_style_link(BUILTIN_STATIC_PREFIX + path) for path in THEME_STYLES]
    styles.append(_style_link(CORE_STATIC_PREFIX + CORE_STYLE))
    styles += [_style_link(BUILTIN_STATIC_PREFIX + block.style_path) for block in assets.blocks if block.style_path]
    templates = [
        f'<template data-block="{html.escape(block.name)}">{block.template}</template>' for block in assets.blocks
    ]
    behaviors = [
        f'<script src="{html.escape(BUILTIN_STATIC_PREFIX + block.behavior_path)}" '
        f'data-block="{html.escape(block.name)}"></script>'
        for block in assets.blocks
        if block.behavior_path
    ]

    return assets.page.substitute(
        language=html.escape(texts.LANGUAGE),
        theme=html.escape(theme),
        title=html.escape(title),
        styles="\n".join(styles),
        icons=assets.icons,
        templates="\n".join(templates),
        page_data=page_json(page_data),
        draw_failed=html.escape(texts.text("page.drawFailed")),
        behaviors="\n".join(behaviors),
    )
