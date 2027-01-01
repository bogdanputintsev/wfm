"""The app's events: every change the open pages must hear about, numbered in the order it happened."""

from __future__ import annotations

import threading
from collections import deque
from dataclasses import dataclass

KEPT_EVENTS = 200
TASKS_CHANGED = "tasks"
CHAT_CHANGED = "chat"
HEALTH_CHANGED = "health"
APP_STOPPED = "stopped"

ASKS = "asks"
FINISHED = "finished"
FAILED = "failed"
PAUSED = "paused"
NOTICE_KINDS = (ASKS, FINISHED, FAILED, PAUSED)
"""What a browser notification can be about."""


@dataclass(frozen=True)
class Notice:
    """Something in a task the user wants to hear about while they are in another program."""

    task_id: str
    kind: str


@dataclass(frozen=True)
class Event:
    """task_id: whose chat changed."""

    number: int
    kind: str
    notice: Notice | None = None
    task_id: str | None = None


class Events:
    def __init__(self):
        self._changed = threading.Condition()
        self._events: deque[Event] = deque(maxlen=KEPT_EVENTS)
        self._last_number = 0
        self._is_closed = False

    @property
    def last_number(self) -> int:
        with self._changed:
            return self._last_number

    @property
    def is_closed(self) -> bool:
        with self._changed:
            return self._is_closed

    def publish(self, kind: str, notice: Notice | None = None, task_id: str | None = None) -> None:
        """A chat changes many times a second, so only its last change is kept: the others would push out the notices."""
        with self._changed:
            if kind == CHAT_CHANGED:
                kept = [event for event in self._events if (event.kind, event.task_id) != (kind, task_id)]
                self._events = deque(kept, maxlen=KEPT_EVENTS)
            self._last_number += 1
            self._events.append(Event(self._last_number, kind, notice, task_id))
            self._changed.notify_all()

    def after(self, number: int, wait_seconds: float) -> list[Event]:
        """The kept events after this number; waits for the next one when there is none, and gives [] when none came."""
        with self._changed:
            self._changed.wait_for(lambda: self._last_number > number or self._is_closed, wait_seconds)

            return [event for event in self._events if event.number > number]

    def close(self) -> None:
        """Lets everyone who waits go, when the app stops."""
        with self._changed:
            self._is_closed = True
            self._changed.notify_all()
