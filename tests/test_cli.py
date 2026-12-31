"""The `wfm` command: a port held by another program, and the whole way from `wfm` to a logged-in page."""

from __future__ import annotations

import json
import os
import signal
import socket
import subprocess
import sys
import time

import pytest

from wfm.core import cli, paths, run_file
from wfm.core.app import App
from wfm.core.server import BIND_HOST

STOP_WAIT_SECONDS = 10
HEALTH_CHECK_WAIT_SECONDS = 25
CONSOLE_WINDOW_HANDLE_PROBE = "import ctypes; print(ctypes.windll.kernel32.GetConsoleWindow())"


@pytest.fixture
def foreign_port():
    """A port another program listens on."""
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as other_program:
        other_program.bind((BIND_HOST, 0))
        other_program.listen()
        yield other_program.getsockname()[1]


def use_port(port: int) -> None:
    settings_file = paths.user_settings_file()
    settings_file.parent.mkdir(parents=True, exist_ok=True)
    settings_file.write_text(json.dumps({"port": port}), encoding="utf-8")


def free_port() -> int:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as probe:
        probe.bind((BIND_HOST, 0))
        return probe.getsockname()[1]


def test_the_app_never_shares_a_port_with_another_program(app_home, foreign_port):
    with pytest.raises(OSError):
        App(foreign_port)


def test_wfm_says_which_port_is_taken_and_where_to_change_it(app_home, project_folder, foreign_port, capsys,
                                                             monkeypatch):
    use_port(foreign_port)
    monkeypatch.chdir(project_folder)

    exit_code = cli.main([])

    assert exit_code == cli.EXIT_PORT_BUSY
    message = capsys.readouterr().err
    assert f"Port {foreign_port} is used by another program" in message
    assert str(paths.user_settings_file()) in message


@pytest.mark.slow
def test_wfm_starts_the_app_in_the_background_and_opens_a_login_link(app_home, project_folder, monkeypatch):
    """Also when the project holds a package named like the app: project code must never run inside wfm.
    The same for a program named like the AI, and WFM_HOME may be a relative path."""
    use_port(free_port())
    monkeypatch.delenv("NoDefaultCurrentDirectoryInExePath", raising=False)
    monkeypatch.setenv(paths.HOME_VARIABLE, os.path.relpath(app_home, project_folder))
    (project_folder / "claude.cmd").write_text("@echo ran > fake-program-ran", encoding="utf-8")
    (project_folder / "wfm").mkdir()
    (project_folder / "wfm" / "__init__.py").write_text("raise SystemExit('the project code ran')", encoding="utf-8")
    monkeypatch.chdir(project_folder)
    opened = []
    monkeypatch.setattr(cli.webbrowser, "open", lambda url: opened.append(url) or True)

    try:
        first_run = cli.main([])
        second_run_uses_the_running_app = cli.main([])
        info = cli.find_running_app()

        assert first_run == cli.EXIT_OK and second_run_uses_the_running_app == cli.EXIT_OK
        assert info is not None
        assert len(opened) == 2
        assert all(url.startswith(f"http://127.0.0.1:{info.port}/login?code=") for url in opened)
        assert opened[0] != opened[1]
        assert _wait_for_log("Health check ai claude")
        assert not (project_folder / "fake-program-ran").exists()
        assert not list(app_home.glob("**/fake-program-ran"))
    finally:
        _stop_app_from_run_file()


@pytest.mark.skipif(os.name != "nt", reason="console windows exist only on Windows")
def test_the_background_app_opens_no_console_window():
    """Also through a venv's python.exe, which is a launcher that starts the real python.exe as its child (pipx)."""
    probe = subprocess.run(
        [sys.executable, "-c", CONSOLE_WINDOW_HANDLE_PROBE],
        stdin=subprocess.DEVNULL,
        capture_output=True,
        text=True,
        check=True,
        **cli._detach_options(),
    )

    assert probe.stdout.strip() == "0"


def _wait_for_log(words: str) -> bool:
    deadline = time.monotonic() + HEALTH_CHECK_WAIT_SECONDS
    while time.monotonic() < deadline:
        if words in paths.log_file().read_text(encoding="utf-8"):
            return True
        time.sleep(0.1)

    return False


def test_wfm_logs_shows_the_latest_lines_and_where_the_file_is(app_home, capsys):
    assert cli.main(["logs"]) == cli.EXIT_FAILED

    paths.log_file().parent.mkdir(parents=True)
    paths.log_file().write_text("".join(f"line {number}\n" for number in range(500)), encoding="utf-8")

    assert cli.main(["logs"]) == cli.EXIT_OK
    shown = capsys.readouterr().out
    assert "line 499" in shown and "line 1\n" not in shown
    assert str(paths.log_file()) in shown


def _stop_app_from_run_file() -> None:
    """Ends the background app this test started, whatever happened in the test."""
    info = run_file.read(paths.run_folder())
    if not info:
        return

    os.kill(info.pid, signal.SIGTERM)
    deadline = time.monotonic() + STOP_WAIT_SECONDS
    while time.monotonic() < deadline and cli.find_running_app():
        time.sleep(0.1)
