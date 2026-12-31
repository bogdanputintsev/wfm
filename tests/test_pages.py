"""Blocks and pages: names come from folders, templates can't run code, and page data can't break out of its element."""

from __future__ import annotations

import json
import logging

import pytest

from wfm.core import home, shell
from wfm.core.blocks import BlockError, check_template, find_blocks
from wfm.core.pages import PageAssets, page_json, render_page
from wfm.core.projects import ProjectList
from wfm.core.texts import text


def test_block_names_come_from_their_folders(tmp_path):
    for folder in ("shells/default/topbar", "blocks/button"):
        block_folder = tmp_path / folder
        block_folder.mkdir(parents=True)
        (block_folder / f"{block_folder.name}.html").write_text("<b></b>", encoding="utf-8")
    (tmp_path / "blocks/button/button.js").write_text("", encoding="utf-8")

    blocks = find_blocks(tmp_path, "acme")

    assert [block.name for block in blocks] == ["acme.shells.default.topbar", "acme.blocks.button"]
    assert blocks[1].behavior_path == "blocks/button/button.js"
    assert blocks[1].style_path is None


@pytest.mark.parametrize("template", [
    "<div><script>alert(1)</script></div>",
    '<button onclick="alert(1)"></button>',
    '<a href="javascript:alert(1)"></a>',
    '<a href=" JavaScript:alert(1)"></a>',
])
def test_a_template_that_could_run_code_is_refused(tmp_path, template):
    with pytest.raises(BlockError):
        check_template(template, tmp_path / "bad.html")


def _templates_in(part) -> set[str]:
    found = set()
    if isinstance(part, dict):
        if "template" in part:
            found.add(part["template"])
        for value in part.values():
            found |= _templates_in(value)
    elif isinstance(part, list):
        for value in part:
            found |= _templates_in(value)

    return found


def _every_page(folder) -> list[dict]:
    projects = ProjectList()
    project = projects.open(folder)
    message_pages = [shell.message_page(name) for name in shell.MESSAGE_PAGES]

    return [home.home_page(project, projects.all()), shell.page_texts(), *message_pages]


def test_every_page_uses_only_blocks_that_exist(tmp_path):
    used = _templates_in(_every_page(tmp_path))

    assert used <= PageAssets.load().block_names(), used - PageAssets.load().block_names()


def test_every_text_on_a_page_is_in_the_language_file(tmp_path, caplog):
    _every_page(tmp_path)
    render_page(PageAssets.load(), text("page.title"), {})

    assert not [record.getMessage() for record in caplog.records if record.levelno >= logging.ERROR]


@pytest.mark.parametrize("text", ["</script><script>alert(1)</script>", "<!--", "a\u2028b", "&amp;"])
def test_page_data_cannot_leave_its_script_element(text):
    encoded = page_json({"title": text})

    assert "<" not in encoded and ">" not in encoded and "&" not in encoded
    assert "\u2028" not in encoded
    assert json.loads(encoded) == {"title": text}
