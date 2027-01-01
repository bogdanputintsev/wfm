"""Home: "What do you want to do?" and the start box, or adding the first project; the health box under it."""

from __future__ import annotations

import logging
from http import HTTPStatus
from typing import TYPE_CHECKING

from wfm.core import controls, parts, shell, urls, worktrees
from wfm.core.ai import AiInfo
from wfm.core.api import ApiError, text_value
from wfm.core.chat_controls import refuse_without_commit
from wfm.core.config import is_ai_own_name
from wfm.core.connectors import AIS
from wfm.core.health import Check
from wfm.core.health_parts import health_box
from wfm.core.projects import Project
from wfm.core.suggestions import refuse_impossible_command
from wfm.core.tasks import AiChoice
from wfm.core.texts import text

if TYPE_CHECKING:
    from wfm.core.app import App

log = logging.getLogger(__name__)

HOME = "wfm.shells.default.home"
ADD_PROJECT_ACTION = "wfm.projects.add"
START_ACTION = "wfm.task.start"
CHOICES_PART = "startChoices"
HEALTH_PART = "health"
TITLE_LENGTH = 80


def add_project_form() -> dict:
    """Paste a folder's path; a browser can't give the app a folder's path, so there is no Browse button."""
    add = parts.button(text("projects.add"), look="primary", action=ADD_PROJECT_ACTION)

    return parts.path_form(text("projects.pathLabel"), text("projects.pathPlaceholder"), add)


def _project_menu(app: App, current: Project) -> dict:
    """The projects of the new chat; the AI works in the folder of the first one."""
    items = [parts.menu_item(project.name, pick=project.id, check=project.id == current.id, disabled=project.is_missing,
                             detail=text("projects.folderMissing") if project.is_missing else str(project.folder))
             for project in app.projects.all()]

    return controls.project_menu(items, [current.name], picked=current.id)


def _last_project(app: App) -> Project:
    """The project of the last changed task, or else the first one whose folder is there."""
    projects = app.projects.all()
    usable = [project for project in projects if not project.is_missing]
    by_id = {project.id: project for project in usable}
    for task in app.tasks.all():
        if task.projects and task.projects[0].id in by_id:
            return by_id[task.projects[0].id]

    return (usable or projects)[0]


def _effort_parts(app: App, ai: str, info: AiInfo) -> list[dict]:
    """A menu for each model that has the choice."""
    saved = app.config.user_value(f"{ai}.effort")
    menus = {model: controls.effort_menu(info, model, saved, lambda value: {"pick": value}, is_home=True)
             for model in controls.models_of(app, ai, info)}

    return [{"picks": controls.ai_pick(ai, model), "part": menu} for model, menu in menus.items() if menu]


def _place_parts(app: App, ai: str, info: AiInfo) -> list[dict]:
    menu = controls.place_menu(ai)

    return [{"picks": _all_picks(app, ai, info), "part": menu}] if menu else []


def _all_picks(app: App, ai: str, info: AiInfo) -> str:
    return " ".join(controls.ai_pick(ai, model) for model in controls.models_of(app, ai, info))


def _mode_parts(app: App, ai: str, info: AiInfo) -> list[dict]:
    """The mode the AI starts in by itself sends nothing, so the AI's own setting stays in charge."""
    start = AIS[ai].start_mode(info, app.config.user_value(f"{ai}.permissions"))
    menu = controls.mode_menu(ai, info, start, lambda value: {"pick": "" if value == start else value}, is_home=True)

    return [{"picks": _all_picks(app, ai, info), "part": menu}] if menu else []


def _start_choices(app: App, project: Project) -> dict:
    """The drop-downs under the text. An AI that hasn't said yet what it can do offers what it said last time."""
    infos = {ai: app.health.known_ai_info(ai) for ai in app.config.ais_on()}
    project_ais = {}
    for listed in app.projects.all():
        ai = app.config.ai_for(listed.id)
        project_ais[listed.id] = controls.ai_pick(ai, app.config.user_value(f"{ai}.model"))
    ai_menu = controls.ai_menu(app, infos, project_ais[project.id], lambda value: {"pick": value}, is_home=True)
    by_ai = [part for ai, info in infos.items()
             for part in [*_effort_parts(app, ai, info), *_mode_parts(app, ai, info), *_place_parts(app, ai, info)]]

    return parts.start_choices([_project_menu(app, project), ai_menu], by_ai, project_ais)


def _start_box(choices: dict) -> dict:
    start = parts.button(text("home.start"), icon="arrow-right", icon_after=True, look="primary", tip=text("home.startTip"),
                         action=START_ACTION)

    return parts.start_box(text("home.placeholder"), text("home.title"), choices, start, text("chat.hint"))


def _title_of(message: str) -> str:
    """The message's first line, cut to fit the side list."""
    first_line = message.splitlines()[0]

    return first_line if len(first_line) <= TITLE_LENGTH else f"{first_line[:TITLE_LENGTH - 1].rstrip()}…"


def _picked_projects(app: App, data: dict) -> list[Project]:
    """In the order the user picked them."""
    projects = [app.projects.find(project_id) for project_id in dict.fromkeys(text_value(data, "projects").split())]
    if not projects or not all(projects):
        raise ApiError(HTTPStatus.NOT_FOUND, text("error.noProject"))
    if any(project.is_missing for project in projects):
        raise ApiError(HTTPStatus.CONFLICT, text("projects.folderMissing"))

    return projects


def start_task(app: App, data: dict) -> dict:
    """Start: a new chat on the picked projects with the picked AI, model, effort, mode and place. An AI without one of
    them sends none."""
    message = text_value(data, "text").strip()
    if not message:
        raise ApiError(HTTPStatus.BAD_REQUEST, text("home.textMissing"))
    projects = _picked_projects(app, data)
    ai, model = controls.split_ai_pick(text_value(data, "ai"))
    effort, mode = data.get("effort") or None, data.get("mode") or None
    if ai not in AIS or any(name is not None and not is_ai_own_name(name) for name in (model, effort, mode)):
        raise ApiError(HTTPStatus.BAD_REQUEST, text("error.brokenRequest"))
    if ai not in app.config.ais_on():
        raise ApiError(HTTPStatus.CONFLICT, text("home.aiIsOff", ai=AIS[ai].name))
    refuse_impossible_command(ai, message, app.infos.of_project(ai, projects[0].id))
    title, worktree_name = _title_of(message), None
    if data.get("place") == controls.IN_WORKTREE and AIS[ai].make_worktree:
        refuse_without_commit(projects)
        worktree_name = worktrees.name_for(title)
    try:
        task = app.tasks.create(title, projects, AiChoice(ai, model, effort, mode), message, worktree_name)
    except OSError as error:
        log.error("A task couldn't be saved: %s", error)
        raise ApiError(HTTPStatus.CONFLICT, text("task.notSaved")) from None

    return {"go": urls.task(task.id)}


def live_parts(app: App, checks: list[Check], project: Project | None = None) -> dict:
    """What Home redraws when a check is done or an AI has said its models. project: the one picked at first."""
    choices = {CHOICES_PART: _start_choices(app, project or _last_project(app))} if app.projects.all() else {}

    return {**choices, HEALTH_PART: health_box(checks)}


def home_page(app: App, checks: list[Check], side_list: dict, project: Project | None = None) -> dict:
    live = {name: parts.live(name, part) for name, part in live_parts(app, checks, project).items()}
    if CHOICES_PART in live:
        main = {"template": HOME, "title": text("home.title"), "start": _start_box(live[CHOICES_PART])}
    else:
        main = {
            "template": HOME,
            "title": text("home.firstProject"),
            "text": text("home.firstProjectText"),
            "start": [parts.command(shell.START_COMMAND), add_project_form()],
        }
    main["problems"] = live[HEALTH_PART]

    return shell.frame(main, side_list)
