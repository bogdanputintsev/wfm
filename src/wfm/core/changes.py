"""What a chat changed, exactly as git shows it: in a worktree everything since it was made, in a project folder what
isn't committed."""

from __future__ import annotations

import hashlib
import logging
import os
import threading
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Callable

from wfm.core import diffs, git, worktrees
from wfm.core.projects import Project
from wfm.core.tasks import Task
from wfm.core.worktrees import Unsaved, Worktree, WorktreeError

log = logging.getLogger(__name__)

READ_TIMEOUT_SECONDS = 60
DIFF_OPTIONS = ("--no-color", "--no-ext-diff", "--no-textconv", "--find-renames")
MAX_READ_BYTES = 2_000_000
BINARY_CHECK_BYTES = 8000
MAX_COUNTED_NEW_FILES = 500
"""The lines of more new files than this aren't counted: each one has to be read."""
SHORTEST_PAUSE_SECONDS = 1
PAUSE_PER_READ = 3
"""How much longer than one look at the files the pause after it is, so a big repository isn't read all the time."""


@dataclass(frozen=True)
class ChangedFile:
    """added, removed: lines; None when it isn't text or wasn't counted. old_path: before it was renamed.
    is_untracked: git doesn't know it yet."""

    path: str
    added: int | None = None
    removed: int | None = None
    old_path: str | None = None
    is_untracked: bool = False


@dataclass(frozen=True)
class Place:
    """One folder of a chat with its changes. root: the repository's top folder there. base: what it is compared with.
    unsaved: what would be lost with a worktree the chat made; None when git can't tell. is_readable: git could read it.
    version: different whenever anything in it changed."""

    project: Project
    root: Path
    worktree: Worktree | None = None
    base: str = ""
    files: tuple[ChangedFile, ...] = ()
    unsaved: Unsaved | None = None
    is_readable: bool = True
    version: str = ""

    @property
    def is_removable(self) -> bool:
        return self.worktree is not None and self.worktree.is_made

    @property
    def is_clean(self) -> bool:
        """Nothing in it is worth a look, and nothing is lost with it."""
        return self.is_readable and not self.files and self.unsaved is not None and not self.unsaved


def _tracked_files(root: Path, base: str) -> list[ChangedFile] | None:
    result = git.run(root, "diff", *DIFF_OPTIONS, "--numstat", "-z", base, "--", timeout_seconds=READ_TIMEOUT_SECONDS)
    if not result or not result.worked:
        return None
    files = []
    fields = iter(result.output.split("\0"))
    for field in fields:
        if not field:
            continue
        added, removed, path = field.split("\t", 2)
        old_path = None if path else next(fields)
        path = path or next(fields)
        files.append(ChangedFile(path, int(added) if added.isdigit() else None, int(removed) if removed.isdigit() else None,
                                 old_path))

    return files


def _content_of(file: Path) -> str | None:
    """A new file as text; None when it isn't text, is too large, or can't be read. A link is never followed."""
    try:
        if file.is_symlink():
            return os.readlink(file)
        if not file.is_file() or file.stat().st_size > MAX_READ_BYTES:
            return None
        content = file.read_bytes()
    except OSError as error:
        log.warning("%s can't be read: %s", file, error)
        return None

    return None if b"\0" in content[:BINARY_CHECK_BYTES] else content.decode("utf-8", "replace")


def _new_files(root: Path) -> list[ChangedFile] | None:
    """Files git doesn't know yet. A repository inside this one, like a worktree, ends with a slash and isn't a file."""
    result = git.run(root, "ls-files", "--others", "--exclude-standard", "-z", timeout_seconds=READ_TIMEOUT_SECONDS)
    if not result or not result.worked:
        return None
    paths = [path for path in result.output.split("\0") if path and not path.endswith("/")]
    files = []
    for number, path in enumerate(paths):
        content = _content_of(root / path) if number < MAX_COUNTED_NEW_FILES else None
        if content is None:
            files.append(ChangedFile(path, is_untracked=True))
        else:
            files.append(ChangedFile(path, diffs.counts(diffs.whole_file(content))[0], 0, is_untracked=True))

    return files


def _stamp(file: Path) -> tuple[int, int] | None:
    try:
        found = file.lstat()
    except OSError:
        return None

    return found.st_mtime_ns, found.st_size


def _read_place(project: Project, folder: Path, worktree: Worktree | None) -> Place:
    if worktree and not worktree.is_whole:
        log.error("%s is only the rest of a worktree", folder)
        return Place(project, folder, worktree, is_readable=False)
    root, head = git.top_folder(folder), git.head(folder)
    base = worktree.base if worktree and worktree.base else head or git.empty_tree(folder)
    if not root or not base:
        return Place(project, folder, worktree, is_readable=False)
    tracked, new = _tracked_files(root, base), _new_files(root)
    if tracked is None or new is None:
        log.error("git can't read the changes in %s", root)
        return Place(project, root, worktree, is_readable=False)
    files = tuple(sorted([*tracked, *new], key=lambda file: file.path.lower()))
    unsaved = None
    if worktree and worktree.is_made:
        try:
            unsaved = worktrees.unsaved_of(worktree)
        except WorktreeError as error:
            log.error("What would be lost with %s isn't known: %s", root, error)
    stamps = [(file.path, file.old_path, file.added, file.removed, _stamp(root / file.path)) for file in files]
    version = hashlib.sha256(repr((str(root), head, unsaved, stamps)).encode("utf-8", "replace")).hexdigest()

    return Place(project, root, worktree, base, files, unsaved, version=version)


def read(task: Task) -> tuple[Place, ...]:
    """The chat's folders as they are now: where it works, then the worktrees it has left. Two projects in one
    repository share a place."""
    wanted = [(project, task.folder_of(project), task.worktree_of(project)) for project in task.projects]
    used = [worktree for _, _, worktree in wanted]
    wanted += [(Project(worktree.project, worktree.source.name, worktree.source), worktree.folder, worktree)
               for worktree in task.worktrees if worktree not in used]
    places = {}
    for project, folder, worktree in wanted:
        if folder.is_dir():
            root = folder if worktree else git.top_folder(folder) or folder
            places[root] = places.get(root) or _read_place(project, folder, worktree)

    return tuple(places.values())


def diff_of(place: Place, file: ChangedFile) -> str | None:
    """The file's hunks; None when there is nothing to show as text."""
    if file.is_untracked:
        content = _content_of(place.root / file.path)
        return diffs.whole_file(content) if content else None
    paths = [path for path in (file.old_path, file.path) if path]
    result = git.run(place.root, "--literal-pathspecs", "diff", *DIFF_OPTIONS, place.base, "--", *paths,
                     timeout_seconds=READ_TIMEOUT_SECONDS)
    if not result or not result.worked:
        log.error("git can't show the changes of %s in %s", file.path, place.root)
        return None
    start = result.output.find("\n@@ ")

    return result.output[start + 1:] if start >= 0 else None


class Changes:
    """The last known changes of every open chat page. They are read in the background, only while a page asks for them
    and only after the chat did something. tell hears the id of a task whose changes are different now."""

    def __init__(self, tell: Callable[[str], None]):
        self._tell = tell
        self._lock = threading.Lock()
        self._known: dict[str, tuple[Place, ...]] = {}
        self._outdated: set[str] = set()
        self._reading: set[str] = set()
        self._read_locks: dict[str, threading.Lock] = {}

    def not_read(self, task_id: str) -> threading.Lock:
        """While it is held, wfm's own git doesn't run in the chat's folders: Windows can't delete a folder in use."""
        with self._lock:
            return self._read_locks.setdefault(task_id, threading.Lock())

    def outdate(self, task_id: str) -> None:
        """The chat may have changed files."""
        with self._lock:
            self._outdated.add(task_id)

    def of(self, task: Task) -> tuple[Place, ...] | None:
        """What is known now, None before the first look; news follow through tell."""
        with self._lock:
            is_needed = task.id not in self._known or task.id in self._outdated
            if is_needed and task.id not in self._reading:
                self._reading.add(task.id)
                threading.Thread(target=self._read, args=(task,), daemon=True, name="changes").start()

            return self._known.get(task.id)

    def now(self, task: Task) -> tuple[Place, ...]:
        """Reads them while the caller waits."""
        with self.not_read(task.id):
            places = read(task)
        with self._lock:
            is_new = self._known.get(task.id) != places
            self._known[task.id] = places
        if is_new:
            self._tell(task.id)

        return places

    def _read(self, task: Task) -> None:
        started_at = time.monotonic()
        with self._lock:
            self._outdated.discard(task.id)
        try:
            self.now(task)
        except Exception:
            log.exception("The changes of the task %s can't be read", task.id)
        time.sleep(max(SHORTEST_PAUSE_SECONDS, PAUSE_PER_READ * (time.monotonic() - started_at)))
        with self._lock:
            self._reading.discard(task.id)
            is_outdated = task.id in self._outdated
        if is_outdated:
            self._tell(task.id)

    def keep_only(self, task_ids: set[str]) -> None:
        """Lets go of deleted tasks."""
        with self._lock:
            self._known = {task_id: places for task_id, places in self._known.items() if task_id in task_ids}
            self._outdated &= task_ids
            self._read_locks = {task_id: lock for task_id, lock in self._read_locks.items() if task_id in task_ids}
