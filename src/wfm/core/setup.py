"""Setup: the pages every project goes through when it is added, prefilled with the earlier answers.

1 trust, 2 git host, 3 AI, 4 health check, 5 look, language and notifications. Nothing of the project runs before Trust.
Part of the core: no extension may replace these pages.
"""

from __future__ import annotations

from http import HTTPStatus
from typing import TYPE_CHECKING

from wfm.core import git, parts, processes, shell, urls
from wfm.core.api import ApiError, list_not_saved, save_settings, text_value, trusted_project
from wfm.core.config import HOSTS
from wfm.core.connectors import AIS, HOST_NAMES, NO_HOST
from wfm.core.health_parts import check_again_button, check_again_data, check_row
from wfm.core.projects import Project
from wfm.core.settings_pages import host_rows, look_rows, permission_row, value_labels
from wfm.core.texts import text

if TYPE_CHECKING:
    from wfm.core.app import App

TRUST_PAGE = 1
HOST_PAGE = 2
AI_PAGE = 3
HEALTH_PAGE = 4
LOOK_PAGE = 5
PAGES = (TRUST_PAGE, HOST_PAGE, AI_PAGE, HEALTH_PAGE, LOOK_PAGE)
TRUST_ACTION = "wfm.setup.trust"
NOT_NOW_ACTION = "wfm.setup.notNow"
CHOOSE_ACTION = "wfm.setup.choose"
CONTINUE_ACTION = "wfm.setup.continue"


def _is_first_project(app: App) -> bool:
    """On the first project the answers become the settings for all projects."""
    return len(app.projects.all()) <= 1


def _guessed_host(guess: git.HostGuess) -> str | None:
    """The host the remote points to; "none" for a known host wfm doesn't support; None when it can't tell."""
    if guess.unsupported_name:
        return NO_HOST

    return guess.host


def _picked_ai(app: App, project: Project) -> str:
    """The AI as it applies to the project; when it isn't installed and another one is, that one."""
    current = app.config.value("ai", project.id)
    if processes.is_installed(AIS[current].program):
        return current

    return next((ai for ai, connector in AIS.items() if processes.is_installed(connector.program)), current)


def _buttons(project: Project, page: int, can_continue: bool = True, picked: str | None = None) -> dict:
    row = []
    if page > HOST_PAGE:
        row.append(parts.button(text("setup.back"), look="ghost", href=urls.setup(project.id, page - 1)))
    if page == LOOK_PAGE:
        row.append(parts.button(text("setup.finish"), icon="arrow-right", icon_after=True, look="primary",
                                href=urls.home_of(project.id)))
    else:
        row.append(parts.button(text("setup.continue"), look="primary", action=CONTINUE_ACTION,
                                send={"project": project.id, "page": page, "picked": picked},
                                disabled=not can_continue))

    return parts.button_row(row, end=True)


def _column(project: Project, page: int, title: str, page_text: str | None, body: list[dict], buttons: dict,
            recheck: dict | None = None) -> dict:
    header = parts.page_header(title, eyebrow=text("setup.pageOf", page=page, count=len(PAGES)), text=page_text,
                               meta=[{"icon": "folder", "text": str(project.folder)}] if page == TRUST_PAGE else None)
    main = shell.column(header, body, buttons, narrow=True, recheck=recheck)

    return shell.frame(main, None, [shell.crumb(text("setup.title", project=project.name))])


def trust_page(project: Project) -> dict:
    buttons = parts.button_row([
        parts.button(text("setup.notNow"), look="ghost", action=NOT_NOW_ACTION, send={"project": project.id}),
        parts.button(text("setup.trust"), look="primary", action=TRUST_ACTION, send={"project": project.id}),
    ], end=True)
    body = [parts.callout(text("setup.trustWarning", project=project.name))]

    return _column(project, TRUST_PAGE, text("setup.trustTitle", project=project.name), text("setup.trustText"),
                   body, buttons)


def _host_text(guess: git.HostGuess) -> str:
    if guess.unsupported_name:
        return text("setup.hostUnsupported", host=guess.unsupported_name)
    if guess.host:
        return text("setup.hostFromRemote", server=guess.server)
    if guess.server:
        return text("setup.hostUnknown", server=guess.server)

    return text("setup.hostNoRemote")


def host_page(app: App, project: Project) -> dict:
    remote = git.remote_url(project.folder)
    if remote is None and git.repository_problem(project.folder):
        body = [parts.setting_list(host_rows(app, project, None), control=check_again_button(project))]
        return _column(project, HOST_PAGE, text("setup.hostTitle"), None, body,
                       _buttons(project, HOST_PAGE, can_continue=False), recheck=check_again_data(project))

    guess = git.guess_host(remote)
    picked = app.config.local_value(project.id, "host") or _guessed_host(guess)
    app.health.start(project, app.config.value("ai", project.id), picked)
    labels = value_labels("host")
    items = [
        parts.choice(labels[host], text(f"host.{host}.detail"), host == picked, CHOOSE_ACTION,
                     {"project": project.id, "key": "host", "value": host})
        for host in HOSTS
    ]

    return _column(project, HOST_PAGE, text("setup.hostTitle"), _host_text(guess), [parts.choices(items)],
                   _buttons(project, HOST_PAGE, can_continue=picked is not None, picked=picked))


def ai_page(app: App, project: Project) -> dict:
    picked = _picked_ai(app, project)
    app.health.start(project, picked, app.config.local_value(project.id, "host"))
    items = [
        parts.choice(connector.name,
                     text("setup.aiFound") if processes.is_installed(connector.program) else text("setup.aiNotFound"),
                     ai == picked, CHOOSE_ACTION, {"project": project.id, "key": "ai", "value": ai})
        for ai, connector in AIS.items()
    ]
    page_text = text("setup.aiText") if _is_first_project(app) else text("setup.aiTextLater", project=project.name)

    return _column(project, AI_PAGE, text("setup.aiTitle"), page_text, [parts.choices(items)],
                   _buttons(project, AI_PAGE, picked=picked))


def _can_go_on(app: App, project: Project) -> bool:
    """Continue needs git and the AI; a missing host login only turns reviews and merge requests off."""
    return app.health.git().ok and app.health.ai(app.config.value("ai", project.id)).ok


def health_page(app: App, project: Project) -> dict:
    """Only what was picked: git, the project's AI and its host."""
    ai = app.config.value("ai", project.id)
    host = app.config.local_value(project.id, "host")
    app.health.start(project, ai, host)
    login = app.health.host(project, host, HOST_NAMES.get(host, text("settings.host")))
    checks = [app.health.git(), app.health.ai(ai)] + ([login] if login else [])
    can_go_on = _can_go_on(app, project)
    page_text = text("setup.healthText") if can_go_on else text("setup.healthBlocked")
    body = [parts.setting_list([check_row(check) for check in checks], control=check_again_button(project))]

    return _column(project, HEALTH_PAGE, text("setup.healthTitle"), page_text, body,
                   _buttons(project, HEALTH_PAGE, can_continue=can_go_on), recheck=check_again_data(project))


def look_page(app: App, project: Project) -> dict:
    body = [parts.setting_list([*look_rows(app), permission_row()])]

    return _column(project, LOOK_PAGE, text("setup.lookTitle"), text("setup.lookText"), body,
                   _buttons(project, LOOK_PAGE))


def not_added_page(project: Project) -> dict:
    header = parts.page_header(text("setup.notAddedTitle", project=project.name), text=text("setup.notAddedText"))

    return shell.frame(shell.column(header, [], narrow=True), None)


def setup_page(app: App, project_id: str, page: int) -> dict | None:
    """The setup page; a folder not trusted yet only gets the trust page. None when the project is unknown."""
    proposed = app.projects.find_proposed(project_id)
    if proposed:
        return trust_page(proposed)

    project = app.projects.find(project_id)
    if not project:
        return None
    pages = {AI_PAGE: ai_page, HEALTH_PAGE: health_page, LOOK_PAGE: look_page}

    return pages.get(page, host_page)(app, project)


def trust(app: App, data: dict) -> dict:
    """Adds the folder and goes on; also when another tab has added it already."""
    wanted_id = text_value(data, "project")
    try:
        project = app.projects.trust(wanted_id) or app.projects.find(wanted_id)
    except OSError as error:
        raise list_not_saved(error) from None
    if not project:
        raise ApiError(HTTPStatus.NOT_FOUND, text("setup.notProposed"))

    return {"go": urls.setup(project.id, HOST_PAGE)}


def not_now(app: App, data: dict) -> dict:
    """The folder is not added and nothing ran; back Home, or on the very first project a page that says so."""
    project = app.projects.forget_proposed(text_value(data, "project"))
    if app.projects.all() or not project:
        return {"go": urls.HOME}

    return {"page": not_added_page(project)}


def _save_ai(app: App, project: Project, ai: str) -> None:
    """First project: for all projects. Later: for this project only, unless it is the same as for all projects.
    An AI the user picks is on."""
    if ai not in app.config.ais_on():
        app.config.set_user(f"{ai}.on", True)
    if _is_first_project(app):
        app.config.set_user("ai", ai)
        app.config.set_local(project.id, "ai", None)
    elif ai == app.config.user_value("ai"):
        app.config.set_local(project.id, "ai", None)
    else:
        app.config.set_local(project.id, "ai", ai)


def choose(app: App, data: dict) -> dict:
    project = trusted_project(app, data)
    key = text_value(data, "key")
    value = text_value(data, "value")
    if key == "host" and value in HOSTS:
        save_settings(lambda: app.config.set_local(project.id, "host", value))
    elif key == "ai" and value in AIS:
        save_settings(lambda: _save_ai(app, project, value))
    else:
        raise ApiError(HTTPStatus.BAD_REQUEST, text("error.brokenRequest"))

    return {"reload": True}


def go_on(app: App, data: dict) -> dict:
    """Continue: saves what the page showed as picked, and opens the next page."""
    project = trusted_project(app, data)
    page = data.get("page")
    picked = data.get("picked")
    if page == HOST_PAGE:
        if picked not in HOSTS:
            raise ApiError(HTTPStatus.CONFLICT, text("setup.pickHostFirst"))
        save_settings(lambda: app.config.set_local(project.id, "host", picked))
    elif page == AI_PAGE:
        if picked not in AIS:
            raise ApiError(HTTPStatus.BAD_REQUEST, text("error.brokenRequest"))
        save_settings(lambda: _save_ai(app, project, picked))
    elif page == HEALTH_PAGE and not _can_go_on(app, project):
        raise ApiError(HTTPStatus.CONFLICT, text("setup.healthBlocked"))
    elif page not in (HOST_PAGE, AI_PAGE, HEALTH_PAGE):
        raise ApiError(HTTPStatus.BAD_REQUEST, text("error.brokenRequest"))

    return {"go": urls.setup(project.id, page + 1)}
