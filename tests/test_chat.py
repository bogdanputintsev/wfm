"""What the chat promises its page: the AI's text never becomes markup, and only what changed is sent."""

from __future__ import annotations

import time

import pytest

from conftest import new_task

from wfm.core import diffs, markdown, paths, task_pages
from wfm.core.api import ApiError
from wfm.core.chat_log import EVENTS_FILE_NAME, ChatLogs

SLOW_SECONDS = 2


def links_in(nodes):
    found = []
    for node in nodes:
        if not isinstance(node, str):
            found += ([node[2]] if node[0] == "a" else []) + links_in(node[1])

    return found


def test_markup_of_the_ai_stays_text_and_only_web_links_are_links():
    assert markdown.nodes("<img src=x onerror=alert(1)>") == [["p", ["<img src=x onerror=alert(1)>"]]]

    links = "[a](https://example.com) [b](javascript:alert(1)) [c](file:///etc/passwd) [d](data:text/html,x)"

    assert links_in(markdown.nodes(links)) == ["https://example.com"]


@pytest.mark.parametrize("text", ["# a" + " " * 3000 + "b", "**a " * 20_000, "`" * 20_000, "a " + "`" * 9_000,
                                  "**a " * 2_400])
def test_strange_text_cant_hold_up_the_app(text):
    started = time.monotonic()

    markdown.nodes(text)

    assert time.monotonic() - started < SLOW_SECONDS


def test_an_added_line_cant_look_unchanged():
    lines = diffs.lines_of("@@ -0,0 +1 @@\n+safe\u2028 evil()")

    assert [(line.kind, line.code) for line in lines] == [(diffs.ADDED, "safe\u2028 evil()")]


def test_after_a_crash_nothing_runs_and_the_next_event_is_kept(app, project_folder):
    proposed, _ = app.projects.find_folder(str(project_folder))
    task = new_task(app, "Fix it", [app.projects.trust(proposed.id)])
    with open(paths.task_folder(task.id) / EVENTS_FILE_NAME, "a", encoding="utf-8") as events_file:
        events_file.write('{"kind": "background", "items": [{"id": "1", "title": "npm run dev"}]}\n{"kind": "te')

    ChatLogs().of(task.id).add({"kind": "message", "text": "Hello"})

    chat = ChatLogs().of(task.id)
    assert chat.latest(1)[0][0]["text"] == "Hello" and not chat.background


def test_an_open_chat_gets_only_what_changed(app, project_folder):
    proposed, _ = app.projects.find_folder(str(project_folder))
    task = new_task(app, "Fix it", [app.projects.trust(proposed.id)])
    chat = app.chats.of(task.id)
    chat.add({"kind": "text", "text": "One"})
    asked = {"task": task.id, "opened": [], "start": app.start_id, "revision": 0, "first": 0}
    before = task_pages.changes(app, asked)
    chat.add({"kind": "text", "text": "Two"})

    after = task_pages.changes(app, {**asked, "revision": before["revision"]})
    after_restart = task_pages.changes(app, {**asked, "revision": before["revision"], "start": "earlier"})

    assert len(after["items"]) == 1
    assert len(after_restart["items"]) == len(before["items"]) + 1
    with pytest.raises(ApiError):
        task_pages.changes(app, {**asked, "opened": ["x"]})
