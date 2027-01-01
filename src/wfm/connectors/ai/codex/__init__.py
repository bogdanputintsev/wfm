"""Codex."""

from __future__ import annotations

from functools import partial

from wfm.connectors.ai.codex.adapter import (COMMAND_PREFIX, COMPACT_COMMAND, PLAN_COMMAND, PROGRAM, REVIEW_COMMAND,
                                             STOP_COMMAND, CodexAdapter)
from wfm.core import ai, worktrees
from wfm.core.ai import AiInfo, Connector
from wfm.core.processes import Result

OWN_RULES_FILE = "AGENTS.override.md"
"""Codex copies it into every worktree it makes."""
COMMANDS_WITHOUT_TEXT = (COMPACT_COMMAND, STOP_COMMAND)
COMMANDS_BETWEEN_ANSWERS = (COMPACT_COMMAND, REVIEW_COMMAND, PLAN_COMMAND)


def _is_logged_in(result: Result) -> bool | None:
    return result.worked


def _command_problem(name: str, arguments: str, info: AiInfo, is_working: bool) -> str | None:
    """Codex's model only pretends to run a command it gets as text, so one wfm can't send is never sent."""
    command = f"{COMMAND_PREFIX}{name}"
    if command not in (*COMMANDS_BETWEEN_ANSWERS, STOP_COMMAND):
        return "command.unknown"
    if command in COMMANDS_WITHOUT_TEXT and arguments:
        return "command.noText"
    if command in COMMANDS_BETWEEN_ANSWERS and is_working:
        return "command.whileWorking"

    return None


CONNECTOR = Connector(
    name="Codex",
    adapter=CodexAdapter,
    program=PROGRAM,
    login_status_command=(PROGRAM, "login", "status"),
    is_logged_in=_is_logged_in,
    login_command="codex login",
    permissions=ai.PERMISSION_MODES,
    command_problem=_command_problem,
    rules_files=("AGENTS.md",),
    make_worktree=partial(worktrees.make_with_git, always_copied=(OWN_RULES_FILE,)),
)
