"""The AIs and git hosts wfm works with. An AI is a folder in `wfm/connectors/ai`; nothing else has to know it."""

from __future__ import annotations

import importlib
import pkgutil
from pathlib import Path

import wfm.connectors.ai
from wfm.core import texts
from wfm.core.ai import Connector

LOCALES_FOLDER_NAME = "locales"
HOST_NAMES = {"github": "GitHub", "gitlab": "GitLab", "azure-devops": "Azure DevOps"}
HOST_PROGRAMS = {"github": "gh", "gitlab": "glab", "azure-devops": "az"}
NO_HOST = "none"


def _text_prefix(ai: str) -> str:
    return f"connector.{ai}"


def find_ais() -> dict[str, Connector]:
    """Every AI with a folder in the connectors package, by its id. Also adds their texts to the language files'."""
    package = wfm.connectors.ai
    found = {}
    for module in pkgutil.iter_modules(package.__path__):
        if not module.ispkg:
            continue
        connector = importlib.import_module(f"{package.__name__}.{module.name}")
        found[module.name] = connector.CONNECTOR
        texts.add_texts(_text_prefix(module.name), Path(connector.__file__).parent / LOCALES_FOLDER_NAME)

    return found


AIS = find_ais()


def ai_name(ai: str) -> str:
    """The name to show; also for an AI of an old chat that has no connector any more."""
    return AIS[ai].name if ai in AIS else ai


def ai_text_key(ai: str, key: str) -> str:
    """The full key of one of the connector's own texts."""
    return f"{_text_prefix(ai)}.{key}"


def ai_text(ai: str, key: str, **values) -> str:
    """One of the connector's own texts, in the language of the page."""
    return texts.text(ai_text_key(ai, key), **values)
