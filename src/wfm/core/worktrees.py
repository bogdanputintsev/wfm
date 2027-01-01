"""Worktrees of chats: making one the way its AI does, what would be lost with it, and removing it.

An AI whose program makes worktrees makes them itself, so the user's own settings for them count. For the others wfm
makes them with git.
"""

from __future__ import annotations

import logging
import os
import re
import secrets
import shutil
import stat
import unicodedata
from dataclasses import dataclass, replace
from pathlib import Path
from typing import Callable

from wfm.core import git, paths, processes, storage

log = logging.getLogger(__name__)

MAKE_TIMEOUT_SECONDS = 30 * 60
"""A big repository takes minutes to check out."""
REMOVE_TIMEOUT_SECONDS = 10 * 60
MAX_TITLE_LENGTH_IN_NAME = 24
NAME_BYTES = 2
FALLBACK_NAME = "chat"
NOT_IN_NAME = re.compile(r"[^a-z0-9]+")
BRANCH_PREFIX = "refs/heads/"
TRIAL_SUFFIX = ".removing"
INCLUDE_FILE_NAME = ".worktreeinclude"
GIT_FILE_NAME = ".git"


class WorktreeError(Exception):
    """A worktree couldn't be made, read or removed; the message is what git or the AI's program said."""


class FolderInUse(WorktreeError):
    """Another program has the worktree's folder or a file in it open; nothing was removed."""

    def __init__(self, folder: Path):
        super().__init__(str(folder))
        self.folder = folder


@dataclass(frozen=True)
class Worktree:
    """A second checkout of a project, where a chat works. project: its id; source: its folder. folder: the top folder
    of the checkout; inside: where the project is in it, when it is only a part of its repository. branch: None for one without a branch. base: the commit it started at, None when that isn't known.
    is_made: the chat made it, so the chat may remove it. is_left: the AI doesn't work in it any more."""

    project: str
    source: Path
    name: str
    folder: Path
    branch: str | None = None
    base: str | None = None
    inside: str = ""
    is_made: bool = True
    is_left: bool = False

    @property
    def is_whole(self) -> bool:
        """Without its .git file, for example after a removal that was cut off, git would answer for the folder around it."""
        return (self.folder / GIT_FILE_NAME).exists()

    @property
    def is_usable(self) -> bool:
        return not self.is_left and self.is_whole

    @property
    def work_folder(self) -> Path:
        """Where the AI works in it."""
        return self.folder / self.inside if (self.folder / self.inside).is_dir() else self.folder


Maker = Callable[[str, Path, str], Worktree]
"""Makes a worktree the way one AI does: for a project's id, its folder and a name. Raises WorktreeError."""


@dataclass(frozen=True)
class Unsaved:
    """What exists only in a worktree: files that aren't committed, and commits no other branch or remote has."""

    files: int
    commits: int

    def __bool__(self) -> bool:
        return bool(self.files or self.commits)


@dataclass(frozen=True)
class _Listed:
    folder: Path
    branch: str | None


def name_for(title: str) -> str:
    """A short name for a folder and a branch, from the chat's title; two chats never get the same one."""
    plain = unicodedata.normalize("NFKD", title).encode("ascii", "ignore").decode("ascii").lower()
    words = NOT_IN_NAME.sub("-", plain).strip("-")
    if len(words) > MAX_TITLE_LENGTH_IN_NAME:
        cut = words[:MAX_TITLE_LENGTH_IN_NAME + 1]
        words = (cut.rpartition("-")[0] or cut)[:MAX_TITLE_LENGTH_IN_NAME]

    return f"{words or FALLBACK_NAME}-{secrets.token_hex(NAME_BYTES)}"


def can_make(folder: Path) -> bool:
    """git can only make one in a repository with a commit."""
    return git.head(folder) is not None


def was_made_since(folder: Path, moment: float) -> bool:
    """git writes the worktree's .git file when it makes it. False when in doubt: then nobody may remove it."""
    try:
        return (folder / GIT_FILE_NAME).stat().st_mtime >= moment
    except OSError as error:
        log.warning("When %s was made can't be read: %s", folder, error)
        return False


def _key(folder: Path) -> str:
    return os.path.normcase(os.path.realpath(folder))


def _problem(result: processes.Result | None, program: str) -> str:
    if not result:
        return f"{program} is not installed"
    if result.timed_out:
        return f"{program} took too long and was stopped"

    return result.errors.strip() or f"{program} ended with exit code {result.exit_code}"


def _git(folder: Path, *arguments: str, timeout_seconds: float = git.GIT_TIMEOUT_SECONDS) -> str:
    """What git printed. Raises WorktreeError when it didn't work."""
    result = git.run(folder, *arguments, timeout_seconds=timeout_seconds)
    if result and result.worked:
        return result.output
    problem = _problem(result, "git")
    log.error("git %s failed in %s: %s", " ".join(arguments), folder, problem)
    raise WorktreeError(problem)


def _listed(project_folder: Path) -> list[_Listed]:
    """The repository's worktrees, its main one first."""
    found = []
    for block in _git(project_folder, "worktree", "list", "--porcelain").split("\n\n"):
        fields = dict(line.partition(" ")[::2] for line in block.splitlines())
        if "worktree" in fields:
            branch = fields.get("branch")
            found.append(_Listed(Path(fields["worktree"]), branch.removeprefix(BRANCH_PREFIX) if branch else None))

    return found


def _free_name(project_folder: Path, name: str) -> str:
    """The name with a number when the repository has a worktree or a branch with it: neither may be taken over."""
    branches = _git(project_folder, "for-each-ref", "--format=%(refname:short)", BRANCH_PREFIX).split()
    taken = [*branches, *(listed.folder.name for listed in _listed(project_folder))]
    free, number = name, 1
    while any(used == free or used.endswith((f"-{free}", f"/{free}")) for used in taken):
        number += 1
        free = f"{name}-{number}"
    if number > 1:
        log.warning("%s already has a worktree or a branch %s, perhaps from a start that was cut off", project_folder, name)

    return free


def _free_folder(project_folder: Path, folder: Path) -> Path:
    """git still knows a worktree whose folder somebody deleted, and doesn't make another one there."""
    known = {_key(listed.folder) for listed in _listed(project_folder)}
    free, number = folder, 1
    while free.exists() or _key(free) in known:
        number += 1
        free = folder.with_name(f"{folder.name}-{number}")
    if number > 1:
        log.warning("%s is already there, perhaps from a start that was cut off", folder)

    return free


def _inside(project_folder: Path) -> str:
    return _git(project_folder, "rev-parse", "--show-prefix").strip().rstrip("/")


def _unknown_files(root: Path, *options: str) -> list[str]:
    return [path for path in _git(root, "ls-files", "--others", "-z", *options).split("\0") if path]


def _copy_included(root: Path, folder: Path, always: tuple[str, ...]) -> None:
    """Copies the files git ignores and .worktreeinclude asks for, like a local configuration, and those named always.
    Links are left out: they can lead anywhere."""
    wanted = set(always)
    if (root / INCLUDE_FILE_NAME).is_file():
        wanted |= set(_unknown_files(root, "--ignored", f"--exclude-from={root / INCLUDE_FILE_NAME}"))
    if not wanted:
        return
    for path in wanted.intersection(_unknown_files(root, "--ignored", "--exclude-standard")):
        source, target = root / path, folder / path
        if source.is_symlink() or not source.is_file() or target.exists():
            continue
        try:
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(source, target)
        except OSError as error:
            raise WorktreeError(f"{source} can't be copied: {error}") from error


def _remove_unfinished(worktree: Worktree) -> None:
    try:
        remove(worktree)
    except WorktreeError as error:
        log.error("The unfinished worktree %s is left behind: %s", worktree.folder, error)


def make_with_git(project: str, project_folder: Path, name: str, always_copied: tuple[str, ...] = ()) -> Worktree:
    """A worktree at the project's current commit, without a branch, in a folder of wfm's own."""
    root = git.top_folder(project_folder)
    if not root:
        raise WorktreeError(f"{project_folder} is not in a git repository")
    folder = _free_folder(root, paths.worktrees_folder() / name.rpartition("-")[2] / root.name)
    folder.parent.mkdir(parents=True, exist_ok=True)
    worktree = Worktree(project, project_folder, name, folder, inside=_inside(project_folder))
    try:
        _git(root, "worktree", "add", "--detach", str(folder), "HEAD", timeout_seconds=MAKE_TIMEOUT_SECONDS)
        _copy_included(root, folder, always_copied)
    except WorktreeError:
        _remove_unfinished(worktree)
        raise
    log.info("Made the worktree %s", folder)

    return replace(worktree, base=git.head(folder))


def make_with_program(project: str, project_folder: Path, name: str, command: Callable[[str], list[str]],
                      environment: dict[str, str], left_out_variables: tuple[str, ...]) -> Worktree:
    """A worktree the AI's own program makes. command: gives its command line for a name."""
    name = _free_name(project_folder, name)
    program = command(name)[0]
    known = {_key(listed.folder) for listed in _listed(project_folder)}
    result = processes.run(command(name), project_folder, MAKE_TIMEOUT_SECONDS, environment, left_out_variables)
    new = [listed for listed in _listed(project_folder) if _key(listed.folder) not in known]
    made = next((listed for listed in new if listed.folder.name == name), None)
    worktree = made and Worktree(project, project_folder, name, made.folder, made.branch, git.head(made.folder),
                                 _inside(project_folder))
    if not result or not result.worked:
        if worktree:
            _remove_unfinished(worktree)
        raise WorktreeError(_problem(result, program))
    if not worktree:
        raise WorktreeError(result.errors.strip() or f"{program} made no worktree with the name {name}")
    log.info("%s made the worktree %s", program, worktree.folder)

    return worktree


def unsaved_of(worktree: Worktree) -> Unsaved:
    """Raises WorktreeError when git can't tell."""
    if not worktree.is_whole:
        raise WorktreeError(f"{worktree.folder} is only the rest of a worktree")
    changed = _git(worktree.folder, "status", "--porcelain", "-z", "--no-renames", "--untracked-files=all")
    own, others = ["HEAD"], ["--not", "--remotes", "--tags"]
    if worktree.branch and _has_branch(worktree.folder, worktree.branch):
        own.append(BRANCH_PREFIX + worktree.branch)
        others.append(f"--exclude={worktree.branch}")
    commits = _git(worktree.folder, "rev-list", "--count", *own, *others, "--branches")

    return Unsaved(changed.count("\0"), int(commits))


def _has_branch(folder: Path, branch: str) -> bool:
    result = git.run(folder, "show-ref", "--verify", "--quiet", BRANCH_PREFIX + branch)

    return bool(result and result.worked)


def _check_not_in_use(folder: Path) -> None:
    """Windows can't rename a folder while something in it is open. git would delete half of it before it noticed."""
    trial = folder.with_name(f"{folder.name}.{secrets.token_hex(NAME_BYTES)}{TRIAL_SUFFIX}")
    try:
        storage.retry_while_held(lambda: os.rename(folder, trial))
    except OSError as error:
        log.warning("%s is in use: %s", folder, error)
        raise FolderInUse(folder) from None
    try:
        storage.retry_while_held(lambda: os.rename(trial, folder))
    except OSError as error:
        log.error("%s can't be renamed back to %s: %s", trial, folder, error)
        raise WorktreeError(f"{folder} is called {trial.name} now and can't be renamed back: {error}") from None


def _delete_read_only(delete: Callable, path: str, _error) -> None:
    os.chmod(path, stat.S_IWRITE)
    delete(path)


def _delete_folder(folder: Path) -> None:
    on_error = _delete_read_only if processes.IS_WINDOWS else None
    try:
        storage.retry_while_held(lambda: shutil.rmtree(folder, onerror=on_error))
    except OSError as error:
        log.error("%s can't be deleted: %s", folder, error)
        raise FolderInUse(folder) from None


def _remove_when_empty(folder: Path) -> None:
    try:
        if folder.is_dir() and not any(folder.iterdir()):
            folder.rmdir()
    except OSError as error:
        log.warning("The empty folder %s stays: %s", folder, error)


def remove(worktree: Worktree) -> None:
    """Deletes its folder and its branch, with everything in them. Raises FolderInUse, or WorktreeError. When somebody
    else removed the folder before, or a part of it, the branch stays: nobody looked at what is in it."""
    project_folder = worktree.source
    had_folder, was_whole = worktree.folder.exists(), worktree.is_whole
    try:
        listed = _listed(project_folder)
    except WorktreeError:
        if had_folder:
            raise
        log.warning("%s and its project are gone, so there is nothing to remove", worktree.folder)
        return
    place = next((number for number, known in enumerate(listed) if _key(known.folder) == _key(worktree.folder)), None)
    is_main_or_strange = place == 0 or place is None and was_whole
    if is_main_or_strange:
        raise WorktreeError(f"{worktree.folder} is not a worktree of {project_folder}")
    if not had_folder and not worktree.branch:
        log.warning("%s is gone; git still knows the commits made in it", worktree.folder)
        return
    inner = next((known.folder for known in listed if Path(_key(worktree.folder)) in Path(_key(known.folder)).parents), None)
    if inner:
        raise WorktreeError(f"another worktree is inside it: {inner}")
    if had_folder:
        _check_not_in_use(worktree.folder)
    if had_folder and not was_whole:
        _delete_folder(worktree.folder)
    if place is not None:
        _git(project_folder, "worktree", "remove", "--force", "--force", str(worktree.folder),
             timeout_seconds=REMOVE_TIMEOUT_SECONDS)
    if worktree.folder.exists():
        _delete_folder(worktree.folder)
    if was_whole and worktree.branch and _has_branch(project_folder, worktree.branch):
        try:
            _git(project_folder, "branch", "-D", worktree.branch)
        except WorktreeError as error:
            log.warning("The branch %s stays: %s", worktree.branch, error)
    if worktree.folder.parent.parent == paths.worktrees_folder():
        _remove_when_empty(worktree.folder.parent)
    log.info("Removed the worktree %s", worktree.folder)
