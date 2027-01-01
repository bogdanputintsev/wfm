"""Runs the AI of each task: one process per task, which stays open between the messages until the chat is closed.

Our code decides when a task is answered: the AI's turn has ended and none of its subagents still works.
Everything the AI says goes into the task's chat (`chat_log`).
"""

from __future__ import annotations

import json
import logging
import secrets
import threading
import time
import traceback
from collections import deque
from dataclasses import asdict, dataclass, replace
from pathlib import Path
from typing import IO, Callable

from wfm.connectors.ai import ADAPTERS, adapter_for
from wfm.core import ai
from wfm.core.ai import Adapter, AiInfo, Answer, ChatOptions, Question
from wfm.core.chat_log import EVENTS_FILE_NAME, ChatLog, ChatLogs
from wfm.core.config import Config
from wfm.core.process_tree import ProcessTree, ProgramMissing
from wfm.core.projects import Project
from wfm.core.tasks import Run, Task

log = logging.getLogger(__name__)

KEPT_ERROR_LINES = 40
ID_PREFIX_BYTES = 4
CLOSE_WAIT_SECONDS = 5
SUBAGENT_RESULT_WAIT_SECONDS = 5
"""How long the AI may take to start the turn that reports what its last subagent found."""
NEXT_TURN_WAIT_SECONDS = 2
"""How long the AI may take to start a turn for a message that came during the last one."""
STOP_WAIT_SECONDS = 10
INFO_WAIT_SECONDS = 20
RULES_FILE_NAMES = ("AGENTS.md", "CLAUDE.md")
WORK_EVENTS = ("text", "toolStarted")
TURN_LIMITS = ("turnStarted", "turnEnded", "stopped", "ended")
ALL_READ_EVENT = "answered"
"""wfm's own event: the AI has finished with everything the user said."""
CONTINUE_TEXT = "Continue where you left off."
STOPPED_TEXT = "I stopped this before you began. It is only context; do it only if what I want now asks for it:"
WANTED_TEXT = "What I want now:"
HALF_CHARACTER_MARK = b"\\ud"


@dataclass
class _Unread:
    """A message of the user the AI hasn't begun to work on."""

    text: str
    was_stopped: bool = False


def _work_left(events: list[dict]) -> tuple[list[_Unread], list[str]]:
    """The user's unread messages, and the commands that were running. A message sent while an earlier one waits or is
    worked on counts as read only after the next tool result, in the next turn, or once the AI has finished: saying it
    twice is better than losing it."""
    readable, late, running, helper_tools = [], [], {}, set()
    is_in_turn = is_new_message = False
    for event in events:
        kind = event.get("kind")
        if event.get("subagent"):
            helper_tools.add(event.get("id"))
            continue
        if kind == "message":
            is_new_message = True
            if not event.get("isFromWfm"):
                (late if is_in_turn or readable else readable).append(_Unread(event.get("text") or ""))
            continue
        if kind in (*WORK_EVENTS, "turnEnded") and is_new_message:
            running, is_new_message = {}, False

        is_own_result = kind == "toolEnded" and event.get("id") not in helper_tools
        is_turn_of_earlier_message = kind == "turnStarted" and bool(readable)
        if (kind in TURN_LIMITS or is_own_result) and not is_turn_of_earlier_message:
            readable, late = readable + late, []
        if kind in TURN_LIMITS:
            is_in_turn = kind == "turnStarted"
        if kind == "stopped":
            readable = [_Unread(message.text, was_stopped=True) for message in readable]
        if kind in WORK_EVENTS:
            readable = []
        if kind == ALL_READ_EVENT:
            readable, late = [], []
        if kind == "toolStarted":
            running[event.get("id")] = event.get("title") or event.get("name")
        elif is_own_result:
            running.pop(event.get("id"), None)

    return readable + late, list(running.values())


def _said_again(messages: list[_Unread]) -> str:
    """Unread messages as one text. One the user stopped is only context once they wrote something after it."""
    stopped = [message.text for message in messages if message.was_stopped]
    wanted = [message.text for message in messages if not message.was_stopped]
    if stopped and wanted:
        stopped = [STOPPED_TEXT, *stopped, WANTED_TEXT]

    return "\n\n".join(stopped + wanted)


def _last_message(events: list[dict]) -> str | None:
    """What the user said last, read or not."""
    return next((event.get("text") for event in reversed(events)
                 if event.get("kind") == "message" and not event.get("isFromWfm")), None)


def _continue_text(events: list[dict]) -> str:
    """What to say to a chat that goes on. The AI may guess wrong about a command that was ended with it, so wfm tells
    it. A message the AI did nothing about yet is said again."""
    unread, running = _work_left(events)
    if unread:
        return _said_again(unread)
    if not running:
        return CONTINUE_TEXT
    names = "\n".join(f"- {name}" for name in running)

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
    """The AI's program of one chat, from its start until it is closed: it stays open between the messages, so the
    commands it left running go on. All its changes happen under its own lock."""

    def __init__(self, task: Task, run: Run, options: ChatOptions, chat: ChatLog):
        self._task = task
        self._run = run
        self._options = options
        self._chat = chat
        self._lock = threading.RLock()
        self._adapter: Adapter | None = None
        self._tree: ProcessTree | None = None
        self._errors: deque[str] = deque(maxlen=KEPT_ERROR_LINES)
        self._questions: dict[str, Question] = {}
        self._id_prefix = f"{secrets.token_hex(ID_PREFIX_BYTES)}-"
        self._subagents: set[str] = set()
        self._first_texts: list[str] = []
        self._answer_text = ""
        self._has_turn_ended = False
        self._has_unread_message = False
        self._is_waiting_for_user = False
        self._is_stopping = False
        self._unwanted_turn_until = 0.0
        self._timer: threading.Timer | None = None
        self._is_over = False

    @property
    def has_ended(self) -> bool:
        return self._is_over and (not self._tree or self._tree.process.returncode is not None)

    def start(self, text: str, is_from_wfm: bool = False, unread: list[_Unread] | None = None) -> None:
        """unread: earlier messages of the user the AI never got to, said again before this one."""
        self._chat.add({"kind": "message", "text": text, "isFromWfm": is_from_wfm})
        self._first_texts.append(_said_again([*(unread or []), _Unread(text)]))
        self._launch(self._options)

    def _launch(self, options: ChatOptions) -> None:
        """A program can take seconds to start, and the user can write or stop meanwhile."""
        if not options.folder.is_dir():
            self._fail(None, ai.FOLDER_MISSING)
            return
        adapter = adapter_for(self._task.choice.ai, options)
        self._errors.clear()
        try:
            tree = ProcessTree(adapter.command(), options.folder, adapter.environment(), adapter.left_out_variables)
        except ProgramMissing:
            self._fail(None, ai.NOT_INSTALLED)
            return
        except OSError as error:
            log.error("The AI of the task %s couldn't start: %s", self._task.id, error)
            self._fail(str(error), None)
            return

        log.info("The AI of the task %s runs as process %s", self._task.id, tree.process.pid)
        with self._lock:
            if self._is_over:
                tree.end()
            self._adapter, self._tree = adapter, tree
            error_reader = threading.Thread(target=self._read_errors, args=(tree,), daemon=True, name="ai-errors")
            error_reader.start()
            threading.Thread(target=self._read, args=(tree, error_reader), daemon=True, name="ai").start()
            self._send(adapter.begin())
            texts, self._first_texts = self._first_texts, []
            self._send(adapter.say("\n\n".join(texts)))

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
        self._chat.add({"kind": "note", "text": what, "unknown": True, "output": line.decode("utf-8", "replace")})

    def _on_exit(self, exit_code: int | None) -> None:
        errors = "\n".join(self._errors)
        if self._is_stopping:
            self._finish_stopped()
            self._end_run()
        elif self._has_turn_ended:
            log.info("The AI of the task %s ended between messages with exit code %s", self._task.id, exit_code)
            if not self._is_waiting_for_user:
                self._finish_answered()
            self._end_run()
        elif self._options.conversation and self._adapter.has_lost_conversation(errors):
            self._start_over()
        else:
            self._fail(f"{errors}\nexit code {exit_code}".strip(), None)

    def _handle(self, event: dict) -> None:
        if self._is_over:
            return
        kind = event["kind"]
        self._chat.add(event)
        if event.get("unknown"):
            log.warning("The task %s: %s", self._task.id, event["text"])

        if kind == "started":
            self._run.has_conversation(event["conversation"])
        elif kind == "text":
            self._answer_text = event["text"]
        elif kind == "turnStarted":
            self._on_turn_start()
        elif kind == "asks":
            question = event["question"]
            self._add_question(replace(question, id=self._id_prefix + question.id))
        elif kind == "questionGone":
            self._remove_question(self._id_prefix + event["id"])
        elif kind == "subagentStarted":
            self._subagents.add(event["id"])
        elif kind == "subagentEnded":
            self._subagents.discard(event["id"])
            if self._is_stopping and self._has_turn_ended and not self._subagents:
                self._finish_stopped()
            else:
                self._settle(SUBAGENT_RESULT_WAIT_SECONDS)
        elif kind == "turnEnded":
            self._on_turn_end(event)

    def _on_turn_start(self) -> None:
        """The AI also starts turns by itself, for example when a command it left running has ended."""
        self._has_turn_ended = False
        if not self._is_stopping:
            self._cancel_timer()
        if self._is_waiting_for_user:
            self._is_waiting_for_user = False
            self._run.works()
        if time.monotonic() < self._unwanted_turn_until:
            self._unwanted_turn_until = 0.0
            self.interrupt()

    def _on_turn_end(self, event: dict) -> None:
        self._has_turn_ended = True
        if self._is_stopping or event["state"] == ai.INTERRUPTED:
            self._finish_stopped()
        elif event["state"] == ai.DONE:
            self._on_done()
        elif event.get("reason") == ai.NO_CONVERSATION and self._options.conversation:
            self._start_over()
        elif event.get("reason") == ai.LIMIT:
            self._questions.clear()
            self._is_waiting_for_user = True
            self._run.paused(event["reason"], event.get("error"), event.get("resetsAt"))
        elif event.get("reason") in ai.PAUSE_REASONS:
            self._close()
            self._run.paused(event["reason"], event.get("error"), event.get("resetsAt"))
            self._run.ended()
        else:
            self._fail(event.get("error"), event.get("reason"))

    def _on_done(self) -> None:
        """A message that came during the turn may get a turn of its own right after."""
        had_unread_message, self._has_unread_message = self._has_unread_message, False
        if self._subagents:
            return
        if had_unread_message:
            self._settle(NEXT_TURN_WAIT_SECONDS)
        else:
            self._finish_answered()

    def _settle(self, wait_seconds: float) -> None:
        """The AI usually starts one more turn now, for example with what its last subagent found; if not, that's it."""
        is_working = not self._has_turn_ended or self._subagents or self._questions
        if not is_working and not self._is_waiting_for_user and not self._is_stopping:
            self._start_timer(wait_seconds, self._on_settled)

    def _on_settled(self) -> None:
        if self._has_turn_ended and not self._subagents and not self._is_waiting_for_user:
            self._finish_answered()

    def _start_timer(self, wait_seconds: float, on_time: Callable[[], None]) -> None:
        def run_if_wanted() -> None:
            with self._lock:
                if timer is self._timer and not self._is_over:
                    self._timer = None
                    on_time()

        self._cancel_timer()
        timer = self._timer = threading.Timer(wait_seconds, run_if_wanted)
        timer.daemon = True
        timer.start()

    def _cancel_timer(self) -> None:
        if self._timer:
            self._timer.cancel()
            self._timer = None

    def _finish_answered(self) -> None:
        self._cancel_timer()
        self._is_waiting_for_user = True
        self._chat.add({"kind": ALL_READ_EVENT})
        self._run.answered(self._answer_text or None)

    def _fail(self, details: str | None, reason: str | None) -> None:
        with self._lock:
            if self._is_over:
                return
            self._close()
            self._run.failed(None, details, reason)

    def _start_over(self) -> None:
        """The AI doesn't have the conversation any more, so a new one begins with what the user said last."""
        log.warning("The AI of the task %s lost its conversation; a new one begins", self._task.id)
        events = self._chat.events()
        text = _said_again(_work_left(events)[0]) or _last_message(events) or self._task.message
        self._chat.add({"kind": "startedOver"})
        self._run.has_conversation(None)
        old_tree, self._tree = self._tree, None
        old_tree.end()
        self._has_turn_ended = False
        self._options = replace(self._options, conversation=None, todo=())
        self._first_texts.append(text)
        self._launch(self._options)

    def _add_question(self, question: Question) -> None:
        self._questions[question.id] = question
        self._is_waiting_for_user = False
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
            self._chat.add({"kind": "answer", "id": ais_id, **asdict(answer)})
            self._send(self._adapter.answer(ais_id, answer))
            self._remove_question(question_id)
            self._settle(SUBAGENT_RESULT_WAIT_SECONDS)

        return True

    def say(self, text: str | None) -> bool:
        """A message of the user; None continues what was stopped. During a turn the AI reads it when it can."""
        with self._lock:
            if self._is_over:
                return False
            is_from_wfm = text is None
            text = _continue_text(self._chat.events()) if is_from_wfm else text
            self._chat.add({"kind": "message", "text": text, "isFromWfm": is_from_wfm})
            if not self._tree:
                self._first_texts.append(text)
                return True
            self._has_unread_message = not self._is_waiting_for_user
            self._unwanted_turn_until = 0.0
            if not self._is_stopping:
                self._cancel_timer()
                self._has_turn_ended = False
            if self._is_waiting_for_user:
                self._is_waiting_for_user = False
                self._run.works()
            self._send(self._adapter.say(text))

        return True

    def interrupt(self) -> bool:
        """Ends the answer like Esc. An AI that doesn't react, or hasn't begun yet, is ended with all it started. Between
        two turns the next one may still come for a message it has; that one is ended too."""
        with self._lock:
            if self._is_over:
                return False
            if self._is_stopping or self._is_waiting_for_user:
                return True
            messages = self._interrupt_messages() if self._tree else None
            if messages is not None:
                self._is_stopping = True
                self._chat.add({"kind": "stopping"})
                self._start_timer(STOP_WAIT_SECONDS, self._end_stopped)
                self._send(messages)
            elif self._tree and (self._has_turn_ended or self._questions):
                self._has_turn_ended = True
                self._finish_stopped()
                self._unwanted_turn_until = time.monotonic() + NEXT_TURN_WAIT_SECONDS
            else:
                self._end_stopped()

        return True

    def _interrupt_messages(self) -> list[dict] | None:
        """None when there is nothing to interrupt."""
        messages = None if self._has_turn_ended else self._adapter.interrupt()
        for subagent in self._subagents:
            messages = (messages or []) + self._adapter.stop_background(subagent)

        return messages

    def _finish_stopped(self) -> None:
        self._cancel_timer()
        self._is_stopping = False
        self._has_unread_message = False
        self._is_waiting_for_user = True
        self._subagents.clear()
        self._questions.clear()
        self._chat.add({"kind": "stopped"})
        self._run.stopped()

    def _end_stopped(self) -> None:
        log.warning("The AI of the task %s didn't stop by itself, so wfm ends it", self._task.id)
        self._finish_stopped()
        self.end()
        self._run.ended()

    def stop_background(self, item_id: str) -> bool:
        with self._lock:
            if self._is_over or not self._tree:
                return False
            self._send(self._adapter.stop_background(item_id))

        return True

    def _end_run(self) -> None:
        self._close()
        self._run.ended()

    def _close(self) -> None:
        """Lets the program end by itself, so it can save its conversation, and ends what is left a moment later."""
        self._is_over = True
        self._cancel_timer()
        self._chat.add({"kind": "ended"})
        if not self._tree:
            return
        self._tree.close_input()
        end_timer = threading.Timer(CLOSE_WAIT_SECONDS, self._tree.end)
        end_timer.daemon = True
        end_timer.start()

    def end(self) -> None:
        """Ends the AI and everything it started, now."""
        with self._lock:
            if not self._is_over:
                self._is_over = True
                self._cancel_timer()
                self._chat.add({"kind": "ended"})
            if self._tree:
                self._tree.end()


class AgentRunner:
    """Does the work of tasks with the AI each one picked (`tasks.Runner`)."""

    def __init__(self, config: Config, chats: ChatLogs):
        self._config = config
        self._chats = chats
        self._lock = threading.Lock()
        self._agents: dict[str, Agent] = {}

    def start(self, task: Task, run: Run) -> None:
        self._begin(task, run, task.message)

    def resume(self, task: Task, run: Run, text: str | None) -> None:
        events = self._chats.of(task.id).events()
        if text is None:
            self._begin(task, run, _continue_text(events), is_from_wfm=True)
        else:
            self._begin(task, run, text, unread=_work_left(events)[0])

    def _begin(self, task: Task, run: Run, text: str, is_from_wfm: bool = False,
               unread: list[_Unread] | None = None) -> None:
        """An AI that failed may still be closing: two of them can't hold one conversation."""
        first, extra = task.projects[0], task.projects[1:]
        chat = self._chats.of(task.id)
        options = ChatOptions(
            folder=first.folder,
            extra_folders=tuple(project.folder for project in extra),
            extra_rules=_rules_of(extra),
            model=task.choice.model,
            effort=task.choice.effort,
            permissions=self._config.value(f"{task.choice.ai}.permissions", first.id),
            conversation=task.step.conversation,
            todo=tuple(chat.todo),
        )
        agent = Agent(task, run, options, chat)
        with self._lock:
            previous = self._agents.pop(task.id, None)
            self._agents = {task_id: known for task_id, known in self._agents.items() if not known.has_ended}
            self._agents[task.id] = agent
        if previous:
            previous.end()
        agent.start(text, is_from_wfm, unread)

    def _agent(self, task: Task) -> Agent | None:
        with self._lock:
            return self._agents.get(task.id)

    def say(self, task: Task, run: Run, text: str | None) -> bool:
        agent = self._agent(task)

        return agent is not None and agent.say(text)

    def interrupt(self, task: Task, run: Run) -> bool:
        agent = self._agent(task)

        return agent is not None and agent.interrupt()

    def stop_background(self, task: Task, run: Run, item_id: str) -> bool:
        agent = self._agent(task)

        return agent is not None and agent.stop_background(item_id)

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
        agent = self._agent(task)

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
