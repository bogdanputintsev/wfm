"""Blocks and pages: names come from folders, templates can't run code, and page data can't break out of its element."""

from __future__ import annotations

import json
import logging

import pytest

from conftest import new_task

from wfm.core import ai, health, home, live, settings_pages, setup, shell, storage, task_pages, texts, urls
from wfm.core.ai import AskedQuestion, Choice, Question
from wfm.core.blocks import BlockError, check_template, find_blocks
from wfm.core.pages import PageAssets, page_json, render_page
from wfm.core.texts import PLACEHOLDER, text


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


QUESTIONS = (
    Question("1", ai.PERMISSION, "Bash", "npm test", "Runs the tests",
             (Choice(ai.ALLOW), Choice(ai.ALLOW_FOR_SESSION), Choice(ai.ALLOW_ALWAYS, "npm test"), Choice(ai.ALLOW_ALWAYS),
              Choice(ai.DENY)), can_say_why=True),
    Question("2", ai.PLAN, detail="1. Fix it", choices=(Choice(ai.ALLOW), Choice(ai.DENY)), can_say_why=True),
    Question("3", ai.QUESTIONS, questions=(AskedQuestion("a", "Which?", (("Red", "Like fire"),)), AskedQuestion("b", "Why?"))),
)


def _task_pages(app, runner, project) -> list[dict]:
    """The page and the live parts of a task in every state, open and closed."""
    pages = []
    reports = [lambda run: run.works(), lambda run: run.answered("Done"), lambda run: run.failed(None, "exit code 1"),
               lambda run: run.paused(ai.LIMIT, None, 2000000000.0)]
    reports += [lambda run, question=question: run.asks(question) for question in QUESTIONS]
    reports += [lambda run, reason=reason: run.failed(None, None, reason) for reason in ai.REASONS]
    for report in reports:
        task = new_task(app, "Fix it", [project])
        report(runner.runs[-1])
        pages.append(task_pages.task_page(app, app.tasks.find(task.id)))
        pages.append(live.page_parts(app, {"path": urls.task(task.id), "looking": True}))
    app.tasks.stop(new_task(app, "Stopped", [project]).id)
    for _ in range(task_pages.SHOWN_CLOSED_TASKS + 1):
        task = new_task(app, "Closed", [project])
        runner.runs[-1].answered()
        app.tasks.close(task.id)
    app.tasks.interrupt_all()
    pages += [task_pages.task_page(app, task) for task in app.tasks.all()]
    events = [json.loads(line) for line in live.event_lines(app, {"start": app.start_id, "after": 0, "once": True})]

    return [*pages, task_pages.closed_page(app), task_pages.side_list(app), *events]


def _every_page(app, runner, folder) -> list[dict]:
    pages = [home.home_page(app, [], task_pages.side_list(app))]
    proposed, _ = app.projects.find_folder(str(folder))
    pages.append(setup.setup_page(app, proposed.id, setup.TRUST_PAGE))
    pages.append(setup.not_added_page(proposed))
    project = app.projects.trust(proposed.id)
    pages += [setup.setup_page(app, project.id, page) for page in setup.PAGES]
    for path in ("/settings/", "/settings/ai", "/settings/notifications", "/settings/projects",
                 urls.project_settings(project.id, "project"), urls.project_settings(project.id, "git")):
        pages.append(settings_pages.settings_page(app, path))
    problems = [health.Check("Codex", health.ERROR, "health.ai.notLoggedIn", command="codex login"),
                health.Check("MyGame", health.INFO, "health.host.notSet", settings_url=urls.HOME)]
    problems += [health.Check("wfm", health.ERROR, key, {"file": "projects.json", "folder": "tasks", "seconds": 20})
                 for key in ("health.projects.movedAside", "health.projects.unreadable", "health.checkFailed",
                             "health.taskBroken", "health.tasksUnreadable", "health.couldNotStart", "health.timedOut")]
    pages.append(home.home_page(app, problems, task_pages.side_list(app)))
    pages += _task_pages(app, runner, project)
    pages += [shell.message_page(name) for name in shell.MESSAGE_PAGES]

    return [*pages, shell.page_texts()]


def test_every_page_uses_only_blocks_that_exist(app, runner, project_folder):
    used = _templates_in(_every_page(app, runner, project_folder))

    assert used <= PageAssets.load().block_names(), used - PageAssets.load().block_names()


@pytest.mark.parametrize("language", sorted(texts.available_languages()))
def test_every_text_on_a_page_is_in_every_language_file(app, runner, project_folder, caplog, language):
    texts.use_language(language)
    try:
        _every_page(app, runner, project_folder)
        render_page(PageAssets.load(), text("page.title"), {}, "dark")
    finally:
        texts.use_language(texts.DEFAULT_LANGUAGE)

    assert not [record.getMessage() for record in caplog.records if record.levelno >= logging.ERROR]


@pytest.mark.parametrize("language", sorted(set(texts.available_languages()) - {texts.DEFAULT_LANGUAGE}))
def test_a_language_file_has_every_text_with_the_same_placeholders(language):
    english = storage.read_json(texts.LOCALES_FOLDER / f"{texts.DEFAULT_LANGUAGE}.json")
    translated = storage.read_json(texts.LOCALES_FOLDER / f"{language}.json")

    assert set(translated) == set(english)
    for key, english_text in english.items():
        assert set(PLACEHOLDER.findall(translated[key])) == set(PLACEHOLDER.findall(english_text)), key


@pytest.mark.parametrize("text", ["</script><script>alert(1)</script>", "<!--", "a\u2028b", "&amp;"])
def test_page_data_cannot_leave_its_script_element(text):
    encoded = page_json({"title": text})

    assert "<" not in encoded and ">" not in encoded and "&" not in encoded
    assert "\u2028" not in encoded
    assert json.loads(encoded) == {"title": text}
