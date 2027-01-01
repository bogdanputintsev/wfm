"""The drop-downs under the message box, the same on Home and in a chat: projects, the AI and its model, effort, mode.

On Home a pick is sent with Start; in a chat it is an action. The caller's `Row` says which, for the value of a row.
"""

from __future__ import annotations

from typing import TYPE_CHECKING, Callable

from wfm.core import parts, urls
from wfm.core.ai import AiInfo, Mode
from wfm.core.connectors import AIS, ai_text
from wfm.core.texts import text

if TYPE_CHECKING:
    from wfm.core.app import App

Row = Callable[[str], dict]
"""What `parts.menu_item` needs to pick this value."""

MODEL_SEPARATOR = "/"
"""Between the AI and its model in a pick; only the AI for its own default model."""
PROJECTS_MENU = "projects"
AI_MENU = "ai"
EFFORT_MENU = "effort"
MODE_MENU = "mode"
PLACE_MENU = "place"
"""The fields Home sends, and the names the page finds the menus by."""
AI_MENU_WIDTH_PX = 280
EFFORT_MENU_WIDTH_PX = 200
MODE_MENU_WIDTH_PX = 340
PLACE_MENU_WIDTH_PX = 340
IN_WORKTREE = "worktree"
"""The pick for a chat in worktrees; an empty one is the project folder."""


def ai_pick(ai: str, model: str | None) -> str:
    return f"{ai}{MODEL_SEPARATOR}{model}" if model else ai


def split_ai_pick(pick: str) -> tuple[str, str | None]:
    ai, _, model = pick.partition(MODEL_SEPARATOR)

    return ai, model or None


def models_of(app: App, ai: str, info: AiInfo, current: str | None = None) -> dict[str | None, str]:
    """The AI's models with the names to show; None is its own default. One in use that it doesn't list stays."""
    names = {None: AIS[ai].name, **{model.id: model.name for model in info.models}}
    for used in (app.config.user_value(f"{ai}.model"), current):
        names.setdefault(used, used)

    return names


def project_menu(items: list[dict], names: list[str], picked: str | None = None, locked: str | None = None) -> dict:
    """items: a row with a check box per project. picked: on Home, what Start sends."""
    add = parts.menu_item(text("projects.add"), icon="plus", href=urls.settings_group(urls.PROJECTS_GROUP))
    opener = parts.button(", ".join(names), icon="folder", look="ghost", small=True, tip=text("controls.projects"))
    head = [parts.menu_note(locked)] if locked else []

    return parts.dropdown(opener, [*head, *items, parts.menu_separator(), add], name=PROJECTS_MENU, picked=picked,
                          many=picked is not None, up=picked is None)


def ai_menu(app: App, infos: dict[str, AiInfo], current: str, row: Row, is_home: bool, locked_ais: tuple[str, ...] = (),
            locked: str | None = None) -> dict:
    """Every AI that is on, with its models. locked: why the locked ones can't be picked now."""
    items = []
    for ai, info in infos.items():
        current_model = split_ai_pick(current)[1] if split_ai_pick(current)[0] == ai else None
        items += [parts.menu_separator()] if items else []
        items.append(parts.menu_heading(AIS[ai].name))
        if ai in locked_ais:
            items.append(parts.menu_note(locked))
        items += [
            parts.menu_item(name, detail=None if model else text("home.defaultModel"), current=ai_pick(ai, model) == current,
                            disabled=ai in locked_ais, **row(ai_pick(ai, model)))
            for model, name in models_of(app, ai, info, current_model).items()
        ]
    shown = next(item["label"] for item in items if item.get("current"))
    items += [parts.menu_separator(), parts.menu_item(text("controls.aiSettings"), icon="gear", href=urls.settings_group("ai"))]
    opener = parts.button(shown, icon="robot", look="ghost", small=True, tip=text("home.ai"))

    return parts.dropdown(opener, items, choose=is_home, name=AI_MENU, width=AI_MENU_WIDTH_PX, up=not is_home)


def known_efforts(info: AiInfo, model: str | None, saved: str | None) -> tuple[str, ...]:
    """What the model can work with. The saved effort stays when the AI doesn't say what its model can do."""
    is_known = bool(info.models) if model is None else any(known.id == model for known in info.models)

    return (saved,) if saved and not is_known else info.efforts_of(model)


def effort_menu(info: AiInfo, model: str | None, saved: str | None, row: Row, is_home: bool) -> dict | None:
    """None for a model that has no such choice."""
    efforts = known_efforts(info, model, saved)
    if not efforts:
        return None
    current = saved if saved in efforts else None
    labels = {None: text("home.defaultEffort"), **{effort: effort for effort in efforts}}
    items = [parts.menu_item(label, current=effort == current, **row(effort or "")) for effort, label in labels.items()]
    opener = parts.button(labels[current], icon="bolt", look="ghost", small=True, tip=text("home.effort"))

    return parts.dropdown(opener, items, choose=is_home, name=EFFORT_MENU, width=EFFORT_MENU_WIDTH_PX, up=not is_home)


def mode_name(info: AiInfo, mode: str) -> str:
    """A mode the AI doesn't list shows under its own id."""
    return next((known.name for known in info.modes if known.id == mode), mode)


def mode_menu(ai: str, info: AiInfo, current: str | None, row: Row, is_home: bool) -> dict | None:
    """The AI's own modes under its own names; None for an AI without modes."""
    if not info.modes:
        return None
    current = current or info.modes[0].id
    modes = list(info.modes)
    if current not in [mode.id for mode in modes]:
        modes.append(Mode(current, current))
    items = [
        parts.menu_item(mode.name, detail=ai_text(ai, mode.detail_key) if mode.detail_key else None,
                        current=mode.id == current, **row(mode.id))
        for mode in modes
    ]
    opener = parts.button(mode_name(info, current), icon="hand", look="ghost", small=True, tip=text("controls.mode"))

    return parts.dropdown(opener, items, choose=is_home, name=MODE_MENU, width=MODE_MENU_WIDTH_PX, up=not is_home)


def place_menu(ai: str) -> dict | None:
    """Where a new chat works; None for an AI that can't work in a worktree."""
    if not AIS[ai].make_worktree:
        return None
    here = text("controls.projectFolder")
    items = [parts.menu_item(here, detail=text("controls.projectFolderDetail"), current=True),
             parts.menu_item(text("controls.newWorktree"), detail=ai_text(ai, "worktree.detail"), pick=IN_WORKTREE)]
    opener = parts.button(here, icon="code-branch", look="ghost", small=True, tip=text("controls.place"))

    return parts.dropdown(opener, items, choose=True, name=PLACE_MENU, width=PLACE_MENU_WIDTH_PX)


def place_info(name: str, rows: list[dict]) -> dict:
    """Where a chat in worktrees works. It only tells: a chat can't move."""
    opener = parts.button(name, icon="code-branch", look="ghost", small=True, tip=text("controls.worktree"))

    return parts.dropdown(opener, rows, width=PLACE_MENU_WIDTH_PX, up=True)
