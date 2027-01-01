"""The chat of a task's page: its entries, what the AI waits for, and the message box with what stands around it."""

from __future__ import annotations

from http import HTTPStatus
from pathlib import Path
from typing import TYPE_CHECKING, Callable

from wfm.core import ai, chat_controls, chat_log, controls, diffs, markdown, parts, tasks
from wfm.core.ai import AskedQuestion, Choice, Question
from wfm.core.api import ApiError, text_value
from wfm.core.chat_log import ChatLog
from wfm.core.connectors import ai_name, ai_text
from wfm.core.tasks import Task
from wfm.core.texts import text

if TYPE_CHECKING:
    from wfm.core.app import App

CHAT = "wfm.shells.default.chat"
ANSWER_ACTION = "wfm.task.answer"
SAY_ACTION = "wfm.task.say"
STOP_ACTION = "wfm.task.stop"
STOP_BACKGROUND_ACTION = "wfm.task.stopBackground"
PICKED_FIELD = "picked-{}"
OWN_WORDS_FIELD = "own-{}"
MORE_HOOK = "more"

STATE_PART = "chatState"
BAR_PART = "chatBar"
ASK_PART = "chatAsk"
STOP_PART = "chatStop"
FACTS_PART = "chatFacts"
CHOICES_PART = "chatChoices"

ITEMS_AT_ONCE = 60
SHOWN_OUTPUT_LINES = 5
SHOWN_EDIT_LINES = 16
SECONDS_IN_MINUTE = 60
MINUTES_IN_HOUR = 60
THOUSAND = 1000

COMMAND_STATUS = {chat_log.RUNNING: "running", chat_log.ASKS: "needs-you", chat_log.DONE: "passed",
                  chat_log.FAILED: "failed", chat_log.STOPPED: "stopped"}
WORK_STATUS = {chat_log.RUNNING: "running", chat_log.ASKS: "needs-you"}
ACTION_ICONS = {ai.READ: "file-lines", ai.SEARCH: "magnifying-glass", ai.EDIT: "pen", ai.RUN: "terminal"}
TODO_STATUS = {"done": "done", "running": "running", "todo": "todo"}


def _duration(item: dict) -> str | None:
    if item.get("startedAt") is None or item.get("endedAt") is None:
        return None
    seconds = max(0, round(item["endedAt"] - item["startedAt"]))
    minutes, seconds = divmod(seconds, SECONDS_IN_MINUTE)
    hours, minutes = divmod(minutes, MINUTES_IN_HOUR)
    if hours:
        return text("time.hours", hours=hours, minutes=minutes)
    if minutes:
        return text("time.minutes", minutes=minutes, seconds=seconds)

    return text("time.seconds", seconds=seconds) if seconds else None


def _status(states: dict[str, str], state: str) -> dict:
    return parts.status(states.get(state, "done"), text(f"chat.state.{state}"))


def _since(item: dict) -> float | None:
    return item.get("startedAt") if item["state"] == chat_log.RUNNING else None


class _Entries:
    """Draws the items of one chat. opened: the numbers of the items the user unfolded to the end."""

    def __init__(self, app: App, task: Task, opened: set[int]):
        self._app = app
        self._folders = [(Path(folder), name) for folder, name in app.chats.of(task.id).worktree_folders.items()]
        self._folders += [(project.folder, project.folder.name) for project in task.projects]
        self._has_several_projects = len(task.projects) > 1
        self._opened = opened

    def part(self, item: dict) -> dict:
        return getattr(self, f"_{item['kind']}")(item)

    def _short_path(self, title: str) -> str:
        """A file's path inside its project; with several projects it starts with the project's folder."""
        for folder, name in self._folders:
            try:
                inside = Path(title).relative_to(folder)
            except ValueError:
                continue
            return (name / inside if self._has_several_projects else inside).as_posix()

        return title

    def _more_button(self, item: dict, hidden_count: int) -> dict | None:
        """Shows the rest, or folds it again."""
        if item["number"] in self._opened:
            return parts.button(text("chat.showLess"), look="ghost", small=True, hook=MORE_HOOK)
        if hidden_count <= 0:
            return None

        return parts.button(text("chat.showMore", count=hidden_count), look="ghost", small=True, hook=MORE_HOOK)

    def _sent(self, item: dict) -> dict:
        return parts.activity("sent", item["number"], sent=item["text"])

    def _say(self, item: dict) -> dict:
        state = chat_log.RUNNING if item["isWriting"] else chat_log.DONE

        return parts.activity("say", item["number"], dotted=True, status=_status(WORK_STATUS, state),
                              body=parts.prose(markdown.nodes(item["text"])))

    def _action(self, action: dict) -> dict:
        label = text(f"chat.action.{action['action']}") if action["action"] in ACTION_ICONS else ""

        return {"icon": ACTION_ICONS.get(action["action"], "circle-dot"), "label": label,
                "target": self._short_path(action["title"])}

    def _look(self, item: dict) -> dict:
        actions = item["actions"]
        running = next((action for action in reversed(actions) if action["state"] == chat_log.RUNNING), None)
        if running:
            title = text(f"chat.look.now.{running['action']}", target=self._short_path(running["title"]))
        else:
            title = self._look_summary(actions)
        work = {"title": title, "agent": None, "time": None, "since": None, "isQuiet": running is None,
                "status": _status(WORK_STATUS, chat_log.RUNNING if running else chat_log.DONE),
                "actions": [self._action(action) for action in actions]}

        return parts.activity("work", item["number"], work=work)

    @staticmethod
    def _look_summary(actions: list[dict]) -> str:
        read_count = len({action["title"] for action in actions if action["action"] == ai.READ})
        has_searched = any(action["action"] == ai.SEARCH for action in actions)
        if not read_count:
            return text("chat.look.searched")
        read = text("chat.look.readOne") if read_count == 1 else text("chat.look.readMany", count=read_count)

        return text("chat.look.readAndSearched", read=read) if has_searched else read

    def _subagent(self, item: dict) -> dict:
        count = text("chat.toolCount", count=len(item["actions"])) if item["actions"] else None
        work = {"title": item["title"], "agent": item["name"] or text("chat.subagent"),
                "time": " · ".join(part for part in (count, _duration(item)) if part), "since": _since(item),
                "isQuiet": item["state"] != chat_log.RUNNING, "status": _status(WORK_STATUS, item["state"]),
                "actions": [self._action(action) for action in item["actions"]]}

        return parts.activity("work", item["number"], work=work)

    def _command(self, item: dict) -> dict:
        lines = item["output"].rstrip().splitlines()
        is_cut = item["number"] not in self._opened and len(lines) > SHOWN_OUTPUT_LINES
        shown = lines[:SHOWN_OUTPUT_LINES] if is_cut else lines
        has_exit_code = item["state"] == chat_log.FAILED and item["exitCode"] is not None
        exit_code = text("chat.exitCode", code=item["exitCode"]) if has_exit_code else None
        command = {"title": " ".join(part for part in (item["name"], item["title"]) if part),
                   "status": _status(COMMAND_STATUS, item["state"]), "since": _since(item),
                   "time": " · ".join(part for part in (exit_code, _duration(item)) if part),
                   "output": "\n".join(shown), "more": self._more_button(item, len(lines) - len(shown)) if lines else None}
        if len(lines) <= SHOWN_OUTPUT_LINES:
            command["more"] = None

        return parts.activity("command", item["number"], command=command)

    def _change(self, item: dict) -> dict:
        views = [self._code_view(item, change) for change in item["changes"]]
        problem = item.get("problem")
        if problem is None and item["state"] == chat_log.STOPPED:
            problem = text("chat.notChanged")

        return parts.activity("change", item["number"], dotted=True, status=_status(WORK_STATUS, item["state"]),
                              body=views, title=None if views else self._short_path(item["title"]), problem=problem)

    def _code_view(self, item: dict, change: dict) -> dict:
        lines = diffs.lines_of(change["diff"])
        is_long = len(lines) > SHOWN_EDIT_LINES
        shown = lines if item["number"] in self._opened else lines[:SHOWN_EDIT_LINES]

        return diff_view(self._short_path(change["path"]), change["diff"], shown,
                         self._more_button(item, len(lines) - len(shown)) if is_long else None)

    def _mark(self, item: dict) -> dict:
        shown = {"handedOver": self._handed_over, "modeRefused": self._about_mode, "modeWaits": self._about_mode}.get(item["mark"])
        names = ", ".join(item.get("names") or [])

        return parts.activity("mark", item["number"],
                              mark=shown(item) if shown else text(f"chat.mark.{item['mark']}", names=names))

    @staticmethod
    def _handed_over(item: dict) -> str:
        """How much of the chat the new AI got."""
        name = ai_name(item["ai"])
        if item.get("messages") is None:
            return text("chat.mark.handedOver", ai=name)
        key = "chat.mark.handedOverCut" if item.get("isCut") else "chat.mark.handedOverWith"

        return text(key, ai=name, messages=item["messages"], files=item["files"])

    def _about_mode(self, item: dict) -> str:
        mode = controls.mode_name(self._app.infos.general(item["ai"]), item["mode"])

        return text(f"chat.mark.{item['mark']}", ai=ai_name(item["ai"]), mode=mode)

    def _note(self, item: dict) -> dict:
        note = ": ".join(part for part in (item["title"], item["text"]) if part)

        return parts.activity("note", item["number"], note=text("chat.refused", what=note) if item["isRefused"] else note)


def diff_view(path: str, diff: str, lines: list[diffs.DiffLine] | None = None, more: dict | None = None) -> dict:
    """An edit; without lines all of it."""
    shown = diffs.lines_of(diff) if lines is None else lines
    drawn = [{"kind": line.kind, "number": line.number, "sign": diffs.SIGNS.get(line.kind, "").strip().replace("-", "−"),
              "code": line.code or " ", "isGap": line.kind == diffs.GAP} for line in shown]

    return parts.code_view(path, drawn, *diffs.counts(diff), more)


# --- what the AI waits for ---


def _choice_label(ai_id: str, question: Question, choice: Choice) -> str:
    if choice.text_key:
        return ai_text(ai_id, choice.text_key)
    if choice.subject:
        return text("task.ask.always", subject=choice.subject)

    return text(f"task.ask.{question.kind}.{choice.id}")


def _write(name: str, label: str, button_label: str, is_open: bool = False) -> dict:
    return {"field": parts.field(name, label), "isOpen": is_open,
            "button": parts.button(button_label, icon="paper-plane", small=True, look="primary", hook="next")}


def _option(label: str, mark: int | None, value: str, detail: str | None = None, many: bool = False,
            write: dict | None = None) -> dict:
    return {"label": label, "detail": detail, "mark": str(mark) if mark and not many else None, "many": many,
            "pressed": "false" if many else None, "value": value, "write": write}


def _asked_question(title: str, number: int, count: int, asked: AskedQuestion) -> dict:
    """One of the AI's own questions; the user can always answer in their own words too."""
    is_last = number == count - 1
    next_label = text("chat.ask.send") if is_last else text("chat.ask.next")
    options = [_option(label, index + 1, label, detail, asked.many) for index, (label, detail) in enumerate(asked.options)]
    own_label = text("chat.ask.somethingElse") if options else text("task.ask.yourAnswer")
    write = _write(OWN_WORDS_FIELD.format(number), text("chat.ask.ownWords"), next_label, is_open=not options)
    options.append(_option(own_label, len(options) + 1, "", write=write))

    return {
        "title": asked.text, "text": title, "body": None, "options": options, "picked": PICKED_FIELD.format(number),
        "hidden": number > 0,
        "count": text("chat.ask.count", number=number + 1, count=count) if count > 1 else None,
        "back": parts.button(text("chat.ask.back"), icon="chevron-left", icon_only=True, small=True, hook="back")
        if number > 0 else None,
        "next": parts.button(next_label, small=True, look="primary", hook="next") if asked.many else None,
        "status": parts.status("needs-you", text("chat.state.asks")),
    }


def _permission(task: Task, question: Question) -> dict:
    """A permission or a plan: one question with the choices the AI offers."""
    ai_id, name = task.choice.ai, ai_name(task.choice.ai)
    instead = text("task.ask.changePlan") if question.kind == ai.PLAN else text("task.ask.instead", ai=name)
    title = text(f"task.ask.{question.kind}", ai=name, tool=question.title)
    options = []
    for index, choice in enumerate(question.choices):
        write = None
        if choice.id == ai.DENY and question.can_say_why:
            write = _write("why", instead, text("chat.ask.send"))
        detail = ai_text(ai_id, choice.detail_key) if choice.detail_key else None
        options.append(_option(_choice_label(ai_id, question, choice), index + 1, choice.id, detail, write=write))
    body = [diff_view(change["path"], change["diff"]) for change in question.changes]
    if question.detail and question.kind == ai.PERMISSION:
        body.append(parts.prose([["pre", [["code", [question.detail]]]]]))

    return {"title": ai_text(ai_id, question.title_key) if question.title_key else title, "text": question.why, "body": body,
            "options": options, "picked": None, "hidden": False, "count": None, "back": None, "next": None,
            "status": parts.status("needs-you", text("chat.state.asks"))}


def _ask(task: Task, question: Question | None) -> dict | None:
    if not question or task.state != tasks.ASKS:
        return None
    if question.kind == ai.QUESTIONS:
        title = text("task.ask.questions", ai=ai_name(task.choice.ai))
        count = len(question.questions)
        questions = [_asked_question(title, number, count, asked) for number, asked in enumerate(question.questions)]
    else:
        questions = [_permission(task, question)]

    return parts.ask(questions, ANSWER_ACTION, {"task": task.id, "question": question.id})


# --- around the message box ---


def _state_line(task: Task, chat: ChatLog) -> dict | None:
    """The line under the newest entry: the AI works, or the chat is closed."""
    if task.is_closed:
        return parts.activity("mark", mark=text("chat.mark.closed"))
    if task.state != tasks.RUNNING:
        return None
    if chat.is_stopping:
        now = text("chat.stopping")
    else:
        now = text("chat.makingWorktrees") if chat.is_making_worktrees else text("chat.working")

    return parts.activity("now", now=now, since=chat.working_since)


def _work_bar(task: Task, chat: ChatLog) -> dict | None:
    """A finished to-do list goes away with the answer."""
    done_count = sum(1 for item in chat.todo if item["state"] == "done")
    todo = None
    if chat.todo and (done_count < len(chat.todo) or task.is_active):
        now = next((item for item in chat.todo if item["state"] == "running"), None) \
              or next((item for item in chat.todo if item["state"] == "todo"), chat.todo[-1])
        todo = {
            "now": now["text"],
            "count": text("chat.todo.count", done=done_count, count=len(chat.todo)),
            "items": [{"text": item["text"], "state": item["state"],
                       "status": parts.status(TODO_STATUS.get(item["state"], "todo"), text(f"chat.todo.{item['state']}"))}
                      for item in chat.todo],
        }
    running = [
        {"text": item["title"], "since": item["since"], "status": parts.status("running", text("chat.stillRuns")),
         "stop": parts.button(text("chat.stopCommand"), icon="stop", icon_only=True, small=True,
                              action=STOP_BACKGROUND_ACTION, send={"task": task.id, "item": item["id"]})}
        for item in chat.background
    ]

    return parts.work_bar(todo, running)


def _neighbour(app: App, task: Task) -> dict | None:
    """Another chat works in the same folder, so the two can get in each other's way."""
    if task.is_closed:
        return None
    for other in app.tasks.all():
        if other.id == task.id or not other.is_active:
            continue
        folders = [other.folder_of(project) for project in other.projects]
        shared = next((project for project in task.projects if task.folder_of(project) in folders), None)
        if shared:
            return parts.activity("mark", mark=text("chat.neighbour", task=other.title, project=shared.name))

    return None


def _tokens(count: int) -> str:
    return text("chat.thousandTokens", count=round(count / THOUSAND)) if count >= THOUSAND else str(count)


def _facts(chat: ChatLog) -> dict | None:
    """How full the AI's context is."""
    used, context = chat.usage.get("used"), chat.usage.get("context")
    if not used:
        return None
    if not context:
        return parts.activity("fact", fact=text("chat.tokens", used=_tokens(used)))

    return parts.activity("fact", fact=text("chat.context", percent=min(100, round(100 * used / context))),
                          tip=text("chat.contextTip", used=_tokens(used), context=_tokens(context)))


def chat_parts(app: App, task: Task, problem: dict | None) -> dict:
    """The live parts of the chat. problem: an error or a pause, under the newest entry."""
    chat = app.chats.of(task.id)
    stop = parts.button(text("task.stop"), icon="stop", icon_only=True, tip=text("chat.stopTip"), action=STOP_ACTION,
                        send={"task": task.id}, hook="stop", disabled=chat.is_stopping)

    return {
        STATE_PART: problem or _state_line(task, chat),
        BAR_PART: [part for part in (_neighbour(app, task), _work_bar(task, chat)) if part],
        ASK_PART: _ask(task, app.tasks.question(task.id)),
        STOP_PART: stop if task.is_active else None,
        FACTS_PART: _facts(chat),
        CHOICES_PART: chat_controls.choices_part(app, task),
    }


def chat_part(app: App, task: Task, live_parts: dict) -> dict:
    """The whole chat, with its newest entries. live_parts: the parts of `chat_parts`, each in a live part."""
    items, revision = app.chats.of(task.id).latest(ITEMS_AT_ONCE)
    entries = _Entries(app, task, set())
    box = parts.chat_box(text("chat.placeholder"), text("chat.message"),
                         live_parts[CHOICES_PART],
                         {"action": SAY_ACTION, "data": {"task": task.id}}, live_parts[STOP_PART],
                         text("chat.hint"), live_parts[FACTS_PART])

    return {
        "template": CHAT, "task": task.id, "start": app.start_id, "revision": revision,
        "items": [entries.part(item) for item in items], "first": items[0]["number"] if items else 0,
        "state": live_parts[STATE_PART], "bar": live_parts[BAR_PART], "ask": live_parts[ASK_PART], "box": box,
        "jump": parts.button(text("chat.jump"), icon="arrow-down", small=True, hook="jump"),
        "times": {name: text(f"time.{name}", seconds="{seconds}", minutes="{minutes}", hours="{hours}")
                  for name in ("seconds", "minutes", "hours")},
    }


def _whole_number(data: dict, name: str) -> int:
    value = data.get(name)
    if not isinstance(value, int) or isinstance(value, bool) or value < 0:
        raise ApiError(HTTPStatus.BAD_REQUEST, text("error.brokenRequest"))

    return value


def chat_changes(app: App, data: dict, live_parts: Callable[[Task], dict]) -> dict:
    """What a page of a chat asks for: with "before" the entries before that number, else everything that changed after
    "revision" from the entry "first" on. "opened": the entries the user unfolded."""
    task = app.tasks.find(text_value(data, "task"))
    if not task:
        raise ApiError(HTTPStatus.NOT_FOUND, text("task.changedMeanwhile"))
    opened = data.get("opened")
    if not isinstance(opened, list) or any(not isinstance(number, int) for number in opened):
        raise ApiError(HTTPStatus.BAD_REQUEST, text("error.brokenRequest"))
    entries, chat = _Entries(app, task, set(opened)), app.chats.of(task.id)
    if data.get("before") is not None:
        older = chat.before(_whole_number(data, "before"), ITEMS_AT_ONCE)
        return {"items": [entries.part(item) for item in older]}
    if data.get("only") is not None:
        item = chat.item(_whole_number(data, "only"))
        return {"items": [entries.part(item)] if item else []}

    is_same_start = data.get("start") == app.start_id
    items, revision = chat.changed(_whole_number(data, "revision") if is_same_start else 0, _whole_number(data, "first"))

    return {"items": [entries.part(item) for item in items], "revision": revision, "start": app.start_id,
            "parts": live_parts(task)}
