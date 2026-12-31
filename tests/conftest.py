"""Shared test helpers: a private wfm home folder and a running app on a free port."""

from __future__ import annotations

import http.client
import json
import threading
import urllib.parse
from dataclasses import dataclass
from pathlib import Path

import pytest

from wfm.core.app import App
from wfm.core.server import BIND_HOST, COMMAND_KEY_HEADER, COMMAND_OPEN_PATH

SERVER_STOP_SECONDS = 5


@pytest.fixture
def app_home(tmp_path, monkeypatch) -> Path:
    """Every test gets its own ~/.wfm, so nothing touches the real one."""
    home = tmp_path / "wfm-home"
    monkeypatch.setenv("WFM_HOME", str(home))

    return home


@pytest.fixture
def running_app(app_home):
    app = App(port=0)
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
