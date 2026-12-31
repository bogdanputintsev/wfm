"""Reads and saves JSON files; a save never leaves a half-written file."""

from __future__ import annotations

import json
import os
import time
from pathlib import Path

TEMP_FILE_SUFFIX = ".tmp"
SAVE_ATTEMPTS = 5
SAVE_RETRY_DELAY_SECONDS = 0.2
PRIVATE_FILE_MODE = 0o600
DEFAULT_FILE_MODE = 0o666


def read_json(path: Path):
    return json.loads(path.read_text(encoding="utf-8"))


def write_json_atomic(path: Path, data, private: bool = False) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    temp_path = path.with_name(path.name + TEMP_FILE_SUFFIX)
    temp_path.unlink(missing_ok=True)
    file_mode = PRIVATE_FILE_MODE if private else DEFAULT_FILE_MODE
    descriptor = os.open(temp_path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, file_mode)
    with open(descriptor, "w", encoding="utf-8") as temp_file:
        temp_file.write(json.dumps(data, ensure_ascii=False, indent=2))

    # Workaround: on Windows an antivirus or the search indexer can hold the file for a moment.
    for attempt in range(1, SAVE_ATTEMPTS + 1):
        try:
            os.replace(temp_path, path)
            return
        except PermissionError:
            if attempt == SAVE_ATTEMPTS:
                raise
            time.sleep(SAVE_RETRY_DELAY_SECONDS)
