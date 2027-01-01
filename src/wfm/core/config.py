"""Settings in layers: built-in, then the user's for all projects, then the user's own for one project (local).

A later layer wins key by key. Files are read on every call, so a change by hand is used for the next page.
A setting a file gets wrong is left out and reported (the health box shows it), never used and never hidden.
"""

from __future__ import annotations

import json
import logging
import re
import threading
from dataclasses import dataclass
from pathlib import Path

from wfm.core import events, paths, storage, texts
from wfm.core.ai import FOLLOW_AI
from wfm.core.connectors import AIS, HOST_NAMES, NO_HOST

log = logging.getLogger(__name__)

NOTE_PREFIX = "_"
LOWEST_PORT = 1
HIGHEST_PORT = 65535
THEMES = ("dark", "light", "system")
HOSTS = (*HOST_NAMES, NO_HOST)

NO_NOTIFICATIONS = "none"
NOTICE_SETTINGS = {events.ASKS: "notifyAsks", events.FINISHED: "notifyFinished", events.FAILED: "notifyFailed",
                   events.PAUSED: "notifyFailed"}
"""The setting that turns each kind of browser notification on or off."""
NOTICE_KEYS = tuple(dict.fromkeys(NOTICE_SETTINGS.values()))
ON_KEY = "on"
PERMISSIONS_KEY = "permissions"
AI_NAME_KEYS = ("model", "effort")
"""A model or an effort as the AI names it; without one the AI uses its own default."""
AI_KEYS = (ON_KEY, PERMISSIONS_KEY, *AI_NAME_KEYS)
"""What can be set for each AI, for example "<ai>.model"."""
AI_OWN_NAME = re.compile(r"[A-Za-z0-9][A-Za-z0-9._:/\[\]-]{0,99}")
"""It goes on the AI's command line, so it can't begin like an option."""

GENERAL_KEYS = ("port", "theme", "language", "aiLanguage", "ai", *NOTICE_KEYS)
PROJECT_KEYS = ("ai", "host", "notifications")
"""What a project's local layer may set: "ai" may differ from all projects, "host" exists only per project, and
"notifications" turns them all off."""


class SettingsError(Exception):
    """A settings file wfm cannot use or change; the message says what to fix."""

    def __init__(self, settings_file: Path, message: str):
        super().__init__(message)
        self.file = settings_file


@dataclass(frozen=True)
class FileProblem:
    """A settings file that is broken (setting is None) or holds a setting wfm can't use; allowed says what fits."""

    file: Path
    setting: str | None
    allowed: str


def user_keys() -> tuple[str, ...]:
    """What the user layer may set."""
    return (*GENERAL_KEYS, *(f"{ai}.{name}" for ai in AIS for name in AI_KEYS))


def ai_of_key(key: str) -> tuple[str | None, str]:
    """The AI and the name of a setting of one AI ("<ai>.model"); None for any other setting."""
    ai, _, name = key.rpartition(".")

    return (ai, name) if ai in AIS and name in AI_KEYS else (None, key)


def is_ai_name_key(key: str) -> bool:
    ai, name = ai_of_key(key)

    return ai is not None and name in AI_NAME_KEYS


def _is_on_off_key(key: str) -> bool:
    ai, name = ai_of_key(key)

    return key in NOTICE_KEYS or ai is not None and name == ON_KEY


def _allowed_values(key: str) -> tuple | None:
    ai, name = ai_of_key(key)
    if ai and name == PERMISSIONS_KEY:
        return AIS[ai].permissions
    if key == "theme":
        return THEMES
    if key in ("language", "aiLanguage"):
        return tuple(texts.available_languages())
    if key == "ai":
        return tuple(AIS)
    if key == "host":
        return HOSTS
    if key == "notifications":
        return (NO_NOTIFICATIONS,)

    return None


def is_ai_own_name(value) -> bool:
    return isinstance(value, str) and AI_OWN_NAME.fullmatch(value) is not None


def allowed_text(key: str) -> str:
    """What a setting allows, for a problem line: "dark, light, system" or "1-65535"."""
    if key == "port":
        return f"{LOWEST_PORT}-{HIGHEST_PORT}"
    if _is_on_off_key(key):
        return "true, false"
    if is_ai_name_key(key):
        return "a name the AI knows"

    return ", ".join(_allowed_values(key) or ())


def is_allowed(key: str, value) -> bool:
    if key == "port":
        is_number = isinstance(value, int) and not isinstance(value, bool)
        return is_number and LOWEST_PORT <= value <= HIGHEST_PORT
    if _is_on_off_key(key):
        return isinstance(value, bool)
    if is_ai_name_key(key):
        return is_ai_own_name(value)

    allowed = _allowed_values(key)

    return allowed is not None and value in allowed


def _read_file(settings_file: Path) -> dict:
    """The file's JSON object, {} when there is no file. Raises SettingsError when it can't be read."""
    try:
        data = storage.read_json(settings_file)
    except FileNotFoundError:
        return {}
    except (OSError, UnicodeDecodeError, json.JSONDecodeError) as error:
        raise SettingsError(settings_file, f"{settings_file} can't be read: {error}") from None

    if not isinstance(data, dict):
        raise SettingsError(settings_file, f"{settings_file} must hold a JSON object.")

    return data


def _read_layer(settings_file: Path, keys: tuple[str, ...]) -> tuple[dict, list[FileProblem]]:
    """The layer's usable settings, and what is wrong in its file."""
    try:
        data = _read_file(settings_file)
    except SettingsError as error:
        log.warning("%s; wfm ignores the whole file", error)
        return {}, [FileProblem(settings_file, None, str(error))]

    settings, problems = {}, []
    for key, value in data.items():
        if key.startswith(NOTE_PREFIX):
            continue
        if key not in keys:
            problems.append(FileProblem(settings_file, key, ", ".join(keys)))
        elif not is_allowed(key, value):
            problems.append(FileProblem(settings_file, key, allowed_text(key)))
        else:
            settings[key] = value

    for problem in problems:
        log.warning('"%s" in %s is not used: it must be one of %s', problem.setting, settings_file, problem.allowed)

    return settings, problems


class Config:
    """Reads and changes the settings of every layer."""

    def __init__(self, builtin_file: Path | None = None):
        self._builtin_file = builtin_file or paths.builtin_settings_file()
        self._lock = threading.Lock()
        builtin, problems = _read_layer(self._builtin_file, user_keys())
        if problems:
            raise SettingsError(self._builtin_file, f"wfm's own {self._builtin_file} is broken: {problems}")
        self._builtin = builtin

    def _builtin_value(self, key: str):
        """An AI needs no defaults in wfm's file: only the default AI is on, and each one follows its own permissions."""
        ai, name = ai_of_key(key)
        default_of_ais = {ON_KEY: ai == self._builtin.get("ai"), PERMISSIONS_KEY: FOLLOW_AI} if ai else {}

        return self._builtin.get(key, default_of_ais.get(name))

    def user_value(self, key: str):
        """The value for all projects: the user's own, or else the built-in one."""
        user, _ = _read_layer(paths.user_settings_file(), user_keys())

        return user[key] if key in user else self._builtin_value(key)

    def local_value(self, project_id: str, key: str):
        """What the project's own layer says, None when it says nothing."""
        local, _ = _read_layer(paths.local_settings_file(project_id), PROJECT_KEYS)

        return local.get(key)

    def value(self, key: str, project_id: str | None = None):
        """The setting as it applies: the project's own value when it has one, or else the value for all projects."""
        if project_id:
            local = self.local_value(project_id, key)
            if local is not None:
                return local

        return self.user_value(key)

    def ai_for(self, project_id: str) -> str:
        """The project's AI; when the user turned that one off, the default one."""
        wanted = self.value("ai", project_id)

        return wanted if wanted in self.ais_on() else self.user_value("ai")

    def ais_on(self) -> list[str]:
        """The AIs the user works with, the default one first; it is always on."""
        default = self.user_value("ai")

        return [default, *(ai for ai in AIS if ai != default and self.user_value(f"{ai}.on"))]

    def port(self) -> int:
        """The port, strict: a broken user file or a wrong port stops wfm with the reason, never a quiet default."""
        settings_file = paths.user_settings_file()
        user = _read_file(settings_file)
        port = user.get("port", self._builtin["port"])
        if not is_allowed("port", port):
            raise SettingsError(settings_file, f'"port" in {settings_file} must be a number: {allowed_text("port")}.')

        return port

    def problems(self, project_ids: list[str]) -> list[FileProblem]:
        """What is wrong in the user's settings file and in the projects' own ones."""
        _, problems = _read_layer(paths.user_settings_file(), user_keys())
        for project_id in project_ids:
            problems += _read_layer(paths.local_settings_file(project_id), PROJECT_KEYS)[1]

        return problems

    def set_user(self, key: str, value) -> None:
        self._change(paths.user_settings_file(), user_keys(), key, value)

    def set_local(self, project_id: str, key: str, value) -> None:
        """Saves the project's own value; None removes it, so the value for all projects applies again."""
        self._change(paths.local_settings_file(project_id), PROJECT_KEYS, key, value)

    def _change(self, settings_file: Path, keys: tuple[str, ...], key: str, value) -> None:
        if key not in keys or (value is not None and not is_allowed(key, value)):
            raise ValueError(f"{key}={value!r} can't be saved in {settings_file}")

        with self._lock:
            data = _read_file(settings_file)
            if value is None:
                data.pop(key, None)
            else:
                data[key] = value
            storage.write_json_atomic(settings_file, data)

        log.info("Saved %s=%r in %s", key, value, settings_file)
