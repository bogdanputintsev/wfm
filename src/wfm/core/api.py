"""What every page action shares: the refused-call error and reading the action's data safely."""

from __future__ import annotations

import logging
from http import HTTPStatus
from typing import TYPE_CHECKING, Callable

from wfm.core.config import SettingsError
from wfm.core.projects import Project
from wfm.core.texts import text

if TYPE_CHECKING:
    from wfm.core.app import App


log = logging.getLogger(__name__)


class ApiError(Exception):
    """A refused call; the message is a sentence for the user. is_about_text: it is about what they wrote in the
    message box, so it shows there."""

    def __init__(self, status: int, message: str, is_about_text: bool = False):
        super().__init__(message)
        self.status = status
        self.is_about_text = is_about_text


def text_value(data: dict, name: str) -> str:
    """A text the page sent; refuses a missing or wrong value."""
    value = data.get(name)
    if not isinstance(value, str):
        raise ApiError(HTTPStatus.BAD_REQUEST, text("error.brokenRequest"))

    return value


def save_settings(save: Callable[[], None]) -> None:
    """Runs a save of settings; when it fails, the page says why."""
    try:
        save()
    except SettingsError as error:
        raise ApiError(HTTPStatus.CONFLICT, text("settings.fileBroken", file=str(error.file))) from None
    except OSError as error:
        log.error("The settings couldn't be saved: %s", error)
        raise ApiError(HTTPStatus.CONFLICT, text("settings.notSaved")) from None


def saved_task_change(change: Callable[[], bool | None]) -> dict:
    """Runs what a button of a task asked for; the page then asks for its live parts, which show the result."""
    try:
        worked = change()
    except OSError as error:
        log.error("A task couldn't be changed: %s", error)
        raise ApiError(HTTPStatus.CONFLICT, text("task.notSaved")) from None
    if worked is False:
        raise ApiError(HTTPStatus.CONFLICT, text("task.changedMeanwhile"))

    return {}


def list_not_saved(error: OSError) -> ApiError:
    log.error("The project list couldn't be saved: %s", error)

    return ApiError(HTTPStatus.CONFLICT, text("projects.notSaved"))


def trusted_project(app: App, data: dict) -> Project:
    """The trusted project the action is about; refuses any other id."""
    project = app.projects.find(text_value(data, "project"))
    if not project:
        raise ApiError(HTTPStatus.NOT_FOUND, text("error.noProject"))

    return project
