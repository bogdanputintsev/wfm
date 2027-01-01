"""The Changes panel beside a chat: what changed in each of its projects, file by file, and closing the chat from it."""

from __future__ import annotations

from http import HTTPStatus
from typing import TYPE_CHECKING, Callable

from wfm.core import changes, diffs, parts, urls, worktrees
from wfm.core.api import ApiError, text_value
from wfm.core.changes import ChangedFile, Place
from wfm.core.chat_page import diff_view
from wfm.core.tasks import Task
from wfm.core.texts import text
from wfm.core.worktrees import FolderInUse, Unsaved, Worktree, WorktreeError

if TYPE_CHECKING:
    from wfm.core.app import App

SIDE_PANEL = "wfm.shells.default.side-panel"
CLOSE_ACTION = "wfm.task.close"
OPEN_HASH = "changes"
CLOSING_HASH = "closing"
OPEN_HOOK = "open-changes"
KEEP = "keep"
REMOVE = "remove"
SHOWN_FILES = 300
SHOWN_LINES = 400
KEY_SEPARATOR = "|"


def address(task: Task, is_closing: bool = False) -> str:
    """The chat with the panel open."""
    return f"{urls.task(task.id)}#{CLOSING_HASH if is_closing else OPEN_HASH}"


def side_panel(task: Task) -> dict:
    """The place for the panel on the page; it asks for its content when it opens."""
    return {"template": SIDE_PANEL, "task": task.id, "label": text("changes.title"), "openHash": OPEN_HASH,
            "closingHash": CLOSING_HASH, "openHook": OPEN_HOOK, "resizeLabel": text("changes.resize")}


def _signed(added: int, removed: int) -> str:
    return " ".join(part for part in (f"+{added}" if added else "", f"−{removed}" if removed else "") if part)


def open_button(app: App, task: Task) -> dict | None:
    """How many lines changed; it opens the panel. Only for a chat that did something, and with something to see."""
    is_over = task.is_closed and not task.worktrees
    if is_over or not task.worktrees and not app.chats.of(task.id).may_have_changed_files:
        return None
    files = [file for place in app.changes.of(task) or () for file in place.files]
    if not files:
        return None
    lines = _signed(sum(file.added or 0 for file in files), sum(file.removed or 0 for file in files))

    return parts.button(lines or text("changes.files", count=len(files)), icon="code-compare", small=True, look="ghost",
                        tip=text("changes.tip"), hook=OPEN_HOOK)


# --- the panel ---


def _key(place: Place, file: ChangedFile) -> str:
    return KEY_SEPARATOR.join((place.project.id, place.root.name, file.path))


def _file_view(place: Place, file: ChangedFile, is_whole: bool) -> dict:
    diff = changes.diff_of(place, file)
    if diff is None:
        return parts.activity("note", note=text("changes.noText"))
    lines = diffs.lines_of(diff)
    shown = lines if is_whole else lines[:SHOWN_LINES]
    hidden_count = len(lines) - len(shown)
    more = parts.button(text("chat.showMore", count=hidden_count), look="ghost", small=True, hook="whole") if hidden_count else None

    return diff_view(file.path, diff, shown, more)


def _file_row(place: Place, file: ChangedFile, opened: list[str], whole: list[str]) -> dict:
    folder, _, name = file.path.rpartition("/")
    key = _key(place, file)
    is_open = key in opened
    detail = text("changes.renamed", path=file.old_path) if file.old_path else f"{folder}/" if folder else ""

    return {"key": key, "name": name, "folder": detail, "added": f"+{file.added}" if file.added else None,
            "removed": f"−{file.removed}" if file.removed else None, "expanded": "true" if is_open else "false",
            "view": _file_view(place, file, key in whole) if is_open else None}


def _place_note(place: Place) -> str:
    if not place.worktree:
        return text("changes.notCommitted")

    return text("changes.leftWorktree", name=place.worktree.name) if place.worktree.is_left else place.worktree.name


def _section(place: Place, opened: list[str], whole: list[str]) -> dict:
    hidden_count = len(place.files) - SHOWN_FILES
    empty = None
    if not place.files:
        empty = text("changes.none") if place.is_readable else text("changes.unreadable")

    return {"title": place.project.name, "note": _place_note(place), "tip": str(place.root), "empty": empty,
            "files": parts.changed_files([_file_row(place, file, opened, whole) for file in place.files[:SHOWN_FILES]],
                                         text("changes.moreFiles", count=hidden_count) if hidden_count > 0 else None)}


def _losses(places: tuple[Place, ...]) -> dict:
    """What the page names before a worktree is removed, by its folder; None when git can't tell."""
    return {str(place.worktree.folder): [place.unsaved.files, place.unsaved.commits] if place.unsaved else None
            for place in places if place.is_removable}


def _remove_question(removable: list[Place]) -> dict | None:
    """None when nothing would be lost."""
    is_unknown = any(place.unsaved is None for place in removable)
    if not is_unknown and not any(place.unsaved for place in removable):
        return None
    files = sum(place.unsaved.files for place in removable if place.unsaved)
    commits = sum(place.unsaved.commits for place in removable if place.unsaved)
    lost = [text("worktree.lostFiles", count=files)] if files else []
    lost += [text("worktree.lostCommits", count=commits)] if commits else []
    lost += [text("worktree.lostUnknown")] if is_unknown else []

    return parts.confirm_dialog(text("worktree.removeQuestion"), text("worktree.removeWarning", lost=", ".join(lost)),
                                text("worktree.removeYes"))


def _closing_foot(task: Task, places: tuple[Place, ...]) -> dict:
    removable = [place for place in places if place.is_removable]
    if not removable:
        close = parts.button(text("task.closeChat"), icon="check", look="primary", small=True, action=CLOSE_ACTION,
                             send={"task": task.id, "looked": True})
        return {"note": text("changes.stayInFolder") if places else "", "buttons": parts.button_row([close])}

    count = "One" if len(removable) == 1 else "Many"
    keep = parts.button(text(f"worktree.keep{count}"), icon="check", look="primary", small=True, action=CLOSE_ACTION,
                        send={"task": task.id, "worktrees": KEEP})
    remove = parts.button(text(f"worktree.remove{count}"), icon="trash", small=True, action=CLOSE_ACTION,
                          send={"task": task.id, "worktrees": REMOVE, "loses": _losses(places)},
                          confirm=_remove_question(removable))

    return {"note": text("worktree.keepNote"), "buttons": parts.button_row([keep, remove])}


def _key_list(data: dict, name: str) -> list[str]:
    keys = data.get(name)
    if not isinstance(keys, list) or any(not isinstance(key, str) for key in keys):
        raise ApiError(HTTPStatus.BAD_REQUEST, text("error.brokenRequest"))

    return keys


def panel(app: App, data: dict) -> dict:
    """The panel as it is now. "opened": the unfolded files, "whole": those of them to show to the end. "fresh": look at
    the files again, also when the chat did nothing since. "closing": with the buttons that close the chat."""
    task = app.tasks.find(text_value(data, "task"))
    if not task:
        raise ApiError(HTTPStatus.NOT_FOUND, text("task.changedMeanwhile"))
    opened, whole = _key_list(data, "opened"), _key_list(data, "whole")
    if data.get("fresh") is True:
        app.changes.outdate(task.id)
    places = app.changes.of(task)
    is_closing = data.get("closing") is True and not task.is_closed and not task.is_active
    empty = None
    if places is None:
        empty = text("changes.reading")
    elif not places:
        empty = text("changes.noFolder")

    return {"panel": parts.panel(text("changes.closingTitle") if is_closing else text("changes.title"),
                                 [_section(place, opened, whole) for place in places or ()], empty,
                                 _closing_foot(task, places) if is_closing and places is not None else None)}


# --- closing and deleting ---


def _refuse(error: WorktreeError) -> ApiError:
    if isinstance(error, FolderInUse):
        return ApiError(HTTPStatus.CONFLICT, text("worktree.inUse", folder=error.folder))

    return ApiError(HTTPStatus.CONFLICT, text("worktree.notRemoved", problem=error))


def _remover(may_lose: Callable[[Worktree, Unsaved | None], bool]) -> Callable[[Worktree], None]:
    """Removes a worktree once its AI has ended, when nothing more is lost than was agreed to."""
    def remove(worktree: Worktree) -> None:
        if worktree.folder.exists():
            try:
                lost = worktrees.unsaved_of(worktree)
            except WorktreeError:
                lost = None
            if not may_lose(worktree, lost):
                raise ApiError(HTTPStatus.CONFLICT, text("worktree.moreLost"))
        worktrees.remove(worktree)

    return remove


def _remove_worktrees(app: App, task: Task, may_lose: Callable[[Worktree, Unsaved | None], bool]) -> None:
    try:
        with app.changes.not_read(task.id):
            is_done = app.tasks.remove_worktrees(task.id, _remover(may_lose))
    except WorktreeError as error:
        raise _refuse(error) from None
    finally:
        app.changes.outdate(task.id)
    if not is_done:
        raise ApiError(HTTPStatus.CONFLICT, text("task.changedMeanwhile"))


def remove_all_worktrees(app: App, task: Task) -> None:
    """Before the chat is deleted; the page said that everything in them goes."""
    _remove_worktrees(app, task, lambda worktree, lost: True)


def _named_losses(data: dict) -> Callable[[Worktree, Unsaved | None], bool]:
    """Only what the page named may be lost."""
    named = data.get("loses")
    if not isinstance(named, dict):
        raise ApiError(HTTPStatus.BAD_REQUEST, text("error.brokenRequest"))

    def may_lose(worktree: Worktree, lost: Unsaved | None) -> bool:
        key = str(worktree.folder)
        if key not in named:
            return False
        if named[key] is None:
            return True
        files, commits = named[key]

        return lost is not None and lost.files <= files and lost.commits <= commits

    return may_lose


def before_close(app: App, task: Task, data: dict) -> dict | None:
    """What has to happen before the chat is closed: the answer that opens the panel when there is something to look at,
    None when it can close now. Worktrees nobody changed anything in go by themselves."""
    choice = data.get("worktrees")
    if choice == REMOVE:
        _remove_worktrees(app, task, _named_losses(data))
    if choice in (KEEP, REMOVE) or data.get("looked") is True:
        return None
    if not task.worktrees and not app.chats.of(task.id).may_have_changed_files:
        return None

    places = app.changes.now(task)
    if any(place.files or not place.is_readable or place.is_removable and not place.is_clean for place in places):
        return {"go": address(task, is_closing=True)}
    if task.own_worktrees:
        try:
            _remove_worktrees(app, task, lambda worktree, lost: lost is not None and not lost)
        except ApiError:
            return {"go": address(task, is_closing=True)}

    return None
