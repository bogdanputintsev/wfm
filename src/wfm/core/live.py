"""Live pages: the stream of events the browser listens to, and the parts of an open page as they are now.

An event only says that something changed. The page then asks for its live parts and redraws those that differ.
"""

from __future__ import annotations

import json
from http import HTTPStatus
from typing import TYPE_CHECKING, Iterator

from wfm import __version__
from wfm.core import home, shell, task_pages, texts, urls
from wfm.core.api import ApiError, text_value
from wfm.core.config import NOTICE_SETTINGS, NO_NOTIFICATIONS
from wfm.core.events import Event, Notice
from wfm.core.texts import text

if TYPE_CHECKING:
    from wfm.core.app import App

HEARTBEAT_SECONDS = 15
HELLO = "hello"
ALIVE = "alive"


def page_parts(app: App, data: dict) -> dict:
    """The live parts of the page at "path". "looking": the user has this tab in front, so an answer there is seen.
    A page of a deleted task leads Home, and so does Home with a project that was removed."""
    path = text_value(data, "path")
    running_count = sum(1 for task in app.tasks.all() if task.is_active or app.chats.has_background(task.id))
    live_parts = {shell.STOP_ICON_PART: shell.stop_button(running_count=running_count),
                  shell.STOP_BUTTON_PART: shell.stop_button(icon_only=False, running_count=running_count)}
    if path == urls.HOME:
        live_parts |= task_pages.side_list_part(app) | home.live_parts(app, app.health.known())
    elif path.startswith(urls.HOME_OF_PREFIX):
        project = app.projects.find(path[len(urls.HOME_OF_PREFIX):])
        if not project:
            return {"go": urls.HOME}
        live_parts |= task_pages.side_list_part(app) | home.live_parts(app, app.health.known(), project)
    elif path == urls.CLOSED_TASKS:
        live_parts |= task_pages.side_list_part(app) | task_pages.closed_part(app)
    elif path.startswith(urls.TASKS_PREFIX):
        task_id = path[len(urls.TASKS_PREFIX):]
        if data.get("looking") is True:
            app.tasks.mark_seen(task_id)
        task = app.tasks.find(task_id)
        if not task:
            return {"go": urls.HOME}
        live_parts |= task_pages.task_parts(app, task)

    return {"parts": live_parts}


def _notice(app: App, notice: Notice) -> dict | None:
    """The browser notification in the user's language; None when the user turned this kind or the project off."""
    task = app.tasks.find(notice.task_id)
    if not task or not app.config.user_value(NOTICE_SETTINGS[notice.kind]):
        return None
    if task.projects and app.config.local_value(task.projects[0].id, "notifications") == NO_NOTIFICATIONS:
        return None

    return {"task": task.id, "title": task.title, "text": text(f"notice.{notice.kind}"), "url": urls.task(task.id)}


def _line(message: dict) -> bytes:
    return json.dumps(message, ensure_ascii=False).encode("utf-8") + b"\n"


def _event_line(app: App, event: Event) -> bytes:
    return _line({"kind": event.kind, "number": event.number,
                  "notice": _notice(app, event.notice) if event.notice else None, "task": event.task_id})


def event_lines(app: App, data: dict) -> Iterator[bytes]:
    """Events as lines of JSON: a hello, then every event after the last one the browser saw ("start" and "after"),
    as they happen until wfm stops. "once": only what is there now, for a browser that asks every second."""
    after = data.get("after")
    if after is not None and (not isinstance(after, int) or isinstance(after, bool)):
        raise ApiError(HTTPStatus.BAD_REQUEST, text("error.brokenRequest"))
    is_once = data.get("once") is True
    is_same_start = after is not None and data.get("start") == app.start_id
    number = after if is_same_start else app.events.last_number

    return _event_lines(app, number, is_once)


def _event_lines(app: App, number: int, is_once: bool) -> Iterator[bytes]:
    yield _line({"kind": HELLO, "start": app.start_id, "version": __version__, "number": number})
    while True:
        new_events = app.events.after(number, 0 if is_once else HEARTBEAT_SECONDS)
        texts.use_language(app.config.user_value("language"))
        for event in new_events:
            yield _event_line(app, event)
            number = event.number
        if is_once or app.events.is_closed:
            return
        if not new_events:
            yield _line({"kind": ALIVE})
