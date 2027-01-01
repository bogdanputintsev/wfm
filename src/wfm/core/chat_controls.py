"""The controls of a chat: its projects, its AI with model and effort, its mode, and what picking in them does.

Projects and the AI can only change between answers, because the AI's program has to start again for it. What it left
running ends with it, so the page asks first and sends which commands it named.
"""

from __future__ import annotations

from http import HTTPStatus
from typing import TYPE_CHECKING, Callable

from wfm.core import controls, handover, parts, worktrees
from wfm.core.agents import known_events
from wfm.core.ai import AiInfo
from wfm.core.api import ApiError, saved_task_change, text_value
from wfm.core.config import is_ai_own_name
from wfm.core.connectors import AIS, ai_name
from wfm.core.projects import Project
from wfm.core.tasks import AiChoice, Task
from wfm.core.texts import text

if TYPE_CHECKING:
    from wfm.core.app import App

SET_PROJECT_ACTION = "wfm.task.setProject"
SET_AI_ACTION = "wfm.task.setAi"
SET_EFFORT_ACTION = "wfm.task.setEffort"
SET_MODE_ACTION = "wfm.task.setMode"
CONTINUE_WITH_ACTION = "wfm.task.continueWith"


def info_of(app: App, task: Task) -> AiInfo:
    return app.infos.of_chat(task.choice.ai, task.projects[0].id, task.id)


def current_mode(app: App, task: Task) -> str | None:
    """Until the AI has said its mode, the one it should start in."""
    ai = task.choice.ai
    permissions = app.config.value(f"{ai}.permissions", task.projects[0].id)

    return task.choice.mode or AIS[ai].start_mode(info_of(app, task), permissions)


def _restart(app: App, task: Task, what: str) -> dict:
    """What a button that starts the AI's program again needs. what: the change, as the button names it."""
    running = app.chats.of(task.id).background
    ends = [item["id"] for item in running]
    if not running:
        return {"ends": ends, "confirm": None}
    names = ", ".join(item["title"] for item in running)
    confirm = parts.confirm_dialog(text("controls.restartQuestion", commands=names),
                                   text("controls.restartText", ai=ai_name(task.choice.ai), change=what),
                                   text("controls.restartYes"), danger=False)

    return {"ends": ends, "confirm": confirm}


def _project_row(app: App, task: Task, project: Project) -> dict:
    is_on = project.id in [used.id for used in task.projects]
    is_last = is_on and len(task.projects) == 1
    key = "controls.removeProject" if is_on else "controls.addProject"
    restart = _restart(app, task, text(key, project=project.name))

    return parts.menu_item(
        project.name, detail=text("projects.folderMissing") if project.is_missing else str(project.folder), check=is_on,
        disabled=task.is_active or is_last or project.is_missing and not is_on, action=SET_PROJECT_ACTION,
        send={"task": task.id, "project": project.id, "on": not is_on, "ends": restart["ends"]},
        confirm=restart["confirm"])


def _project_menu(app: App, task: Task) -> dict:
    listed = app.projects.all()
    removed = [project for project in task.projects if project.id not in [known.id for known in listed]]
    rows = [_project_row(app, task, project) for project in [*listed, *removed]]
    locked = text("controls.lockedProjects") if task.is_active else None

    return controls.project_menu(rows, [project.name for project in task.projects], locked=locked)


def _ai_menu(app: App, task: Task) -> dict:
    """The chat's own AI is always in it, also when it was turned off meanwhile."""
    own_ai = task.choice.ai
    infos = {ai: info_of(app, task) if ai == own_ai else app.health.known_ai_info(ai)
             for ai in AIS if ai == own_ai or ai in app.config.ais_on()}

    def row(pick: str) -> dict:
        other_ai = controls.split_ai_pick(pick)[0]
        restart = {"ends": [], "confirm": None}
        if other_ai != own_ai:
            restart = _restart(app, task, text("controls.switchAi", ai=AIS[other_ai].name))

        return {"action": SET_AI_ACTION, "send": {"task": task.id, "pick": pick, "ends": restart["ends"]},
                "confirm": restart["confirm"]}

    others = tuple(ai for ai in infos if ai != own_ai) if task.is_active else ()

    return controls.ai_menu(app, infos, controls.ai_pick(own_ai, task.choice.model), row, is_home=False, locked_ais=others,
                            locked=text("controls.lockedAi"))


def choices_part(app: App, task: Task) -> dict | None:
    """The drop-downs under the message box. An AI without a connector can't be changed any more."""
    if task.choice.ai not in AIS:
        return None
    info = info_of(app, task)
    effort = controls.effort_menu(
        info, task.choice.model, task.choice.effort,
        lambda value: {"action": SET_EFFORT_ACTION, "send": {"task": task.id, "effort": value}}, is_home=False)
    mode = controls.mode_menu(
        task.choice.ai, info, current_mode(app, task),
        lambda value: {"action": SET_MODE_ACTION, "send": {"task": task.id, "mode": value}}, is_home=False)

    return parts.button_row([menu for menu in (_project_menu(app, task), _ai_menu(app, task), effort, mode, _place_info(task))
                             if menu])


def _place_info(task: Task) -> dict | None:
    used = [worktree for worktree in (task.worktree_of(project) for project in task.projects) if worktree]
    if not used:
        return None
    rows = []
    for project in task.projects:
        rows += [parts.menu_heading(project.name), parts.menu_note(str(task.folder_of(project)))]

    return controls.place_info(used[0].name, rows)


def continue_with_buttons(app: App, task: Task) -> list[dict]:
    """For a chat whose AI reached its limit: every other AI that is ready to go on with it."""
    buttons = []
    for ai in app.config.ais_on():
        if ai == task.choice.ai or not app.health.is_ai_ready(ai):
            continue
        restart = _restart(app, task, text("controls.switchAi", ai=AIS[ai].name))
        buttons.append(parts.button(text("controls.continueWith", ai=AIS[ai].name), icon="robot", small=True,
                                    action=CONTINUE_WITH_ACTION, confirm=restart["confirm"],
                                    send={"task": task.id, "ai": ai, "ends": restart["ends"]}))

    return buttons


# --- what a pick does ---


def _task(app: App, data: dict) -> Task:
    task = app.tasks.find(text_value(data, "task"))
    if not task:
        raise ApiError(HTTPStatus.NOT_FOUND, text("task.changedMeanwhile"))

    return task


def _check_restart(app: App, task: Task, data: dict) -> None:
    """Nothing the page didn't name may end."""
    ends = data.get("ends")
    if not isinstance(ends, list):
        raise ApiError(HTTPStatus.BAD_REQUEST, text("error.brokenRequest"))
    if any(item["id"] not in ends for item in app.chats.of(task.id).background):
        raise ApiError(HTTPStatus.CONFLICT, text("controls.moreRunning"))


def _own_name(value: str) -> str | None:
    """A model, an effort or a mode as an AI names it; an empty text is its default."""
    if value and not is_ai_own_name(value):
        raise ApiError(HTTPStatus.BAD_REQUEST, text("error.brokenRequest"))

    return value or None


def refuse_without_commit(projects: list[Project]) -> None:
    """Raises an ApiError for a project git can't make a worktree of."""
    for project in projects:
        if not worktrees.can_make(project.folder):
            raise ApiError(HTTPStatus.CONFLICT, text("worktree.noCommit", project=project.name))


def set_project(app: App, data: dict) -> dict:
    """Adds a project to the chat, or takes one out of it. At least one stays."""
    task, project_id, is_on = _task(app, data), text_value(data, "project"), data.get("on")
    _check_restart(app, task, data)
    others = [project for project in task.projects if project.id != project_id]
    if is_on is True:
        project = app.projects.find(project_id)
        if not project:
            raise ApiError(HTTPStatus.NOT_FOUND, text("error.noProject"))
        if project.is_missing:
            raise ApiError(HTTPStatus.CONFLICT, text("projects.folderMissing"))
        if task.worktree_name:
            refuse_without_commit([project])
        projects = [*others, project]
    elif others:
        projects = others
    else:
        raise ApiError(HTTPStatus.CONFLICT, text("controls.lastProject"))

    answer = saved_task_change(lambda: app.tasks.set_projects(task.id, projects))
    app.chats.of(task.id).add({"kind": "projectsChanged", "names": [project.name for project in projects]})

    return answer


def _saved_choice(app: App, ai: str, model: str | None, mode: str | None = None) -> AiChoice:
    """The user's default effort for this AI, when the model can work with it."""
    saved = app.config.user_value(f"{ai}.effort")
    efforts = controls.known_efforts(app.health.known_ai_info(ai), model, saved)

    return AiChoice(ai, model, saved if saved in efforts else None, mode)


def _hand_over(app: App, task: Task, ai: str, model: str | None) -> dict:
    """Another AI goes on with the chat. Plan mode stays plan mode, when it has one; otherwise an AI that comes back
    works in the mode it had, never in one the user didn't pick here."""
    if ai not in app.config.ais_on():
        raise ApiError(HTTPStatus.CONFLICT, text("home.aiIsOff", ai=AIS[ai].name))
    plans = [mode.id for mode in info_of(app, task).modes if mode.is_plan]
    other_plan = next((mode.id for mode in app.health.known_ai_info(ai).modes if mode.is_plan), None)
    is_planning = current_mode(app, task) in plans
    if is_planning and not other_plan:
        raise ApiError(HTTPStatus.CONFLICT, text("chat.noPlanMode", ai=AIS[ai].name))
    earlier_mode = task.left[ai].mode if ai in task.left else None
    usual_mode = None if earlier_mode == other_plan else earlier_mode
    choice = _saved_choice(app, ai, model, other_plan if is_planning else usual_mode)

    chat = app.chats.of(task.id)
    events = chat.events()
    answer = saved_task_change(lambda: app.tasks.hand_over(task.id, choice, known_events(events)))
    missed = handover.of(events, app.tasks.find(task.id).handover_from or 0)
    counts = {"messages": missed.message_count, "files": missed.file_count, "isCut": missed.is_cut} if missed else {}
    chat.add({"kind": "handedOver", "ai": ai, "from": task.choice.ai, **counts})

    return answer


def set_ai(app: App, data: dict) -> dict:
    """Another model of the chat's AI, or another AI."""
    task = _task(app, data)
    ai, model = controls.split_ai_pick(text_value(data, "pick"))
    model = _own_name(model or "")
    if ai not in AIS:
        raise ApiError(HTTPStatus.BAD_REQUEST, text("error.brokenRequest"))
    if ai != task.choice.ai:
        _check_restart(app, task, data)
        return _hand_over(app, task, ai, model)

    effort = task.choice.effort if task.choice.effort in info_of(app, task).efforts_of(model) else None

    return saved_task_change(lambda: app.tasks.set_model(task.id, model, effort))


def set_effort(app: App, data: dict) -> dict:
    task, effort = _task(app, data), _own_name(text_value(data, "effort"))

    return saved_task_change(lambda: app.tasks.set_model(task.id, task.choice.model, effort))


def set_mode(app: App, data: dict) -> dict:
    task, mode = _task(app, data), _own_name(text_value(data, "mode"))
    if not mode:
        raise ApiError(HTTPStatus.BAD_REQUEST, text("error.brokenRequest"))

    return saved_task_change(lambda: app.tasks.set_mode(task.id, mode))


def continue_with(app: App, data: dict) -> dict:
    """Another AI takes the chat over and goes on right away."""
    task, ai = _task(app, data), text_value(data, "ai")
    if ai not in AIS or ai == task.choice.ai:
        raise ApiError(HTTPStatus.CONFLICT, text("task.changedMeanwhile"))
    _check_restart(app, task, data)
    _hand_over(app, task, ai, app.config.user_value(f"{ai}.model"))

    return saved_task_change(lambda: app.tasks.resume(task.id))
