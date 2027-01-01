"""The texts the user sees in the browser, looked up by key in the language files of the built-in package.

Each request picks its language with `use_language`; a text missing in that language falls back to English.
"""

from __future__ import annotations

import logging
import re
import threading
from pathlib import Path

from wfm.core import paths, storage

log = logging.getLogger(__name__)

DEFAULT_LANGUAGE = "en"
LANGUAGE_NAME_KEY = "language.name"
LOCALES_FOLDER = paths.BUILTIN_PACKAGE_FOLDER / "locales"
PLACEHOLDER = re.compile(r"\{(\w+)\}")

_languages: dict[str, dict[str, str]] = {
    locale_file.stem: storage.read_json(locale_file) for locale_file in sorted(LOCALES_FOLDER.glob("*.json"))
}
_request = threading.local()


def add_texts(prefix: str, locales_folder: Path) -> None:
    """Adds the language files of a part. Their keys get the prefix, so no part can change another one's texts."""
    for locale_file in sorted(locales_folder.glob("*.json")):
        own_texts = {f"{prefix}.{key}": value for key, value in storage.read_json(locale_file).items()}
        _languages.setdefault(locale_file.stem, {}).update(own_texts)


def available_languages() -> dict[str, str]:
    """Every language with a file, by code, with its own name ("cs": "Čeština")."""
    return {code: texts[LANGUAGE_NAME_KEY] for code, texts in _languages.items() if LANGUAGE_NAME_KEY in texts}


def use_language(language: str) -> None:
    """Sets the language of the texts made in this thread, for example for one request."""
    if language not in _languages:
        log.error("There is no language file %s.json; the page stays in %s", language, DEFAULT_LANGUAGE)
        language = DEFAULT_LANGUAGE
    _request.language = language


def current_language() -> str:
    return getattr(_request, "language", DEFAULT_LANGUAGE)


def _template(key: str) -> str | None:
    language = current_language()
    template = _languages[language].get(key)
    if template is None and language != DEFAULT_LANGUAGE:
        log.error("%s.json has no text %r; it shows in English", language, key)
        template = _languages[DEFAULT_LANGUAGE].get(key)

    return template


def text(key: str, **values) -> str:
    """The text for the key in the current language, with each {name} replaced by its value."""
    template = _template(key)
    if template is None:
        log.error("%s.json has no text %r", DEFAULT_LANGUAGE, key)
        return key

    def fill(match: re.Match) -> str:
        name = match.group(1)
        if name not in values:
            log.error("The text %r needs a value for {%s}", key, name)
            return match.group(0)

        return str(values[name])

    return PLACEHOLDER.sub(fill, template)
