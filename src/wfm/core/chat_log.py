"""What happened in a task's chat: every event in the task's folder, and the items the chat page draws from them.

Each item has a number, its place in the chat, and a revision that grows with every change. A page says which revision
it has and gets only what is newer, so a long chat costs nothing while the user looks at it.
"""

from __future__ import annotations

import json
import os
import logging
import threading
import time
from copy import deepcopy
from dataclasses import asdict
from pathlib import PurePath
from typing import Callable

from wfm.core import ai, paths

log = logging.getLogger(__name__)

EVENTS_FILE_NAME = "events.jsonl"
KEPT_OUTPUT_CHARACTERS = 100_000
NOT_KEPT_EVENTS = ("textPart", "background", "stopping", "mode", "makingWorktrees")
WORK_DONE_EVENTS = ("toolEnded", "turnEnded", "stopped", "ended", "worktreesMade", "worktreeEntered", "worktreeLeft",
                    "projectsChanged")
"""After these the files of the chat may be different."""
TELL_AFTER_SECONDS = 0.15
"""Text comes in small pieces; the pages hear about several of them at once."""

SENT = "sent"
SAY = "say"
LOOK = "look"
COMMAND = "command"
CHANGE = "change"
SUBAGENT = "subagent"
MARK = "mark"
NOTE = "note"
"""The kinds of items: the user's words, the AI's words, reading and searching in a row, a command, an edit,
a helper of the AI, something that happened to the chat, and a remark of the AI's program."""

RUNNING = "running"
ASKS = "asks"
DONE = "done"
FAILED = "failed"
STOPPED = "stopped"
UNFINISHED = (RUNNING, ASKS)

MARK_EVENTS = ("compacted", "cleared", "startedOver", "stopped")
LOOK_ACTIONS = (ai.READ, ai.SEARCH)


class EventLog:
    """The events of a task, one per line of a file in its folder."""

    def __init__(self, task_id: str):
        self._file = paths.task_folder(task_id) / EVENTS_FILE_NAME
        self._has_whole_lines = False

    def add(self, event: dict) -> None:
        """A line cut off by a crash is ended first, so this event doesn't get lost with it."""
        try:
            with open(self._file, "ab+") as events_file:
                if not self._has_whole_lines and events_file.tell():
                    events_file.seek(-1, os.SEEK_END)
                    if events_file.read(1) != b"\n":
                        events_file.write(b"\n")
                self._has_whole_lines = False
                events_file.write(json.dumps(event).encode("utf-8") + b"\n")
            self._has_whole_lines = True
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
                event = json.loads(line)
            except json.JSONDecodeError:
                log.warning("%s has a broken line", self._file)
                continue
            if isinstance(event, dict):
                found.append(event)

        return found


def _with_cut_output(event: dict) -> dict:
    output = event.get("output")
    if isinstance(output, str) and len(output) > KEPT_OUTPUT_CHARACTERS:
        return {**event, "output": f"{output[:KEPT_OUTPUT_CHARACTERS]}\n…"}

    return event


def answers_text(event: dict, question: dict) -> str:
    """What the user said to a question, as a message of theirs."""
    if event.get("why"):
        return event["why"]
    texts = {asked["id"]: asked["text"] for asked in question.get("questions") or []}
    answers = event.get("answers") or {}

    return "\n\n".join(f"{texts.get(name, name)}\n{', '.join(picked)}" for name, picked in answers.items())


class ChatLog:
    """The chat of one task, as its page shows it. on_change is called after every change, from any thread, and on_work
    before it when files may have changed."""

    def __init__(self, task_id: str, on_change: Callable[[], None], on_work: Callable[[], None]):
        self._on_work = on_work
        self._file = EventLog(task_id)
        self._on_change = on_change
        self._lock = threading.RLock()
        self._items: list[dict] = []
        self._revision = 0
        self._by_id: dict[str, dict] = {}
        self._subagents: dict[str, str] = {}
        self._questions: dict[str, dict] = {}
        self._writing: dict | None = None
        self.todo: list[dict] = []
        self.background: list[dict] = []
        self.usage: dict = {}
        self.working_since: float | None = None
        self.is_stopping = False
        self.is_making_worktrees = False
        self.may_have_changed_files = False
        """The AI edited something or ran a command, itself or through a helper."""
        self.worktree_folders: dict[str, str] = {}
        """Every folder of a worktree it ever worked in, with the name of its project; also of those removed since."""
        for event in self._file.all():
            self._apply_saved(event)
        self._on_ended({})

    def _apply_saved(self, event: dict) -> None:
        """A damaged or older event is skipped, so the rest of the chat still shows."""
        try:
            self._apply(event)
        except (KeyError, TypeError, AttributeError, ValueError) as error:
            log.error("An event of a chat can't be shown (%s: %s): %r", type(error).__name__, error, event.get("kind"))

    def add(self, event: dict) -> None:
        event = {"at": time.time(), **json.loads(json.dumps(_with_cut_output(event), default=asdict))}
        with self._lock:
            if event["kind"] in ("turnEnded", "stopped", "ended") and self._writing:
                self._keep({"at": event["at"], "kind": "text", "text": self._writing["text"]})
            self._keep(event)
        if event["kind"] in WORK_DONE_EVENTS:
            self._on_work()
        self._on_change()

    def _keep(self, event: dict) -> None:
        if event["kind"] not in NOT_KEPT_EVENTS:
            self._file.add(event)
        self._apply_saved(event)

    def events(self) -> list[dict]:
        return self._file.all()

    def latest(self, count: int) -> tuple[list[dict], int]:
        """The newest items, and the revision they are of."""
        with self._lock:
            return [deepcopy(item) for item in self._items[-count:]], self._revision

    def before(self, number: int, count: int) -> list[dict]:
        with self._lock:
            return [deepcopy(item) for item in self._items[max(0, number - count):max(0, number)]]

    def changed(self, revision: int, first_number: int) -> tuple[list[dict], int]:
        """The items that changed after a revision, from the first one the page shows, and the revision now."""
        with self._lock:
            found = [deepcopy(item) for item in self._items[max(0, first_number):] if item["revision"] > revision]
            return found, self._revision

    def item(self, number: int) -> dict | None:
        with self._lock:
            return deepcopy(self._items[number]) if 0 <= number < len(self._items) else None

    def _touch(self, item: dict) -> None:
        self._revision += 1
        item["revision"] = self._revision

    def _add_item(self, kind: str, **values) -> dict:
        item = {"kind": kind, "number": len(self._items), **values}
        self._items.append(item)
        self._touch(item)

        return item

    def _apply(self, event: dict) -> None:
        kind = event.get("kind")
        handler = getattr(self, f"_on_{kind}", None)
        if handler:
            handler(event)
        elif kind in MARK_EVENTS:
            self._add_item(MARK, mark=kind)

    def _on_message(self, event: dict) -> None:
        self._on_turnStarted(event)
        if event.get("isFromWfm"):
            self._add_item(MARK, mark="continued")
        else:
            self._add_item(SENT, text=event["text"])

    def _on_handedOver(self, event: dict) -> None:
        """Another AI goes on. What it gets is missing when it knows everything already."""
        self._add_item(MARK, mark="handedOver", ai=event["ai"], fromAi=event["from"], messages=event.get("messages"),
                       files=event.get("files"), isCut=event.get("isCut"))
        self.todo = []
        self.usage = {}

    def _on_projectsChanged(self, event: dict) -> None:
        self._add_item(MARK, mark="projectsChanged", names=event["names"])

    def _on_makingWorktrees(self, event: dict) -> None:
        self.is_making_worktrees = True

    def _on_worktreesMade(self, event: dict) -> None:
        is_news = self.is_making_worktrees or not event["folders"].keys() <= self.worktree_folders.keys()
        self.is_making_worktrees = False
        self.worktree_folders |= event["folders"]
        if is_news:
            self._add_item(MARK, mark="worktreesMade", names=[event["name"]])

    def _on_worktreeEntered(self, event: dict) -> None:
        self.worktree_folders[event["folder"]] = event["project"]
        self._add_item(MARK, mark="worktreeEntered", names=[PurePath(event["folder"]).name])

    def _on_worktreeLeft(self, event: dict) -> None:
        self._add_item(MARK, mark="worktreeRemoved" if event["isRemoved"] else "worktreeLeft",
                       names=[PurePath(event["folder"]).name])

    def _on_modeRefused(self, event: dict) -> None:
        self._add_item(MARK, mark="modeRefused", ai=event["ai"], mode=event["mode"])

    def _on_modeWaits(self, event: dict) -> None:
        self._add_item(MARK, mark="modeWaits", ai=event["ai"], mode=event["mode"])

    def _on_turnStarted(self, event: dict) -> None:
        self.working_since = self.working_since or event.get("at")

    def _on_textPart(self, event: dict) -> None:
        if self._writing:
            self._writing["text"] += event["text"]
            self._touch(self._writing)
        elif event["text"].strip():
            self._writing = self._add_item(SAY, text=event["text"], isWriting=True)

    def _on_text(self, event: dict) -> None:
        writing, self._writing = self._writing, None
        if writing:
            writing.update(text=event["text"], isWriting=False)
            self._touch(writing)
        elif event["text"].strip():
            self._add_item(SAY, text=event["text"], isWriting=False)

    def _on_toolStarted(self, event: dict) -> None:
        action, title = event.get("action", ai.OTHER), event.get("title") or ""
        self.may_have_changed_files = self.may_have_changed_files or action not in (*LOOK_ACTIONS, ai.DELEGATE)
        line = {"id": event.get("id"), "action": action, "title": title or event.get("name") or "", "state": RUNNING}
        subagent = event.get("subagent")
        if subagent:
            helper = self._by_id.get(self._subagents.get(subagent, subagent)) or self._add_subagent(subagent, "", event)
            helper["actions"].append(line)
            self._touch(helper)
            self._by_id[line["id"]] = helper
            return
        if action in LOOK_ACTIONS:
            last = self._items[-1] if self._items else None
            look = last if last and last["kind"] == LOOK else self._add_item(LOOK, actions=[])
            look["actions"].append(line)
            self._touch(look)
            self._by_id[line["id"]] = look
        elif action == ai.EDIT:
            self._by_id[line["id"]] = self._add_item(CHANGE, id=line["id"], title=line["title"], state=RUNNING,
                                                     changes=event.get("changes") or [])
        elif action == ai.DELEGATE:
            self._by_id[line["id"]] = self._add_subagent(line["id"], title, event)
        else:
            name = "" if action == ai.RUN else event.get("name") or ""
            self._by_id[line["id"]] = self._add_item(COMMAND, id=line["id"], name=name, title=title, state=RUNNING,
                                                     startedAt=event.get("at"), endedAt=None, output="", exitCode=None)

    def _add_subagent(self, subagent_id: str, title: str, event: dict) -> dict:
        helper = self._add_item(SUBAGENT, id=subagent_id, title=title, name=event.get("agent") or "", state=RUNNING,
                                actions=[], startedAt=event.get("at"), endedAt=None, isFollowed=False)
        self._by_id[subagent_id] = helper

        return helper

    def _on_toolEnded(self, event: dict) -> None:
        """What the user stopped stays stopped, also when the AI says later how it ended."""
        item = self._by_id.get(event.get("id"))
        if not item or item.get("state") == STOPPED:
            return
        state = FAILED if event.get("failed") else DONE
        if "actions" in item and item.get("id") != event["id"]:
            for action in item["actions"]:
                if action["id"] == event["id"]:
                    action["state"] = state
        elif item["kind"] == SUBAGENT:
            if not item["isFollowed"] or event.get("failed"):
                item.update(state=state, endedAt=event.get("at"))
        else:
            item["state"] = state
            if item["kind"] == CHANGE:
                item["changes"] = event.get("changes") or item["changes"]
                item["problem"] = event.get("output") if event.get("failed") else None
            else:
                item.update(endedAt=event.get("at"), output=event.get("output") or "", exitCode=event.get("exitCode"))
        self._touch(item)

    def _on_subagentStarted(self, event: dict) -> None:
        tool = event.get("tool")
        if tool:
            self._subagents[event["id"]] = tool
        helper = self._by_id.get(tool or event["id"]) or self._add_subagent(event["id"], event.get("title") or "", event)
        if helper["kind"] == SUBAGENT:
            helper.update(isFollowed=True, state=RUNNING)
            self._touch(helper)

    def _on_subagentEnded(self, event: dict) -> None:
        helper = self._by_id.get(self._subagents.get(event["id"], event["id"]))
        if helper and helper["kind"] == SUBAGENT:
            helper.update(state=DONE, endedAt=event.get("at"))
            self._touch(helper)

    def _on_asks(self, event: dict) -> None:
        question = event.get("question") or {}
        self._questions[question.get("id")] = question
        if question.get("kind") == ai.PLAN:
            self._add_item(SAY, text=question.get("detail") or "", isWriting=False)
        self._set_asked_state(question, ASKS)

    def _on_answer(self, event: dict) -> None:
        question = self._questions.pop(event.get("id"), {})
        self._set_asked_state(question, RUNNING)
        said = answers_text(event, question)
        if said:
            self._add_item(SENT, text=said)

    def _on_questionGone(self, event: dict) -> None:
        self._set_asked_state(self._questions.pop(event.get("id"), {}), RUNNING)

    def _set_asked_state(self, question: dict, state: str) -> None:
        """The command or edit a permission is about waits while the user is asked."""
        item = self._by_id.get(question.get("tool"))
        if item and item.get("state") in UNFINISHED and item["kind"] in (COMMAND, CHANGE):
            item["state"] = state
            self._touch(item)

    def _on_todo(self, event: dict) -> None:
        self.todo = event.get("items") or []

    def _on_background(self, event: dict) -> None:
        since = {item["id"]: item["since"] for item in self.background}
        self.background = [{**item, "since": since.get(item["id"], event.get("at"))} for item in event.get("items") or []]

    def _on_usage(self, event: dict) -> None:
        self.usage = {name: event.get(name) for name in ("used", "context") if event.get(name)} or self.usage

    def _on_refused(self, event: dict) -> None:
        self._add_item(NOTE, title=event.get("title") or "", text=event.get("text") or "", isRefused=True)

    def _on_note(self, event: dict) -> None:
        if not event.get("unknown"):
            self._add_item(NOTE, title="", text=event.get("text") or "", isRefused=False)

    def _on_stopping(self, event: dict) -> None:
        self.is_stopping = True

    def _on_turnEnded(self, event: dict) -> None:
        self._end_work()
        if event.get("state") == ai.FAILED:
            self._stop_unfinished()

    def _on_stopped(self, event: dict) -> None:
        """The user stopped the answer."""
        self._end_work()
        self._stop_unfinished()
        if not self._items or self._items[-1].get("mark") != "stopped":
            self._add_item(MARK, mark="stopped")

    def _on_ended(self, event: dict) -> None:
        """The AI's program has ended, and everything it left running with it."""
        self.background = []
        self._end_work()
        self._stop_unfinished()

    def _end_work(self) -> None:
        self._writing = None
        self.working_since = None
        self.is_stopping = False
        self.is_making_worktrees = False

    def _stop_unfinished(self) -> None:
        """Everything but the commands that run on by themselves."""
        self._writing = None
        self._questions = {}
        left_running = {item.get("tool") for item in self.background} - {None}
        for item in self._items:
            if item.get("id") in left_running:
                continue
            is_changed = item.get("state") in UNFINISHED or item.get("isWriting")
            if item.get("state") in UNFINISHED:
                item["state"] = STOPPED
            if item.get("isWriting"):
                item["isWriting"] = False
            for action in item.get("actions") or []:
                if action["state"] == RUNNING:
                    action["state"] = STOPPED
                    is_changed = True
            if is_changed:
                self._touch(item)


class ChatLogs:
    """The chats that were opened or worked since wfm started. tell hears the id of a task whose chat changed, and
    tell_work that of one whose files may have."""

    def __init__(self):
        self.tell_work: Callable[[str], None] = lambda task_id: None
        self.tell: Callable[[str], None] = lambda task_id: None
        self._lock = threading.Lock()
        self._logs: dict[str, ChatLog] = {}
        self._to_tell: set[str] = set()

    def of(self, task_id: str) -> ChatLog:
        with self._lock:
            if task_id not in self._logs:
                self._logs[task_id] = ChatLog(task_id, lambda: self._on_change(task_id),
                                                   lambda: self.tell_work(task_id))

            return self._logs[task_id]

    def has_background(self, task_id: str) -> bool:
        """The AI of this chat left something running. A chat nobody opened since wfm started can't have any."""
        with self._lock:
            chat = self._logs.get(task_id)

        return chat is not None and bool(chat.background)

    def keep_only(self, task_ids: set[str]) -> None:
        """Lets go of the chats of deleted tasks."""
        with self._lock:
            self._logs = {task_id: chat for task_id, chat in self._logs.items() if task_id in task_ids}

    def _on_change(self, task_id: str) -> None:
        with self._lock:
            if task_id in self._to_tell:
                return
            self._to_tell.add(task_id)
        timer = threading.Timer(TELL_AFTER_SECONDS, self._tell, args=(task_id,))
        timer.daemon = True
        timer.start()

    def _tell(self, task_id: str) -> None:
        with self._lock:
            self._to_tell.discard(task_id)
        self.tell(task_id)
