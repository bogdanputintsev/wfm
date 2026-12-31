"""The `wfm` command.

    wfm          opens wfm in the browser with the current folder: Home for a project you have, the trust question
                 for a new folder; starts the app in the background first when it isn't running
    wfm logs     shows the latest lines of the app's log
"""

from __future__ import annotations

import argparse
import http.client
import json
import logging
import os
import socket
import subprocess
import sys
import time
import webbrowser
from collections import deque
from http import HTTPStatus
from pathlib import Path

from wfm import __version__
from wfm.core import logs, paths, run_file
from wfm.core.config import Config, SettingsError
from wfm.core.server import BIND_HOST, COMMAND_KEY_HEADER, COMMAND_OPEN_PATH, COMMAND_PING_PATH

EXIT_OK = 0
EXIT_FAILED = 1
EXIT_PORT_BUSY = 3
REQUEST_TIMEOUT_SECONDS = 2
START_WAIT_SECONDS = 15
START_POLL_SECONDS = 0.1
BACKGROUND_MODULE = "wfm.core.background"
LOG_FILE_NAME = "app.log"
SHOWN_LOG_LINES = 100
MAX_LOG_BYTES = 5 * 1024 * 1024
OLD_LOG_SUFFIX = ".1"
COMMAND_LOG_FORMAT = "%(message)s"
WINDOWS_DETACH_FLAGS = getattr(subprocess, "CREATE_NO_WINDOW", 0) | getattr(subprocess, "CREATE_NEW_PROCESS_GROUP", 0)


def port_busy_message(port: int) -> str:
    return f"Port {port} is used by another program. Set another port in {paths.user_settings_file()}."


def _log_path() -> Path:
    return paths.logs_folder() / LOG_FILE_NAME


def _hung_app_message(port: int) -> str:
    return f"wfm already runs on port {port} but doesn't answer. Its log is {_log_path()}. End it, then run wfm again."


def _rotate_log(log_path: Path) -> None:
    if log_path.is_file() and log_path.stat().st_size > MAX_LOG_BYTES:
        os.replace(log_path, log_path.with_name(log_path.name + OLD_LOG_SUFFIX))


class CommandError(Exception):
    """The running app didn't answer a call from the command; the message says why."""


def _command_request(info: run_file.RunInfo, method: str, path: str, body: dict | None = None) -> dict:
    """Sends one call to the running app with the command's key and returns its answer."""
    headers = {COMMAND_KEY_HEADER: info.command_key, "Host": f"{BIND_HOST}:{info.port}"}
    payload = None
    if body is not None:
        payload = json.dumps(body).encode("utf-8")
        headers["Content-Type"] = "application/json"

    connection = http.client.HTTPConnection(BIND_HOST, info.port, timeout=REQUEST_TIMEOUT_SECONDS)
    try:
        connection.request(method, path, body=payload, headers=headers)
        response = connection.getresponse()
        answer = json.loads(response.read() or b"{}")
    except (OSError, http.client.HTTPException, ValueError) as error:
        raise CommandError(f"no answer from port {info.port}: {error}") from None
    finally:
        connection.close()

    if response.status != HTTPStatus.OK or not isinstance(answer, dict):
        raise CommandError(f"port {info.port} answered {response.status}: {answer}")

    return answer


def find_running_app() -> run_file.RunInfo | None:
    """The running app, or None when no app of ours answers."""
    info = run_file.read(paths.run_folder())
    if not info:
        return None
    try:
        _command_request(info, "GET", COMMAND_PING_PATH)
    except CommandError:
        return None

    return info


def is_port_taken(port: int) -> bool:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as probe:
        probe.settimeout(REQUEST_TIMEOUT_SECONDS)
        return probe.connect_ex((BIND_HOST, port)) == 0


def _detach_options() -> dict:
    if os.name == "nt":
        return {"creationflags": WINDOWS_DETACH_FLAGS}

    return {"start_new_session": True}


def start_in_background(port: int) -> run_file.RunInfo | None:
    """Starts the app without a console window and waits until it answers. Prints why when it doesn't. The app runs in
    its own folder: Windows looks for programs in the current one first, and a project may hold a fake one."""
    log_path = _log_path()
    log_path.parent.mkdir(parents=True, exist_ok=True)
    _rotate_log(log_path)
    run_file.run_file_path(paths.run_folder()).unlink(missing_ok=True)
    with open(log_path, "ab") as log_file:
        process = subprocess.Popen(
            [sys.executable, "-u", "-X", "utf8", "-m", BACKGROUND_MODULE],
            stdin=subprocess.DEVNULL,
            stdout=log_file,
            stderr=log_file,
            close_fds=True,
            cwd=paths.app_home(),
            env={**os.environ, paths.HOME_VARIABLE: str(paths.app_home())},
            **_detach_options(),
        )

    deadline = time.monotonic() + START_WAIT_SECONDS
    while time.monotonic() < deadline:
        info = find_running_app()
        if info:
            return info

        exit_code = process.poll()
        if exit_code == EXIT_PORT_BUSY:
            print(port_busy_message(port), file=sys.stderr)
            return None
        if exit_code is not None:
            print(f"wfm stopped right after it started. The reason is in {log_path}", file=sys.stderr)
            return None

        time.sleep(START_POLL_SECONDS)

    print(f"wfm didn't start within {START_WAIT_SECONDS} seconds. See {log_path}", file=sys.stderr)

    return None


def open_folder(folder: Path) -> int:
    try:
        port = Config().port()
    except SettingsError as error:
        print(error, file=sys.stderr)
        return EXIT_FAILED

    info = find_running_app()
    if not info:
        if is_port_taken(port):
            stale_info = run_file.read(paths.run_folder())
            is_own_app = stale_info is not None and stale_info.port == port
            print(_hung_app_message(port) if is_own_app else port_busy_message(port), file=sys.stderr)
            return EXIT_PORT_BUSY
        info = start_in_background(port)
        if not info:
            return EXIT_FAILED

    try:
        opened = _command_request(info, "POST", COMMAND_OPEN_PATH, {"folder": str(folder)})
    except CommandError as error:
        print(f"wfm couldn't open {folder}: {error}", file=sys.stderr)
        return EXIT_FAILED

    if webbrowser.open(opened["url"]):
        print(f"Opened wfm with {opened['project']} in the browser.")
    else:
        print(f"Open this link within a minute to see wfm with {opened['project']}: {opened['url']}")

    return EXIT_OK


def show_logs() -> int:
    """Prints the latest lines of the app's log, and where the whole file is."""
    log_path = _log_path()
    try:
        with open(log_path, encoding="utf-8", errors="replace") as log_file:
            latest_lines = deque(log_file, maxlen=SHOWN_LOG_LINES)
    except FileNotFoundError:
        print(f"There is no log yet. It will be in {log_path}", file=sys.stderr)
        return EXIT_FAILED
    except OSError as error:
        print(f"The log can't be read: {error}", file=sys.stderr)
        return EXIT_FAILED

    sys.stdout.reconfigure(errors="replace")
    sys.stdout.writelines(latest_lines)
    print(f"\nThe whole log is in {log_path}")

    return EXIT_OK


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="wfm", description="One local app for AI-assisted development.")
    parser.add_argument("--version", action="version", version=f"wfm {__version__}")
    commands = parser.add_subparsers(dest="command")
    commands.add_parser("logs", help="show the latest lines of the app's log")
    arguments = parser.parse_args(argv)

    logs.setup(logging.WARNING, COMMAND_LOG_FORMAT)
    if arguments.command == "logs":
        return show_logs()

    return open_folder(Path.cwd())
