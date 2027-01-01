"""What wfm and an AI connector agree on. The rest of the app never sees which AI runs.

An adapter only translates: the AI's messages into wfm's own events, and what the user does into the AI's messages.
It starts nothing and reads nothing by itself, so recorded messages are enough to test it.

An event is a dict with "kind" and these fields:
    started        conversation (the AI's own id, for resume), model
    text           text: a finished message of the AI
    textPart       text: a piece of a message while it is written
    thinking       text
    toolStarted    id, name, action (what kind of work), title (one line: the command or the file), subagent,
                   changes [{path, diff}] of an edit, agent (the kind of helper the AI starts)
    toolEnded      id, output, failed, exitCode, changes (what an edit really changed)
    asks           question (a Question)
    questionGone   id: the AI doesn't wait for this answer any more
    todo           items [{id, text, state (todo, running or done)}]
    subagentStarted, subagentEnded   id, title, tool (the id of the tool call that started it)
    background     items [{id, title, tool}]: every command that runs on by itself now; tool: the id of the tool call
                   that still counts as running with it, if any
    mode           mode
    compacted, cleared
    usage          input, output, cost, used (tokens in the conversation now), context (how many fit)
    refused        title, text: the AI or wfm refused an action without asking the user
    note           text: anything the user may want to know, also a message wfm doesn't understand
    turnStarted
    turnEnded      state (done, interrupted or failed), reason (a failure wfm knows), error, resetsAt
"""

from __future__ import annotations

import json
from dataclasses import dataclass, field
from pathlib import Path
from typing import Protocol

FOLLOW_AI = "follow"
ALWAYS_ASK = "ask"
AUTO = "auto"
PERMISSION_MODES = (FOLLOW_AI, ALWAYS_ASK, AUTO)
"""Who decides what the AI may do: the AI's own setting, the user every time, or the AI's own reviewer."""

NORMAL_MODE = "normal"
PLAN_MODE = "plan"

DONE = "done"
INTERRUPTED = "interrupted"
FAILED = "failed"

LIMIT = "limit"
LOGIN = "login"
MODEL = "model"
NOT_INSTALLED = "notInstalled"
FOLDER_MISSING = "folderMissing"
NO_CONVERSATION = "noConversation"
PAUSE_REASONS = (LIMIT, LOGIN)
"""Reasons outside the work: the task pauses instead of failing."""
REASONS = (LIMIT, LOGIN, MODEL, NOT_INSTALLED, FOLDER_MISSING, NO_CONVERSATION)

PERMISSION = "permission"
QUESTIONS = "questions"
PLAN = "plan"

READ = "read"
SEARCH = "search"
EDIT = "edit"
RUN = "run"
DELEGATE = "delegate"
OTHER = "other"
"""What a tool does, whatever the AI calls it."""

ALLOW = "allow"
ALLOW_ALWAYS = "always"
ALLOW_FOR_SESSION = "session"
DENY = "deny"


@dataclass(frozen=True)
class ChatOptions:
    """How a chat starts. model and effort: None is the AI's own default. conversation: the one to go on with.
    extra_rules: the rules files of the extra folders, for an AI that doesn't read them itself.
    todo: the AI's to-do list so far, for an AI that only says what changes in it."""

    folder: Path
    extra_folders: tuple[Path, ...] = ()
    extra_rules: str = ""
    model: str | None = None
    effort: str | None = None
    permissions: str = FOLLOW_AI
    mode: str = NORMAL_MODE
    conversation: str | None = None
    todo: tuple[dict, ...] = ()


@dataclass(frozen=True)
class Choice:
    """One answer to a permission question. subject: what "don't ask again" is about, in the AI's own words."""

    id: str
    subject: str | None = None


@dataclass(frozen=True)
class AskedQuestion:
    """One question of the AI. options: (label, detail) to pick from; without options the user writes."""

    id: str
    text: str
    options: tuple[tuple[str, str], ...] = ()
    many: bool = False


@dataclass(frozen=True)
class Question:
    """What the AI waits for. kind: a permission, its own questions, or a plan to approve.
    title: the tool; detail: the exact command, the change or the plan; why: the AI's own words.
    can_say_why: a Deny can tell the AI what to do instead. tool: the id of the tool call it is about.
    changes: the edit it is about, [{path, diff}]; detail then holds only what the edit doesn't show."""

    id: str
    kind: str
    title: str = ""
    detail: str = ""
    why: str = ""
    choices: tuple[Choice, ...] = ()
    questions: tuple[AskedQuestion, ...] = ()
    can_say_why: bool = False
    tool: str | None = None
    changes: tuple[dict, ...] = ()


@dataclass(frozen=True)
class Answer:
    """The user's answer. choice: for a permission or a plan (allow or deny); answers: by question id."""

    choice: str = ALLOW
    why: str = ""
    answers: dict[str, list[str]] = field(default_factory=dict)


@dataclass(frozen=True)
class Model:
    """A model as the AI names it; efforts it can work with, none when it has no such choice."""

    id: str
    name: str
    detail: str = ""
    efforts: tuple[str, ...] = ()


@dataclass(frozen=True)
class AiInfo:
    """What an AI says about itself. default_efforts: what its own default model can work with.
    needs_sandbox: it has a sandbox that isn't set up on this computer."""

    models: tuple[Model, ...] = ()
    default_efforts: tuple[str, ...] = ()
    commands: tuple[tuple[str, str], ...] = ()
    needs_sandbox: bool = False

    def efforts_of(self, model: str | None) -> tuple[str, ...]:
        """The efforts of a model, None for the default one; none for a model the AI doesn't list."""
        if model is None:
            return self.default_efforts

        return next((known.efforts for known in self.models if known.id == model), ())


def fields_text(fields: dict) -> str:
    """Every field of what the AI wants to do, one per line."""
    return "\n".join(f"{name}: {value if isinstance(value, str) else json.dumps(value, ensure_ascii=False)}"
                     for name, value in fields.items())


class CommandNotSupported(Exception):
    """The AI has no such command here."""


class Adapter(Protocol):
    """Speaks with one running process of an AI. Every method that returns a list gives the messages to send next.
    left_out_variables: environment variables the AI must not inherit from wfm."""

    left_out_variables: tuple[str, ...]

    def command(self) -> list[str]: ...

    def info_command(self) -> list[str]:
        """The program to start for `ask_info`."""

    def environment(self) -> dict[str, str]: ...

    def begin(self) -> list[dict]:
        """The first messages, before the user's."""

    def read(self, message: dict) -> tuple[list[dict], list[dict]]:
        """One message of the AI: the events it means, and what to send back right away."""

    def must_be_understood(self, message: dict) -> bool:
        """The task would hang without this message: the AI waits for its answer, or its turn ends with it."""

    def has_lost_conversation(self, errors: str) -> bool:
        """The AI ended because it doesn't have the conversation to resume. errors: what it printed."""

    def say(self, text: str) -> list[dict]: ...

    def answer(self, question_id: str, answer: Answer) -> list[dict]: ...

    def interrupt(self) -> list[dict] | None:
        """Like Esc: the turn ends and the AI listens. None when no turn runs."""

    def stop_background(self, item_id: str) -> list[dict]:
        """Ends a command that runs on by itself, or a subagent."""

    def set_mode(self, mode: str) -> list[dict]: ...

    def set_model(self, model: str | None, effort: str | None) -> list[dict]: ...

    def run_command(self, name: str, arguments: str = "") -> list[dict]:
        """A command of the AI's own / menu. Raises CommandNotSupported."""

    def ask_info(self) -> list[dict]:
        """Asks what the AI can do, without starting a chat; `info` has it once it is complete."""

    @property
    def info(self) -> AiInfo | None: ...
