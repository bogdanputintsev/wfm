"""The page data of the shared blocks: each part is a dict with "template" (the block's full name) and its fields."""

from __future__ import annotations

from wfm.core.texts import text

BUTTON = "wfm.blocks.button"
BUTTON_ROW = "wfm.blocks.button-row"
DROPDOWN = "wfm.blocks.dropdown"
STATUS = "wfm.blocks.status"
TASK_LIST = "wfm.blocks.task-list"
START_BOX = "wfm.blocks.start-box"
PAGE_HEADER = "wfm.blocks.page-header"
COMMAND = "wfm.blocks.command"
NAV_LIST = "wfm.blocks.nav-list"
SETTING_LIST = "wfm.blocks.setting-list"
CHOICES = "wfm.blocks.choices"
CALLOUT = "wfm.blocks.callout"
PATH_FORM = "wfm.blocks.path-form"
PROBLEMS = "wfm.blocks.problems"
LIVE = "wfm.blocks.live"
TAG = "wfm.blocks.tag"
SWITCH = "wfm.blocks.switch"
NOTIFICATION_PERMISSION = "wfm.blocks.notification-permission"
NOTICE = "wfm.blocks.notice"
FIELD = "wfm.blocks.field"
ACTIVITY = "wfm.blocks.activity"
CODE_VIEW = "wfm.blocks.code-view"
PROSE = "wfm.blocks.prose"
ASK = "wfm.blocks.ask"
WORK_BAR = "wfm.blocks.work-bar"
START_CHOICES = "wfm.blocks.start-choices"
PANEL = "wfm.blocks.panel"
CHANGED_FILES = "wfm.blocks.changed-files"
DIALOG = "wfm.shells.default.dialog"

BUTTON_LOOKS = ("primary", "secondary", "ghost", "danger")
STATUS_STATES = ("needs-you", "running", "current", "done", "passed", "read", "stopped", "failed", "todo", "info")
DEFAULT_MENU_WIDTH_PX = 300
CONFIRM_HOOK = "confirm"
CLOSE_HOOK = "close"
DROPDOWN_BUTTON_HOOK = "dropdown-button"
COPY_HOOK = "copy"


def button(
    label: str,
    icon: str | None = None,
    look: str = "secondary",
    icon_after: bool = False,
    icon_only: bool = False,
    small: bool = False,
    tip: str | None = None,
    href: str | None = None,
    action: str | None = None,
    send: dict | None = None,
    confirm: dict | None = None,
    disabled: bool = False,
    menu: bool = False,
    hook: str | None = None,
) -> dict:
    """A button. href: a link that looks like a button. action: the name sent to the server on a click, with the
    send values and the fields around it. confirm: a dialog part asked first (its confirm button lets the action go).
    hook: a name for behaviors."""
    if look not in BUTTON_LOOKS:
        raise ValueError(f"Unknown button look {look!r}")

    return {
        "template": BUTTON,
        "label": label,
        "look": look,
        "small": small,
        "iconOnly": icon_only,
        "iconBefore": icon if icon and not icon_after else None,
        "iconAfter": icon if icon and icon_after else None,
        "icon": icon,
        "ariaLabel": label if icon_only else None,
        "tip": tip or (label if icon_only else None),
        "href": href,
        "action": action,
        "send": send,
        "confirm": confirm,
        "disabled": disabled,
        "menu": menu,
        "menuPopup": "menu" if menu else None,
        "menuExpanded": "false" if menu else None,
        "hook": hook,
    }


def button_row(buttons: list[dict], end: bool = False) -> dict:
    """Buttons side by side; the main one sits at the outer edge (last when end puts the row on the right)."""
    return {"template": BUTTON_ROW, "buttons": buttons, "end": end}


def menu_item(
    label: str,
    value: str | None = None,
    detail: str | None = None,
    icon: str | None = None,
    pick: str = "",
    current: bool = False,
    disabled: bool = False,
    tip: str | None = None,
    href: str | None = None,
    action: str | None = None,
    send: dict | None = None,
    confirm: dict | None = None,
    check: bool | None = None,
) -> dict:
    """One row of a drop-down. check: a check box that is on or off, for picking several.
    value: what the button shows once this row is picked (default: the label).
    pick: what a drop-down with a name sends for this row.
    action: sent to the server when the row is picked, with the send values; confirm: a dialog part asked first."""
    return {
        "label": label,
        "value": value or label,
        "pick": pick,
        "detail": detail,
        "icon": icon,
        "disabled": disabled,
        "ariaDisabled": "true" if disabled else "false",
        "tip": tip,
        "href": href,
        "action": action,
        "send": send,
        "confirm": confirm,
        "isItem": True,
        "role": "menuitem" if check is None else "menuitemcheckbox",
        "ariaChecked": None if check is None else "true" if check else "false",
        "current": current or check is True,
    }


def menu_heading(label: str) -> dict:
    """The title of the rows under it."""
    return {"heading": label}


def menu_note(note: str) -> dict:
    """A quiet line about the rows under it, for example why they can't be picked now."""
    return {"note": note}


def menu_separator() -> dict:
    return {"separator": True}


def dropdown(
    button_part: dict,
    items: list[dict],
    choose: bool = False,
    width: int = DEFAULT_MENU_WIDTH_PX,
    name: str | None = None,
    end: bool = False,
    up: bool = False,
    many: bool = False,
    picked: str | None = None,
) -> dict:
    """A button that opens a menu under it. choose: a pick becomes the current row and shows on the button.
    many: the same with check boxes; the button names all that are on, and the last one can't be turned off.
    end: the menu is aligned to the button's right edge; up: it opens over the button.
    name: the field an action around it sends, with the current row's pick, or those that are on with spaces between.
    picked: what the field holds at first, when the order of several matters."""
    opener = dict(button_part, menu=True, menuPopup="menu", menuExpanded="false", hook=DROPDOWN_BUTTON_HOOK)

    return {"template": DROPDOWN, "button": opener, "items": items, "choose": choose, "many": many,
            "width": width, "end": end, "up": up, "name": name,
            "picked": next((item["pick"] for item in items if item.get("current")), "") if picked is None else picked}


def status(state: str, label: str) -> dict:
    """The small round mark of a state; label is read by screen readers and shown as a tooltip."""
    if state not in STATUS_STATES:
        raise ValueError(f"Unknown status state {state!r}")

    return {"template": STATUS, "state": state, "label": label, "isRead": state == "read"}


def task_list(groups: list[dict], empty: str) -> dict:
    """Tasks and merge requests in groups: [{title, items, clear, more}]. items: [{title, detail, status, href, current,
    tags, buttons}], the buttons show under the mouse. clear: the button in the heading. more: a link {label, href}."""
    shown_groups = [
        dict(group, items=[dict(item, ariaCurrent="page" if item.get("current") else None) for item in group["items"]])
        for group in groups
        if group.get("items")
    ]

    return {"template": TASK_LIST, "groups": shown_groups, "isEmpty": not shown_groups, "empty": empty}


def start_box(placeholder: str, label: str, choices: dict | None, start: dict, hint: str) -> dict:
    """Where a task starts: the user's words, the choices (a start_choices part) and the Start button. Enter starts.
    hint: a muted line under the box."""
    return {"template": START_BOX, "placeholder": placeholder, "label": label, "choices": choices, "start": start,
            "chat": None, "rows": "3", "hint": hint, "facts": None, "noSuggestions": text("chat.noSuggestions")}


def chat_box(placeholder: str, label: str, choices: dict, send: dict, stop: dict, hint: str, facts: dict) -> dict:
    """The message box of a chat. send: {action, data}, sent with what the user wrote as "text". choices, stop and facts
    are live parts: Stop is there while the AI works, and Send takes its place once something is typed."""
    send_button = button(text("chat.send"), icon="arrow-up", icon_only=True, tip=text("chat.sendTip"), hook="send")

    return {"template": START_BOX, "placeholder": placeholder, "label": label, "choices": choices, "start": None, "rows": "1",
            "chat": {"send": send_button, "stop": stop}, "hint": hint, "facts": facts,
            "noSuggestions": text("chat.noSuggestions"),
            "sendAction": send["action"], "sendData": send["data"]}


def start_choices(choices: list[dict], by_ai: list[dict], project_ais: dict[str, str]) -> dict:
    """The drop-downs of a new task. by_ai: those that depend on the AI and its model, [{picks, part}], with the
    picks of the AI menu a part belongs to; only the picked one's show. project_ais: what a project starts with, until the user picks an AI."""
    return {"template": START_CHOICES, "choices": choices, "byAi": by_ai, "projectAis": project_ais}


def prose(nodes: list) -> dict:
    """What the AI wrote, from `markdown.nodes`."""
    return {"template": PROSE, "nodes": nodes}


def code_view(path: str, lines: list[dict], added: int, removed: int, more: dict | None = None) -> dict:
    """An edited file: lines [{kind (same, added, removed or gap), number, sign, code}]; more: the button for the rest."""
    return {"template": CODE_VIEW, "path": path, "lines": lines, "added": f"+{added}" if added else None,
            "removed": f"−{removed}" if removed else None, "more": more}


def changed_files(files: list[dict], more: str | None) -> dict:
    """Changed files with their counts, each unfolds: [{key, name, folder, added, removed, expanded, view}]. view: the
    unfolded file. more: says how many aren't listed."""
    return {"template": CHANGED_FILES, "files": files, "more": more}


def panel(title: str, sections: list[dict], empty: str | None = None, foot: dict | None = None) -> dict:
    """Something beside the page. sections: [{title, note, tip, empty, files}]; empty: shown instead of them.
    foot: {note, buttons}, stays in sight under them."""
    return {"template": PANEL, "title": title, "sections": sections, "empty": empty, "foot": foot,
            "maximize": button(text("panel.maximize"), icon="expand", icon_only=True, small=True, look="ghost", hook="maximize"),
            "close": button(text("panel.close"), icon="xmark", icon_only=True, small=True, look="ghost", hook="close-panel")}


def activity(kind: str, number: int | None = None, **fields) -> dict:
    """One entry of a chat. kind: its look; the other fields are those of the template."""
    return {"template": ACTIVITY, "kind": kind, "number": number, **fields}


def work_bar(todo: dict | None, running: list[dict]) -> dict | None:
    """What stays in sight over the message box: the AI's to-do list {now, count, items [{text, state, status}]}, and
    the commands it left running [{text, since, status, stop}]."""
    if not todo and not running:
        return None

    return {"template": WORK_BAR, "todo": todo, "running": running}


def ask(questions: list[dict], action: str, send: dict) -> dict:
    """What the AI waits for, in the place of the message box, one question at a time; the answer to the last one sends
    the action. A question: {title, text, body, options, count, back, next}. An option: {label, detail, mark, many,
    value, write}; write: a field for the user's own words that opens under it, {field, button, isOpen}."""
    return {"template": ASK, "questions": questions, "action": action, "send": send}


def field(name: str, label: str, placeholder: str = "") -> dict:
    """A few lines to write in, sent with the action of a button around it."""
    return {"template": FIELD, "name": name, "label": label, "placeholder": placeholder}


def page_header(title: str, eyebrow: str | None = None, text: str | None = None, meta: list[dict] | None = None) -> dict:
    """The page's title with a small line above it, a muted text under it and a row of short facts:
    meta [{icon, text}]."""
    return {"template": PAGE_HEADER, "title": title, "eyebrow": eyebrow, "text": text, "meta": meta}


def live(name: str, part: dict) -> dict:
    """A part that is redrawn when it changes; the page asks for it by its name (`live.py`)."""
    return {"template": LIVE, "name": name, "part": part}


def tag(label: str, faded: bool = False, tip: str | None = None) -> dict:
    """A small quiet label, for example a task's project."""
    return {"template": TAG, "label": label, "faded": faded, "tip": tip}


def switch(label: str, is_on: bool, action: str, send: dict) -> dict:
    """An on/off switch for one thing."""
    return {"template": SWITCH, "label": label, "checked": "true" if is_on else "false", "action": action, "send": send}


def notification_permission() -> dict:
    """Whether this browser lets wfm show notifications, with Allow when it wasn't asked yet."""
    return {
        "template": NOTIFICATION_PERMISSION,
        "allowed": text("notifications.allowed"),
        "blocked": text("notifications.blocked"),
        "unsupported": text("notifications.unsupported"),
        "allow": button(text("notifications.allow"), small=True, hook="allow"),
    }


def notice(message: str) -> dict:
    """A short note about the app itself in the corner of the page, while wfm works on it."""
    return {"template": NOTICE, "text": message, "status": status("running", message)}


def command(command_line: str) -> dict:
    """A command for the user to run in a terminal, with a Copy button."""
    return {
        "template": COMMAND,
        "text": command_line,
        "copy": button(text("command.copy"), icon="copy", icon_only=True, small=True, hook=COPY_HOOK),
        "copiedTip": text("command.copied"),
        "copyFailedTip": text("command.copyFailed"),
    }


def dialog(title: str, message: str | None, buttons: list[dict]) -> dict:
    """A dialog over a dimmed page, only for a choice the user must make before going on. The main button is last."""
    return {"template": DIALOG, "title": title, "text": message, "buttons": button_row(buttons, end=True)}


def confirm_dialog(title: str, message: str, yes: str, danger: bool = True) -> dict:
    """Asks before something happens: Cancel, and the button named yes that lets it happen."""
    return dialog(
        title,
        message,
        [
            button(text("dialog.cancel"), look="ghost", hook=CLOSE_HOOK),
            button(yes, look="danger" if danger else "primary", hook=CONFIRM_HOOK),
        ],
    )


def nav_list(groups: list[dict]) -> dict:
    """Links in groups, for moving between the parts of one page: [{title, items: [{label, href, current, quiet}]}].
    quiet: a link under the item above it."""
    shown_groups = [
        dict(group, items=[dict(item, ariaCurrent="page" if item.get("current") else None) for item in group["items"]])
        for group in groups
    ]

    return {"template": NAV_LIST, "groups": shown_groups}


def setting_item(
    title: str,
    text: str | None = None,
    warning: str | None = None,
    control: dict | list | None = None,
    code: bool = False,
    quiet: bool = False,
    body: dict | None = None,
) -> dict:
    """One row of a setting list: the name and a muted line on the left, a control (parts) on the
    right, a warning in amber, and a body under the row (for example the command that fixes it)."""
    return {
        "title": title,
        "text": text,
        "warning": warning,
        "control": control,
        "code": code,
        "quiet": quiet,
        "body": body,
    }


def setting_list(items: list[dict], title: str | None = None, control: dict | None = None) -> dict:
    """Settings in a box, one per row, with a small heading and the list's own button above it."""
    return {
        "template": SETTING_LIST,
        "items": items,
        "title": title,
        "control": control,
        "hasHead": bool(title or control),
    }


def choice(title: str, text: str | None, selected: bool, action: str, send: dict) -> dict:
    """One way to go on in a choices part; picking it sends the action."""
    return {
        "title": title,
        "text": text,
        "selected": selected,
        "pressed": "true" if selected else "false",
        "action": action,
        "send": send,
    }


def choices(items: list[dict]) -> dict:
    return {"template": CHOICES, "items": items}


def callout(text: str) -> dict:
    """The one sentence to take away, set apart from the text around it."""
    return {"template": CALLOUT, "text": text}


def path_form(label: str, placeholder: str, button_part: dict) -> dict:
    """A field to paste a folder's path into, sent as "path" by the button next to it (Enter presses it)."""
    return {"template": PATH_FORM, "label": label, "placeholder": placeholder, "button": button_part}


def problems(title: str, summary: str, items: list[dict], check_again: dict, fold_label: str) -> dict:
    """The health box: [{status, subject, text, command, action}], with Check again and a fold button."""
    fold = button(fold_label, icon="chevron-down", icon_only=True, small=True, hook="toggle")

    return {"template": PROBLEMS, "title": title, "summary": summary, "items": items, "checkAgain": check_again,
            "fold": fold}
