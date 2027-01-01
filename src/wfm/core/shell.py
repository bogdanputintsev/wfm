"""The page data of the frame every page sits in (`wfm.shells.default`), and of the small message pages."""

from __future__ import annotations

from wfm.core import parts, urls
from wfm.core.health_parts import CHECK_AGAIN_ACTION
from wfm.core.texts import text

FRAME = "wfm.shells.default.frame"
TOPBAR = "wfm.shells.default.topbar"
TOOL_STRIP = "wfm.shells.default.tool-strip"
COLUMN = "wfm.shells.default.column"
MESSAGE_PAGE = "wfm.shells.default.message-page"
STOP_APP_ACTION = "wfm.app.stop"
START_COMMAND = "wfm"

STOP_ICON_PART = "stopIcon"
STOP_BUTTON_PART = "stopButton"

STOPPED = "stopped"
NOT_RUNNING = "notRunning"
NOT_LOGGED_IN = "notLoggedIn"
LINK_USED = "linkUsed"
NOT_FOUND = "notFound"
FAILED = "failed"
MESSAGE_PAGES = (STOPPED, NOT_RUNNING, NOT_LOGGED_IN, LINK_USED, NOT_FOUND, FAILED)


def crumb(label: str, href: str | None = None) -> dict:
    """One step of where the page is, in the top bar; the last one is the open page and has no link."""
    return {"label": label, "href": href, "isOpenPage": href is None, "part": None}


def part_crumb(part: dict) -> dict:
    """A step that is a part of its own, for example the task's name with its menu."""
    return {"label": None, "href": None, "isOpenPage": False, "part": part}


def stop_button(icon_only: bool = True, running_count: int = 0) -> dict:
    """Stop wfm; it asks first and says how many tasks run. A page starts without the count and gets it live."""
    warning = text("topbar.stopWarningRunning", count=running_count) if running_count else text("topbar.stopWarning")
    confirm = parts.confirm_dialog(text("topbar.stopQuestion"), warning, text("topbar.stop"))

    return parts.button(text("topbar.stop"), icon="power-off", icon_only=icon_only, small=not icon_only,
                        action=STOP_APP_ACTION, confirm=confirm)


def topbar(crumbs: list[dict], has_sidebar: bool, actions: dict | None = None) -> dict:
    """actions: the open page's own buttons, before the app's."""
    sidebar_toggle = (
        parts.button(text("frame.toggleSidebar"), icon="bars", icon_only=True, hook="sidebar-toggle")
        if has_sidebar
        else None
    )

    return {
        "template": TOPBAR,
        "sidebarToggle": sidebar_toggle,
        "name": text("app.name"),
        "home": urls.HOME,
        "crumbs": crumbs,
        "actions": actions,
        "settings": parts.button(text("topbar.settings"), icon="gear", icon_only=True, href=urls.SETTINGS),
        "stop": parts.live(STOP_ICON_PART, stop_button()),
    }


def frame(main: dict, sidebar: dict | None, crumbs: list[dict] | None = None, actions: dict | None = None,
          panel: dict | None = None) -> dict:
    """The frame: the top bar, the side list (None: no side list), the page, a panel beside it and the tool strip."""
    return {
        "template": FRAME,
        "topbar": topbar(crumbs or [], sidebar is not None, actions),
        "sidebar": sidebar,
        "noSidebar": sidebar is None,
        "resizeLabel": text("frame.resizeSidebar"),
        "main": main,
        "panel": panel,
        "strip": {"template": TOOL_STRIP, "label": text("frame.tools"), "tools": []},
    }


def column(header: dict, body: list[dict], buttons: dict | None = None, narrow: bool = False,
           recheck: dict | None = None) -> dict:
    """A calm column of a setup or settings page. recheck: what Check again sends by itself when the user comes back
    to the tab, so a login done in a terminal shows at once; None on a page without a health check."""
    return {
        "template": COLUMN,
        "header": header,
        "body": body,
        "buttons": buttons,
        "narrow": narrow,
        "recheckAction": CHECK_AGAIN_ACTION if recheck is not None else None,
        "recheckData": recheck,
    }


def message_page(name: str) -> dict:
    """A small page with no frame: what happened and the command that helps, for example after Stop wfm."""
    header = parts.page_header(text(f"message.{name}.title"), eyebrow=text("app.name"),
                               text=text(f"message.{name}.text"))

    return {
        "template": MESSAGE_PAGE,
        "header": header,
        "command": parts.command(START_COMMAND),
        "hint": text(f"message.{name}.hint"),
        "waiting": parts.status("running", text("message.notRunning.waiting")) if name == NOT_RUNNING else None,
        "waitingText": text("message.notRunning.waiting") if name == NOT_RUNNING else None,
    }


def page_texts() -> dict:
    """What the page runtime draws by itself: an action failed, wfm can't be reached, a browser notification."""
    close = parts.button(text("dialog.close"), look="primary", hook=parts.CLOSE_HOOK)

    return {
        "errorDialog": parts.dialog(text("error.title"), None, [close]),
        "notAnswering": text("error.notAnswering"),
        "failed": text("error.failed", status="{status}"),
        "lostNotice": parts.notice(text("live.lost")),
        "notRunningPage": message_page(NOT_RUNNING),
        "stoppedPage": message_page(STOPPED),
        "notLoggedInPage": message_page(NOT_LOGGED_IN),
        "stoppedTitle": text("page.stoppedTitle"),
        "severalNotices": text("notice.several", count="{count}"),
    }
