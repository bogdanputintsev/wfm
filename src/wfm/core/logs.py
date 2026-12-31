"""Logging for the app and the command; the very same warning or error shows at most once a minute."""

from __future__ import annotations

import logging
import threading
import time

REPEAT_WINDOW_SECONDS = 60


class RepeatFilter(logging.Filter):
    """Lets the same warning or error through once a minute, and counts the ones it held back. An error with a
    traceback always shows."""

    def __init__(self):
        super().__init__()
        self._lock = threading.Lock()
        self._last_shown: dict[tuple, float] = {}
        self._held_back: dict[tuple, int] = {}

    def filter(self, record: logging.LogRecord) -> bool:
        if record.levelno < logging.WARNING or record.exc_info:
            return True

        key = (record.name, record.levelno, record.getMessage())
        now = time.monotonic()
        with self._lock:
            last_shown = self._last_shown.get(key)
            if last_shown is not None and now - last_shown < REPEAT_WINDOW_SECONDS:
                self._held_back[key] = self._held_back.get(key, 0) + 1
                return False
            self._last_shown = {
                known: shown_at for known, shown_at in self._last_shown.items()
                if now - shown_at < REPEAT_WINDOW_SECONDS or known in self._held_back
            }
            self._last_shown[key] = now
            held_back = self._held_back.pop(key, 0)

        if held_back:
            record.msg = f"{record.getMessage()} ({held_back} more like this were left out)"
            record.args = None

        return True


def setup(level: int, log_format: str) -> None:
    """Sends the log to stderr."""
    handler = logging.StreamHandler()
    handler.setFormatter(logging.Formatter(log_format))
    handler.addFilter(RepeatFilter())
    logging.basicConfig(level=level, handlers=[handler], force=True)
