"""The `wfm` command.

    wfm          opens the current folder as a project in the browser; starts the app in the background first
                 when it isn't running
    wfm serve    runs the app in this terminal until Ctrl+C or Stop wfm
"""

from __future__ import annotations

import argparse
import errno
import http.client
import json
import logging
import os
import socket
import subprocess
import sys
import time
import webbrowser
from http import HTTPStatus
from pathlib import Path

from wfm import __version__
from wfm.core import logs, paths, run_file, settings
from wfm.core.app import App
from wfm.core.server import BIND_HOST, COMMAND_KEY_HEADER, COMMAND_OPEN_PATH, COMMAND_PING_PATH

log = logging.getLogger(__name__)

EXIT_OK = 0
EXIT_FAILED = 1
EXIT_PORT_BUSY = 3
REQUEST_TIMEOUT_SECONDS = 2
START_WAIT_SECONDS = 15
START_POLL_SECONDS = 0.1
LOG_FILE_NAME = "app.log"
MAX_LOG_BYTES = 5 * 1024 * 1024
OLD_LOG_SUFFIX = ".1"
APP_LOG_FORMAT = "%(asctime)s %(levelname)s %(message)s"
COMMAND_LOG_FORMAT = "%(message)s"
PORT_UNAVAILABLE_ERRORS = {
    code
    for code in (errno.EADDRINUSE, errno.EACCES, getattr(errno, "WSAEADDRINUSE", None), getattr(errno, "WSAEACCES", None))
    if code is not None
}
WINDOWS_DETACH_FLAGS = getattr(subprocess, "CREATE_NO_WINDOW", 0) | getattr(subprocess, "CREATE_NEW_PROCESS_GROUP", 0)


def _port_busy_message(port: int) -> str:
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
    """Starts `wfm serve` without a console window and waits until it answers. Prints why when it doesn't."""
    log_path = _log_path()
    log_path.parent.mkdir(parents=True, exist_ok=True)
    _rotate_log(log_path)
    run_file.run_file_path(paths.run_folder()).unlink(missing_ok=True)
    with open(log_path, "ab") as log_file:
        process = subprocess.Popen(
            [sys.executable, "-u", "-m", "wfm", "serve"],
            stdin=subprocess.DEVNULL,
            stdout=log_file,
            stderr=log_file,
            close_fds=True,
            cwd=paths.app_home(),
            **_detach_options(),
        )

    deadline = time.monotonic() + START_WAIT_SECONDS
    while time.monotonic() < deadline:
        info = find_running_app()
        if info:
            return info

        exit_code = process.poll()
        if exit_code == EXIT_PORT_BUSY:
            print(_port_busy_message(port), file=sys.stderr)
            return None
        if exit_code is not None:
            print(f"wfm stopped right after it started. The reason is in {log_path}", file=sys.stderr)
            return None

        time.sleep(START_POLL_SECONDS)

    print(f"wfm didn't start within {START_WAIT_SECONDS} seconds. See {log_path}", file=sys.stderr)

    return None


def open_folder(folder: Path) -> int:
    try:
        port = settings.read_port(paths.user_settings_file())
    except settings.SettingsError as error:
        print(error, file=sys.stderr)
        return EXIT_FAILED

    info = find_running_app()
    if not info:
        if is_port_taken(port):
            stale_info = run_file.read(paths.run_folder())
            is_own_app = stale_info is not None and stale_info.port == port
            print(_hung_app_message(port) if is_own_app else _port_busy_message(port), file=sys.stderr)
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
        print(f"Opened {opened['project']} in the browser.")
    else:
        print(f"Open this link within a minute to see {opened['project']}: {opened['url']}")

    return EXIT_OK


def serve() -> int:
    """Runs the app until it stops; everything it does goes to the log on stderr."""
    try:
        port = settings.read_port(paths.user_settings_file())
    except settings.SettingsError as error:
        log.error("%s", error)
        return EXIT_FAILED

    if find_running_app():
        log.error("wfm already runs. Run wfm in a project folder to open it.")
        return EXIT_FAILED

    try:
        app = App(port)
    except OSError as error:
        if error.errno in PORT_UNAVAILABLE_ERRORS:
            log.error("%s", _port_busy_message(port))
            return EXIT_PORT_BUSY
        log.exception("wfm couldn't start")
        return EXIT_FAILED

    app.serve()

    return EXIT_OK


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="wfm", description="One local app for AI-assisted development.")
    parser.add_argument("--version", action="version", version=f"wfm {__version__}")
    commands = parser.add_subparsers(dest="command")
    commands.add_parser("serve", help="run the app in this terminal until Ctrl+C or Stop wfm")
    arguments = parser.parse_args(argv)

    if arguments.command == "serve":
        logs.setup(logging.INFO, APP_LOG_FORMAT)
        return serve()

    logs.setup(logging.WARNING, COMMAND_LOG_FORMAT)

    return open_folder(Path.cwd())
