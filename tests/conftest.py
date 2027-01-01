"""Shared test helpers: a private wfm home folder and a running app on a free port."""

from __future__ import annotations

import http.client
import json
import threading
import urllib.parse
from dataclasses import dataclass
from pathlib import Path

import pytest

from wfm.core import agents, processes
from wfm.core.ai import AiInfo, Command, Mode, Model
from wfm.core.app import App
from wfm.core.server import API_ACTION_PATH, BIND_HOST, COMMAND_KEY_HEADER, COMMAND_OPEN_PATH
from wfm.core.tasks import AiChoice

SERVER_STOP_SECONDS = 5


class SilentRunner:
    """Stands in for the AI: starts everything and says nothing; the test reports through the runs it kept."""

    def __init__(self):
        self.runs = []
        self.stopped = []
        self.answers = []
        self.said = []
        self.models = []
        self.modes = []

    def start(self, task, run):
        self.runs.append(run)

    def resume(self, task, run, text):
        self.runs.append(run)
        self.said.append(text)

    def say(self, task, run, text):
        self.said.append(text)
        run.works()

        return True

    def interrupt(self, task, run):
        return False

    def stop_background(self, task, run, item_id):
        return True

    def set_model(self, task, run, model, effort):
        self.models.append((model, effort))

        return True

    def set_mode(self, task, run, mode):
        self.modes.append(mode)
        run.has_mode(mode)

        return True

    def stop(self, task, run):
        self.stopped.append(task.id)

    def stop_all(self):
        pass

    def answer(self, task, run, question_id, answer):
        self.answers.append((question_id, answer))
        run.works()

        return True


def new_task(app: App, title: str, projects: list):
    return app.tasks.create(title, projects, AiChoice("claude"), title)


@pytest.fixture
def app_home(tmp_path, monkeypatch) -> Path:
    """Every test gets its own ~/.wfm, so nothing touches the real one."""
    home = tmp_path / "wfm-home"
    monkeypatch.setenv("WFM_HOME", str(home))

    return home


@pytest.fixture
def no_programs(monkeypatch):
    """Every outside program is installed but answers nothing, so no test depends on this computer's git or logins."""
    monkeypatch.setattr(processes, "run", lambda *arguments, **options: None)
    monkeypatch.setattr(processes, "is_installed", lambda program: True)
    info = AiInfo((Model("big", "Big", efforts=("low", "high")), Model("small", "Small")), ("high",),
                  commands=(Command("/compact", "Compact"), Command("/tools:deploy", "Ship it", "tools")),
                  modes=(Mode("normal", "Normal"), Mode("plan", "Plan", is_plan=True)), default_mode="normal")
    monkeypatch.setattr(agents, "ask_info", lambda ai, folder: info)


@pytest.fixture
def runner():
    return SilentRunner()


@pytest.fixture
def app(app_home, no_programs, runner):
    """An app that isn't serving."""
    app = App(port=0, runner=runner)
    yield app
    app.server.server_close()


@pytest.fixture
def running_app(app_home, no_programs, runner):
    app = App(port=0, runner=runner)
    thread = threading.Thread(target=app.serve, daemon=True)
    thread.start()
    yield app
    app.server.shutdown()
    thread.join(SERVER_STOP_SECONDS)


@pytest.fixture
def project_folder(tmp_path) -> Path:
    folder = tmp_path / "MyGame"
    folder.mkdir()

    return folder


@dataclass
class Response:
    status: int
    headers: http.client.HTTPMessage
    body: bytes

    def json(self):
        return json.loads(self.body)

    @property
    def text(self) -> str:
        return self.body.decode("utf-8")


def request(app: App, method: str, path: str, headers: dict | None = None, body: dict | None = None) -> Response:
    connection = http.client.HTTPConnection(BIND_HOST, app.server.server_port, timeout=5)
    payload = json.dumps(body).encode("utf-8") if body is not None else None
    try:
        connection.request(method, path, body=payload, headers=headers or {})
        response = connection.getresponse()
        return Response(response.status, response.headers, response.read())
    finally:
        connection.close()


def open_link(app: App, folder: Path) -> str:
    """What the `wfm` command does: asks the app for a one-time login link to the folder's project."""
    answer = request(app, "POST", COMMAND_OPEN_PATH, {COMMAND_KEY_HEADER: app.command_key}, {"folder": str(folder)})
    assert answer.status == 200, answer.text

    return answer.json()["url"]


def path_of(url: str) -> str:
    parts = urllib.parse.urlsplit(url)

    return f"{parts.path}?{parts.query}" if parts.query else parts.path


def log_in(app: App, folder: Path) -> str:
    """Opens the folder's login link like a browser and returns the Cookie header the browser would send."""
    answer = request(app, "GET", path_of(open_link(app, folder)))
    assert answer.status == 303, answer.text
    cookie = answer.headers["Set-Cookie"].split(";")[0]

    return cookie


def origin_of(app: App) -> str:
    return f"http://127.0.0.1:{app.server.server_port}"


def send_action(app: App, cookie: str, name: str, data: dict) -> Response:
    """What a button on the page sends."""
    headers = {"Cookie": cookie, "Origin": origin_of(app)}

    return request(app, "POST", API_ACTION_PATH, headers, {"name": name, "data": data})
