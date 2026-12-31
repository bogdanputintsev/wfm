"""Where wfm's files are: the ones it ships with, and the user's own in `~/.wfm` or the folder WFM_HOME names."""

from __future__ import annotations

import os
from pathlib import Path

HOME_VARIABLE = "WFM_HOME"
DEFAULT_HOME_NAME = ".wfm"
BUILTIN_PACKAGE_FOLDER = Path(__file__).resolve().parents[1] / "builtin" / "extensions" / "wfm"
PAGE_RUNTIME_FOLDER = Path(__file__).resolve().parent / "page"


def app_home() -> Path:
    custom_home = os.environ.get(HOME_VARIABLE)
    if custom_home:
        return Path(custom_home).absolute()

    return Path.home() / DEFAULT_HOME_NAME


def config_folder() -> Path:
    """The user layer: settings, workflows, actions and extensions for all projects."""
    return app_home() / "config"


def data_folder() -> Path:
    """Projects, tasks and the app's own saved data."""
    return app_home() / "data"


def logs_folder() -> Path:
    return app_home() / "logs"


def run_folder() -> Path:
    """Which port and process the running app uses."""
    return app_home() / "run"


def user_settings_file() -> Path:
    return config_folder() / "settings.json"
