"""Where wfm's files are: the ones it ships with, and the user's own in `~/.wfm` or the folder WFM_HOME names."""

from __future__ import annotations

import os
from pathlib import Path

HOME_VARIABLE = "WFM_HOME"
DEFAULT_HOME_NAME = ".wfm"
SETTINGS_FILE_NAME = "settings.json"
LOG_FILE_NAME = "app.log"
BUILTIN_FOLDER = Path(__file__).resolve().parents[1] / "builtin"
BUILTIN_PACKAGE_FOLDER = BUILTIN_FOLDER / "extensions" / "wfm"
PAGE_RUNTIME_FOLDER = Path(__file__).resolve().parent / "page"


def app_home() -> Path:
    custom_home = os.environ.get(HOME_VARIABLE)
    if custom_home:
        return Path(custom_home).expanduser().absolute()

    return Path.home() / DEFAULT_HOME_NAME


def config_folder() -> Path:
    """The user layer: settings, workflows, actions and extensions for all projects."""
    return app_home() / "config"


def data_folder() -> Path:
    """Projects, tasks and the app's own saved data."""
    return app_home() / "data"


def logs_folder() -> Path:
    return app_home() / "logs"


def log_file() -> Path:
    return logs_folder() / LOG_FILE_NAME


def run_folder() -> Path:
    """Which port and process the running app uses."""
    return app_home() / "run"


def builtin_settings_file() -> Path:
    return BUILTIN_FOLDER / SETTINGS_FILE_NAME


def user_settings_file() -> Path:
    return config_folder() / SETTINGS_FILE_NAME


def projects_file() -> Path:
    return data_folder() / "projects.json"


def tasks_folder() -> Path:
    return data_folder() / "tasks"


def task_folder(task_id: str) -> Path:
    return tasks_folder() / task_id


def worktrees_folder() -> Path:
    """The worktrees wfm makes itself. A short path: a project's own paths come on top of it."""
    return app_home() / "wt"


def local_layer_folder(project_id: str) -> Path:
    """The local layer: the user's own settings for one project."""
    return data_folder() / "projects" / project_id


def local_settings_file(project_id: str) -> Path:
    return local_layer_folder(project_id) / SETTINGS_FILE_NAME
