"""The page login: a cookie that a one-time link from the `wfm` command sets, and that survives restarts."""

from __future__ import annotations

import hmac
import logging
import secrets
import threading
import time
from pathlib import Path

from wfm.core import storage

log = logging.getLogger(__name__)

SECRET_BYTES = 32
CODE_BYTES = 24
CODE_LIFETIME_SECONDS = 60
SECRET_KEY = "cookieSecret"
COOKIE_NAME_PREFIX = "wfm_login_"
COOKIE_MAX_AGE_SECONDS = 400 * 24 * 60 * 60


def _load_or_create_secret(secret_file: Path) -> str:
    try:
        secret = storage.read_json(secret_file).get(SECRET_KEY)
    except FileNotFoundError:
        secret = None
    except (OSError, ValueError, AttributeError) as error:
        log.warning("Can't read %s (%s); every browser has to log in again", secret_file, error)
        secret = None

    if isinstance(secret, str) and secret:
        return secret

    log.info("New login secret in %s", secret_file)
    secret = secrets.token_urlsafe(SECRET_BYTES)
    storage.write_json_atomic(secret_file, {SECRET_KEY: secret}, private=True)

    return secret


class Login:
    def __init__(self, secret_file: Path, port: int):
        self._secret = _load_or_create_secret(secret_file)
        self._codes: dict[str, float] = {}
        self._lock = threading.Lock()
        self.cookie_name = f"{COOKIE_NAME_PREFIX}{port}"

    def new_code(self) -> str:
        """A code for one link; it works once and only for a short time."""
        code = secrets.token_urlsafe(CODE_BYTES)
        with self._lock:
            now = time.monotonic()
            self._codes = {known: expires for known, expires in self._codes.items() if expires > now}
            self._codes[code] = now + CODE_LIFETIME_SECONDS

        return code

    def use_code(self, code: str) -> bool:
        with self._lock:
            expires = self._codes.pop(code, None)

        return expires is not None and expires > time.monotonic()

    def is_valid_cookie(self, value: str) -> bool:
        return hmac.compare_digest(value.encode("utf-8"), self._secret.encode("utf-8"))

    def cookie_header(self) -> str:
        """The Set-Cookie value that logs a browser in."""
        return (
            f"{self.cookie_name}={self._secret}; Path=/; HttpOnly; SameSite=Strict; "
            f"Max-Age={COOKIE_MAX_AGE_SECONDS}"
        )
