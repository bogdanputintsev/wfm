"""The pages of tasks: the side list, a task's page and all closed tasks, and what their buttons do."""

from __future__ import annotations

import logging
from datetime import datetime
from http import HTTPStatus
from typing import TYPE_CHECKING, Callable

from wfm import __version__
from wfm.core import ai, parts, paths, shell, tasks, urls
from wfm.core.ai import Answer, AskedQuestion, Choice, Question
from wfm.core.api import ApiError, text_value
from wfm.core.connectors import AI_NAMES
from wfm.core.health import AI_LOGIN_COMMANDS
from wfm.core.tasks import Task
from wfm.core.texts import text

if TYPE_CHECKING:
    from wfm.core.app import App

log = logging.getLogger(__name__)

TASK_PAGE = "wfm.shells.default.task"
TASK_CRUMB = "wfm.shells.default.task-crumb"
REQUEST = "wfm.shells.default.request"
ANSWER_ACTION = "wfm.task.answer"
CONTINUE_ACTION = "wfm.task.continue"
STOP_ACTION = "wfm.task.stop"
CLOSE_ACTION = "wfm.task.close"
DELETE_ACTION = "wfm.task.delete"
DELETE_CLOSED_ACTION = "wfm.task.deleteClosed"
SIDE_LIST_PART = "tasks"
CLOSED_PART = "closed"
TASK_PART = "task"
CRUMB_PART = "taskCrumb"
SHOWN_CLOSED_TASKS = 10
FOLLOW_HOOK = "follow"
PICKED_FIELD = "picked-{}"
OWN_WORDS_FIELD = "own-{}"
TIME_FORMAT = "%Y-%m-%d %H:%M"

MARK_OF_STATE = {tasks.RUNNING: "running", tasks.ASKS: "needs-you", tasks.ANSWERED: "needs-you",
                 tasks.FAILED: "failed", tasks.STOPPED: "stopped", tasks.INTERRUPTED: "stopped",
                 tasks.PAUSED: "stopped"}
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


def _delete_button(task: Task, icon_only: bool) -> dict:
    confirm = parts.confirm_dialog(text("task.deleteQuestion", task=task.title), text("task.deleteWarning"),
                                   text("task.delete"))

    return parts.button(text("task.delete"), icon="trash", icon_only=icon_only, small=True, look="ghost",
                        action=DELETE_ACTION, send={"task": task.id}, confirm=confirm)


def _task_button(task: Task, key: str, icon: str, action: str, icon_only: bool = False, look: str = "ghost") -> dict:
    return parts.button(text(key), icon=icon, icon_only=icon_only, small=True, look=look, action=action,
                        send={"task": task.id})


def _row_buttons(task: Task) -> list[dict]:
    """The buttons under the mouse on a side list row; what needs the user is handled on the task's own page."""
    if task.group == tasks.RUNNING_GROUP:
        return [_task_button(task, "task.stop", "stop", STOP_ACTION, icon_only=True)]
    if task.group == tasks.OPEN_GROUP:
        return [_task_button(task, "task.close", "check", CLOSE_ACTION, icon_only=True),
                _delete_button(task, icon_only=True)]
    if task.group == tasks.CLOSED_GROUP:
        return [_delete_button(task, icon_only=True)]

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
    ai_name = AI_NAMES[task.choice.ai]
    if step.reason == ai.LIMIT and step.resumes_at:
        return text("task.reason.limitUntil", ai=ai_name, time=datetime.fromtimestamp(step.resumes_at).strftime(TIME_FORMAT))
    if step.reason in ai.REASONS:
        return text(f"task.reason.{step.reason}", ai=ai_name)

    return step.text or text(f"task.request.{task.state}")


def _problem(task: Task) -> dict:
    """An error, a pause, or work that was stopped."""
    key, icon = _continue_label(task)
    details = _details(task)

    return {
        "title": text(f"task.state.{task.state}"),
        "text": _why_it_waits(task),
        "body": parts.command(AI_LOGIN_COMMANDS[task.choice.ai]) if task.step.reason == ai.LOGIN else None,
        "details": details,
        "detailsLabel": text("task.details"),
        "copy": parts.button(text("task.copyDetails"), icon="copy", small=True, look="ghost", hook=parts.COPY_HOOK,
                             tip=text("task.copyDetailsTip")) if details else None,
        "copiedTip": text("command.copied"),
        "copyFailedTip": text("command.copyFailed"),
        "buttons": parts.button_row([_task_button(task, key, icon, CONTINUE_ACTION, look="primary")]),
    }


def _answer_button(task: Task, question: Question, label: str, choice: str, look: str = "secondary") -> dict:
    return parts.button(label, small=True, look=look, action=ANSWER_ACTION,
                        send={"task": task.id, "question": question.id, "choice": choice})


def _choice_label(question: Question, choice: Choice) -> str:
    if choice.subject:
        return text("task.ask.always", subject=choice.subject)

    return text(f"task.ask.{question.kind}.{choice.id}")


def _choice_buttons(task: Task, question: Question) -> list[dict]:
    """A button per choice. Deny opens a field for the reason when the AI takes one."""
    buttons = []
    for choice in question.choices:
        label = _choice_label(question, choice)
        if choice.id == ai.DENY and question.can_say_why:
            buttons.append(parts.button(label, small=True, look="ghost", hook=FOLLOW_HOOK))
        else:
            look = {ai.ALLOW: "primary", ai.DENY: "ghost"}.get(choice.id, "secondary")
            buttons.append(_answer_button(task, question, label, choice.id, look))

    return buttons


def _asked_question(number: int, asked: AskedQuestion) -> dict:
    options = [
        {"type": "checkbox" if asked.many else "radio", "name": PICKED_FIELD.format(number), "value": label, "detail": detail}
        for label, detail in asked.options
    ]
    own_label = text("task.ask.ownWords") if options else text("task.ask.yourAnswer")

    return {"text": asked.text, "options": options,
            "own": parts.field(OWN_WORDS_FIELD.format(number), own_label)}


def _waiting_question(task: Task, question: Question) -> dict:
    """What the AI waits for: a permission, its own questions or a plan."""
    ai_name = AI_NAMES[task.choice.ai]
    title = text(f"task.ask.{question.kind}", ai=ai_name, tool=question.title)
    if question.kind == ai.QUESTIONS:
        body = parts.question_list([_asked_question(number, asked) for number, asked in enumerate(question.questions)])
        send = _answer_button(task, question, text("task.ask.send"), ai.ALLOW, "primary")
        return {"title": title, "body": body, "buttons": parts.button_row([send])}

    follow = None
    if question.can_say_why:
        deny_label = text(f"task.ask.{question.kind}.{ai.DENY}")
        follow = {"field": parts.field("why", text("task.ask.instead", ai=ai_name)),
                  "button": _answer_button(task, question, deny_label, ai.DENY, "primary")}
    is_plan = question.kind == ai.PLAN

    return {
        "title": title,
        "text": question.why,
        "code": None if is_plan else question.detail,
        "prose": question.detail if is_plan else None,
        "buttons": parts.button_row(_choice_buttons(task, question)),
        "follow": follow,
    }


def _request(app: App, task: Task) -> dict | None:
    """What waits for the user in the task: a question, an error, or work that was stopped."""
    if task.is_closed or task.state in (tasks.RUNNING, tasks.ANSWERED):
        return None
    if task.state != tasks.ASKS:
        return {"template": REQUEST, **_problem(task)}
    question = app.tasks.question(task.id)
    if not question:
        return None

    return {"template": REQUEST, **_waiting_question(task, question)}


def _state_key(task: Task) -> str:
    return "task.group.closed" if task.is_closed else f"task.state.{task.state}"


def _ai_tag(task: Task) -> dict:
    choice = task.choice

    return parts.tag(" · ".join(part for part in (AI_NAMES[choice.ai], choice.model, choice.effort) if part))


def _task_body(app: App, task: Task) -> dict:
    buttons = []
    if task.is_active:
        buttons.append(_task_button(task, "task.stop", "stop", STOP_ACTION, look="secondary"))
    elif not task.is_closed:
        buttons.append(_task_button(task, "task.close", "check", CLOSE_ACTION, look="secondary"))
    buttons.append(_delete_button(task, icon_only=False))
    request = _request(app, task)

    return {
        "template": TASK_PAGE,
        "title": task.title,
        "tags": [*_project_tags(app, task), _ai_tag(task)],
        "message": task.message if task.message != task.title else None,
        "answer": task.step.text if task.state == tasks.ANSWERED else None,
        "status": None if request else _status(task),
        "state": None if request else text(_state_key(task)),
        "request": request,
        "buttons": parts.button_row(buttons),
    }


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
    return {**side_list_part(app, task), TASK_PART: _task_body(app, task), CRUMB_PART: _crumb(app, task)}


def side_list(app: App) -> dict:
    return parts.live(SIDE_LIST_PART, side_list_part(app)[SIDE_LIST_PART])


def task_page(app: App, task: Task) -> dict:
    live_parts = {name: parts.live(name, part) for name, part in task_parts(app, task).items()}

    return shell.frame(live_parts[TASK_PART], live_parts[SIDE_LIST_PART], [shell.part_crumb(live_parts[CRUMB_PART])])


def closed_page(app: App) -> dict:
    header = parts.page_header(text("task.closedTitle"))
    main = shell.column(header, [parts.live(CLOSED_PART, closed_part(app)[CLOSED_PART])])

    return shell.frame(main, side_list(app), [shell.crumb(text("task.closedTitle"))])


def _change(change: Callable[[], bool | None]) -> dict:
    """Runs what a button asked for; the page then asks for its live parts, which show the result."""
    try:
        worked = change()
    except OSError as error:
        log.error("A task couldn't be changed: %s", error)
        raise ApiError(HTTPStatus.CONFLICT, text("task.notSaved")) from None
    if worked is False:
        raise ApiError(HTTPStatus.CONFLICT, text("task.changedMeanwhile"))

    return {}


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

    return _change(lambda: app.tasks.answer(task_id, question.id, answer))


def continue_task(app: App, data: dict) -> dict:
    task_id = text_value(data, "task")

    return _change(lambda: app.tasks.resume(task_id))


def stop_task(app: App, data: dict) -> dict:
    task_id = text_value(data, "task")

    return _change(lambda: app.tasks.stop(task_id))


def close_task(app: App, data: dict) -> dict:
    task_id = text_value(data, "task")

    return _change(lambda: app.tasks.close(task_id))


def delete_task(app: App, data: dict) -> dict:
    task_id = text_value(data, "task")

    return _change(lambda: app.tasks.delete(task_id))


def delete_closed_tasks(app: App, data: dict) -> dict:
    return _change(app.tasks.delete_closed)
