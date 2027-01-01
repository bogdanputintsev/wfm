"""What the message box offers while the user types: commands and skills after "/", files of the projects after "@".

Names and descriptions come from repositories, so they are only ever shown as plain text.
"""

from __future__ import annotations

import heapq
import logging
import re
import threading
import time
from dataclasses import replace
from http import HTTPStatus
from pathlib import Path
from typing import TYPE_CHECKING

from wfm.core import git
from wfm.core.ai import AiInfo, Command
from wfm.core.api import ApiError, text_value
from wfm.core.connectors import AIS, ai_text
from wfm.core.projects import Project, ProjectList
from wfm.core.texts import text

if TYPE_CHECKING:
    from wfm.core.app import App

log = logging.getLogger(__name__)

COMMANDS = "commands"
FILES = "files"
TYPED_COMMAND = re.compile(r"/([A-Za-z0-9][\w:.-]*)(?:\s+(.*))?", re.DOTALL)
"""A path like /usr/bin is no command."""
DIFF_COMMAND = "/diff"
"""wfm's own command in a chat, for every AI: it opens the Changes panel."""
MAX_FILES = 20
MAX_DETAIL_CHARACTERS = 300
FILES_MAX_AGE_SECONDS = 30
QUOTE = '"'
NOT_A_MATCH = 4


def _plain(shown: str) -> str:
    """One line without the invisible characters that could make it look like something else."""
    return "".join(character if character.isprintable() else " " for character in shown).strip()[:MAX_DETAIL_CHARACTERS]


def _command_rank(command: Command, query: str) -> int | None:
    """Lower is better; None: no match. A plugin's command is found by its own name too."""
    name = command.name[1:].lower()
    if name == query:
        return 0
    if name.startswith(query):
        return 1
    if name.rpartition(":")[2].startswith(query):
        return 2

    return 3 if query in name else None


def find_commands(info: AiInfo, query: str) -> list[dict]:
    """The commands in the AI's own order, those that begin with the query first."""
    usable = [command for command in info.commands
              if command.name.isprintable() and " " not in command.name and command.name[1:] not in info.terminal_commands]
    ranked = [(_command_rank(command, query.lower()), command) for command in usable]
    found = sorted([(rank, command) for rank, command in ranked if rank is not None], key=lambda pair: pair[0])

    return [{"name": command.name, "detail": _plain(command.detail), "source": _plain(command.source), "insert": command.name}
            for _, command in found]


class ProjectFiles:
    """The files of each project as git knows them, without the ignored ones. Kept for a moment while the user types."""

    def __init__(self):
        self._lock = threading.Lock()
        self._known: dict[Path, tuple[float, list[str]]] = {}

    def of(self, folder: Path) -> list[str]:
        with self._lock:
            read_at, files = self._known.get(folder, (None, []))
            if read_at is None or time.monotonic() - read_at > FILES_MAX_AGE_SECONDS:
                files = self._read(folder)
                self._known[folder] = (time.monotonic(), files)

            return files

    @staticmethod
    def _read(folder: Path) -> list[str]:
        result = git.run(folder, "ls-files", "--cached", "--others", "--exclude-standard", "-z")
        if not result or not result.worked:
            log.warning("The files of %s can't be listed: %s", folder, result.errors.strip() if result else "git is missing")
            return []

        return [path for path in dict.fromkeys(result.output.split("\0")) if path and path.isprintable() and QUOTE not in path]


def _has_in_order(path: str, query: str) -> bool:
    characters = iter(path)

    return all(character in characters for character in query)


def _file_rank(path: str, query: str) -> tuple[int, int]:
    """Lower is better: the file's name begins with the query, holds it, the path holds it, or only its characters."""
    lowered = path.lower()
    name = lowered.rpartition("/")[2]
    if name.startswith(query):
        rank = 0
    elif query in name:
        rank = 1
    elif query in lowered:
        rank = 2
    else:
        rank = 3 if _has_in_order(lowered, query) else NOT_A_MATCH

    return rank, len(path)


def _reference(project: Project, path: str, is_first: bool) -> str:
    """How the AI finds the file: it works in the first project's folder."""
    full_path = path if is_first else (project.folder / path).as_posix()

    return f'@{QUOTE}{full_path}{QUOTE}' if " " in full_path else f"@{full_path}"


def find_files(files: ProjectFiles, trusted: ProjectList, projects: list[Project], query: str) -> list[dict]:
    """The files that fit best, over all projects of the chat that are still in the user's list. projects: each with the
    folder the AI works in."""
    query = query.lower().replace("\\", "/")
    ranked = ((*_file_rank(path, query), number, path)
              for number, project in enumerate(projects) if trusted.find(project.id) and not project.is_missing
              for path in files.of(project.folder))
    best = heapq.nsmallest(MAX_FILES, (found for found in ranked if found[0] != NOT_A_MATCH))

    return [{"name": path, "detail": "", "source": _plain(projects[number].name) if len(projects) > 1 else "",
             "insert": _reference(projects[number], path, number == 0)} for _, _, number, path in best]


def _home_projects(app: App, data: dict) -> list[Project]:
    picked = [app.projects.find(project_id) for project_id in text_value(data, "projects").split()]

    return [project for project in picked if project]


def suggestions(app: App, data: dict) -> dict:
    """"kind" and "query", and the chat's "task", or Home's picked "ai" and "projects". Only folders the user trusts."""
    kind, query = text_value(data, "kind"), text_value(data, "query")
    if kind not in (COMMANDS, FILES):
        raise ApiError(HTTPStatus.BAD_REQUEST, text("error.brokenRequest"))
    task = app.tasks.find(text_value(data, "task")) if data.get("task") else None
    if data.get("task") and not task:
        raise ApiError(HTTPStatus.NOT_FOUND, text("task.changedMeanwhile"))

    projects = [replace(project, folder=task.folder_of(project)) for project in task.projects] if task \
        else _home_projects(app, data)
    if kind == FILES:
        return {"items": find_files(app.files, app.projects, projects, query)}
    if task:
        info = app.infos.of_chat(task.choice.ai, projects[0].id, task.id)
        others = [command for command in info.commands if command.name != DIFF_COMMAND]
        own = Command(DIFF_COMMAND, text("changes.command"))
        return {"items": find_commands(replace(info, commands=(own, *others), terminal_commands=tuple(
            name for name in info.terminal_commands if f"/{name}" != DIFF_COMMAND)), query)}

    ai = text_value(data, "ai").partition("/")[0]
    if ai not in AIS:
        raise ApiError(HTTPStatus.BAD_REQUEST, text("error.brokenRequest"))

    return {"items": find_commands(app.infos.of_project(ai, projects[0].id) if projects else app.infos.general(ai), query)}


def refuse_impossible_command(ai: str, message: str, info: AiInfo, is_working: bool = False,
                              too_early_key: str | None = None) -> None:
    """Raises an ApiError about the text when the message is a command that can't run here now. too_early_key: why no
    command can, for example because the AI has to read something else with it."""
    typed = TYPED_COMMAND.fullmatch(message)
    if not typed:
        return
    name, arguments = typed[1], (typed[2] or "").strip()
    if too_early_key:
        problem = text(too_early_key, command=f"/{name}", ai=AIS[ai].name)
    else:
        key = AIS[ai].command_problem(name, arguments, info, is_working)
        problem = ai_text(ai, key, command=f"/{name}") if key else None
    if problem:
        raise ApiError(HTTPStatus.CONFLICT, problem, is_about_text=True)
