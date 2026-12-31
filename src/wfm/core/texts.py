"""The texts the user sees in the browser, looked up by key in the language file of the built-in package."""

from __future__ import annotations

import logging
import re

from wfm.core import paths, storage

log = logging.getLogger(__name__)

LANGUAGE = "en"
LOCALES_FOLDER = paths.BUILTIN_PACKAGE_FOLDER / "locales"
PLACEHOLDER = re.compile(r"\{(\w+)\}")

_texts: dict[str, str] = storage.read_json(LOCALES_FOLDER / f"{LANGUAGE}.json")


def text(key: str, **values) -> str:
    """The text for the key in the page's language, with each {name} replaced by its value."""
    template = _texts.get(key)
    if template is None:
        log.error("%s.json has no text %r", LANGUAGE, key)
        return key

    def fill(match: re.Match) -> str:
        name = match.group(1)
        if name not in values:
            log.error("The text %r needs a value for {%s}", key, name)
            return match.group(0)

        return str(values[name])

    return PLACEHOLDER.sub(fill, template)
