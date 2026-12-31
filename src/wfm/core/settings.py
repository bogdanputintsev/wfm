"""The few user settings the skeleton reads. The settings loader with all layers replaces this later."""

from __future__ import annotations

import json
from pathlib import Path

DEFAULT_PORT = 7300
LOWEST_PORT = 1
HIGHEST_PORT = 65535
PORT_KEY = "port"


class SettingsError(Exception):
    """A setting the user wrote that wfm cannot use; the message says what to fix."""


def read_port(settings_file: Path) -> int:
    """The port from the user's settings.json, or the default when the file or the key is missing."""
    try:
        text = settings_file.read_text(encoding="utf-8")
    except FileNotFoundError:
        return DEFAULT_PORT

    try:
        settings = json.loads(text)
    except json.JSONDecodeError as error:
        raise SettingsError(f"{settings_file} is not valid JSON: {error}") from None

    if not isinstance(settings, dict):
        raise SettingsError(f"{settings_file} must hold a JSON object.")

    port = settings.get(PORT_KEY, DEFAULT_PORT)
    is_number = isinstance(port, int) and not isinstance(port, bool)
    if not is_number or not LOWEST_PORT <= port <= HIGHEST_PORT:
        raise SettingsError(f'"{PORT_KEY}" in {settings_file} must be a number from {LOWEST_PORT} to {HIGHEST_PORT}.')

    return port
