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
    mode           mode (the id of the one it works in now)
    worktreeEntered   folder, branch, askedAt: the AI works in this worktree from now on. askedAt: when it was allowed to
                   make a new one, None when it asked for one that was there
    worktreeLeft   folder, isRemoved: it is back where it was before
    modeRefused    mode: the AI can't work in it here and stays in its current one
    modeWaits      mode: the AI works in it only once its current answer is finished; comes with `mode`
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
from typing import Callable, Protocol

from wfm.core.processes import Result
from wfm.core.worktrees import Maker

FOLLOW_AI = "follow"
ALWAYS_ASK = "ask"
AUTO = "auto"
PERMISSION_MODES = (FOLLOW_AI, ALWAYS_ASK, AUTO)
"""Who decides what the AI may do: the AI's own setting, the user every time, or the AI's own reviewer."""

DONE = "done"
INTERRUPTED = "interrupted"
FAILED = "failed"

LIMIT = "limit"
LOGIN = "login"
MODEL = "model"
NOT_INSTALLED = "notInstalled"
FOLDER_MISSING = "folderMissing"
NO_CONVERSATION = "noConversation"
NO_WORKTREE = "noWorktree"
PAUSE_REASONS = (LIMIT, LOGIN)
"""Reasons outside the work: the task pauses instead of failing."""
REASONS = (LIMIT, LOGIN, MODEL, NOT_INSTALLED, FOLDER_MISSING, NO_CONVERSATION, NO_WORKTREE)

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
    mode: the id of one of its modes, None for the one it starts in by itself.
    extra_rules: the rules files of the extra folders, for an AI that doesn't read them itself.
    todo: the AI's to-do list so far, for an AI that only says what changes in it."""

    folder: Path
    extra_folders: tuple[Path, ...] = ()
    extra_rules: str = ""
    model: str | None = None
    effort: str | None = None
    permissions: str = FOLLOW_AI
    mode: str | None = None
    conversation: str | None = None
    todo: tuple[dict, ...] = ()


@dataclass(frozen=True)
class Choice:
    """One answer to a permission or a plan. subject: what "don't ask again" is about, in the AI's own words.
    text_key, detail_key: what to show, from the connector's own texts; without them wfm's usual words."""

    id: str
    subject: str | None = None
    text_key: str | None = None
    detail_key: str | None = None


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
    title_key: what to ask instead of wfm's usual words, from the connector's own texts.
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
    title_key: str | None = None


@dataclass(frozen=True)
class Answer:
    """The user's answer. choice: the id of the picked one, for a permission or a plan; answers: by question id."""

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
class Mode:
    """A way the AI works, as the AI names it. detail_key: what it means, from the connector's own texts.
    is_plan: it only reads and makes a plan."""

    id: str
    name: str
    detail_key: str | None = None
    is_plan: bool = False


@dataclass(frozen=True)
class Command:
    """A command or skill of the AI. name: as the user types it, with its "/" or "$".
    source: where it comes from (a plugin, a project), when it isn't the AI's own."""

    name: str
    detail: str = ""
    source: str = ""


@dataclass(frozen=True)
class AiInfo:
    """What an AI says about itself. default_efforts: what its own default model can work with. default_mode: the mode
    it starts in by itself. terminal_commands: what it says works only in its own terminal. notes: what the user should
    know about it on this computer, as keys of the connector's own texts."""

    models: tuple[Model, ...] = ()
    default_efforts: tuple[str, ...] = ()
    commands: tuple[Command, ...] = ()
    terminal_commands: tuple[str, ...] = ()
    modes: tuple[Mode, ...] = ()
    default_mode: str | None = None
    notes: tuple[str, ...] = ()

    def efforts_of(self, model: str | None) -> tuple[str, ...]:
        """The efforts of a model, None for the default one; none for a model the AI doesn't list."""
        if model is None:
            return self.default_efforts

        return next((known.efforts for known in self.models if known.id == model), ())


def fields_text(fields: dict) -> str:
    """Every field of what the AI wants to do, one per line."""
    return "\n".join(f"{name}: {value if isinstance(value, str) else json.dumps(value, ensure_ascii=False)}"
                     for name, value in fields.items())


def info_from_json(data: dict) -> AiInfo:
    """What `dataclasses.asdict` made of an AiInfo. Raises KeyError, TypeError or ValueError when it isn't one."""
    return AiInfo(
        models=tuple(Model(**{**model, "efforts": tuple(model["efforts"])}) for model in data["models"]),
        default_efforts=tuple(data["default_efforts"]),
        commands=tuple(Command(**command) for command in data["commands"]),
        terminal_commands=tuple(data["terminal_commands"]),
        modes=tuple(Mode(**mode) for mode in data["modes"]),
        default_mode=data["default_mode"],
        notes=tuple(data["notes"]),
    )


Outcome = tuple[list[dict], list[dict]]
"""What a call of an adapter leads to: the events it means, and the messages to send to the AI."""


class Adapter(Protocol):
    """Speaks with one running process of an AI. A method that returns a list gives the messages to send next.
    left_out_variables: environment variables the AI must not inherit from wfm."""

    left_out_variables: tuple[str, ...]

    def command(self) -> list[str]: ...

    def info_command(self) -> list[str]:
        """The program to start for `ask_info`."""

    def environment(self) -> dict[str, str]: ...

    def begin(self) -> list[dict]:
        """The first messages, before the user's."""

    def read(self, message: dict) -> Outcome:
        """One message of the AI."""

    def must_be_understood(self, message: dict) -> bool:
        """The task would hang without this message: the AI waits for its answer, or its turn ends with it."""

    def has_lost_conversation(self, errors: str) -> bool:
        """The AI ended because it doesn't have the conversation to resume. errors: what it printed."""

    def say(self, text: str) -> Outcome:
        """What the user wrote, also a command of the AI's own."""

    def answer(self, question_id: str, answer: Answer) -> Outcome: ...

    def interrupt(self) -> list[dict] | None:
        """Like Esc: the turn ends and the AI listens. None when no turn runs."""

    def stop_background(self, item_id: str) -> list[dict]:
        """Ends a command that runs on by itself, or a subagent."""

    def set_mode(self, mode: str) -> Outcome:
        """Also while it works. The event `mode` or `modeRefused` tells how it went."""

    def set_model(self, model: str | None, effort: str | None) -> list[dict]:
        """Also while it works; None is the AI's own default."""

    def ask_info(self) -> list[dict]:
        """Asks what the AI can do, without starting a chat; `info` has it once it is complete."""

    @property
    def info(self) -> AiInfo | None:
        """What the AI says it can do; a chat's own one also knows the commands of its projects."""


def no_command_problem(name: str, arguments: str, info: AiInfo, is_working: bool) -> str | None:
    """For an AI that takes every command as text."""
    return None


@dataclass(frozen=True)
class Connector:
    """Everything wfm knows about an AI: each folder in `wfm/connectors/ai` has one, as CONNECTOR.

    adapter: speaks with the AI's program. program: what has to be installed.
    login_status_command and is_logged_in: how to ask it about its login, and how to read the answer (None: it doesn't
    say). login_command: what the user runs to log in.
    permissions: the PERMISSION_MODES it can work with; each has its text "permissions.<mode>" in the connector's locales.
    mode_of_permissions: the mode a chat starts in, where the setting decides that and not the AI itself.
    command_problem: why a command can't run now, as a key of the connector's own texts ({command} is its name).
    rules_files: what to hand over from the chat's other projects, the first one found; empty when the AI reads them.
    make_worktree: makes a worktree like the AI does itself, None when it can't work in one; where it starts is the text
    "worktree.detail" in the connector's locales."""

    name: str
    adapter: Callable[[ChatOptions], Adapter]
    program: str
    login_status_command: tuple[str, ...]
    is_logged_in: Callable[[Result], bool | None]
    login_command: str
    permissions: tuple[str, ...] = (FOLLOW_AI,)
    mode_of_permissions: dict[str, str] = field(default_factory=dict)
    command_problem: Callable[[str, str, AiInfo, bool], str | None] = no_command_problem
    rules_files: tuple[str, ...] = ()
    make_worktree: Maker | None = None

    def start_mode(self, info: AiInfo, permissions: str) -> str | None:
        """The mode a chat starts in when the user picks none."""
        return self.mode_of_permissions.get(permissions, info.default_mode)
