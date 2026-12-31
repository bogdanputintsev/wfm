"""Settings in layers: the file formats and the rules that decide which value applies."""

from __future__ import annotations

import json

import pytest

from wfm.core import paths
from wfm.core.config import Config, SettingsError


def write(path, data) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(data if isinstance(data, str) else json.dumps(data), encoding="utf-8")


def test_a_later_layer_wins_key_by_key(app_home):
    write(paths.user_settings_file(), {"theme": "light", "_about": "a note"})
    write(paths.local_settings_file("game-1"), {"ai": "codex"})
    config = Config()

    assert config.value("theme", "game-1") == "light"
    assert config.value("language", "game-1") == "en"
    assert config.value("ai", "game-1") == "codex"
    assert config.value("ai", "other-2") == "claude"


def test_a_value_wfm_cant_use_is_left_out_and_reported(app_home):
    write(paths.user_settings_file(), {"theme": "purple", "language": "en", "colour": "red"})
    config = Config()

    assert config.value("theme") == "dark"
    assert {problem.setting for problem in config.problems([])} == {"theme", "colour"}


def test_a_project_cant_change_what_is_for_all_projects(app_home):
    write(paths.local_settings_file("game-1"), {"theme": "light"})
    config = Config()

    assert config.value("theme", "game-1") == "dark"
    assert [problem.setting for problem in config.problems(["game-1"])] == ["theme"]


def test_same_as_all_projects_removes_the_projects_own_value(app_home):
    config = Config()
    config.set_local("game-1", "ai", "codex")

    config.set_local("game-1", "ai", None)

    assert config.local_value("game-1", "ai") is None
    assert json.loads(paths.local_settings_file("game-1").read_text(encoding="utf-8")) == {}


def test_a_broken_settings_file_is_never_overwritten(app_home):
    write(paths.user_settings_file(), "{ not json")
    config = Config()

    with pytest.raises(SettingsError):
        config.set_user("theme", "light")

    assert paths.user_settings_file().read_text(encoding="utf-8") == "{ not json"
    assert config.value("theme") == "dark"
    assert [problem.setting for problem in config.problems([])] == [None]


def test_a_file_saved_by_windows_powershell_works(app_home):
    paths.user_settings_file().parent.mkdir(parents=True)
    paths.user_settings_file().write_text('{"theme": "light"}', encoding="utf-8-sig")

    assert Config().value("theme") == "light"


def test_a_wrong_port_stops_wfm_instead_of_using_another(app_home):
    write(paths.user_settings_file(), {"port": "7300"})

    with pytest.raises(SettingsError):
        Config().port()
