"""The pages of tasks: the side list, a task's page and all closed tasks, and what their buttons do."""

from __future__ import annotations

from datetime import datetime
from http import HTTPStatus
from typing import TYPE_CHECKING

from wfm import __version__
from wfm.core import ai, changes_page, chat_controls, handover, parts, paths, shell, tasks, urls
from wfm.core.agents import has_unread
from wfm.core.ai import Answer, Question
from wfm.core.api import ApiError, saved_task_change, text_value
from wfm.core.changes_page import CLOSE_ACTION
from wfm.core.chat_page import OWN_WORDS_FIELD, PICKED_FIELD, STOP_ACTION, chat_changes, chat_part, chat_parts
from wfm.core.connectors import AIS, ai_name
from wfm.core.suggestions import DIFF_COMMAND, refuse_impossible_command
from wfm.core.tasks import Task
from wfm.core.texts import text

if TYPE_CHECKING:
    from wfm.core.app import App

TASK_CRUMB = "wfm.shells.default.task-crumb"
REQUEST = "wfm.shells.default.request"
CONTINUE_ACTION = "wfm.task.continue"
DELETE_ACTION = "wfm.task.delete"
DELETE_CLOSED_ACTION = "wfm.task.deleteClosed"
SIDE_LIST_PART = "tasks"
CLOSED_PART = "closed"
ACTIONS_PART = "taskActions"
CRUMB_PART = "taskCrumb"
SHOWN_CLOSED_TASKS = 10
TASK_MENU_WIDTH_PX = 240
TIME_FORMAT = "%Y-%m-%d %H:%M"

MARK_OF_STATE = {tasks.RUNNING: "running", tasks.ASKS: "needs-you", tasks.ANSWERED: "needs-you",
                 tasks.FAILED: "failed", tasks.STOPPED: "stopped", tasks.INTERRUPTED: "stopped",
                 tasks.PAUSED: "stopped"}
PROBLEM_STATES = (tasks.FAILED, tasks.PAUSED, tasks.INTERRUPTED)
MARK_OF_GROUP = {tasks.OPEN_GROUP: "info", tasks.CLOSED_GROUP: "done"}


def _status(task: Task) -> dict:
    if task.group in MARK_OF_GROUP:
        return parts.status(MARK_OF_GROUP[task.group], text(f"task.group.{task.group}"))

    return parts.status(MARK_OF_STATE[task.state], text(f"task.state.{task.state}"))


def _project_tags(app: App, task: Task) -> list[dict]:
    """The task's projects; one that is not in the user's list any more is greyed."""
    return [
        parts.tag(project.name) if app.projects.find(project.id)
        else parts.tag(project.name, faded=True, tip=text("task.projectRemoved"))
        for project in task.projects
    ]


def _delete_dialog(task: Task) -> dict:
    warning = "task.deleteWarning"
    if task.own_worktrees:
        warning = "task.deleteWarningKept" if task.is_closed else "task.deleteWarningWorktrees"

    return parts.confirm_dialog(text("task.deleteQuestion", task=task.title), text(warning), text("task.delete"))


def _delete_button(task: Task) -> dict:
    return parts.button(text("task.delete"), icon="trash", icon_only=True, small=True, look="ghost",
                        action=DELETE_ACTION, send={"task": task.id}, confirm=_delete_dialog(task))


def _task_button(task: Task, key: str, icon: str, action: str, icon_only: bool = False, look: str = "ghost") -> dict:
    return parts.button(text(key), icon=icon, icon_only=icon_only, small=True, look=look, action=action,
                        send={"task": task.id})


def _row_buttons(task: Task) -> list[dict]:
    """The buttons under the mouse on a side list row; what needs the user is handled on the task's own page."""
    if task.group == tasks.RUNNING_GROUP:
        return [_task_button(task, "task.stop", "stop", STOP_ACTION, icon_only=True)]
    if task.group == tasks.OPEN_GROUP:
        return [_task_button(task, "task.close", "check", CLOSE_ACTION, icon_only=True),
                _delete_button(task)]
    if task.group == tasks.CLOSED_GROUP:
        return [_delete_button(task)]

    return []


def _row(app: App, task: Task, current: Task | None) -> dict:
    needs_you = task.group == tasks.NEEDS_YOU_GROUP

    return {
        "title": task.title,
        "detail": text(f"task.state.{task.state}") if needs_you else None,
        "status": _status(task),
        "href": urls.task(task.id),
        "current": current is not None and task.id == current.id,
        "tags": _project_tags(app, task),
        "buttons": _row_buttons(task),
    }


def _group(app: App, group: str, group_tasks: list[Task], current: Task | None, shown_count: int | None) -> dict:
    more, clear = None, None
    count = len(group_tasks)
    if group == tasks.CLOSED_GROUP:
        confirm = parts.confirm_dialog(text("task.clearQuestion", count=count), text("task.clearWarning"),
                                       text("task.clearAll"))
        clear = parts.button(text("task.clearAll"), small=True, look="ghost", action=DELETE_CLOSED_ACTION,
                             confirm=confirm)
    if shown_count is not None and count > shown_count:
        more = {"label": text("task.showAll", count=count), "href": urls.CLOSED_TASKS}

    return {
        "title": text(f"task.group.{group}"),
        "items": [_row(app, task, current) for task in group_tasks[:shown_count]],
        "clear": clear,
        "more": more,
    }


def side_list_part(app: App, current: Task | None = None) -> dict:
    """The side list: every task of every project, in groups, the last changed first."""
    all_tasks = app.tasks.all()
    groups = []
    for group in tasks.GROUPS:
        shown_count = SHOWN_CLOSED_TASKS if group == tasks.CLOSED_GROUP else None
        groups.append(_group(app, group, [task for task in all_tasks if task.group == group], current, shown_count))

    return {SIDE_LIST_PART: parts.task_list(groups, empty=text("home.noTasks"))}


def closed_part(app: App) -> dict:
    closed = [task for task in app.tasks.all() if task.group == tasks.CLOSED_GROUP]
    group = _group(app, tasks.CLOSED_GROUP, closed, None, None)

    return {CLOSED_PART: parts.task_list([group], empty=text("task.noneClosed"))}


def _details(task: Task) -> str | None:
    """The raw error for a bug report, with wfm's version and where its log is."""
    if not task.step.details:
        return None

    return f"{task.step.details.rstrip()}\n\nwfm {__version__}\n{paths.log_file()}"


def _continue_label(task: Task) -> tuple[str, str]:
    """The text key and icon of the button that goes on with the task."""
    if task.step.reason == ai.LOGIN:
        return "health.checkAgain", "arrows-rotate"
    if task.state in (tasks.FAILED, tasks.PAUSED):
        return "task.tryAgain", "rotate-right"

    return "task.continue", "play"


def _why_it_waits(task: Task) -> str:
    step = task.step
    name = ai_name(task.choice.ai)
    if step.reason == ai.LIMIT and step.resumes_at:
        return text("task.reason.limitUntil", ai=name, time=datetime.fromtimestamp(step.resumes_at).strftime(TIME_FORMAT))
    if step.reason in ai.REASONS:
        return text(f"task.reason.{step.reason}", ai=name)

    return step.text or text(f"task.request.{task.state}")


def _problem(app: App, task: Task) -> dict | None:
    """An error, a pause, or work that was interrupted, with the button that goes on."""
    if task.is_closed or task.state not in PROBLEM_STATES:
        return None
    key, icon = _continue_label(task)
    details = _details(task)
    connector = AIS.get(task.choice.ai)
    others = chat_controls.continue_with_buttons(app, task) if task.step.reason == ai.LIMIT else []

    return {
        "template": REQUEST,
        "title": text(f"task.state.{task.state}"),
        "text": _why_it_waits(task),
        "body": parts.command(connector.login_command) if connector and task.step.reason == ai.LOGIN else None,
        "details": details,
        "detailsLabel": text("task.details"),
        "copy": parts.button(text("task.copyDetails"), icon="copy", small=True, look="ghost", hook=parts.COPY_HOOK,
                             tip=text("task.copyDetailsTip")) if details else None,
        "copiedTip": text("command.copied"),
        "copyFailedTip": text("command.copyFailed"),
        "buttons": parts.button_row([_task_button(task, key, icon, CONTINUE_ACTION, look="primary"), *others]),
    }


def _state_key(task: Task) -> str:
    return "task.group.closed" if task.is_closed else f"task.state.{task.state}"


def _actions(app: App, task: Task) -> dict:
    """The chat's buttons in the top bar. Closing ends what the AI left running, so then it asks first."""
    changes_button = changes_page.open_button(app, task)
    buttons = [changes_button] if changes_button else []
    if not task.is_active and not task.is_closed:
        confirm = None
        if app.chats.has_background(task.id):
            confirm = parts.confirm_dialog(text("task.closeQuestion", task=task.title), text("task.closeWarning"),
                                           text("task.close"), danger=False)
        buttons.append(parts.button(text("task.close"), icon="check", small=True, look="ghost", tip=text("task.closeTip"),
                                    action=CLOSE_ACTION, send={"task": task.id}, confirm=confirm))
    opener = parts.button(text("task.menu"), icon="ellipsis", icon_only=True)
    delete = parts.menu_item(text("task.delete"), icon="trash", action=DELETE_ACTION, send={"task": task.id},
                             confirm=_delete_dialog(task))

    return parts.button_row([*buttons, parts.dropdown(opener, [delete], width=TASK_MENU_WIDTH_PX, end=True)])


def _crumb(app: App, task: Task) -> dict:
    """The task's name in the top bar: a menu of the tasks that aren't closed. The dot: another task needs the user."""
    others = [other for other in app.tasks.all() if not other.is_closed and other.id != task.id]
    needs_other = any(other.group == tasks.NEEDS_YOU_GROUP for other in others)
    items = [
        parts.menu_item(shown.title, detail=text(_state_key(shown)), current=shown.id == task.id,
                        href=urls.task(shown.id))
        for shown in [task, *others]
    ]
    opener = parts.button(task.title, look="ghost", tip=text("task.switch"))

    return {"template": TASK_CRUMB, "menu": parts.dropdown(opener, items),
            "dot": needs_other, "dotLabel": text("task.otherNeedsYou")}


def task_parts(app: App, task: Task) -> dict:
    return {**side_list_part(app, task), CRUMB_PART: _crumb(app, task), ACTIONS_PART: _actions(app, task),
            **chat_parts(app, task, _problem(app, task))}


def side_list(app: App) -> dict:
    return parts.live(SIDE_LIST_PART, side_list_part(app)[SIDE_LIST_PART])


def task_page(app: App, task: Task) -> dict:
    app.changes.outdate(task.id)
    live_parts = {name: parts.live(name, part) for name, part in task_parts(app, task).items()}

    return shell.frame(chat_part(app, task, live_parts), live_parts[SIDE_LIST_PART], [shell.part_crumb(live_parts[CRUMB_PART])],
                       live_parts[ACTIONS_PART], changes_page.side_panel(task))


def changes(app: App, data: dict) -> dict:
    """What changed in an open chat (`chat_page.chat_changes`)."""
    return chat_changes(app, data, lambda task: {ACTIONS_PART: _actions(app, task), **chat_parts(app, task, _problem(app, task))})


def closed_page(app: App) -> dict:
    header = parts.page_header(text("task.closedTitle"))
    main = shell.column(header, [parts.live(CLOSED_PART, closed_part(app)[CLOSED_PART])])

    return shell.frame(main, side_list(app), [shell.crumb(text("task.closedTitle"))])


def _picked_answers(question: Question, data: dict) -> dict[str, list[str]]:
    """What the user picked or wrote for each of the AI's questions; their own words win over a single choice."""
    answers = {}
    for number, asked in enumerate(question.questions):
        picked = data.get(PICKED_FIELD.format(number), [])
        labels = [label for label, _ in asked.options]
        if not isinstance(picked, list) or any(label not in labels for label in picked):
            raise ApiError(HTTPStatus.BAD_REQUEST, text("error.brokenRequest"))
        own_words = text_value(data, OWN_WORDS_FIELD.format(number)).strip()
        if own_words:
            picked = [*picked, own_words] if asked.many else [own_words]
        if not picked:
            raise ApiError(HTTPStatus.BAD_REQUEST, text("task.ask.answerAll"))
        answers[asked.id] = picked

    return answers


def answer_question(app: App, data: dict) -> dict:
    task_id, choice = text_value(data, "task"), text_value(data, "choice")
    question = app.tasks.question(task_id)
    if not question or question.id != data.get("question"):
        raise ApiError(HTTPStatus.CONFLICT, text("task.changedMeanwhile"))
    if question.choices and choice not in [offered.id for offered in question.choices]:
        raise ApiError(HTTPStatus.BAD_REQUEST, text("error.brokenRequest"))
    why = text_value(data, "why").strip() if question.can_say_why else ""
    answer = Answer(choice, why, _picked_answers(question, data))

    return saved_task_change(lambda: app.tasks.answer(task_id, question.id, answer))


def say(app: App, data: dict) -> dict:
    """The user's next message, also while the AI works."""
    task_id, message = text_value(data, "task"), text_value(data, "text").strip()
    if not message:
        raise ApiError(HTTPStatus.BAD_REQUEST, text("chat.textMissing"))
    task = app.tasks.find(task_id)
    if task and message == DIFF_COMMAND:
        return {"go": changes_page.address(task)}
    if task and task.choice.ai in AIS:
        refuse_impossible_command(task.choice.ai, message, chat_controls.info_of(app, task), task.is_active,
                                  _why_no_command(app, task))

    return saved_task_change(lambda: app.tasks.say(task_id, message))


def _why_no_command(app: App, task: Task) -> str | None:
    """A command works only alone, not when the AI has to read something else with it."""
    events = app.chats.of(task.id).events()
    if task.handover_from is not None and handover.of(events, task.handover_from):
        return "chat.commandTooEarly"

    return "chat.commandAfterUnread" if not app.tasks.has_open_run(task.id) and has_unread(events) else None


def stop_background(app: App, data: dict) -> dict:
    """Stops a command the AI left running. One that has ended by itself meanwhile is fine too."""
    task_id, item_id = text_value(data, "task"), text_value(data, "item")
    if app.tasks.find(task_id) and item_id in [item["id"] for item in app.chats.of(task_id).background]:
        return saved_task_change(lambda: app.tasks.stop_background(task_id, item_id))

    return {}


def continue_task(app: App, data: dict) -> dict:
    task_id = text_value(data, "task")

    return saved_task_change(lambda: app.tasks.resume(task_id))


def stop_task(app: App, data: dict) -> dict:
    task_id = text_value(data, "task")

    return saved_task_change(lambda: app.tasks.stop(task_id))


def close_task(app: App, data: dict) -> dict:
    """When files changed or it has worktrees, the page shows them first and sends this again with the user's choice."""
    task = app.tasks.find(text_value(data, "task"))
    if not task or task.is_closed or task.is_active:
        raise ApiError(HTTPStatus.CONFLICT, text("task.changedMeanwhile"))
    answer = changes_page.before_close(app, task, data)

    return answer or {**saved_task_change(lambda: app.tasks.close(task.id)), "reload": "worktrees" in data or "looked" in data}


def delete_task(app: App, data: dict) -> dict:
    """An open chat takes its worktrees with it; those of a closed one were kept on purpose."""
    task_id = text_value(data, "task")
    task = app.tasks.find(task_id)
    if task and task.own_worktrees and not task.is_closed:
        changes_page.remove_all_worktrees(app, task)

    try:
        return saved_task_change(lambda: app.tasks.delete(task_id))
    finally:
        _forget_deleted(app)


def _forget_deleted(app: App) -> None:
    task_ids = {task.id for task in app.tasks.all()}
    app.chats.keep_only(task_ids)
    app.changes.keep_only(task_ids)


def delete_closed_tasks(app: App, data: dict) -> dict:
    try:
        return saved_task_change(app.tasks.delete_closed)
    finally:
        _forget_deleted(app)
