"""Home: "What do you want to do?" and the start box, or adding the first project; the health box under it."""

from __future__ import annotations

import logging
from http import HTTPStatus
from typing import TYPE_CHECKING

from wfm.core import parts, shell, urls
from wfm.core.ai import AiInfo
from wfm.core.api import ApiError, text_value, trusted_project
from wfm.core.config import is_ai_own_name
from wfm.core.connectors import AI_NAMES
from wfm.core.health import Check
from wfm.core.health_parts import health_box
from wfm.core.projects import Project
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
MODEL_SEPARATOR = "/"
"""Between the AI and its model in what the AI menu sends; only the AI for its own default model."""
TITLE_LENGTH = 80


def add_project_form() -> dict:
    """Paste a folder's path; a browser can't give the app a folder's path, so there is no Browse button."""
    add = parts.button(text("projects.add"), look="primary", action=ADD_PROJECT_ACTION)

    return parts.path_form(text("projects.pathLabel"), text("projects.pathPlaceholder"), add)


def _ai_pick(ai: str, model: str | None) -> str:
    return f"{ai}{MODEL_SEPARATOR}{model}" if model else ai


def _models(app: App, ai: str, info: AiInfo) -> dict[str | None, str]:
    """The AI's models with the names to show; None is its own default. A saved model it doesn't list stays."""
    names = {None: AI_NAMES[ai], **{model.id: model.name for model in info.models}}
    saved = app.config.user_value(f"{ai}.model")

    return names if saved in names else {**names, saved: saved}


def _project_choice(app: App, current: Project) -> dict:
    items = [parts.menu_item(project.name, detail=str(project.folder), pick=project.id, current=project.id == current.id,
                             disabled=project.is_missing)
             for project in app.projects.all()]
    opener = parts.button(current.name, icon="folder", look="ghost", small=True, tip=text("home.project"))

    return parts.dropdown(opener, items, choose=True, name="project")


def _ai_choice(models: dict[str, dict[str | None, str]], current: str) -> dict:
    items = [
        parts.menu_item(name, detail=AI_NAMES[ai] if model else text("home.defaultModel"), pick=_ai_pick(ai, model),
                        current=_ai_pick(ai, model) == current)
        for ai, names in models.items() for model, name in names.items()
    ]
    shown = next(item["label"] for item in items if item["current"])
    opener = parts.button(shown, icon="robot", look="ghost", small=True, tip=text("home.ai"))

    return parts.dropdown(opener, items, choose=True, name="ai")


def _effort_choice(info: AiInfo, model: str | None, saved: str | None) -> dict:
    """Only what the model can work with. The saved effort stays when the AI doesn't say what its model can do."""
    efforts = info.efforts_of(model)
    is_known = bool(info.models) if model is None else any(known.id == model for known in info.models)
    if saved and not is_known:
        efforts = (saved,)
    current = saved if saved in efforts else None
    labels = {None: text("home.defaultEffort"), **{effort: effort for effort in efforts}}
    items = [parts.menu_item(label, pick=effort or "", current=effort == current) for effort, label in labels.items()]
    opener = parts.button(labels[current], icon="bolt", look="ghost", small=True, tip=text("home.effort"))

    return parts.dropdown(opener, items, choose=True, name="effort")


def _last_project(app: App) -> Project:
    """The project of the last changed task, or else the first one whose folder is there."""
    projects = app.projects.all()
    usable = [project for project in projects if not project.is_missing]
    by_id = {project.id: project for project in usable}
    for task in app.tasks.all():
        if task.projects and task.projects[0].id in by_id:
            return by_id[task.projects[0].id]

    return (usable or projects)[0]


def _start_choices(app: App) -> dict:
    """The drop-downs under the text. An AI that hasn't said yet what it can do offers what it said last time."""
    infos = {ai: app.health.known_ai_info(ai) for ai in app.config.ais_on()}
    models = {ai: _models(app, ai, info) for ai, info in infos.items()}
    project = _last_project(app)
    project_ais = {}
    for listed in app.projects.all():
        ai = app.config.ai_for(listed.id)
        project_ais[listed.id] = _ai_pick(ai, app.config.user_value(f"{ai}.model"))
    efforts = [
        {"ai": _ai_pick(ai, model),
         "part": _effort_choice(infos[ai], model, app.config.user_value(f"{ai}.effort"))}
        for ai, names in models.items() for model in names
    ]

    return parts.start_choices([_project_choice(app, project), _ai_choice(models, project_ais[project.id])], efforts,
                               project_ais)


def _start_box(choices: dict) -> dict:
    start = parts.button(text("home.start"), icon="arrow-right", icon_after=True, look="primary", tip=text("home.startTip"),
                         action=START_ACTION)

    return parts.start_box(text("home.placeholder"), text("home.title"), choices, start)


def _title_of(message: str) -> str:
    """The message's first line, cut to fit the side list."""
    first_line = message.splitlines()[0]

    return first_line if len(first_line) <= TITLE_LENGTH else f"{first_line[:TITLE_LENGTH - 1].rstrip()}…"


def start_task(app: App, data: dict) -> dict:
    """Start: a new chat on one project with the picked AI, model and effort."""
    message = text_value(data, "text").strip()
    if not message:
        raise ApiError(HTTPStatus.BAD_REQUEST, text("home.textMissing"))
    project = trusted_project(app, data)
    if project.is_missing:
        raise ApiError(HTTPStatus.CONFLICT, text("projects.folderMissing"))
    ai, _, model = text_value(data, "ai").partition(MODEL_SEPARATOR)
    effort = text_value(data, "effort")
    if ai not in AI_NAMES or any(name and not is_ai_own_name(name) for name in (model, effort)):
        raise ApiError(HTTPStatus.BAD_REQUEST, text("error.brokenRequest"))
    if ai not in app.config.ais_on():
        raise ApiError(HTTPStatus.CONFLICT, text("home.aiIsOff", ai=AI_NAMES[ai]))
    try:
        task = app.tasks.create(_title_of(message), [project], AiChoice(ai, model or None, effort or None), message)
    except OSError as error:
        log.error("A task couldn't be saved: %s", error)
        raise ApiError(HTTPStatus.CONFLICT, text("task.notSaved")) from None

    return {"go": urls.task(task.id)}


def live_parts(app: App, checks: list[Check]) -> dict:
    """What Home redraws when a check is done or an AI has said its models."""
    choices = {CHOICES_PART: _start_choices(app)} if app.projects.all() else {}

    return {**choices, HEALTH_PART: health_box(checks)}


def home_page(app: App, checks: list[Check], side_list: dict) -> dict:
    live = {name: parts.live(name, part) for name, part in live_parts(app, checks).items()}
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
