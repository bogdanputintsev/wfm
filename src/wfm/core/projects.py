"""Projects: the user's repository folders, each known by its folder path."""

from __future__ import annotations

import hashlib
import os
import re
import threading
from dataclasses import dataclass
from pathlib import Path

HASH_LENGTH = 8
UNSAFE_ID_CHARACTERS = re.compile(r"[^A-Za-z0-9._-]+")
MAX_NAME_LENGTH_IN_ID = 40
FALLBACK_ID_NAME = "project"


@dataclass(frozen=True)
class Project:
    id: str
    name: str
    folder: Path


def project_id(folder: Path) -> str:
    """An id that is safe in URLs and file names: the folder name and a short hash of the full path."""
    full_path = os.path.normcase(str(folder))
    path_hash = hashlib.sha256(full_path.encode("utf-8")).hexdigest()[:HASH_LENGTH]
    name_part = UNSAFE_ID_CHARACTERS.sub("-", folder.name).strip("-.")[:MAX_NAME_LENGTH_IN_ID]

    return f"{name_part or FALLBACK_ID_NAME}-{path_hash}"


class ProjectList:
    """The projects opened since the app started, the most recent first."""

    def __init__(self):
        self._lock = threading.Lock()
        self._projects: list[Project] = []

    def open(self, folder: Path) -> Project:
        resolved = folder.resolve()
        if not resolved.is_dir():
            raise NotADirectoryError(f"{resolved} is not a folder.")

        project = Project(project_id(resolved), resolved.name or str(resolved), resolved)
        with self._lock:
            self._projects = [project] + [known for known in self._projects if known.id != project.id]

        return project

    def find(self, wanted_id: str) -> Project | None:
        with self._lock:
            return next((project for project in self._projects if project.id == wanted_id), None)

    def all(self) -> list[Project]:
        with self._lock:
            return list(self._projects)
