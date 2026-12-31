"""The page data of the frame every page sits in (`wfm.shells.default`), and of the small message pages."""

from __future__ import annotations

from wfm.core import parts
from wfm.core.projects import Project
from wfm.core.texts import text

FRAME = "wfm.shells.default.frame"
TOPBAR = "wfm.shells.default.topbar"
TOOL_STRIP = "wfm.shells.default.tool-strip"
MESSAGE_PAGE = "wfm.shells.default.message-page"
STOP_APP_ACTION = "wfm.app.stop"
START_COMMAND = "wfm"
MENU_WIDTH_PX = 320

STOPPED = "stopped"
NOT_LOGGED_IN = "notLoggedIn"
LINK_USED = "linkUsed"
PROJECT_NOT_OPEN = "projectNotOpen"
NO_PROJECT = "noProject"
NOT_FOUND = "notFound"
MESSAGE_PAGES = (STOPPED, NOT_LOGGED_IN, LINK_USED, PROJECT_NOT_OPEN, NO_PROJECT, NOT_FOUND)


def project_url(project: Project) -> str:
    return f"/projects/{project.id}/"


def project_switcher(current: Project, projects: list[Project]) -> dict:
    items = [
        parts.menu_item(project.name, detail=str(project.folder), current=project.id == current.id,
                        href=project_url(project))
        for project in projects
    ]
    opener = parts.button(current.name, look="ghost", tip=text("topbar.switchProject"))

    return parts.dropdown(opener, items, width=MENU_WIDTH_PX)


def stop_button() -> dict:
    confirm = parts.confirm_dialog(text("topbar.stopQuestion"), text("topbar.stopWarning"), text("topbar.stop"))

    return parts.button(text("topbar.stop"), icon="power-off", icon_only=True, action=STOP_APP_ACTION, confirm=confirm)


def topbar(current: Project, projects: list[Project], has_sidebar: bool) -> dict:
    sidebar_toggle = (
        parts.button(text("frame.toggleSidebar"), icon="bars", icon_only=True, hook="sidebar-toggle")
        if has_sidebar
        else None
    )

    return {
        "template": TOPBAR,
        "sidebarToggle": sidebar_toggle,
        "home": project_url(current),
        "switcher": project_switcher(current, projects),
        "settings": parts.button(text("topbar.settings"), icon="gear", icon_only=True, disabled=True,
                                 tip=text("topbar.settingsLater")),
        "stop": stop_button(),
    }


def frame(current: Project, projects: list[Project], main: dict, sidebar: dict | None) -> dict:
    """The frame: the top bar, the side list (None: no side list), the page and the tool strip."""
    return {
        "template": FRAME,
        "topbar": topbar(current, projects, has_sidebar=sidebar is not None),
        "sidebar": sidebar,
        "noSidebar": sidebar is None,
        "resizeLabel": text("frame.resizeSidebar"),
        "main": main,
        "strip": {"template": TOOL_STRIP, "label": text("frame.tools"), "tools": []},
    }


def message_page(name: str) -> dict:
    """A small page with no frame: what happened and the command that helps, for example after Stop wfm."""
    header = parts.page_header(text(f"message.{name}.title"), eyebrow=text("message.eyebrow"),
                               text=text(f"message.{name}.text"))

    return {
        "template": MESSAGE_PAGE,
        "header": header,
        "command": parts.command(START_COMMAND),
        "hint": text(f"message.{name}.hint"),
    }


def page_texts() -> dict:
    """What the page runtime needs to tell the user that an action failed."""
    close = parts.button(text("dialog.close"), look="primary", hook=parts.CLOSE_HOOK)

    return {
        "errorDialog": parts.dialog(text("error.title"), None, [close]),
        "notAnswering": text("error.notAnswering"),
        "failed": text("error.failed", status="{status}"),
    }
