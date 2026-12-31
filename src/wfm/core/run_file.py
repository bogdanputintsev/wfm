"""The run file: how the `wfm` command finds the running app, its port and the key for its calls."""

from __future__ import annotations

import logging
from dataclasses import asdict, dataclass
from pathlib import Path

from wfm.core import storage

log = logging.getLogger(__name__)

RUN_FILE_NAME = "app.json"


@dataclass(frozen=True)
class RunInfo:
    pid: int
    port: int
    command_key: str


def run_file_path(run_folder: Path) -> Path:
    return run_folder / RUN_FILE_NAME


def write(run_folder: Path, info: RunInfo) -> None:
    storage.write_json_atomic(run_file_path(run_folder), asdict(info), private=True)


def read(run_folder: Path) -> RunInfo | None:
    """The running app's info, or None when no app wrote one."""
    path = run_file_path(run_folder)
    try:
        data = storage.read_json(path)
        info = RunInfo(pid=data["pid"], port=data["port"], command_key=data["command_key"])
    except FileNotFoundError:
        return None
    except (OSError, ValueError, KeyError, TypeError) as error:
        log.warning("Ignored the broken run file %s (%s)", path, error)
        return None

    if not (isinstance(info.pid, int) and isinstance(info.port, int) and isinstance(info.command_key, str)):
        log.warning("Ignored the run file %s: wrong value types", path)
        return None

    return info


def remove_if_ours(run_folder: Path, info: RunInfo) -> None:
    """Removes the run file only when it still names this app, never one that started after it."""
    if read(run_folder) == info:
        run_file_path(run_folder).unlink(missing_ok=True)
