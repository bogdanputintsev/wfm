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
DIALOG = "wfm.shells.default.dialog"

BUTTON_LOOKS = ("primary", "secondary", "ghost", "danger")
STATUS_STATES = ("needs-you", "running", "current", "done", "read", "stopped", "failed", "todo", "info")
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
    confirm: dict | None = None,
    disabled: bool = False,
    menu: bool = False,
    hook: str | None = None,
) -> dict:
    """A button. href: a link that looks like a button. action: the name sent to the server on a click.
    confirm: a dialog part asked first (its confirm button lets the action go). hook: a name for behaviors."""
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
    current: bool = False,
    disabled: bool = False,
    tip: str | None = None,
    href: str | None = None,
) -> dict:
    """One row of a drop-down. value: what the button shows once this row is picked (default: the label)."""
    return {
        "isItem": True,
        "label": label,
        "value": value or label,
        "detail": detail,
        "icon": icon,
        "current": current,
        "disabled": disabled,
        "ariaDisabled": "true" if disabled else "false",
        "tip": tip,
        "href": href,
    }


def menu_separator() -> dict:
    return {"separator": True}


def menu_heading(text: str) -> dict:
    return {"heading": text}


def dropdown(
    button_part: dict,
    items: list[dict],
    choose: bool = False,
    width: int = DEFAULT_MENU_WIDTH_PX,
) -> dict:
    """A button that opens a menu under it. choose: a pick becomes the current row and shows on the button."""
    opener = dict(button_part, menu=True, menuPopup="menu", menuExpanded="false", hook=DROPDOWN_BUTTON_HOOK)

    return {"template": DROPDOWN, "button": opener, "items": items, "choose": choose, "width": width}


def status(state: str, label: str) -> dict:
    """The small round mark of a state; label is read by screen readers and shown as a tooltip."""
    if state not in STATUS_STATES:
        raise ValueError(f"Unknown status state {state!r}")

    return {"template": STATUS, "state": state, "label": label, "isRead": state == "read"}


def task_list(groups: list[dict], empty: str) -> dict:
    """Tasks and merge requests in groups: [{title, items: [{title, detail, status, href, current}]}]."""
    shown_groups = [
        dict(group, items=[dict(item, ariaCurrent="page" if item.get("current") else None) for item in group["items"]])
        for group in groups
        if group.get("items")
    ]

    return {"template": TASK_LIST, "groups": shown_groups, "isEmpty": not shown_groups, "empty": empty}


def start_box(placeholder: str, label: str, choices: list[dict], start: dict) -> dict:
    """Where a task starts: the user's words, the choices (drop-down parts) and the Start button."""
    return {"template": START_BOX, "placeholder": placeholder, "label": label, "choices": choices, "start": start}


def page_header(title: str, eyebrow: str | None = None, text: str | None = None) -> dict:
    return {"template": PAGE_HEADER, "title": title, "eyebrow": eyebrow, "text": text}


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
