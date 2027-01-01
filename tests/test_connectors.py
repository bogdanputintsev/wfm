"""An AI is only its connector's folder: a new one works without a change in the common code, which names none."""

from __future__ import annotations

import re
import time
from pathlib import Path

import pytest

import wfm
import wfm.connectors.ai
from wfm.connectors.ai.claude import adapter as claude
from wfm.core import agents, chat_controls, connectors, home, storage, suggestions, task_pages, tasks
from wfm.core.agents import AgentRunner
from wfm.core.ai import AiInfo
from wfm.core.ai_infos import AiInfos
from wfm.core.api import ApiError
from wfm.core.app import App
from wfm.core.chat_log import ChatLogs
from wfm.core.config import Config
from wfm.core.connectors import LOCALES_FOLDER_NAME
from wfm.core.texts import PLACEHOLDER

from test_agents import FAKE_AI, sys, wait_for

MADE_UP_AIS = Path(__file__).with_name("made_up_ais")
SOURCE_FOLDER = Path(wfm.__file__).parent
AIS_FOLDER = SOURCE_FOLDER / "connectors" / "ai"
TEXT_FILES = (".py", ".js", ".html", ".css", ".json")
DEFAULT_AI_LINE = '"ai": "claude",'


def test_the_common_code_names_no_ai():
    """Only the default AI in the built-in settings may: it is the user's choice, not a special case."""
    names = re.compile("|".join(connectors.AIS), re.IGNORECASE)
    named = []
    for file in SOURCE_FOLDER.rglob("*"):
        if file.suffix in TEXT_FILES and AIS_FOLDER not in file.parents:
            named += [f"{file.name}: {line.strip()}" for line in file.read_text(encoding="utf-8").splitlines()
                      if names.search(line)]

    assert named == [f"settings.json: {DEFAULT_AI_LINE}"]


@pytest.mark.parametrize("ai", connectors.AIS)
def test_a_connector_has_every_text_in_every_language(ai):
    folder = AIS_FOLDER / ai / LOCALES_FOLDER_NAME
    english, czech = storage.read_json(folder / "en.json"), storage.read_json(folder / "cs.json")

    assert set(english) == set(czech)
    assert all(set(PLACEHOLDER.findall(english[key])) == set(PLACEHOLDER.findall(czech[key])) for key in english)
    assert {f"permissions.{mode}" for mode in connectors.AIS[ai].permissions} <= set(english)


@pytest.fixture
def robot_app(app_home, no_programs, monkeypatch):
    monkeypatch.setattr(wfm.connectors.ai, "__path__", [*wfm.connectors.ai.__path__, str(MADE_UP_AIS)])
    monkeypatch.setitem(connectors.AIS, "robot", connectors.find_ais()["robot"])
    monkeypatch.setattr(claude, "CHAT_COMMAND", [sys.executable, FAKE_AI, "claude"])
    others_info = agents.ask_info
    robot_info = connectors.AIS["robot"].adapter(None).info
    monkeypatch.setattr(agents, "ask_info", lambda ai, folder: robot_info if ai == "robot" else others_info(ai, folder))
    chats, infos = ChatLogs(), AiInfos()
    app = App(0, AgentRunner(Config(), chats, infos), chats, infos)
    yield app
    app.tasks.interrupt_all()
    app.server.server_close()


def test_a_new_ai_needs_only_its_folder(robot_app, project_folder):
    app = robot_app
    project = app.projects.trust(app.projects.find_folder(str(project_folder))[0].id)
    app.config.set_user("robot.on", True)
    app.health.ai_info("robot")

    assert "Walks around" in repr(home.home_page(app, [], {}))
    home.start_task(app, {"text": "hello", "projects": project.id, "ai": "robot", "mode": "think"})
    task = wait_for(app.tasks, app.tasks.all()[0], tasks.ANSWERED)
    assert task.step.text == "think: hello"

    chat_controls.set_mode(app, {"task": task.id, "mode": "walk"})
    deadline = time.monotonic() + 10
    while app.tasks.find(task.id).choice.mode != "walk" and time.monotonic() < deadline:
        time.sleep(0.02)
    offered = suggestions.suggestions(app, {"kind": "commands", "query": "be", "task": task.id})
    assert [item["insert"] for item in offered["items"]] == ["/beep"]
    task_pages.say(app, {"task": task.id, "text": "/beep"})
    assert wait_for(app.tasks, task, tasks.ANSWERED).step.text == "Beep!"

    chat_controls.set_ai(app, {"task": task.id, "pick": "claude", "ends": []})
    task_pages.say(app, {"task": task.id, "text": "go on"})
    assert "think: hello" in wait_for(app.tasks, task, tasks.ANSWERED).step.text
    chat_controls.set_ai(app, {"task": task.id, "pick": "robot/tin", "ends": []})
    task_pages.say(app, {"task": task.id, "text": "back"})
    said = wait_for(app.tasks, task, tasks.ANSWERED).step.text
    repeated_by_the_other_ai = 1
    assert said.startswith("walk: ") and "User:\ngo on" in said
    assert said.count("User:\nhello") == repeated_by_the_other_ai
    assert "robot" in repr(task_pages.task_page(app, app.tasks.find(task.id)))


def test_a_chat_in_plan_mode_never_moves_to_an_ai_without_one(robot_app, project_folder, monkeypatch):
    app = robot_app
    project = app.projects.trust(app.projects.find_folder(str(project_folder))[0].id)
    app.config.set_user("robot.on", True)
    home.start_task(app, {"text": "hello", "projects": project.id, "ai": "claude", "mode": "plan"})
    task = wait_for(app.tasks, app.tasks.all()[0], tasks.ANSWERED)
    monkeypatch.setattr(app.health, "known_ai_info", lambda ai_name: AiInfo())

    with pytest.raises(ApiError):
        chat_controls.set_ai(app, {"task": task.id, "pick": "robot", "ends": []})
    assert app.tasks.find(task.id).choice.ai == "claude"


def test_an_ai_that_comes_back_works_in_the_mode_it_had(robot_app, project_folder):
    app = robot_app
    project = app.projects.trust(app.projects.find_folder(str(project_folder))[0].id)
    app.config.set_user("robot.on", True)
    home.start_task(app, {"text": "hello", "projects": project.id, "ai": "claude", "mode": "acceptEdits"})
    task = wait_for(app.tasks, app.tasks.all()[0], tasks.ANSWERED)

    for ai_name in ("robot", "claude"):
        chat_controls.set_ai(app, {"task": task.id, "pick": ai_name, "ends": []})

    assert app.tasks.find(task.id).choice.mode == "acceptEdits"
