"""Reads and saves JSON files; a save never leaves a half-written file."""

from __future__ import annotations

import json
import os
import time
from pathlib import Path
from typing import Callable

TEMP_FILE_SUFFIX = ".tmp"
HELD_FILE_ATTEMPTS = 5
HELD_FILE_DELAY_SECONDS = 0.2
PRIVATE_FILE_MODE = 0o600
DEFAULT_FILE_MODE = 0o666


def read_json(path: Path):
    """The file's JSON; also from Windows editors that start a UTF-8 file with a mark."""
    return json.loads(path.read_text(encoding="utf-8-sig"))


def write_json_atomic(path: Path, data, private: bool = False) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    temp_path = path.with_name(path.name + TEMP_FILE_SUFFIX)
    temp_path.unlink(missing_ok=True)
    file_mode = PRIVATE_FILE_MODE if private else DEFAULT_FILE_MODE
    descriptor = os.open(temp_path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, file_mode)
    with open(descriptor, "w", encoding="utf-8") as temp_file:
        temp_file.write(json.dumps(data, ensure_ascii=False, indent=2))

    retry_while_held(lambda: os.replace(temp_path, path))


def retry_while_held(operation: Callable):
    """Tries again for a second: on Windows an antivirus or the search indexer can hold a file for a moment."""
    for _ in range(HELD_FILE_ATTEMPTS - 1):
        try:
            return operation()
        except PermissionError:
            time.sleep(HELD_FILE_DELAY_SECONDS)

    return operation()
