"""The page login's promises: a link works once for one minute, and a bookmark survives a restart."""

from __future__ import annotations

from wfm.core import login as login_module
from wfm.core.login import CODE_LIFETIME_SECONDS, Login

PORT = 7300


def test_a_login_code_expires_after_one_minute(tmp_path, monkeypatch):
    now = [1000.0]
    monkeypatch.setattr(login_module.time, "monotonic", lambda: now[0])
    login = Login(tmp_path / "login.json", PORT)
    code = login.new_code("/")

    now[0] += CODE_LIFETIME_SECONDS + 1

    assert CODE_LIFETIME_SECONDS == 60
    assert login.use_code(code) is None


def test_the_cookie_still_works_after_a_restart(tmp_path):
    secret_file = tmp_path / "login.json"
    before = Login(secret_file, PORT)
    cookie_value = before.cookie_header().split(";")[0].split("=", 1)[1]

    after = Login(secret_file, PORT)

    assert after.is_valid_cookie(cookie_value)
    assert not after.is_valid_cookie(cookie_value + "x")
