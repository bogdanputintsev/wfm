"""The log never fills up with the same warning."""

from __future__ import annotations

import logging

from wfm.core import logs


def _record(level: int, message: str, *arguments) -> logging.LogRecord:
    return logging.LogRecord("wfm.test", level, __file__, 1, message, arguments, None)


def test_the_same_warning_shows_once_a_minute_and_says_how_many_were_left_out(monkeypatch):
    now = [1000.0]
    monkeypatch.setattr(logs.time, "monotonic", lambda: now[0])
    repeat_filter = logs.RepeatFilter()
    shown = [repeat_filter.filter(_record(logging.WARNING, "Refused %s", path)) for path in ("/a", "/b", "/c")]
    normal_work = [repeat_filter.filter(_record(logging.INFO, "Action %s", "stop")) for _ in range(3)]

    assert shown == [True, False, False]
    assert normal_work == [True, True, True]

    now[0] += logs.REPEAT_WINDOW_SECONDS
    next_record = _record(logging.WARNING, "Refused %s", "/d")

    assert repeat_filter.filter(next_record)
    assert next_record.getMessage() == "Refused /d (2 more like this were left out)"
