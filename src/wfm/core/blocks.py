"""Reads the blocks of a package: folders with `<name>.html` and, if needed, `<name>.css` and `<name>.js`.

The full name comes from the folder: `blocks/button/` is `wfm.blocks.button`.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from html.parser import HTMLParser
from pathlib import Path

SHELLS_FOLDER = "shells"
BLOCKS_FOLDER = "blocks"
TEMPLATE_SUFFIX = ".html"
STYLE_SUFFIX = ".css"
BEHAVIOR_SUFFIX = ".js"
LINK_ATTRIBUTES = ("href", "src", "action", "formaction", "xlink:href")
SCRIPT_LINK = re.compile(r"^\s*(javascript|vbscript|data):", re.IGNORECASE)
EVENT_ATTRIBUTE_PREFIX = "on"


class BlockError(Exception):
    """A block that cannot be used; the message names the file and the reason."""


@dataclass(frozen=True)
class Block:
    name: str
    template: str
    style_path: str | None
    behavior_path: str | None


class _TemplateChecker(HTMLParser):
    """Lists what a template may never hold: scripts, event attributes and script links."""

    def __init__(self):
        super().__init__()
        self.problems: list[str] = []

    def handle_starttag(self, tag, attributes):
        if tag == "script":
            self.problems.append("a <script> element")
        for name, value in attributes:
            if name.startswith(EVENT_ATTRIBUTE_PREFIX):
                self.problems.append(f'the event attribute "{name}"')
            if name in LINK_ATTRIBUTES and value and SCRIPT_LINK.match(value):
                self.problems.append(f'a script link in "{name}"')


def check_template(template: str, source: Path) -> None:
    checker = _TemplateChecker()
    checker.feed(template)
    checker.close()
    if checker.problems:
        raise BlockError(f"{source} has {', '.join(checker.problems)}. Templates only draw; put behavior in a .js file.")


def _read_block(name: str, folder: Path, package_root: Path) -> Block:
    template_file = folder / (folder.name + TEMPLATE_SUFFIX)
    if not template_file.is_file():
        raise BlockError(f"{folder} has no {template_file.name}.")

    template = template_file.read_text(encoding="utf-8")
    check_template(template, template_file)
    style_file = folder / (folder.name + STYLE_SUFFIX)
    behavior_file = folder / (folder.name + BEHAVIOR_SUFFIX)

    return Block(
        name=name,
        template=template,
        style_path=style_file.relative_to(package_root).as_posix() if style_file.is_file() else None,
        behavior_path=behavior_file.relative_to(package_root).as_posix() if behavior_file.is_file() else None,
    )


def _block_folders(parent: Path) -> list[Path]:
    if not parent.is_dir():
        return []

    return sorted(child for child in parent.iterdir() if child.is_dir() and not child.name.startswith(("_", ".")))


def find_blocks(package_root: Path, owner: str) -> list[Block]:
    """Every block of a package: the shells' blocks first, then the shared ones (the order styles load in)."""
    found = []
    for shell_folder in _block_folders(package_root / SHELLS_FOLDER):
        for block_folder in _block_folders(shell_folder):
            name = f"{owner}.{SHELLS_FOLDER}.{shell_folder.name}.{block_folder.name}"
            found.append(_read_block(name, block_folder, package_root))

    for block_folder in _block_folders(package_root / BLOCKS_FOLDER):
        found.append(_read_block(f"{owner}.{BLOCKS_FOLDER}.{block_folder.name}", block_folder, package_root))

    return found
