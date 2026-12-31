"""Home: "What do you want to do?" and the start box, with the project's tasks in the side list."""

from __future__ import annotations

from wfm.core import parts, shell
from wfm.core.projects import Project
from wfm.core.texts import text

HOME = "wfm.shells.default.home"
CHOICE_MENU_WIDTH_PX = 300
LEVELS = ("fast", "balanced", "strong")
DEFAULT_LEVEL = "balanced"


def _workflow_choice() -> dict:
    items = [parts.menu_item(text("home.auto"), detail=text("home.autoDetail"), current=True)]
    opener = parts.button(text("home.auto"), icon="wand-magic-sparkles", look="ghost", small=True,
                          tip=text("home.workflow"))

    return parts.dropdown(opener, items, choose=True, width=CHOICE_MENU_WIDTH_PX)


def _level_choice() -> dict:
    items = [
        parts.menu_item(text(f"home.level.{level}"), detail=text(f"home.level.{level}.detail"),
                        current=level == DEFAULT_LEVEL)
        for level in LEVELS
    ]
    opener = parts.button(text(f"home.level.{DEFAULT_LEVEL}"), icon="robot", look="ghost", small=True,
                          tip=text("home.level"))

    return parts.dropdown(opener, items, choose=True, width=CHOICE_MENU_WIDTH_PX)


def _folder_choice(project: Project) -> dict:
    items = [
        parts.menu_item(text("home.projectFolder"), detail=project.name, current=True),
        parts.menu_item(text("home.newWorktree"), detail=text("home.newWorktreeDetail")),
    ]
    opener = parts.button(text("home.projectFolder"), icon="folder", look="ghost", small=True,
                          tip=text("home.folder"))

    return parts.dropdown(opener, items, choose=True, width=CHOICE_MENU_WIDTH_PX)


def home_page(project: Project, projects: list[Project]) -> dict:
    start = parts.button(
        text("home.start"),
        icon="arrow-right",
        icon_after=True,
        look="primary",
        disabled=True,
        tip=text("home.startLater"),
        hook="start",
    )
    start_box = parts.start_box(
        placeholder=text("home.placeholder"),
        label=text("home.title"),
        choices=[_workflow_choice(), _level_choice(), _folder_choice(project)],
        start=start,
    )
    main = {"template": HOME, "title": text("home.title"), "start": start_box}
    sidebar = parts.task_list([], empty=text("home.noTasks"))

    return shell.frame(project, projects, main, sidebar)
