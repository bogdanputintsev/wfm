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
import time
import traceback
from dataclasses import dataclass, field, replace
from datetime import datetime, timezone
from pathlib import Path
from typing import Callable, Protocol

from wfm.core import events, paths, storage
from wfm.core.ai import Answer, Question
from wfm.core.connectors import AIS
from wfm.core.events import Events, Notice
from wfm.core.projects import Project
from wfm.core.worktrees import Worktree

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
PAUSED = "paused"
STATES = (RUNNING, ASKS, ANSWERED, FAILED, STOPPED, INTERRUPTED, PAUSED)
"""STOPPED: by the user. INTERRUPTED: because wfm stopped or crashed. PAUSED: the plan's limit or a login."""
ACTIVE_STATES = (RUNNING, ASKS)
"""The AI works, or it waits for an answer. Its program may stay open in every other state too."""
RESUMABLE_STATES = (FAILED, STOPPED, INTERRUPTED, PAUSED)

NEEDS_YOU_GROUP = "needsYou"
RUNNING_GROUP = "running"
OPEN_GROUP = "open"
CLOSED_GROUP = "closed"
GROUPS = (NEEDS_YOU_GROUP, RUNNING_GROUP, OPEN_GROUP, CLOSED_GROUP)

NOTICE_OF_STATE = {ASKS: events.ASKS, ANSWERED: events.FINISHED, FAILED: events.FAILED,
                   PAUSED: events.PAUSED}
LIMIT_MARGIN_SECONDS = 30
"""How long after its reset a plan's limit is tried again, so a clock that differs a little doesn't matter."""
LATE_RESET_WAIT_SECONDS = 15 * 60


@dataclass(frozen=True)
class AiChoice:
    """Which AI works on a task. model and effort: None is the AI's own default. mode: the AI's own id of the mode it
    works in, None until it has said that."""

    ai: str
    model: str | None = None
    effort: str | None = None
    mode: str | None = None


@dataclass(frozen=True)
class LeftChat:
    """Where an AI was when another one took over the chat. conversation: its own id of the chat;
    seen_events: how many events of the chat it knows; mode: the one it worked in."""

    conversation: str | None
    seen_events: int
    mode: str | None = None


@dataclass(frozen=True)
class Step:
    """One stage of a task. text: the AI's answer, or what went wrong in a sentence; details: the raw error;
    reason: a failure or pause wfm knows (ai.REASONS); resumes_at: when a pause ends by itself, in Unix seconds;
    conversation: the AI's own id of the chat, to go on with it."""

    id: str
    run: str
    state: str
    text: str | None = None
    details: str | None = None
    reason: str | None = None
    resumes_at: float | None = None
    conversation: str | None = None


@dataclass(frozen=True)
class Task:
    """message: what the user asked for. is_seen: the user has opened the last answer.
    left: the other AIs that worked on it, by their id. handover_from: how many events the AI knows from before, while it
    still has to hear what happened after them; None when it knows everything.
    worktree_name: every project gets a worktree with this name; None for a chat in the project folders.
    worktrees: those it has, also ones its AI made or entered by itself, the newest last."""

    id: str
    title: str
    projects: tuple[Project, ...]
    steps: tuple[Step, ...]
    created_at: str
    changed_at: str
    message: str
    choice: AiChoice
    is_closed: bool = False
    is_seen: bool = False
    left: dict[str, LeftChat] = field(default_factory=dict)
    handover_from: int | None = None
    worktree_name: str | None = None
    worktrees: tuple[Worktree, ...] = ()

    def worktree_of(self, project: Project) -> Worktree | None:
        """The one the AI works in now for this project."""
        return next((worktree for worktree in reversed(self.worktrees)
                     if worktree.project == project.id and worktree.is_usable), None)

    def folder_of(self, project: Project) -> Path:
        """Where the AI works on the project."""
        worktree = self.worktree_of(project)

        return worktree.work_folder if worktree else project.folder

    @property
    def projects_without_worktree(self) -> list[Project]:
        """Those that still need one."""
        return [project for project in self.projects if self.worktree_name and not self.worktree_of(project)]

    @property
    def own_worktrees(self) -> list[Worktree]:
        """Those the chat made, so they can go with it."""
        return [worktree for worktree in self.worktrees if worktree.is_made]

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
        if self.state == STOPPED or self.state == ANSWERED and self.is_seen:
            return OPEN_GROUP

        return NEEDS_YOU_GROUP


class Runner(Protocol):
    """Does a task's work in the background, and tells through the Run how it goes. For one task start, resume and stop
    come one after another: a run begins only after the one before was stopped. stop ends exactly the given run, which
    start or resume was called with; it may have ended by itself already."""

    def start(self, task: Task, run: Run) -> None: ...

    def resume(self, task: Task, run: Run, text: str | None) -> None:
        """Goes on with a chat whose program has ended. text: the user's message; None continues where it stopped."""

    def say(self, task: Task, run: Run, text: str | None) -> bool:
        """The same while the run is still open, also while the AI works. False when its program is gone."""

    def interrupt(self, task: Task, run: Run) -> bool:
        """Ends the answer but not the run, and says so through the run. False when its program is gone."""

    def stop_background(self, task: Task, run: Run, item_id: str) -> bool:
        """Ends one command the AI left running. False when its program is gone."""

    def set_model(self, task: Task, run: Run, model: str | None, effort: str | None) -> bool:
        """What the open run works with from now on. False when its program is gone."""

    def set_mode(self, task: Task, run: Run, mode: str) -> bool:
        """The same for the mode; the run says which mode it is in then. False when its program is gone."""

    def stop(self, task: Task, run: Run) -> None: ...

    def stop_all(self) -> None:
        """Ends everything, also what stays open after an answer: wfm stops."""

    def answer(self, task: Task, run: Run, question_id: str, answer: Answer) -> bool:
        """Gives the user's answer to the AI; False when the AI doesn't wait for it any more."""


class Run:
    """One run of a task, for its runner to say how it goes: from the start of the AI's program to its end, over as many
    messages as the user sends. Once it ended, failed or was closed, what it says is ignored."""

    def __init__(self, tasks: Tasks, task_id: str):
        self._tasks = tasks
        self._task_id = task_id
        self.has_begun = False

    def works(self) -> None:
        """Goes on after a question or an answer."""
        self._tasks.report(self, self._task_id, RUNNING)

    def asks(self, question: Question) -> None:
        self._tasks.report(self, self._task_id, ASKS, question=question)

    def answered(self, text: str | None = None) -> None:
        self._tasks.report(self, self._task_id, ANSWERED, text)

    def failed(self, text: str | None, details: str | None, reason: str | None = None) -> None:
        self._tasks.report(self, self._task_id, FAILED, text, details, reason)

    def paused(self, reason: str, details: str | None, resumes_at: float | None) -> None:
        """Can't go on for a reason outside the work. With resumes_at it goes on by itself then."""
        self._tasks.report(self, self._task_id, PAUSED, None, details, reason, resumes_at)

    def stopped(self) -> None:
        """The user stopped the answer; the AI listens."""
        self._tasks.report(self, self._task_id, STOPPED)

    def ended(self) -> None:
        """The program is gone. The next message starts a new run."""
        self._tasks.end_of_run(self, self._task_id)

    def has_conversation(self, conversation: str | None) -> None:
        """The AI's own id of the chat, saved at once so a crash doesn't lose it."""
        self._tasks.keep_conversation(self, self._task_id, conversation)

    def has_mode(self, mode: str) -> None:
        """The mode the AI says it works in now."""
        self._tasks.keep_mode(self, self._task_id, mode)

    def has_taken_over(self) -> None:
        """The AI works with what the one before handed over, so it doesn't have to hear it again."""
        self._tasks.end_handover(self, self._task_id)

    def keep_worktree(self, worktree: Worktree) -> bool:
        """A worktree the chat has now. False when the chat was closed or deleted meanwhile, so nobody needs it. Counts
        also after the run has ended: the worktree is there."""
        return self._tasks.keep_worktree(self._task_id, worktree)

    def forget_worktree(self, folder: Path) -> None:
        """It was removed."""
        self._tasks.forget_worktree(self._task_id, folder)

    def task(self) -> Task | None:
        """The task as it is now."""
        return self._tasks.find(self._task_id)


def _now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="microseconds")


def _to_json(task: Task) -> dict:
    return {
        "id": task.id,
        "title": task.title,
        "projects": [{"id": project.id, "name": project.name, "folder": str(project.folder)}
                     for project in task.projects],
        "steps": [{"id": step.id, "run": step.run, "state": step.state, "text": step.text, "details": step.details,
                   "reason": step.reason, "resumesAt": step.resumes_at, "conversation": step.conversation}
                  for step in task.steps],
        "message": task.message,
        "ai": task.choice.ai,
        "model": task.choice.model,
        "effort": task.choice.effort,
        "mode": task.choice.mode,
        "left": {ai: {"conversation": left.conversation, "seenEvents": left.seen_events, "mode": left.mode}
                 for ai, left in task.left.items()},
        "handoverFrom": task.handover_from,
        "worktreeName": task.worktree_name,
        "worktrees": [{"project": worktree.project, "source": str(worktree.source), "name": worktree.name,
                       "folder": str(worktree.folder), "branch": worktree.branch, "base": worktree.base,
                       "inside": worktree.inside, "made": worktree.is_made, "left": worktree.is_left}
                      for worktree in task.worktrees],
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


def _checked_count(value) -> int:
    if not isinstance(value, int) or isinstance(value, bool) or value < 0:
        raise ValueError(f"{value!r} must be a count")

    return value


def _checked_time(value) -> float | None:
    if value is not None and (not isinstance(value, (int, float)) or isinstance(value, bool)):
        raise ValueError(f"{value!r} must be a time")

    return _possible_time(value)


def _possible_time(value: float | None) -> float | None:
    """None for a time no clock can show, which an AI may send."""
    if value is None:
        return None
    try:
        datetime.fromtimestamp(value)
    except (TypeError, ValueError, OverflowError, OSError) as error:
        log.error("%r isn't a possible time: %s", value, error)
        return None

    return value


def _from_json(data: dict) -> Task:
    """Raises KeyError, TypeError or ValueError when the data isn't a task."""
    steps = tuple(
        Step(_checked_text(step["id"]), _checked_text(step["run"]), step["state"],
             _checked_optional_text(step.get("text")), _checked_optional_text(step.get("details")),
             _checked_optional_text(step.get("reason")), _checked_time(step.get("resumesAt")),
             _checked_optional_text(step.get("conversation")))
        for step in data["steps"]
    )
    if not steps or any(step.state not in STATES for step in steps):
        raise ValueError("the steps are missing or have an unknown state")
    if data["ai"] not in AIS:
        raise ValueError(f"wfm doesn't know the AI {data['ai']!r}")
    projects = tuple(
        Project(_checked_text(project["id"]), _checked_text(project["name"]), Path(_checked_text(project["folder"])))
        for project in data["projects"]
    )
    left = {ai: LeftChat(_checked_optional_text(chat.get("conversation")), _checked_count(chat["seenEvents"]),
                         _checked_optional_text(chat.get("mode")))
            for ai, chat in (data.get("left") or {}).items()}
    handover_from = data.get("handoverFrom")
    worktrees = tuple(
        Worktree(_checked_text(worktree["project"]), Path(_checked_text(worktree["source"])),
                 _checked_text(worktree["name"]), Path(_checked_text(worktree["folder"])),
                 _checked_optional_text(worktree["branch"]), _checked_optional_text(worktree["base"]),
                 _checked_text(worktree["inside"]), worktree["made"] is True, worktree["left"] is True)
        for worktree in data.get("worktrees") or [])

    return Task(
        id=_checked_text(data["id"]),
        title=_checked_text(data["title"]),
        projects=projects,
        steps=steps,
        created_at=_checked_text(data["createdAt"]),
        changed_at=_checked_text(data["changedAt"]),
        message=_checked_text(data["message"]),
        choice=AiChoice(data["ai"], _checked_optional_text(data.get("model")), _checked_optional_text(data.get("effort")),
                        _checked_optional_text(data.get("mode"))),
        is_closed=data["closed"] is True,
        is_seen=data["seen"] is True,
        left=left,
        handover_from=None if handover_from is None else _checked_count(handover_from),
        worktree_name=_checked_optional_text(data.get("worktreeName")),
        worktrees=worktrees,
    )


def _next_try(resets_at: float | None) -> float | None:
    """A reset that is over already, after a wrong clock for example, mustn't lead to a try every few seconds."""
    resets_at, now = _possible_time(resets_at), time.time()

    return now + LATE_RESET_WAIT_SECONDS if resets_at is not None and resets_at <= now else resets_at


def _writable(text: str | None) -> str | None:
    """The text without what can't be saved as UTF-8, for example half an emoji."""
    return text.encode("utf-8", "replace").decode("utf-8") if text else text


def _with_state(task: Task, state: str, text: str | None = None, details: str | None = None, reason: str | None = None,
                resumes_at: float | None = None) -> Task:
    step = replace(task.step, state=state, text=_writable(text), details=_writable(details), reason=reason,
                   resumes_at=_next_try(resumes_at))

    return replace(task, steps=(*task.steps[:-1], step), changed_at=_now(), is_seen=False)


class Tasks:
    """Every task. Methods the user's clicks call give None or False when the task is gone or its state doesn't
    allow it (another tab was faster), and raise OSError when the change can't be saved."""

    def __init__(self, app_events: Events, runner: Runner | None = None):
        self._events = app_events
        self._runner = runner
        self._lock = threading.RLock()
        self._runs: dict[str, Run] = {}
        self._questions: dict[str, Question] = {}
        self._runner_locks: dict[str, threading.Lock] = {}
        self._runs_to_stop: dict[str, list[Run]] = {}
        self._without_worktrees: set[str] = set()
        """Tasks whose worktrees were removed to close or delete them: one that is finished only now isn't wanted."""
        self._is_stopping = False
        self.broken_files: list[Path] = []
        self.unreadable_folder: Path | None = None
        self._tasks = self._load()

    def all(self) -> list[Task]:
        """Every task, the last changed first."""
        with self._lock:
            return sorted(self._tasks.values(), key=lambda task: task.changed_at, reverse=True)

    def find(self, task_id: str) -> Task | None:
        with self._lock:
            return self._tasks.get(task_id)

    def question(self, task_id: str) -> Question | None:
        """What the task's AI waits for now."""
        with self._lock:
            return self._questions.get(task_id)

    def create(self, title: str, projects: list[Project], choice: AiChoice, message: str,
               worktree_name: str | None = None) -> Task:
        """Starts a new chat on the projects; the first one is where the agent starts. worktree_name: in worktrees."""
        if not self._runner:
            raise RuntimeError("There is no runner to start a task with")

        now = _now()
        step = Step(CHAT_STEP_ID, AGENT_MODULE, RUNNING)
        task = Task(secrets.token_hex(ID_BYTES), _writable(title), tuple(projects), (step,), now, now,
                    _writable(message), choice, worktree_name=worktree_name)
        with self._lock:
            if self._is_stopping:
                raise RuntimeError("wfm is stopping")
            self._save(task)
            run = self._runs[task.id] = Run(self, task.id)
        log.info("Started the task %s", task.id)
        self._hand_over(self._runner.start, task, run)

        return task

    def resume(self, task_id: str) -> bool:
        """Continue after a stop, or Try again after an error."""
        task = self.find(task_id)

        return task is not None and not task.is_closed and task.state in RESUMABLE_STATES and self._talk(task_id, None)

    def say(self, task_id: str, text: str) -> bool:
        """The user's next message, at any time, also while the AI works. A closed chat is open again with it."""
        return self._talk(task_id, _writable(text))

    def _talk(self, task_id: str, text: str | None) -> bool:
        """Talks to the open run, or starts a new one when there is none any more."""
        with self._lock:
            task, run = self._tasks.get(task_id), self._runs.get(task_id)
            if not self._runner or self._is_stopping or not task:
                return False
        if run and self._tell_run(task_id, run, lambda: self._runner.say(task, run, text)):
            return True

        with self._lock:
            task, current_run = self._tasks.get(task_id), self._runs.get(task_id)
            if self._is_stopping or not task:
                return False
            is_ours = current_run is None or current_run is run
            if is_ours:
                task = replace(_with_state(task, RUNNING), is_closed=False)
                self._save(task)
                if current_run:
                    self._runs_to_stop.setdefault(task_id, []).append(current_run)
                new_run = self._runs[task_id] = Run(self, task_id)
                self._without_worktrees.discard(task_id)
        if not is_ours:
            return self._talk(task_id, text)
        log.info("Continued the task %s", task_id)
        self._hand_over(lambda begun_task, begun_run: self._runner.resume(begun_task, begun_run, text), task, new_run)

        return True

    def _tell_run(self, task_id: str, run: Run, tell: Callable[[], bool]) -> bool:
        """A run that is just beginning is told again once it has begun."""
        if run.has_begun and tell():
            return True
        with self._runner_lock(task_id):
            return run.has_begun and self._is_current(task_id, run) and tell()

    def has_open_run(self, task_id: str) -> bool:
        """The AI's program is there, so it gets the next message by itself."""
        with self._lock:
            return task_id in self._runs

    def set_model(self, task_id: str, model: str | None, effort: str | None) -> bool:
        """The model and effort of the chat from now on, also while the AI works."""
        with self._lock:
            task, run = self._tasks.get(task_id), self._runs.get(task_id)
            if not task:
                return False
            self._save(replace(task, choice=replace(task.choice, model=model, effort=effort)))
        if run:
            self._tell_run(task_id, run, lambda: self._runner.set_model(task, run, model, effort))

        return True

    def set_mode(self, task_id: str, mode: str) -> bool:
        """An open run says itself when it is in the mode, or that it can't be."""
        with self._lock:
            task, run = self._tasks.get(task_id), self._runs.get(task_id)
        if not task:
            return False
        if run and self._tell_run(task_id, run, lambda: self._runner.set_mode(task, run, mode)):
            return True

        with self._lock:
            task = self._tasks.get(task_id)
            if task:
                self._save(replace(task, choice=replace(task.choice, mode=mode)))

        return task is not None

    def set_projects(self, task_id: str, projects: list[Project]) -> bool:
        """The AI works on them from the next message on. Not while it works."""
        return self._change_at_rest(task_id, lambda task: replace(task, projects=tuple(projects)))

    def hand_over(self, task_id: str, choice: AiChoice, known_events: int) -> bool:
        """Another AI goes on with the next message. known_events: how much of the chat the AI before knows. Not while an AI works."""
        def change(task: Task) -> Task:
            knows = known_events if task.handover_from is None else task.handover_from
            leaving = LeftChat(task.step.conversation, knows if task.step.conversation else 0, task.choice.mode)
            left = {**task.left, task.choice.ai: leaving}
            returning = left.pop(choice.ai, LeftChat(None, 0))
            step = replace(task.step, conversation=returning.conversation)
            changed = replace(task, steps=(*task.steps[:-1], step), choice=choice, left=left,
                              handover_from=returning.seen_events)

            return changed if task.state == ANSWERED else _with_state(changed, STOPPED)

        return self._change_at_rest(task_id, change)

    def _change_at_rest(self, task_id: str, change: Callable[[Task], Task]) -> bool:
        """Changes what an AI's program can only get at its start, and ends the program. The next message starts one."""
        with self._lock:
            task = self._tasks.get(task_id)
            if not task or task.is_active or self._is_stopping:
                return False
            self._save(change(task))
            run = self._runs.pop(task_id, None)
            if run:
                self._runs_to_stop.setdefault(task_id, []).append(run)
        with self._runner_lock(task_id):
            self._stop_ended_runs(task)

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
                begin(self.find(task.id) or task, run)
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

    def report(self, run: Run, task_id: str, state: str, text: str | None = None, details: str | None = None,
               reason: str | None = None, resumes_at: float | None = None, question: Question | None = None) -> None:
        """What a run says about its task. The state counts also when it can't be saved: the page shows the truth."""
        with self._lock:
            task = self._tasks.get(task_id)
            if not task or self._runs.get(task_id) is not run:
                log.info("A run of the task %s that ended before said %r", task_id, state)
                return
            if state == FAILED:
                del self._runs[task_id]
            if question:
                self._questions[task_id] = question
            notice = Notice(task_id, NOTICE_OF_STATE[state]) if state in NOTICE_OF_STATE else None
            self._save_or_log(_with_state(task, state, text, details, reason, resumes_at), notice)
        log.info("The task %s: %s", task_id, state)

    def end_of_run(self, run: Run, task_id: str) -> None:
        with self._lock:
            if self._runs.get(task_id) is run:
                del self._runs[task_id]

    def keep_conversation(self, run: Run, task_id: str, conversation: str | None) -> None:
        with self._lock:
            task = self._tasks.get(task_id)
            if task and self._runs.get(task_id) is run:
                step = replace(task.step, conversation=_writable(conversation))
                is_new_ai_lost = conversation is None and task.handover_from is not None
                self._save_or_log(replace(task, steps=(*task.steps[:-1], step),
                                          handover_from=0 if is_new_ai_lost else task.handover_from))

    def keep_mode(self, run: Run, task_id: str, mode: str) -> None:
        with self._lock:
            task = self._tasks.get(task_id)
            if task and self._runs.get(task_id) is run and task.choice.mode != mode:
                self._save_or_log(replace(task, choice=replace(task.choice, mode=_writable(mode))))

    def end_handover(self, run: Run, task_id: str) -> None:
        with self._lock:
            task = self._tasks.get(task_id)
            if task and self._runs.get(task_id) is run:
                self._save_or_log(replace(task, handover_from=None))

    def keep_worktree(self, task_id: str, worktree: Worktree) -> bool:
        """Adds it, or changes what is known about it. One of the same project whose folder is gone goes."""
        with self._lock:
            task = self._tasks.get(task_id)
            if not task or task.is_closed or task_id in self._without_worktrees:
                return False
            others = tuple(known for known in task.worktrees if known.folder != worktree.folder
                           and (known.project != worktree.project or known.folder.is_dir()))
            self._save_or_log(replace(task, worktrees=(*others, worktree)))

        return True

    def forget_worktree(self, task_id: str, folder: Path) -> None:
        with self._lock:
            task = self._tasks.get(task_id)
            if task:
                left = tuple(known for known in task.worktrees if known.folder != folder)
                self._save_or_log(replace(task, worktrees=left))

    def remove_worktrees(self, task_id: str, remove: Callable[[Worktree], None]) -> bool:
        """Ends the AI, then lets remove delete each worktree the chat made. Raises what remove raises; the ones removed
        before that stay removed. Nothing new starts in the chat meanwhile."""
        self._end_run(task_id, STOPPED)
        with self._runner_lock(task_id):
            task = self.find(task_id)
            if not task or task.is_active:
                return False
            with self._lock:
                self._without_worktrees.add(task_id)
                own_worktrees = self._tasks[task_id].own_worktrees if task_id in self._tasks else []
            try:
                for worktree in own_worktrees:
                    remove(worktree)
                    self.forget_worktree(task_id, worktree.folder)
            except Exception:
                with self._lock:
                    self._without_worktrees.discard(task_id)
                raise

        return True

    def answer(self, task_id: str, question_id: str, answer: Answer) -> bool:
        """The runner is told outside the lock: it reports how the task goes on."""
        with self._lock:
            task, run, question = self._tasks.get(task_id), self._runs.get(task_id), self._questions.get(task_id)
            if not task or not run or not question or question.id != question_id:
                return False
        log.info("Answered the task %s", task_id)

        return self._runner.answer(task, run, question_id, answer)

    def continue_due(self) -> None:
        """Continues every task whose pause is over."""
        now = time.time()
        for task in self.all():
            resumes_at = task.step.resumes_at
            if task.state != PAUSED or resumes_at is None or now < resumes_at + LIMIT_MARGIN_SECONDS:
                continue
            try:
                self.resume(task.id)
            except OSError as error:
                log.error("The paused task %s couldn't continue: %s", task.id, error)

    def stop(self, task_id: str) -> bool:
        """Like Esc: ends the answer, and the chat stays open."""
        with self._lock:
            task, run = self._tasks.get(task_id), self._runs.get(task_id)
            if not task or not run or not task.is_active:
                return False
        if run.has_begun and self._runner.interrupt(task, run):
            return True

        return self._end_run(task_id, STOPPED)

    def stop_background(self, task_id: str, item_id: str) -> bool:
        """Ends one command the AI left running."""
        with self._lock:
            task, run = self._tasks.get(task_id), self._runs.get(task_id)

        return bool(task and run) and self._runner.stop_background(task, run, item_id)

    def interrupt_all(self) -> None:
        """Stops everything that runs, because wfm stops. Nothing starts after this."""
        with self._lock:
            self._is_stopping = True
        for task in self.all():
            if task.is_active:
                self._end_run(task.id, INTERRUPTED)
        if self._runner:
            self._runner.stop_all()

    def _end_run(self, task_id: str, state: str) -> bool:
        """Ends the AI's program and everything it started. The state is for a task that works; False for any other.
        The runner is told outside the lock: it may wait for its threads, and they may be reporting."""
        with self._lock:
            task, run = self._tasks.get(task_id), self._runs.pop(task_id, None)
            if not task or not run:
                return False
            self._runs_to_stop.setdefault(task_id, []).append(run)
            was_active = task.is_active
            if was_active:
                self._save_or_log(_with_state(task, state))
        log.info("The task %s has ended its AI", task_id)
        with self._runner_lock(task_id):
            self._stop_ended_runs(task)

        return was_active

    def close(self, task_id: str) -> bool:
        with self._lock:
            task = self._tasks.get(task_id)
            if not task or task.is_closed or task.is_active:
                return False
            self._save(replace(task, is_closed=True, changed_at=_now()))
        self._end_run(task_id, STOPPED)
        log.info("Closed the task %s", task_id)

        return True

    def mark_seen(self, task_id: str) -> None:
        """The user looks at the task's page."""
        with self._lock:
            task = self._tasks.get(task_id)
            if task and task.is_unseen_answer:
                self._save_or_log(replace(task, is_seen=True))

    def delete(self, task_id: str) -> bool:
        """Ends the task's AI, then deletes its files."""
        self._end_run(task_id, STOPPED)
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
        if task.state != ASKS:
            self._questions.pop(task.id, None)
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
