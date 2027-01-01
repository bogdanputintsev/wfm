"""Settings: All projects (General, Notifications, AI) and Projects (the list, and each
project's Project and Git and hosts pages).

Every setting lives in one place: All projects saves in the user layer, a project's pages in its local layer.
"""

from __future__ import annotations

from http import HTTPStatus
from typing import TYPE_CHECKING

from wfm import __version__
from wfm.core import config, git, parts, processes, shell, texts, urls
from wfm.core.api import ApiError, list_not_saved, save_settings, text_value, trusted_project
from wfm.core.connectors import AIS, HOST_NAMES, NO_HOST, ai_text
from wfm.core.health_parts import check_again_button, check_again_data, check_row
from wfm.core.home import add_project_form
from wfm.core.projects import Project
from wfm.core.texts import text

if TYPE_CHECKING:
    from wfm.core.app import App

SET_ACTION = "wfm.settings.set"
REMOVE_PROJECT_ACTION = "wfm.projects.remove"
CREATE_REPOSITORY_ACTION = "wfm.projects.createRepository"
SAME_AS_ALL_PROJECTS = ""
AI_DEFAULT = ""
GIT_STATUS_COMMAND = "git status"
GENERAL = "general"
AI = "ai"
PROJECT_PAGE = "project"
GIT_PAGE = "git"
NOTIFICATIONS = "notifications"
ALL_PROJECTS_GROUPS = (GENERAL, NOTIFICATIONS, AI)
PROJECT_GROUPS = (PROJECT_PAGE, GIT_PAGE)


def value_labels(key: str) -> dict[str, str]:
    """Every value a setting can take, with the words the page shows for it."""
    if key == "theme":
        return {theme: text(f"theme.{theme}") for theme in config.THEMES}
    if key in ("language", "aiLanguage"):
        return texts.available_languages()
    if key == "ai":
        return {ai: connector.name for ai, connector in AIS.items()}
    ai, name = config.ai_of_key(key)
    if ai and name == config.PERMISSIONS_KEY:
        return {mode: text(f"permissions.{mode}") for mode in AIS[ai].permissions}
    if key == "host":
        return {**HOST_NAMES, NO_HOST: text("host.none")}
    if key == "notifications":
        return {config.NO_NOTIFICATIONS: text("notifications.noneHere")}

    raise ValueError(f"No labels for the setting {key!r}")


def setting_choice(key: str, current, project_id: str | None = None, same_as: str | None = None) -> dict:
    """A drop-down that saves the picked value right away. same_as: the project's first row, "Same as all projects
    (that value)", which removes the project's own value; current is then None while the project has none."""
    labels = value_labels(key)
    send = {"key": key, "project": project_id} if project_id else {"key": key}
    items = []
    if same_as is not None:
        same_label = text("settings.sameAsAll", value=labels.get(same_as, same_as))
        items.append(parts.menu_item(same_label, current=current is None, action=SET_ACTION,
                                     send=dict(send, value=SAME_AS_ALL_PROJECTS)))
    items += [
        parts.menu_item(label, current=value == current, action=SET_ACTION, send=dict(send, value=value))
        for value, label in labels.items()
    ]
    shown = next((item["label"] for item in items if item["current"]), text("settings.notPicked"))
    opener = parts.button(shown, small=True)

    return parts.dropdown(opener, items, choose=True)


def look_rows(app: App) -> list[dict]:
    """Theme, page language and AI writing language: General's rows, also the last setup page."""
    return [
        parts.setting_item(text("settings.theme"), control=setting_choice("theme", app.config.user_value("theme"))),
        parts.setting_item(text("settings.language"),
                           control=setting_choice("language", app.config.user_value("language"))),
        parts.setting_item(text("settings.aiLanguage"), text=text("settings.aiLanguageDetail"),
                           control=setting_choice("aiLanguage", app.config.user_value("aiLanguage"))),
    ]


def host_rows(app: App, project: Project, host: str | None) -> list[dict]:
    """The project's git host and its login, or the fix when the folder is gone or not a git repository."""
    if project.is_missing:
        return [parts.setting_item(str(project.folder), code=True, warning=text("projects.folderMissing"))]
    problem = git.repository_problem(project.folder)
    if problem == git.NOT_INSTALLED:
        return [parts.setting_item("git", warning=text("health.git.missing"))]
    if problem == git.FAILED:
        return [parts.setting_item(str(project.folder), code=True, warning=text("setup.gitFailed"),
                                   body=parts.command(GIT_STATUS_COMMAND))]
    if problem == git.NOT_REPOSITORY:
        create = parts.button(text("setup.createRepository"), small=True, action=CREATE_REPOSITORY_ACTION,
                              send={"project": project.id})
        return [parts.setting_item(str(project.folder), code=True, warning=text("setup.notRepository"), control=create)]

    guess = git.guess_host(git.remote_url(project.folder))
    remote_text = text("settings.remote", server=guess.server) if guess.server else text("settings.noRemote")
    rows = [parts.setting_item(text("settings.host"), text=remote_text,
                               control=setting_choice("host", host, project.id))]
    login = app.health.host(project, host, text("settings.hostLogin"))
    if login:
        rows.append(check_row(login))

    return rows


def _navigation(app: App, current: str, open_project: Project | None) -> dict:
    all_projects = [
        {"label": text(f"settings.{group}"), "href": urls.settings_group(group), "current": current == group}
        for group in ALL_PROJECTS_GROUPS
    ]
    projects = [{"label": text("settings.projects"), "href": urls.settings_group(urls.PROJECTS_GROUP),
                 "current": current == urls.PROJECTS_GROUP}]
    for project in app.projects.all():
        projects.append({"label": project.name, "href": urls.project_settings(project.id, PROJECT_PAGE),
                         "current": False})
        if open_project and project.id == open_project.id:
            projects += [
                {"label": text(f"settings.{group}"), "href": urls.project_settings(project.id, group),
                 "current": current == group, "quiet": True}
                for group in PROJECT_GROUPS
            ]

    return parts.nav_list([
        {"title": text("settings.allProjects"), "items": all_projects},
        {"title": text("settings.projects"), "items": projects},
    ])


def _page(app: App, current: str, header: dict, body: list[dict], open_project: Project | None = None,
          recheck: dict | None = None) -> dict:
    main = shell.column(header, body, recheck=recheck)
    crumbs = [shell.crumb(text("settings.title"))]

    return shell.frame(main, _navigation(app, current, open_project), crumbs)


def general_page(app: App) -> dict:
    stop = parts.live(shell.STOP_BUTTON_PART, shell.stop_button(icon_only=False))
    app_row = parts.setting_item(
        text("settings.version", version=__version__),
        text=text("settings.appDetail", port=app.server.server_port, folder=str(app.home)),
        control=stop,
    )
    header = parts.page_header(text("settings.general"), eyebrow=text("settings.allProjects"))
    body = [parts.setting_list(look_rows(app)), parts.setting_list([app_row], title=text("settings.app"))]

    return _page(app, GENERAL, header, body)


def permission_row() -> dict:
    """Whether this browser lets wfm show notifications; also on the last setup page."""
    return parts.setting_item(text("notifications.browser"), text=text("notifications.about"),
                              control=parts.notification_permission())


def _is_kind_on(app: App) -> list[bool]:
    return [app.config.user_value(key) for key in config.NOTICE_KEYS]


def _notifications_summary(app: App) -> str:
    """How many kinds are on, for a project's "Same as all projects (all)"."""
    is_on = _is_kind_on(app)
    if all(is_on):
        return text("notifications.all")

    return text("notifications.some") if any(is_on) else text("notifications.off")


def notifications_page(app: App) -> dict:
    kinds = [
        parts.setting_item(text(f"notifications.{key}"),
                           control=parts.switch(text(f"notifications.{key}"), is_on, SET_ACTION,
                                                {"key": key, "value": not is_on}))
        for key, is_on in zip(config.NOTICE_KEYS, _is_kind_on(app))
    ]
    header = parts.page_header(text("settings.notifications"), eyebrow=text("settings.allProjects"),
                               text=text("notifications.text"))
    body = [parts.setting_list([permission_row()]), parts.setting_list(kinds, title=text("notifications.when"))]

    return _page(app, NOTIFICATIONS, header, body)


def _ai_name_choice(key: str, current: str | None, labels: dict[str, str]) -> dict:
    """A model or effort of an AI. A saved one the AI doesn't list stays in the menu, so it is never hidden."""
    if current and current not in labels:
        labels = {**labels, current: current}
    items = [
        parts.menu_item(label, current=value == (current or AI_DEFAULT), action=SET_ACTION,
                        send={"key": key, "value": value})
        for value, label in {AI_DEFAULT: text("ai.default"), **labels}.items()
    ]
    shown = next(item["label"] for item in items if item["current"])

    return parts.dropdown(parts.button(shown, small=True), items, choose=True)


def _ai_rows(app: App, ai: str) -> list[dict]:
    """An AI that is on: its login, and what its chats start with."""
    info = app.health.ai_info(ai)
    model, effort = app.config.user_value(f"{ai}.model"), app.config.user_value(f"{ai}.effort")
    efforts = {effort_name: effort_name for effort_name in info.efforts_of(model)}
    permissions = app.config.user_value(f"{ai}.permissions")

    rows = [
        check_row(app.health.ai(ai)),
        parts.setting_item(text("settings.model"), control=_ai_name_choice(
            f"{ai}.model", model, {known.id: known.name for known in info.models})),
        parts.setting_item(text("settings.effort"), text=text("settings.effortDetail"),
                           control=_ai_name_choice(f"{ai}.effort", effort, efforts)),
    ]
    if len(AIS[ai].permissions) > 1:
        rows.append(parts.setting_item(text("settings.permissions"), text=ai_text(ai, f"permissions.{permissions}"),
                                       control=setting_choice(f"{ai}.permissions", permissions)))

    return rows


def _ai_list(app: App, ai: str, default: str) -> dict:
    is_on = ai in app.config.ais_on()
    switch = None if ai == default else parts.switch(text("settings.aiOn", ai=AIS[ai].name), is_on, SET_ACTION,
                                                     {"key": f"{ai}.on", "value": not is_on})
    rows = _ai_rows(app, ai) if is_on else [parts.setting_item(text("settings.aiOff"), quiet=True)]

    return parts.setting_list(rows, title=AIS[ai].name, control=switch)


def ai_page(app: App) -> dict:
    ai = app.config.user_value("ai")
    choice_row = parts.setting_item(text("settings.aiChoice"), text=text("settings.aiChoiceDetail"),
                                    control=setting_choice("ai", ai))
    header = parts.page_header(text("settings.ai"), eyebrow=text("settings.allProjects"))
    body = [parts.setting_list([choice_row], control=check_again_button()),
            *(_ai_list(app, listed, ai) for listed in AIS)]

    return _page(app, AI, header, body, recheck=check_again_data())


def projects_page(app: App) -> dict:
    rows = []
    for project in app.projects.all():
        confirm = parts.confirm_dialog(text("projects.removeQuestion", project=project.name),
                                       text("projects.removeWarning"), text("projects.remove"))
        remove = parts.button(text("projects.remove"), icon="trash", icon_only=True, small=True,
                              action=REMOVE_PROJECT_ACTION, send={"project": project.id}, confirm=confirm)
        open_settings = parts.button(text("projects.settings"), icon="gear", icon_only=True, small=True,
                                     href=urls.project_settings(project.id, PROJECT_PAGE))
        warning = text("projects.folderMissing") if project.is_missing else None
        rows.append(parts.setting_item(project.name, text=str(project.folder), warning=warning,
                                       control=[open_settings, remove], quiet=project.is_missing))

    header = parts.page_header(text("settings.projects"), text=text("projects.about"))
    body = [add_project_form()]
    if rows:
        body.append(parts.setting_list(rows))

    return _page(app, urls.PROJECTS_GROUP, header, body)


def _project_header(project: Project, group: str) -> dict:
    return parts.page_header(text(f"settings.{group}"), eyebrow=project.name,
                             meta=[{"icon": "folder", "text": str(project.folder)}])


def project_page(app: App, project: Project) -> dict:
    local_ai = app.config.local_value(project.id, "ai")
    ai_row = parts.setting_item(text("settings.aiChoice"),
                                control=setting_choice("ai", local_ai, project.id, app.config.user_value("ai")))
    local_notifications = app.config.local_value(project.id, "notifications")
    notifications_row = parts.setting_item(
        text("settings.notifications"),
        control=setting_choice("notifications", local_notifications, project.id, _notifications_summary(app)),
    )
    body = [parts.setting_list([ai_row, notifications_row], title=text("settings.differentHere"))]

    return _page(app, PROJECT_PAGE, _project_header(project, PROJECT_PAGE), body, project)


def git_page(app: App, project: Project) -> dict:
    rows = host_rows(app, project, app.config.local_value(project.id, "host"))
    body = [parts.setting_list(rows, control=check_again_button(project))]

    return _page(app, GIT_PAGE, _project_header(project, GIT_PAGE), body, project, recheck=check_again_data(project))


def settings_page(app: App, path: str) -> dict | None:
    """The settings page at the path, None when there is none."""
    parts_of_path = [part for part in path[len(urls.SETTINGS):].split("/") if part]
    if not parts_of_path or parts_of_path == [GENERAL]:
        return general_page(app)
    if parts_of_path == [NOTIFICATIONS]:
        return notifications_page(app)
    if parts_of_path == [AI]:
        return ai_page(app)
    if parts_of_path == [urls.PROJECTS_GROUP]:
        return projects_page(app)
    if len(parts_of_path) == 3 and parts_of_path[0] == urls.PROJECTS_GROUP:
        project = app.projects.find(parts_of_path[1])
        if project and parts_of_path[2] == PROJECT_PAGE:
            return project_page(app, project)
        if project and parts_of_path[2] == GIT_PAGE:
            return git_page(app, project)

    return None


def set_setting(app: App, data: dict) -> dict:
    """Saves one setting where its page is: a project's own value, or the value for all projects."""
    key = text_value(data, "key")
    value = data.get("value")
    if data.get("project") is not None:
        project = trusted_project(app, data)
        if key not in config.PROJECT_KEYS:
            raise ApiError(HTTPStatus.BAD_REQUEST, text("error.brokenRequest"))
        saved = None if value == SAME_AS_ALL_PROJECTS else value
        save = lambda: app.config.set_local(project.id, key, saved)
    else:
        if key not in config.user_keys() or key == "port":
            raise ApiError(HTTPStatus.BAD_REQUEST, text("error.brokenRequest"))
        saved = None if value == AI_DEFAULT and config.is_ai_name_key(key) else value
        save = lambda: app.config.set_user(key, saved)

    if saved is not None and not config.is_allowed(key, saved):
        raise ApiError(HTTPStatus.BAD_REQUEST, text("error.brokenRequest"))
    save_settings(save)

    return {"reload": True}


def remove_project(app: App, data: dict) -> dict:
    project = trusted_project(app, data)
    try:
        app.projects.remove(project.id)
    except OSError as error:
        raise list_not_saved(error) from None

    return {"go": urls.settings_group(urls.PROJECTS_GROUP)}


def create_repository(app: App, data: dict) -> dict:
    project = trusted_project(app, data)
    if not processes.is_installed("git"):
        raise ApiError(HTTPStatus.CONFLICT, text("health.git.missing"))
    if not git.create_repository(project.folder):
        raise ApiError(HTTPStatus.CONFLICT, text("setup.createRepositoryFailed"))

    return {"reload": True}
