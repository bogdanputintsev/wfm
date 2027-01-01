"""Which page each address shows, and the actions the pages can send."""

from __future__ import annotations

import logging
from dataclasses import dataclass
from http import HTTPStatus
from typing import TYPE_CHECKING, Callable

from wfm.core import chat_controls, chat_page, events, settings_pages, setup, shell, task_pages, urls
from wfm.core.api import ApiError, text_value, trusted_project
from wfm.core.health_parts import CHECK_AGAIN_ACTION
from wfm.core.home import ADD_PROJECT_ACTION, START_ACTION, home_page, start_task
from wfm.core.projects import Project
from wfm.core.texts import text

if TYPE_CHECKING:
    from wfm.core.app import App

log = logging.getLogger(__name__)


@dataclass(frozen=True)
class Page:
    status: int
    data: dict
    title: str


def page(app: App, path: str) -> Page:
    if path == urls.HOME:
        return Page(HTTPStatus.OK, home_page(app, app.health.known(), task_pages.side_list(app)), text("page.title"))

    if path.startswith(urls.HOME_OF_PREFIX):
        project = app.projects.find(path[len(urls.HOME_OF_PREFIX):])
        if project:
            home_data = home_page(app, app.health.known(), task_pages.side_list(app), project)
            return Page(HTTPStatus.OK, home_data, text("page.title"))

    if path == urls.CLOSED_TASKS:
        return Page(HTTPStatus.OK, task_pages.closed_page(app), text("page.title"))

    if path.startswith(urls.TASKS_PREFIX):
        task = app.tasks.find(path[len(urls.TASKS_PREFIX):])
        if task:
            return Page(HTTPStatus.OK, task_pages.task_page(app, task), text("page.taskTitle", task=task.title))

    if f"{path}/".startswith(urls.SETTINGS):
        settings = settings_pages.settings_page(app, path)
        if settings:
            return Page(HTTPStatus.OK, settings, text("page.settingsTitle"))

    if path.startswith(urls.SETUP_PREFIX):
        project_id, _, page_text = path[len(urls.SETUP_PREFIX):].partition("/")
        page_number = next((number for number in setup.PAGES if str(number) == page_text), None)
        setup_page = setup.setup_page(app, project_id, page_number) if page_number else None
        if setup_page:
            return Page(HTTPStatus.OK, setup_page, text("page.setupTitle"))

    return Page(HTTPStatus.NOT_FOUND, shell.message_page(shell.NOT_FOUND), text("page.title"))


def _find_folder(app: App, path_text: str) -> tuple[Project, bool]:
    try:
        return app.projects.find_folder(path_text)
    except NotADirectoryError:
        raise ApiError(HTTPStatus.BAD_REQUEST, text("projects.notAFolder", path=path_text)) from None


def open_folder(app: App, path_text: str) -> tuple[str, str]:
    """What `wfm` in a folder does: the project's name, and the page to open (Home with a project the
    user has, the trust question for a new folder). Raises ApiError when the path is not a folder."""
    project, is_trusted = _find_folder(app, path_text)

    return project.name, urls.home_of(project.id) if is_trusted else urls.setup(project.id, setup.TRUST_PAGE)


def _add_project(app: App, data: dict) -> dict:
    path_text = text_value(data, "path").strip()
    if not path_text:
        raise ApiError(HTTPStatus.BAD_REQUEST, text("projects.pathMissing"))
    project, is_trusted = _find_folder(app, path_text)
    if is_trusted:
        raise ApiError(HTTPStatus.CONFLICT, text("projects.alreadyAdded", project=project.name))

    return {"go": urls.setup(project.id, setup.TRUST_PAGE)}


def _stop_app(app: App, data: dict) -> dict:
    log.info("Stop wfm was pressed on the page")
    app.events.publish(events.APP_STOPPED)
    app.server.stop_soon()

    return {"page": shell.message_page(shell.STOPPED), "title": text("page.stoppedTitle")}


def _check_again(app: App, data: dict) -> dict:
    """Without a project it is for Home, which shows only what is known: so this waits for the new answers."""
    project = trusted_project(app, data) if "project" in data else None
    app.health.recheck(project)
    if not project:
        app.health.report()

    return {"reload": True}


ACTIONS: dict[str, Callable[[App, dict], dict]] = {
    shell.STOP_APP_ACTION: _stop_app,
    ADD_PROJECT_ACTION: _add_project,
    START_ACTION: start_task,
    CHECK_AGAIN_ACTION: _check_again,
    settings_pages.SET_ACTION: settings_pages.set_setting,
    settings_pages.REMOVE_PROJECT_ACTION: settings_pages.remove_project,
    settings_pages.CREATE_REPOSITORY_ACTION: settings_pages.create_repository,
    setup.TRUST_ACTION: setup.trust,
    setup.NOT_NOW_ACTION: setup.not_now,
    setup.CHOOSE_ACTION: setup.choose,
    setup.CONTINUE_ACTION: setup.go_on,
    chat_page.ANSWER_ACTION: task_pages.answer_question,
    chat_page.SAY_ACTION: task_pages.say,
    chat_page.STOP_BACKGROUND_ACTION: task_pages.stop_background,
    chat_controls.SET_PROJECT_ACTION: chat_controls.set_project,
    chat_controls.SET_AI_ACTION: chat_controls.set_ai,
    chat_controls.SET_EFFORT_ACTION: chat_controls.set_effort,
    chat_controls.SET_MODE_ACTION: chat_controls.set_mode,
    chat_controls.CONTINUE_WITH_ACTION: chat_controls.continue_with,
    task_pages.CONTINUE_ACTION: task_pages.continue_task,
    chat_page.STOP_ACTION: task_pages.stop_task,
    task_pages.CLOSE_ACTION: task_pages.close_task,
    task_pages.DELETE_ACTION: task_pages.delete_task,
    task_pages.DELETE_CLOSED_ACTION: task_pages.delete_closed_tasks,
}
