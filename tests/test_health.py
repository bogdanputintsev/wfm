"""The health check: a slow, hanging or crashing check never breaks a page, and accounts are never kept."""

from __future__ import annotations

import json
import logging
import sys
import threading
import time

import pytest

from wfm.core import health, processes

ACCOUNT = "someone@example.test"


def test_of_claudes_login_answer_only_logged_in_is_used(monkeypatch, caplog):
    caplog.set_level(logging.DEBUG)
    answers = [json.dumps({"loggedIn": True, "email": ACCOUNT}), f"broken {ACCOUNT}"]
    checks = []
    for answer in answers:
        monkeypatch.setattr(processes, "run", lambda *arguments: processes.Result(0, answer, ACCOUNT))
        checks.append(health.check_ai("claude"))

    assert [check.ok for check in checks] == [True, False]
    assert ACCOUNT not in repr(checks) + caplog.text


def test_a_check_that_crashes_is_a_red_line(app, monkeypatch):
    def crash(ai):
        raise RuntimeError("broken")

    monkeypatch.setattr(health, "check_ai", crash)

    assert app.health.ai("claude").text_key == "health.checkFailed"
    assert not app.health.ai("claude").ok


def test_an_old_answer_shows_while_a_new_one_runs(app, monkeypatch):
    may_answer = threading.Event()
    monkeypatch.setattr(health, "check_ai", lambda ai: health.Check(ai, health.OK, "old"))
    app.health.ai("claude")

    def slow_check(ai):
        may_answer.wait(5)
        return health.Check(ai, health.OK, "new")

    monkeypatch.setattr(health, "check_ai", slow_check)
    monkeypatch.setattr(health, "ANSWER_MAX_AGE_SECONDS", -1)
    shown = app.health.ai("claude")
    may_answer.set()

    assert shown.text_key == "old"


def _hanging_script(tmp_path):
    """On Windows a .cmd is a cmd.exe that starts the real program, which keeps the pipes open."""
    child = f'"{sys.executable}" -c "import time; time.sleep(15)"'
    if processes.IS_WINDOWS:
        script = tmp_path / "hang.cmd"
        script.write_text(f"@{child}\n", encoding="utf-8")
    else:
        script = tmp_path / "hang.sh"
        script.write_text(f"#!/bin/sh\n{child}\necho done\n", encoding="utf-8")
        script.chmod(0o755)

    return str(script)


@pytest.mark.slow
def test_a_program_that_hangs_is_stopped_with_everything_it_started(tmp_path):
    script = _hanging_script(tmp_path)
    started_at = time.monotonic()

    result = processes.run([script], tmp_path, timeout_seconds=1)

    assert result.timed_out
    assert time.monotonic() - started_at < 8


@pytest.mark.slow
def test_stopping_wfm_stops_the_programs_it_runs(tmp_path):
    script = _hanging_script(tmp_path)
    waiting = threading.Thread(target=processes.run, args=([script], tmp_path, 60), daemon=True)
    waiting.start()
    deadline = time.monotonic() + 5
    while not processes._running and time.monotonic() < deadline:
        time.sleep(0.05)
    time.sleep(0.5)

    processes.stop_all()
    waiting.join(8)

    assert not waiting.is_alive()
