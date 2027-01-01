"""Runs outside programs (git, the AI and host CLIs) and waits for them, never opening a console window."""

from __future__ import annotations

import logging
import os
import shutil
import signal
import subprocess
import threading
from dataclasses import dataclass
from pathlib import Path

log = logging.getLogger(__name__)

NO_WINDOW_FLAGS = getattr(subprocess, "CREATE_NO_WINDOW", 0)
TIMED_OUT = -1
COULD_NOT_START = -2
STOP_WAIT_SECONDS = 5
IS_WINDOWS = os.name == "nt"
NOT_FROM_CURRENT_FOLDER = {"NoDefaultCurrentDirectoryInExePath": "1"}
"""Tells Windows not to look for programs in the current folder, where a project could hold a fake one."""

_running: set[subprocess.Popen] = set()
_running_lock = threading.Lock()


@dataclass(frozen=True)
class Result:
    exit_code: int
    output: str
    errors: str

    @property
    def worked(self) -> bool:
        return self.exit_code == 0

    @property
    def timed_out(self) -> bool:
        return self.exit_code == TIMED_OUT

    @property
    def could_not_start(self) -> bool:
        return self.exit_code == COULD_NOT_START


def is_installed(program: str) -> bool:
    return shutil.which(program) is not None


def run(command: list[str], folder: Path, timeout_seconds: float, environment: dict[str, str] | None = None,
        left_out_variables: tuple[str, ...] = ()) -> Result | None:
    """Runs the command in the folder and returns what it printed; None when the program isn't installed. A program
    that takes too long is stopped together with everything it started."""
    program = shutil.which(command[0])
    if not program:
        return None

    inherited = {name: value for name, value in os.environ.items() if name not in left_out_variables}
    try:
        process = subprocess.Popen(
            [program, *command[1:]],
            cwd=folder,
            stdin=subprocess.DEVNULL,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
            encoding="utf-8",
            errors="replace",
            env={**inherited, **NOT_FROM_CURRENT_FOLDER, **(environment or {})},
            creationflags=NO_WINDOW_FLAGS,
            start_new_session=not IS_WINDOWS,
        )
    except OSError as error:
        log.warning("%s couldn't start: %s", " ".join(command), error)
        return Result(COULD_NOT_START, "", str(error))

    with _running_lock:
        _running.add(process)
    try:
        output, errors = process.communicate(timeout=timeout_seconds)
    except subprocess.TimeoutExpired:
        log.warning("%s didn't finish within %s seconds, stopping it", " ".join(command), timeout_seconds)
        _stop_with_children(process)
        return Result(TIMED_OUT, "", "")
    finally:
        with _running_lock:
            _running.discard(process)

    return Result(process.returncode, output, errors)


def stop_all() -> None:
    """Stops every program that still runs, when wfm stops."""
    with _running_lock:
        still_running = list(_running)
    for process in still_running:
        log.info("Stopping process %s, because wfm stops", process.pid)
        _kill_with_children(process)


def _stop_with_children(process: subprocess.Popen) -> None:
    _kill_with_children(process)
    try:
        process.communicate(timeout=STOP_WAIT_SECONDS)
    except subprocess.TimeoutExpired:
        log.error("Process %s is still running", process.pid)


def _kill_with_children(process: subprocess.Popen) -> None:
    """A .cmd on Windows is a cmd.exe that starts the real program, so the whole tree has to go."""
    try:
        if IS_WINDOWS:
            taskkill = Path(os.environ["SystemRoot"]) / "System32" / "taskkill.exe"
            subprocess.run([taskkill, "/T", "/F", "/PID", str(process.pid)], capture_output=True,
                           creationflags=NO_WINDOW_FLAGS, timeout=STOP_WAIT_SECONDS)
        else:
            os.killpg(process.pid, signal.SIGKILL)
    except ProcessLookupError:
        return
    except (OSError, KeyError, subprocess.TimeoutExpired) as error:
        log.error("Process %s couldn't be stopped: %s", process.pid, error)
