"""Tasks: everything the user does with the AI. One history for all projects, saved after every change.

A task is a folder in `~/.wfm/data/tasks/` with its task.json. The work itself is done by a runner (the AI connector);
it tells how it goes through a Run. A task that ran when wfm stopped or crashed is interrupted and can continue.
"""

from __future__ import annotations

import json
import logging
import secrets
import shutil
import threading
import traceback
from dataclasses import dataclass, replace
from datetime import datetime, timezone
from pathlib import Path
from typing import Protocol

from wfm.core import events, paths, storage
from wfm.core.events import Events, Notice
from wfm.core.projects import Project

log = logging.getLogger(__name__)

TASK_FILE_NAME = "task.json"
ID_BYTES = 6
CHAT_STEP_ID = "chat"
AGENT_MODULE = "wfm.modules.agent"

RUNNING = "running"
ASKS = "asks"
ANSWERED = "answered"
FAILED = "failed"
STOPPED = "stopped"
INTERRUPTED = "interrupted"
STATES = (RUNNING, ASKS, ANSWERED, FAILED, STOPPED, INTERRUPTED)
"""STOPPED: by the user. INTERRUPTED: because wfm stopped or crashed."""
ACTIVE_STATES = (RUNNING, ASKS)
"""The AI's process is alive: it works, or it waits for an answer."""
RESUMABLE_STATES = (FAILED, STOPPED, INTERRUPTED)

NEEDS_YOU_GROUP = "needsYou"
RUNNING_GROUP = "running"
OPEN_GROUP = "open"
CLOSED_GROUP = "closed"
GROUPS = (NEEDS_YOU_GROUP, RUNNING_GROUP, OPEN_GROUP, CLOSED_GROUP)

NOTICE_OF_STATE = {ASKS: events.ASKS, ANSWERED: events.FINISHED, FAILED: events.FAILED}


@dataclass(frozen=True)
class Step:
    """One stage of a task. text: the question or what went wrong, in a sentence; details: the raw error."""

    id: str
    run: str
    state: str
    text: str | None = None
    details: str | None = None


@dataclass(frozen=True)
class Task:
    """is_seen: the user has opened the last answer."""

    id: str
    title: str
    projects: tuple[Project, ...]
    steps: tuple[Step, ...]
    created_at: str
    changed_at: str
    is_closed: bool = False
    is_seen: bool = False

    @property
    def step(self) -> Step:
        """The step the task is at."""
        return self.steps[-1]

    @property
    def state(self) -> str:
        return self.step.state

    @property
    def is_active(self) -> bool:
        return self.state in ACTIVE_STATES

    @property
    def is_unseen_answer(self) -> bool:
        return self.state == ANSWERED and not self.is_seen and not self.is_closed

    @property
    def group(self) -> str:
        if self.is_closed:
            return CLOSED_GROUP
        if self.state == RUNNING:
            return RUNNING_GROUP
        if self.state == ANSWERED and self.is_seen:
            return OPEN_GROUP

        return NEEDS_YOU_GROUP


class Runner(Protocol):
    """Does a task's work in the background, and tells through the Run how it goes. For one task the calls come one
    after another: a run begins only after the one before was stopped. stop ends exactly the given run, which start or
    resume was called with; it may have ended by itself already."""

    def start(self, task: Task, run: Run) -> None: ...

    def resume(self, task: Task, run: Run) -> None: ...

    def stop(self, task: Task, run: Run) -> None: ...


class Run:
    """One run of a task, for its runner to say how it goes. Once it ended or was stopped, what it says is ignored."""

    def __init__(self, tasks: Tasks, task_id: str):
        self._tasks = tasks
        self._task_id = task_id
        self.has_begun = False

    def works(self) -> None:
        """Goes on after a question."""
        self._tasks.report(self, self._task_id, RUNNING)

    def asks(self, text: str) -> None:
        self._tasks.report(self, self._task_id, ASKS, text)

    def answered(self) -> None:
        self._tasks.report(self, self._task_id, ANSWERED)

    def failed(self, text: str | None, details: str | None) -> None:
        self._tasks.report(self, self._task_id, FAILED, text, details)


def _now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="microseconds")


def _to_json(task: Task) -> dict:
    return {
        "id": task.id,
        "title": task.title,
        "projects": [{"id": project.id, "name": project.name, "folder": str(project.folder)}
                     for project in task.projects],
        "steps": [{"id": step.id, "run": step.run, "state": step.state, "text": step.text, "details": step.details}
                  for step in task.steps],
        "createdAt": task.created_at,
        "changedAt": task.changed_at,
        "closed": task.is_closed,
        "seen": task.is_seen,
    }


def _checked_text(value) -> str:
    if not isinstance(value, str):
        raise ValueError(f"{value!r} must be a text")
    value.encode("utf-8")

    return value


def _checked_optional_text(value) -> str | None:
    return None if value is None else _checked_text(value)


def _from_json(data: dict) -> Task:
    """Raises KeyError, TypeError or ValueError when the data isn't a task."""
    steps = tuple(
        Step(_checked_text(step["id"]), _checked_text(step["run"]), step["state"],
             _checked_optional_text(step.get("text")), _checked_optional_text(step.get("details")))
        for step in data["steps"]
    )
    if not steps or any(step.state not in STATES for step in steps):
        raise ValueError("the steps are missing or have an unknown state")
    projects = tuple(
        Project(_checked_text(project["id"]), _checked_text(project["name"]), Path(_checked_text(project["folder"])))
        for project in data["projects"]
    )

    return Task(
        id=_checked_text(data["id"]),
        title=_checked_text(data["title"]),
        projects=projects,
        steps=steps,
        created_at=_checked_text(data["createdAt"]),
        changed_at=_checked_text(data["changedAt"]),
        is_closed=data["closed"] is True,
        is_seen=data["seen"] is True,
    )


def _writable(text: str | None) -> str | None:
    """The text without what can't be saved as UTF-8, for example half an emoji."""
    return text.encode("utf-8", "replace").decode("utf-8") if text else text


def _with_state(task: Task, state: str, text: str | None = None, details: str | None = None) -> Task:
    step = replace(task.step, state=state, text=_writable(text), details=_writable(details))

    return replace(task, steps=(*task.steps[:-1], step), changed_at=_now(), is_seen=False)


class Tasks:
    """Every task. Methods the user's clicks call give None or False when the task is gone or its state doesn't
    allow it (another tab was faster), and raise OSError when the change can't be saved."""

    def __init__(self, app_events: Events, runner: Runner | None = None):
        self._events = app_events
        self._runner = runner
        self._lock = threading.RLock()
        self._runs: dict[str, Run] = {}
        self._runner_locks: dict[str, threading.Lock] = {}
        self._runs_to_stop: dict[str, list[Run]] = {}
        self.broken_files: list[Path] = []
        self.unreadable_folder: Path | None = None
        self._tasks = self._load()

    @property
    def can_run(self) -> bool:
        return self._runner is not None

    def all(self) -> list[Task]:
        """Every task, the last changed first."""
        with self._lock:
            return sorted(self._tasks.values(), key=lambda task: task.changed_at, reverse=True)

    def find(self, task_id: str) -> Task | None:
        with self._lock:
            return self._tasks.get(task_id)

    def active_count(self) -> int:
        with self._lock:
            return sum(1 for task in self._tasks.values() if task.is_active)

    def create(self, title: str, projects: list[Project]) -> Task:
        """Starts a new chat on the projects; the first one is where the agent starts."""
        if not self._runner:
            raise RuntimeError("There is no runner to start a task with")

        now = _now()
        step = Step(CHAT_STEP_ID, AGENT_MODULE, RUNNING)
        task = Task(secrets.token_hex(ID_BYTES), _writable(title), tuple(projects), (step,), now, now)
        with self._lock:
            self._save(task)
            run = self._runs[task.id] = Run(self, task.id)
        log.info("Started the task %s", task.id)
        self._hand_over(self._runner.start, task, run)

        return task

    def resume(self, task_id: str) -> bool:
        """Continue after a stop, or Try again after an error."""
        with self._lock:
            task = self._tasks.get(task_id)
            if not self._runner or not task or task.is_closed or task.state not in RESUMABLE_STATES:
                return False
            task = _with_state(task, RUNNING)
            self._save(task)
            run = self._runs[task_id] = Run(self, task_id)
        log.info("Continued the task %s", task_id)
        self._hand_over(self._runner.resume, task, run)

        return True

    def _runner_lock(self, task_id: str) -> threading.Lock:
        with self._lock:
            return self._runner_locks.setdefault(task_id, threading.Lock())

    def _is_current(self, task_id: str, run: Run) -> bool:
        with self._lock:
            return self._runs.get(task_id) is run

    def _hand_over(self, begin, task: Task, run: Run) -> None:
        """Lets the runner begin, once it has ended the run before; not when the user has stopped this one already."""
        with self._runner_lock(task.id):
            self._stop_ended_runs(task)
            if not self._is_current(task.id, run):
                return
            run.has_begun = True
            try:
                begin(task, run)
            except Exception:
                log.exception("The task %s couldn't start", task.id)
                run.failed(None, traceback.format_exc())

    def _stop_ended_runs(self, task: Task) -> None:
        """Lets the runner end the runs that were stopped. Only with the task's runner lock, whoever gets it first."""
        with self._lock:
            ended_runs = self._runs_to_stop.pop(task.id, [])
        for run in ended_runs:
            if not run.has_begun:
                continue
            try:
                self._runner.stop(task, run)
            except Exception:
                log.exception("The runner couldn't stop the task %s", task.id)

    def report(self, run: Run, task_id: str, state: str, text: str | None = None, details: str | None = None) -> None:
        """What a run says about its task. The state counts also when it can't be saved: the page shows the truth."""
        with self._lock:
            task = self._tasks.get(task_id)
            if not task or self._runs.get(task_id) is not run:
                log.info("A run of the task %s that ended before said %r", task_id, state)
                return
            if state not in ACTIVE_STATES:
                del self._runs[task_id]
            notice = Notice(task_id, NOTICE_OF_STATE[state]) if state in NOTICE_OF_STATE else None
            self._save_or_log(_with_state(task, state, text, details), notice)
        log.info("The task %s: %s", task_id, state)

    def stop(self, task_id: str) -> bool:
        return self._end_run(task_id, STOPPED)

    def interrupt_all(self) -> None:
        """Stops everything that runs, because wfm stops."""
        for task in self.all():
            if task.is_active:
                self._end_run(task.id, INTERRUPTED)

    def _end_run(self, task_id: str, state: str) -> bool:
        """The runner is told outside the lock: it may wait for its threads, and they may be reporting."""
        with self._lock:
            task = self._tasks.get(task_id)
            if not task or not task.is_active:
                return False
            self._runs_to_stop.setdefault(task_id, []).append(self._runs.pop(task_id))
            self._save_or_log(_with_state(task, state))
        log.info("The task %s: %s", task_id, state)
        with self._runner_lock(task_id):
            self._stop_ended_runs(task)

        return True

    def close(self, task_id: str) -> bool:
        with self._lock:
            task = self._tasks.get(task_id)
            if not task or task.is_closed or task.is_active:
                return False
            self._save(replace(task, is_closed=True, changed_at=_now()))
        log.info("Closed the task %s", task_id)

        return True

    def mark_seen(self, task_id: str) -> None:
        """The user looks at the task's page."""
        with self._lock:
            task = self._tasks.get(task_id)
            if task and task.is_unseen_answer:
                self._save_or_log(replace(task, is_seen=True))

    def delete(self, task_id: str) -> bool:
        """Stops the task if it runs, then deletes its files."""
        self.stop(task_id)
        with self._lock:
            task = self._tasks.get(task_id)
            if not task or task.is_active:
                return False
            self._delete_files(task_id)
            del self._tasks[task_id]
            self._runner_locks.pop(task_id, None)
            self._events.publish(events.TASKS_CHANGED)
        log.info("Deleted the task %s", task_id)

        return True

    def delete_closed(self) -> None:
        """Deletes every closed task; one that can't be deleted doesn't keep the others. Raises its OSError then."""
        problem = None
        for task in self.all():
            if not task.is_closed:
                continue
            try:
                self.delete(task.id)
            except OSError as error:
                problem = error
        if problem:
            raise problem

    def _delete_files(self, task_id: str) -> None:
        folder = paths.task_folder(task_id)
        try:
            storage.retry_while_held(lambda: shutil.rmtree(folder))
        except FileNotFoundError:
            log.warning("%s was already gone", folder)

    def _save(self, task: Task, notice: Notice | None = None) -> None:
        """Saves the task first and keeps it only then. Raises OSError when it can't be saved."""
        storage.write_json_atomic(paths.task_folder(task.id) / TASK_FILE_NAME, _to_json(task))
        self._keep(task, notice)

    def _save_or_log(self, task: Task, notice: Notice | None = None) -> None:
        try:
            self._save(task, notice)
        except OSError as error:
            log.error("The task %s couldn't be saved: %s", task.id, error)
            self._keep(task, notice)

    def _keep(self, task: Task, notice: Notice | None) -> None:
        self._tasks[task.id] = task
        self._events.publish(events.TASKS_CHANGED, notice)

    def _load(self) -> dict[str, Task]:
        """Every saved task. A broken file stays where it is and is reported; the other tasks work."""
        tasks_folder = paths.tasks_folder()
        try:
            folders = [entry for entry in tasks_folder.iterdir() if entry.is_dir()]
        except FileNotFoundError:
            return {}
        except OSError as error:
            log.error("%s can't be read: %s", tasks_folder, error)
            self.unreadable_folder = tasks_folder
            return {}

        loaded = {}
        for folder in folders:
            task = self._load_task(folder)
            if task:
                loaded[task.id] = task

        return loaded

    def _load_task(self, folder: Path) -> Task | None:
        task_file = folder / TASK_FILE_NAME
        try:
            task = _from_json(storage.retry_while_held(lambda: storage.read_json(task_file)))
            if task.id != folder.name:
                raise ValueError(f"the id {task.id!r} is not the folder's name")
        except FileNotFoundError:
            log.warning("%s holds no task: it was never saved, or not deleted to the end", folder)
            return None
        except (OSError, UnicodeDecodeError, json.JSONDecodeError, KeyError, TypeError, ValueError,
                AttributeError) as error:
            log.error("%s can't be used (%s: %s); its task doesn't show", task_file, type(error).__name__, error)
            self.broken_files.append(task_file)
            return None

        if not task.is_active:
            return task
        interrupted = replace(_with_state(task, INTERRUPTED), changed_at=task.changed_at)
        log.info("The task %s ran when wfm ended; it is interrupted", task.id)
        try:
            storage.write_json_atomic(task_file, _to_json(interrupted))
        except OSError as error:
            log.error("The task %s couldn't be saved: %s", task.id, error)

        return interrupted
