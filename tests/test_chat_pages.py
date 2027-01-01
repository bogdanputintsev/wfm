"""Starting a task on Home and answering its AI: only what the page offered is accepted."""

from __future__ import annotations

import pytest

from conftest import new_task

from wfm.core import ai, home, settings_pages, task_pages, tasks
from wfm.core.ai import Answer, AskedQuestion, Choice, Question
from wfm.core.api import ApiError

PERMISSION = Question("1", ai.PERMISSION, "Bash", "npm test", choices=(Choice(ai.ALLOW), Choice(ai.DENY)), can_say_why=True)
QUESTIONS = Question("2", ai.QUESTIONS, questions=(AskedQuestion("color", "Which?", (("Red", ""), ("Blue", ""))),
                                                   AskedQuestion("parts", "What?", (("Top", ""), ("Side", "")), many=True)))


@pytest.fixture
def project(app, project_folder):
    proposed, _ = app.projects.find_folder(str(project_folder))

    return app.projects.trust(proposed.id)


def start(app, trusted, **changes):
    return home.start_task(app, {"text": "Fix it\nplease", "project": trusted.id, "ai": "codex/big", "effort": "high", **changes})


def test_start_runs_the_picked_ai_on_the_picked_project(app, runner, project):
    with pytest.raises(ApiError):
        start(app, project)
    app.config.set_user("codex.on", True)

    start(app, project)

    task = app.tasks.all()[0]
    assert (task.title, task.message, task.projects) == ("Fix it", "Fix it\nplease", (project,))
    assert task.choice == tasks.AiChoice("codex", "big", "high")


@pytest.mark.parametrize("changes", [{"text": "  "}, {"project": "unknown"}, {"ai": "other"}, {"ai": "claude/--bad"},
                                     {"effort": "--bad"}])
def test_start_refuses_what_the_page_cant_have_sent(app, project, changes):
    with pytest.raises(ApiError):
        start(app, project, **changes)

    assert app.tasks.all() == []


def test_an_answer_the_ai_didnt_offer_is_refused(app, runner, project):
    task = new_task(app, "Fix it", [project])
    runner.runs[-1].asks(PERMISSION)
    sent = {"task": task.id, "question": "1", "choice": ai.DENY, "why": " use yarn "}

    for changes in ({"choice": ai.ALLOW_ALWAYS}, {"question": "old"}):
        with pytest.raises(ApiError):
            task_pages.answer_question(app, {**sent, **changes})
    task_pages.answer_question(app, sent)

    assert runner.answers == [("1", Answer(ai.DENY, "use yarn"))]


def test_every_question_needs_an_answer_and_own_words_win(app, runner, project):
    task = new_task(app, "Fix it", [project])
    runner.runs[-1].asks(QUESTIONS)
    sent = {"task": task.id, "question": "2", "choice": ai.ALLOW, "picked-0": ["Red"], "own-0": "Green", "own-1": ""}

    for changes in ({}, {"picked-1": ["Not offered"]}):
        with pytest.raises(ApiError):
            task_pages.answer_question(app, {**sent, **changes})
    task_pages.answer_question(app, {**sent, "picked-1": ["Top", "Side"]})

    assert runner.answers[0][1].answers == {"color": ["Green"], "parts": ["Top", "Side"]}


def test_only_the_ais_that_are_on_are_offered(app, project):
    assert "codex" not in repr(home.home_page(app, [], {}))

    settings_pages.set_setting(app, {"key": "codex.on", "value": True})
    settings_pages.set_setting(app, {"key": "codex.model", "value": "big"})

    assert "codex/big" in repr(home.home_page(app, [], {}))
    settings_pages.set_setting(app, {"key": "codex.model", "value": ""})
    assert app.config.user_value("codex.model") is None
