"""Projects: the user's repository folders, each known by its folder path.

A folder becomes a project only when the user trusts it. Until then it is only proposed: kept in memory, never saved,
and nothing of it runs.
"""

from __future__ import annotations

import hashlib
import json
import logging
import os
import re
import threading
import time
from dataclasses import dataclass
from pathlib import Path

from wfm.core import paths, storage

log = logging.getLogger(__name__)

HASH_LENGTH = 8
UNSAFE_ID_CHARACTERS = re.compile(r"[^A-Za-z0-9._-]+")
MAX_NAME_LENGTH_IN_ID = 40
FALLBACK_ID_NAME = "project"
PROJECTS_KEY = "projects"
FOLDER_KEY = "folder"
BROKEN_FILE_SUFFIX = ".broken"
MOVED_ASIDE = "movedAside"
UNREADABLE = "unreadable"


@dataclass(frozen=True)
class Project:
    id: str
    name: str
    folder: Path

    @property
    def is_missing(self) -> bool:
        """The folder is gone (moved, deleted, a drive not connected)."""
        return not os.path.isdir(self.folder)


def project_id(folder: Path) -> str:
    """An id that is safe in URLs and file names: the folder name and a short hash of the full path."""
    full_path = os.path.normcase(str(folder))
    path_hash = hashlib.sha256(full_path.encode("utf-8")).hexdigest()[:HASH_LENGTH]
    name_part = UNSAFE_ID_CHARACTERS.sub("-", folder.name).strip("-.")[:MAX_NAME_LENGTH_IN_ID]

    return f"{name_part or FALLBACK_ID_NAME}-{path_hash}"


def _project_of(folder: Path) -> Project:
    return Project(project_id(folder), folder.name or str(folder), folder)


def _folder_of(path_text: str) -> Path:
    """The full path of a folder the user named; raises NotADirectoryError when it is not a folder."""
    folder = Path(path_text.strip().strip('"')).expanduser()
    if not folder.is_absolute() or not os.path.isdir(folder):
        raise NotADirectoryError(path_text)

    return folder.resolve()


@dataclass(frozen=True)
class LoadProblem:
    """Why the saved list isn't used: its content is broken (file is where it was moved to), or it can't be read."""

    kind: str
    file: Path


class ProjectList:
    """The user's projects, saved in projects.json in the order they were added, and the folders proposed now."""

    def __init__(self, projects_file: Path | None = None):
        self._file = projects_file or paths.projects_file()
        self._lock = threading.Lock()
        self._proposed: dict[str, Project] = {}
        self.load_problem: LoadProblem | None = None
        self._projects = self._load()

    def _load(self) -> list[Project]:
        try:
            data = storage.retry_while_held(lambda: storage.read_json(self._file))
            folders = [Path(entry[FOLDER_KEY]) for entry in data[PROJECTS_KEY]]
        except FileNotFoundError:
            return []
        except (UnicodeDecodeError, json.JSONDecodeError, KeyError, TypeError) as error:
            log.error("%s is broken (%s); wfm starts with no projects", self._file, error)
            self._move_aside()
            return []
        except OSError as error:
            log.error("%s can't be read (%s); wfm starts with no projects and leaves the file alone", self._file, error)
            self.load_problem = LoadProblem(UNREADABLE, self._file)
            return []

        return [_project_of(folder) for folder in folders]

    def _move_aside(self) -> None:
        """Keeps the broken file under a new name; an older broken file stays too."""
        backup = self._file.with_name(self._file.name + BROKEN_FILE_SUFFIX)
        if backup.exists():
            backup = backup.with_name(f"{backup.name}-{time.time_ns()}")
        try:
            storage.retry_while_held(lambda: os.replace(self._file, backup))
        except OSError as error:
            log.error("%s couldn't be moved to %s: %s", self._file, backup, error)
            self.load_problem = LoadProblem(UNREADABLE, self._file)
            return

        log.error("The broken list was moved to %s", backup)
        self.load_problem = LoadProblem(MOVED_ASIDE, backup)

    def _save(self, projects: list[Project]) -> None:
        """Saves the list first and keeps it only then, so a failed save changes nothing. Raises OSError when it
        can't be saved, also when the list on disk was never read: saving would lose the projects in it."""
        if self.load_problem and self.load_problem.kind == UNREADABLE:
            raise PermissionError(f"{self._file} couldn't be read at start, so wfm doesn't overwrite it")

        data = {PROJECTS_KEY: [{FOLDER_KEY: str(project.folder)} for project in projects]}
        storage.write_json_atomic(self._file, data)
        self._projects = projects

    def all(self) -> list[Project]:
        with self._lock:
            return list(self._projects)

    def find(self, wanted_id: str) -> Project | None:
        """A trusted project by its id."""
        with self._lock:
            return next((project for project in self._projects if project.id == wanted_id), None)

    def find_proposed(self, wanted_id: str) -> Project | None:
        with self._lock:
            return self._proposed.get(wanted_id)

    def find_folder(self, path_text: str) -> tuple[Project, bool]:
        """The project of a folder, and whether it is already trusted; a new folder becomes proposed.
        Raises NotADirectoryError when the path is not a full path to a folder."""
        project = _project_of(_folder_of(path_text))
        known = self.find(project.id)
        if known:
            return known, True

        with self._lock:
            self._proposed[project.id] = project
        log.info("Proposed %s as a project", project.folder)

        return project, False

    def trust(self, wanted_id: str) -> Project | None:
        """Adds a proposed folder to the projects; None when it isn't proposed (any more). Raises OSError when the
        list can't be saved."""
        with self._lock:
            project = self._proposed.get(wanted_id)
            if not project:
                return None
            if all(known.id != project.id for known in self._projects):
                self._save(self._projects + [project])
            del self._proposed[wanted_id]

        log.info("Trusted and added the project %s", project.folder)

        return project

    def forget_proposed(self, wanted_id: str) -> Project | None:
        with self._lock:
            return self._proposed.pop(wanted_id, None)

    def remove(self, wanted_id: str) -> Project | None:
        """Takes the project off the list; its folder stays as it is. Raises OSError when the list can't be saved."""
        with self._lock:
            project = next((known for known in self._projects if known.id == wanted_id), None)
            if not project:
                return None
            self._save([known for known in self._projects if known.id != wanted_id])

        log.info("Removed the project %s from the list", project.folder)

        return project
