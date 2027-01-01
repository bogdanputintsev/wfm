"""Runs the AI of each task: one process per task, from its first message to its answer.

Our code decides when a task is answered: the AI's turn has ended and none of its subagents still works.
Everything the AI says is kept in the task's folder, one event per line.
"""

from __future__ import annotations

import json
import logging
import secrets
import threading
import time
import traceback
from collections import deque
from dataclasses import asdict, replace
from pathlib import Path
from typing import IO

from wfm.connectors.ai import ADAPTERS, adapter_for
from wfm.core import ai, paths
from wfm.core.ai import Adapter, AiInfo, Answer, ChatOptions, Question
from wfm.core.config import Config
from wfm.core.process_tree import ProcessTree, ProgramMissing
from wfm.core.projects import Project
from wfm.core.tasks import Run, Task

log = logging.getLogger(__name__)

EVENTS_FILE_NAME = "events.jsonl"
KEPT_OUTPUT_CHARACTERS = 100_000
KEPT_ERROR_LINES = 40
ID_PREFIX_BYTES = 4
CLOSE_WAIT_SECONDS = 5
SUBAGENT_RESULT_WAIT_SECONDS = 5
"""How long the AI may take to start the turn that reports what its last subagent found."""
INFO_WAIT_SECONDS = 20
RULES_FILE_NAMES = ("AGENTS.md", "CLAUDE.md")
NOT_KEPT_EVENTS = ("textPart",)
WORK_EVENTS = ("text", "toolStarted")
CONTINUE_TEXT = "Continue where you left off."
HALF_CHARACTER_MARK = b"\\ud"


class EventLog:
    """What happened in a task's chat, in the task's folder."""

    def __init__(self, task_id: str):
        self._file = paths.task_folder(task_id) / EVENTS_FILE_NAME

    def add(self, event: dict) -> None:
        output = event.get("output")
        if isinstance(output, str) and len(output) > KEPT_OUTPUT_CHARACTERS:
            event = {**event, "output": output[:KEPT_OUTPUT_CHARACTERS], "isCut": True}
        line = json.dumps({"at": time.time(), **event}, default=asdict) + "\n"
        try:
            with open(self._file, "a", encoding="utf-8") as events_file:
                events_file.write(line)
        except OSError as error:
            log.error("An event couldn't be saved in %s: %s", self._file, error)

    def all(self) -> list[dict]:
        """Every event; a line cut off by a crash is left out."""
        try:
            lines = self._file.read_text(encoding="utf-8").splitlines()
        except FileNotFoundError:
            return []
        except (OSError, UnicodeDecodeError) as error:
            log.error("%s can't be read: %s", self._file, error)
            return []

        found = []
        for line in lines:
            try:
                found.append(json.loads(line))
            except json.JSONDecodeError:
                log.warning("%s has a broken line", self._file)

        return found


def _continue_text(task: Task, happened: list[dict]) -> str:
    """What to say to a resumed chat. The AI may guess wrong about a command that was ended with it, so wfm tells it.
    A chat that did nothing yet gets the user's message again."""
    if not any(event.get("kind") in WORK_EVENTS for event in happened):
        return task.message

    running, is_new_message = {}, False
    for event in happened:
        if event.get("kind") == "message":
            is_new_message = True
        elif is_new_message and event.get("kind") in (*WORK_EVENTS, "turnEnded"):
            running, is_new_message = {}, False
        if event.get("kind") == "toolStarted":
            running[event.get("id")] = event.get("title") or event.get("name")
        elif event.get("kind") == "toolEnded":
            running.pop(event.get("id"), None)
    if not running:
        return CONTINUE_TEXT
    names = "\n".join(f"- {name}" for name in running.values())

    return f"You were stopped before this was finished, so it may be half done or not even started:\n{names}\n" \
           f"{CONTINUE_TEXT}"


def _read_message(line: bytes) -> dict | None:
    """One message of an AI, None when the line isn't one. Half an emoji is replaced: it can't be saved or shown."""
    try:
        message = json.loads(line)
    except ValueError:
        return None
    if HALF_CHARACTER_MARK in line.lower():
        message = json.loads(json.dumps(message, ensure_ascii=False).encode("utf-8", "replace"))

    return message if isinstance(message, dict) else None


def _rules_of(projects: tuple[Project, ...]) -> str:
    """The rules files of the projects, for an AI that reads only the ones of the folder it starts in."""
    rules = []
    for project in projects:
        rules_file = next((project.folder / name for name in RULES_FILE_NAMES if (project.folder / name).is_file()), None)
        if not rules_file:
            continue
        try:
            rules.append(f"The rules of the project in {project.folder}:\n\n{rules_file.read_text(encoding='utf-8')}")
        except (OSError, UnicodeDecodeError) as error:
            log.error("The rules in %s can't be read: %s", rules_file, error)

    return "\n\n".join(rules)


class Agent:
    """The AI at work on one run of a task. All its changes happen under its own lock."""

    def __init__(self, task: Task, run: Run, options: ChatOptions):
        self._task = task
        self._run = run
        self._options = options
        self._events = EventLog(task.id)
        self._lock = threading.RLock()
        self._adapter: Adapter | None = None
        self._tree: ProcessTree | None = None
        self._errors: deque[str] = deque(maxlen=KEPT_ERROR_LINES)
        self._questions: dict[str, Question] = {}
        self._id_prefix = f"{secrets.token_hex(ID_PREFIX_BYTES)}-"
        self._subagents: set[str] = set()
        self._answer_text = ""
        self._has_turn_ended = False
        self._settle_timer: threading.Timer | None = None
        self._is_over = False

    @property
    def has_ended(self) -> bool:
        return self._is_over and (not self._tree or self._tree.process.returncode is not None)

    def start(self, text: str) -> None:
        with self._lock:
            self._launch(self._options, text)

    def _launch(self, options: ChatOptions, text: str) -> None:
        if not options.folder.is_dir():
            self._fail(None, ai.FOLDER_MISSING)
            return
        self._adapter = adapter_for(self._task.choice.ai, options)
        self._errors.clear()
        try:
            self._tree = ProcessTree(self._adapter.command(), options.folder, self._adapter.environment(),
                                     self._adapter.left_out_variables)
        except ProgramMissing:
            self._fail(None, ai.NOT_INSTALLED)
            return
        except OSError as error:
            log.error("The AI of the task %s couldn't start: %s", self._task.id, error)
            self._fail(str(error), None)
            return

        log.info("The AI of the task %s runs as process %s", self._task.id, self._tree.process.pid)
        self._events.add({"kind": "message", "text": text})
        error_reader = threading.Thread(target=self._read_errors, args=(self._tree,), daemon=True, name="ai-errors")
        error_reader.start()
        threading.Thread(target=self._read, args=(self._tree, error_reader), daemon=True, name="ai").start()
        self._send(self._adapter.begin() + self._adapter.say(text))

    def _send(self, messages: list[dict]) -> None:
        for message in messages:
            self._tree.send(message)

    def _read_errors(self, tree: ProcessTree) -> None:
        with tree.process.stderr as error_output:
            for line in error_output:
                self._errors.append(line.decode("utf-8", "replace").rstrip())

    def _read(self, tree: ProcessTree, error_reader: threading.Thread) -> None:
        try:
            with tree.process.stdout as output:
                for line in output:
                    with self._lock:
                        if tree is self._tree and not self._is_over:
                            self._read_line(line)
        except Exception:
            log.exception("wfm can't follow the AI of the task %s any more", self._task.id)
            with self._lock:
                if tree is self._tree and not self._is_over:
                    self._fail(traceback.format_exc(), None)
        tree.finish(CLOSE_WAIT_SECONDS)
        error_reader.join(CLOSE_WAIT_SECONDS)
        with self._lock:
            if tree is self._tree and not self._is_over:
                self._on_exit(tree.process.returncode)

    def _read_line(self, line: bytes) -> None:
        message = _read_message(line)
        if message is None:
            self._note_unknown("The AI printed a line that isn't a message", line)
            return
        try:
            happened, replies = self._adapter.read(message)
        except Exception:
            log.exception("wfm couldn't understand a message of the AI of the task %s", self._task.id)
            self._note_unknown("wfm couldn't understand a message", line)
            if self._adapter.must_be_understood(message):
                self._fail(traceback.format_exc(), None)
            return
        self._send(replies)
        for event in happened:
            self._handle(event)

    def _note_unknown(self, what: str, line: bytes) -> None:
        """The line itself goes only to the task's folder: it may hold the user's code."""
        log.warning("The task %s: %s; it is kept in %s", self._task.id, what, EVENTS_FILE_NAME)
        self._events.add({"kind": "note", "text": what, "unknown": True, "output": line.decode("utf-8", "replace")})

    def _on_exit(self, exit_code: int | None) -> None:
        errors = "\n".join(self._errors)
        if self._has_turn_ended:
            self._finish_answered()
        elif self._options.conversation and self._adapter.has_lost_conversation(errors):
            self._start_over()
        else:
            self._fail(f"{errors}\nexit code {exit_code}".strip(), None)

    def _handle(self, event: dict) -> None:
        if self._is_over:
            return
        kind = event["kind"]
        if kind not in NOT_KEPT_EVENTS:
            self._events.add(event)
        if event.get("unknown"):
            log.warning("The task %s: %s", self._task.id, event["text"])

        if kind == "started":
            self._run.has_conversation(event["conversation"])
        elif kind == "text":
            self._answer_text = event["text"]
        elif kind == "turnStarted":
            self._has_turn_ended = False
            self._cancel_settling()
        elif kind == "asks":
            question = event["question"]
            self._add_question(replace(question, id=self._id_prefix + question.id))
        elif kind == "questionGone":
            self._remove_question(self._id_prefix + event["id"])
        elif kind == "subagentStarted":
            self._subagents.add(event["id"])
        elif kind == "subagentEnded":
            self._subagents.discard(event["id"])
            self._settle()
        elif kind == "turnEnded":
            self._on_turn_end(event)

    def _on_turn_end(self, event: dict) -> None:
        if event["state"] == ai.DONE:
            self._has_turn_ended = True
            if not self._subagents:
                self._finish_answered()
        elif event["state"] == ai.INTERRUPTED:
            self._fail(None, None)
        elif event.get("reason") == ai.NO_CONVERSATION and self._options.conversation:
            self._start_over()
        elif event.get("reason") in ai.PAUSE_REASONS:
            self._close()
            self._run.paused(event["reason"], event.get("error"), event.get("resetsAt"))
        else:
            self._fail(event.get("error"), event.get("reason"))

    def _settle(self) -> None:
        """After the last subagent the AI usually starts one more turn with what it found; when it doesn't, that's it."""
        if not self._has_turn_ended or self._subagents:
            return
        self._cancel_settling()
        self._settle_timer = threading.Timer(SUBAGENT_RESULT_WAIT_SECONDS, self._on_settled)
        self._settle_timer.daemon = True
        self._settle_timer.start()

    def _on_settled(self) -> None:
        with self._lock:
            if not self._is_over and self._has_turn_ended and not self._subagents:
                self._finish_answered()

    def _cancel_settling(self) -> None:
        if self._settle_timer:
            self._settle_timer.cancel()
            self._settle_timer = None

    def _finish_answered(self) -> None:
        self._close()
        self._run.answered(self._answer_text or None)

    def _fail(self, details: str | None, reason: str | None) -> None:
        self._close()
        self._run.failed(None, details, reason)

    def _start_over(self) -> None:
        """The AI doesn't have the conversation any more, so the task begins again with the user's message."""
        log.warning("The AI of the task %s lost its conversation; the task starts over", self._task.id)
        self._run.has_conversation(None)
        old_tree, self._tree = self._tree, None
        old_tree.end()
        self._options = replace(self._options, conversation=None)
        self._launch(self._options, self._task.message)

    def _add_question(self, question: Question) -> None:
        self._questions[question.id] = question
        if len(self._questions) == 1:
            self._run.asks(question)

    def _remove_question(self, question_id: str) -> None:
        """The page shows one question at a time, the oldest."""
        was_shown = next(iter(self._questions), None) == question_id
        if self._questions.pop(question_id, None) is None or not was_shown:
            return
        following = next(iter(self._questions.values()), None)
        if following:
            self._run.asks(following)
        else:
            self._run.works()

    def answer(self, question_id: str, answer: Answer) -> bool:
        """The ids on the page are of this run only: the AI counts its questions from 0 in every run."""
        ais_id = question_id.removeprefix(self._id_prefix)
        with self._lock:
            if self._is_over or question_id not in self._questions:
                return False
            self._events.add({"kind": "answer", "id": ais_id, **asdict(answer)})
            self._send(self._adapter.answer(ais_id, answer))
            self._remove_question(question_id)

        return True

    def _close(self) -> None:
        """Lets the program end by itself, so it can save its conversation, and ends what is left a moment later."""
        self._is_over = True
        self._cancel_settling()
        if not self._tree:
            return
        self._tree.close_input()
        end_timer = threading.Timer(CLOSE_WAIT_SECONDS, self._tree.end)
        end_timer.daemon = True
        end_timer.start()

    def end(self) -> None:
        """Ends the AI and everything it started, now."""
        with self._lock:
            self._is_over = True
            self._cancel_settling()
            if self._tree:
                self._tree.end()


class AgentRunner:
    """Does the work of tasks with the AI each one picked (`tasks.Runner`)."""

    def __init__(self, config: Config):
        self._config = config
        self._lock = threading.Lock()
        self._agents: dict[str, Agent] = {}

    def start(self, task: Task, run: Run) -> None:
        self._begin(task, run, task.message)

    def resume(self, task: Task, run: Run) -> None:
        text = _continue_text(task, EventLog(task.id).all()) if task.step.conversation else task.message
        self._begin(task, run, text)

    def _begin(self, task: Task, run: Run, text: str) -> None:
        """An AI that answered may still be closing: two of them can't hold one conversation."""
        with self._lock:
            previous = self._agents.pop(task.id, None)
        if previous:
            previous.end()

        first, extra = task.projects[0], task.projects[1:]
        options = ChatOptions(
            folder=first.folder,
            extra_folders=tuple(project.folder for project in extra),
            extra_rules=_rules_of(extra),
            model=task.choice.model,
            effort=task.choice.effort,
            permissions=self._config.value(f"{task.choice.ai}.permissions", first.id),
            conversation=task.step.conversation,
        )
        agent = Agent(task, run, options)
        with self._lock:
            self._agents = {task_id: known for task_id, known in self._agents.items() if not known.has_ended}
            self._agents[task.id] = agent
        agent.start(text)

    def stop(self, task: Task, run: Run) -> None:
        with self._lock:
            agent = self._agents.pop(task.id, None)
        if agent:
            agent.end()

    def stop_all(self) -> None:
        with self._lock:
            agents, self._agents = list(self._agents.values()), {}
        for agent in agents:
            agent.end()

    def answer(self, task: Task, run: Run, question_id: str, answer: Answer) -> bool:
        with self._lock:
            agent = self._agents.get(task.id)

        return agent is not None and agent.answer(question_id, answer)


def ask_info(ai_name: str, folder: Path) -> AiInfo:
    """What the AI says about its models and commands. Starts no chat, so it costs nothing.
    Raises ProgramMissing, or OSError when the AI doesn't say."""
    adapter = ADAPTERS[ai_name](ChatOptions(folder))
    tree = ProcessTree(adapter.info_command(), folder, adapter.environment(), adapter.left_out_variables)
    timer = threading.Timer(INFO_WAIT_SECONDS, tree.end)
    timer.daemon = True
    timer.start()
    threading.Thread(target=_read_to_the_end, args=(tree.process.stderr,), daemon=True, name="ai-info-errors").start()
    try:
        for message in adapter.ask_info():
            tree.send(message)
        for line in tree.process.stdout:
            message = _read_message(line)
            if message is None:
                continue
            for reply in adapter.read(message)[1]:
                tree.send(reply)
            if adapter.info:
                return adapter.info
    except (ValueError, KeyError, TypeError) as error:
        raise OSError(f"{ai_name} said something wfm doesn't understand: {error!r}") from error
    finally:
        timer.cancel()
        tree.end()
        tree.process.stdout.close()

    raise OSError(f"{ai_name} didn't say which models it has")


def _read_to_the_end(output: IO[bytes]) -> None:
    """A program stands still when nobody reads what it prints."""
    with output:
        output.read()
