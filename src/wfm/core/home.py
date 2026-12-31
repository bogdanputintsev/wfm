"""Home: "What do you want to do?" and the start box, or adding the first project; the health box under it."""

from __future__ import annotations

from wfm.core import parts, shell
from wfm.core.health import Check
from wfm.core.health_parts import health_box
from wfm.core.projects import Project
from wfm.core.texts import text

HOME = "wfm.shells.default.home"
ADD_PROJECT_ACTION = "wfm.projects.add"
LEVELS = ("fast", "balanced", "strong")
DEFAULT_LEVEL = "balanced"


def add_project_form() -> dict:
    """Paste a folder's path; a browser can't give the app a folder's path, so there is no Browse button."""
    add = parts.button(text("projects.add"), look="primary", action=ADD_PROJECT_ACTION)

    return parts.path_form(text("projects.pathLabel"), text("projects.pathPlaceholder"), add)


def _workflow_choice() -> dict:
    items = [parts.menu_item(text("home.auto"), detail=text("home.autoDetail"), current=True)]
    opener = parts.button(text("home.auto"), icon="wand-magic-sparkles", look="ghost", small=True,
                          tip=text("home.workflow"))

    return parts.dropdown(opener, items, choose=True)


def _level_choice() -> dict:
    items = [
        parts.menu_item(text(f"home.level.{level}"), detail=text(f"home.level.{level}.detail"),
                        current=level == DEFAULT_LEVEL)
        for level in LEVELS
    ]
    opener = parts.button(text(f"home.level.{DEFAULT_LEVEL}"), icon="robot", look="ghost", small=True,
                          tip=text("home.level"))

    return parts.dropdown(opener, items, choose=True)


def _start_box() -> dict:
    start = parts.button(
        text("home.start"),
        icon="arrow-right",
        icon_after=True,
        look="primary",
        disabled=True,
        tip=text("home.startLater"),
        hook="start",
    )

    return parts.start_box(
        placeholder=text("home.placeholder"),
        label=text("home.title"),
        choices=[_workflow_choice(), _level_choice()],
        start=start,
    )


def home_page(projects: list[Project], checks: list[Check]) -> dict:
    if projects:
        main = {"template": HOME, "title": text("home.title"), "start": _start_box()}
    else:
        main = {
            "template": HOME,
            "title": text("home.firstProject"),
            "text": text("home.firstProjectText"),
            "start": [parts.command(shell.START_COMMAND), add_project_form()],
        }
    main["problems"] = health_box(checks)
    sidebar = parts.task_list([], empty=text("home.noTasks"))

    return shell.frame(main, sidebar)
