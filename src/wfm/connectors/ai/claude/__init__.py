"""Claude Code."""

from __future__ import annotations

import json

from wfm.connectors.ai.claude.adapter import AUTO_MODE, MANUAL_MODE, PROGRAM, ClaudeAdapter, make_worktree
from wfm.core import ai
from wfm.core.ai import AiInfo, Connector
from wfm.core.processes import Result

TERMINAL_COMMANDS = ("color", "diff", "doctor", "focus", "help", "memory", "reload-plugins", "status", "theme")
"""What Claude Code answers with "isn't available in this environment" (docs/architecture/test-findings.md)."""


def _is_logged_in(result: Result) -> bool | None:
    """Reads only "loggedIn"; the rest of the answer (the account) is never kept."""
    try:
        logged_in = json.loads(result.output).get("loggedIn")
    except (ValueError, AttributeError):
        return None

    return logged_in if isinstance(logged_in, bool) else None


def _command_problem(name: str, arguments: str, info: AiInfo, is_working: bool) -> str | None:
    is_terminal_only = name in TERMINAL_COMMANDS or name in info.terminal_commands

    return "command.onlyInTerminal" if is_terminal_only else None


CONNECTOR = Connector(
    name="Claude Code",
    adapter=ClaudeAdapter,
    program=PROGRAM,
    login_status_command=(PROGRAM, "auth", "status"),
    is_logged_in=_is_logged_in,
    login_command="claude auth login",
    permissions=ai.PERMISSION_MODES,
    mode_of_permissions={ai.ALWAYS_ASK: MANUAL_MODE, ai.AUTO: AUTO_MODE},
    command_problem=_command_problem,
    make_worktree=make_worktree,
)
