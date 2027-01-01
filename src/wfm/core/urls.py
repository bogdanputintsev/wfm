"""The addresses of the app's pages."""

from __future__ import annotations

HOME = "/"
HOME_OF_PREFIX = "/home/"
SETTINGS = "/settings/"
SETUP_PREFIX = "/setup/"
PROJECTS_GROUP = "projects"
TASKS_PREFIX = "/tasks/"
CLOSED_TASKS = "/tasks/closed"


def home_of(project_id: str) -> str:
    """Home with this project picked."""
    return f"{HOME_OF_PREFIX}{project_id}"


def task(task_id: str) -> str:
    return f"{TASKS_PREFIX}{task_id}"


def setup(project_id: str, page: int) -> str:
    return f"{SETUP_PREFIX}{project_id}/{page}"


def settings_group(group: str) -> str:
    return f"{SETTINGS}{group}"


def project_settings(project_id: str, group: str) -> str:
    return f"{SETTINGS}{PROJECTS_GROUP}/{project_id}/{group}"
