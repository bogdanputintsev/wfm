"""Tasks: what is saved, what a restart does to them, and what open pages hear about them."""

from __future__ import annotations

import json
import socket
import threading

import pytest

from conftest import log_in, new_task, origin_of, request, send_action

from wfm.core import ai, live, paths, storage, task_pages, tasks, urls
from wfm.core.ai import Choice, Question
from wfm.core.app import App
from wfm.core.events import Events
from wfm.core.server import API_EVENTS_PATH, API_PARTS_PATH, BIND_HOST
from wfm.core.tasks import Tasks


WAIT_SECONDS = 5
SHORT_WAIT_SECONDS = 0.2


@pytest.fixture
def project(app, project_folder):
    proposed, _ = app.projects.find_folder(str(project_folder))

    return app.projects.trust(proposed.id)


def answered_task(app, runner, project):
    task = new_task(app, "Fix it", [project])
    runner.runs[-1].answered()

    return task


def events_since(app, number: int) -> list[dict]:
    lines = live.event_lines(app, {"start": app.start_id, "after": number, "once": True})

    return [json.loads(line) for line in lines]


def test_tasks_survive_a_restart_and_the_ones_that_ran_can_continue(app, runner, project):
    running = new_task(app, "Running", [project])
    asking = new_task(app, "Asking", [project])
    runner.runs[-1].asks(Question("1", ai.PERMISSION, choices=(Choice(ai.ALLOW),)))
    closed = answered_task(app, runner, project)
    app.tasks.close(closed.id)

    restarted = Tasks(Events(), runner)

    assert restarted.find(running.id).state == tasks.INTERRUPTED
    assert restarted.find(asking.id).state == tasks.INTERRUPTED
    assert restarted.find(running.id).projects == (project,)
    assert restarted.find(closed.id).group == tasks.CLOSED_GROUP
    assert restarted.resume(running.id)
    assert restarted.find(running.id).state == tasks.RUNNING


def test_a_second_wfm_on_the_same_port_leaves_running_tasks_alone(app, runner, project):
    task = new_task(app, "Running", [project])
    app.server.server_close()
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as first_wfm:
        first_wfm.bind((BIND_HOST, 0))
        first_wfm.listen()
        with pytest.raises(OSError):
            App(first_wfm.getsockname()[1])

    saved = storage.read_json(paths.task_folder(task.id) / tasks.TASK_FILE_NAME)
    assert saved["steps"][-1]["state"] == tasks.RUNNING


def test_what_a_stopped_run_still_says_is_ignored(app, runner, project):
    task = new_task(app, "Fix it", [project])
    old_run = runner.runs[-1]
    app.tasks.stop(task.id)
    old_run.answered()
    assert app.tasks.find(task.id).state == tasks.STOPPED

    app.tasks.resume(task.id)
    old_run.failed("late", None)

    assert app.tasks.find(task.id).state == tasks.RUNNING
    assert runner.stopped == [task.id]


@pytest.mark.parametrize("content", ["{ broken", "[]", "{}", '{"id": 1}'])
def test_a_broken_task_file_is_kept_and_reported_and_the_others_work(app, runner, project, content):
    healthy = answered_task(app, runner, project)
    broken = answered_task(app, runner, project)
    broken_file = paths.task_folder(broken.id) / tasks.TASK_FILE_NAME
    broken_file.write_text(content, encoding="utf-8")

    restarted = Tasks(Events(), runner)

    assert [task.id for task in restarted.all()] == [healthy.id]
    assert restarted.broken_files == [broken_file]
    assert broken_file.read_text(encoding="utf-8") == content


@pytest.mark.parametrize("change", [{"title": "Half an emoji \ud83d"}, {"title": 7}, {"steps": []}])
def test_a_task_with_a_value_no_page_can_show_is_reported_as_broken(app, runner, project, change):
    task = answered_task(app, runner, project)
    task_file = paths.task_folder(task.id) / tasks.TASK_FILE_NAME
    task_file.write_text(json.dumps(storage.read_json(task_file) | change), encoding="utf-8")

    restarted = Tasks(Events(), runner)

    assert restarted.all() == []
    assert restarted.broken_files == [task_file]


def test_deleting_stops_the_task_and_removes_only_its_files(app, runner, project):
    other = answered_task(app, runner, project)
    task = new_task(app, "Running", [project])

    assert app.tasks.delete(task.id)
    runner.runs[-1].answered()

    assert runner.stopped == [task.id]
    assert not paths.task_folder(task.id).exists()
    assert paths.task_folder(other.id).is_dir()
    assert project.folder.is_dir()


def test_a_change_that_cant_be_saved_is_refused_but_stop_always_works(app, runner, project, monkeypatch):
    def refuse(*arguments, **options):
        raise OSError("disk full")

    answered = answered_task(app, runner, project)
    running = new_task(app, "Running", [project])
    monkeypatch.setattr(storage, "write_json_atomic", refuse)

    with pytest.raises(OSError):
        app.tasks.close(answered.id)
    assert not app.tasks.find(answered.id).is_closed
    assert app.tasks.stop(running.id)
    assert app.tasks.find(running.id).state == tasks.STOPPED


def test_a_runner_that_cant_start_fails_the_task(app, runner, project, monkeypatch):
    def break_down(task, run):
        raise RuntimeError("no such program")

    monkeypatch.setattr(runner, "start", break_down)

    task = app.tasks.find(new_task(app, "Fix it", [project]).id)

    assert task.state == tasks.FAILED
    assert "no such program" in task.step.details


def test_continue_waits_until_the_old_run_has_ended(app, runner, project, monkeypatch):
    calls = []
    is_stopping, may_end = threading.Event(), threading.Event()

    def slow_stop(task, run):
        is_stopping.set()
        may_end.wait(WAIT_SECONDS)
        calls.append(("stop", run))

    monkeypatch.setattr(runner, "stop", slow_stop)
    monkeypatch.setattr(runner, "resume", lambda task, run, text: calls.append(("resume", run)))
    task = new_task(app, "Fix it", [project])
    old_run = runner.runs[-1]
    stopping = threading.Thread(target=app.tasks.stop, args=(task.id,))
    stopping.start()
    assert is_stopping.wait(WAIT_SECONDS)
    continuing = threading.Thread(target=app.tasks.resume, args=(task.id,))
    continuing.start()
    continuing.join(SHORT_WAIT_SECONDS)
    may_end.set()
    stopping.join(WAIT_SECONDS)
    continuing.join(WAIT_SECONDS)

    assert [name for name, _ in calls] == ["stop", "resume"]
    assert calls[0][1] is old_run and calls[1][1] is not old_run


def test_stop_while_the_runner_still_starts_ends_that_run(app, runner, project, monkeypatch):
    calls = []
    is_starting, may_start = threading.Event(), threading.Event()

    def slow_start(task, run):
        is_starting.set()
        may_start.wait(WAIT_SECONDS)
        calls.append(("start", run))

    monkeypatch.setattr(runner, "start", slow_start)
    monkeypatch.setattr(runner, "stop", lambda task, run: calls.append(("stop", run)))
    starting = threading.Thread(target=new_task, args=(app, "Fix it", [project]))
    starting.start()
    assert is_starting.wait(WAIT_SECONDS)
    task = app.tasks.all()[0]
    stopping = threading.Thread(target=app.tasks.stop, args=(task.id,))
    stopping.start()
    stopping.join(SHORT_WAIT_SECONDS)
    may_start.set()
    starting.join(WAIT_SECONDS)
    stopping.join(WAIT_SECONDS)

    assert [name for name, _ in calls] == ["start", "stop"]
    assert calls[0][1] is calls[1][1]
    assert app.tasks.find(task.id).state == tasks.STOPPED


def test_text_that_isnt_valid_utf8_doesnt_leave_the_task_running(app, runner, project):
    task = new_task(app, "Half an emoji \ud83d", [project])
    runner.runs[-1].failed(None, "bad \udce9 byte")

    assert app.tasks.find(task.id).state == tasks.FAILED
    assert Tasks(Events(), runner).find(task.id).state == tasks.FAILED


def test_an_answer_needs_the_user_until_they_look_at_it(app, runner, project):
    task = answered_task(app, runner, project)
    page = {"path": urls.task(task.id)}

    live.page_parts(app, dict(page, looking=False))
    assert app.tasks.find(task.id).group == tasks.NEEDS_YOU_GROUP

    live.page_parts(app, dict(page, looking=True))
    assert app.tasks.find(task.id).group == tasks.OPEN_GROUP


def test_a_browser_that_lost_the_connection_gets_what_it_missed(app, runner, project):
    task = new_task(app, "Fix it", [project])
    seen = events_since(app, 0)[-1]["number"]
    runner.runs[-1].answered()

    hello, event = events_since(app, seen)
    after_a_restart = [json.loads(line) for line in live.event_lines(app, {"start": "old", "after": 0, "once": True})]

    assert hello["start"] == app.start_id
    assert event["notice"]["url"] == urls.task(task.id)
    assert [message["kind"] for message in after_a_restart] == ["hello"]


def test_notifications_the_user_turned_off_are_not_sent(app, runner, project):
    answered_task(app, runner, project)
    is_sent = lambda: events_since(app, 0)[-1]["notice"] is not None
    assert is_sent()

    app.config.set_user("notifyFinished", False)
    assert not is_sent()

    app.config.set_user("notifyFinished", True)
    app.config.set_local(project.id, "notifications", "none")
    assert not is_sent()


@pytest.mark.parametrize("path", [API_EVENTS_PATH, API_PARTS_PATH])
def test_live_updates_need_the_cookie_and_this_origin(running_app, project_folder, path):
    cookie = log_in(running_app, project_folder)
    body = {"path": urls.HOME, "once": True}
    origin = origin_of(running_app)

    assert request(running_app, "POST", path, {"Origin": origin}, body).status == 403
    assert request(running_app, "POST", path, {"Cookie": cookie}, body).status == 403
    assert request(running_app, "POST", path, {"Cookie": cookie, "Origin": "http://evil.test"}, body).status == 403
    assert request(running_app, "POST", path, {"Cookie": cookie, "Origin": origin}, body).status == 200


def test_a_click_on_a_task_another_tab_changed_says_so(running_app, runner, project_folder):
    cookie = log_in(running_app, project_folder)
    task = new_task(running_app, "Fix it", [])

    assert send_action(running_app, cookie, task_pages.STOP_ACTION, {"task": task.id}).status == 200
    assert send_action(running_app, cookie, task_pages.STOP_ACTION, {"task": task.id}).status == 409
