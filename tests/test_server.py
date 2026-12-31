"""The server's promises: only the user's own browser and `wfm` command can use the app, and a folder becomes a
project only when the user trusts it."""

from __future__ import annotations

import socket

import pytest

from conftest import log_in, open_link, origin_of, path_of, request, send_action

from wfm.core import paths, routes, setup, urls
from wfm.core.app import App
from wfm.core.projects import ProjectList, project_id
from wfm.core.server import API_ACTION_PATH, COMMAND_KEY_HEADER, COMMAND_PING_PATH


def test_a_page_needs_the_login_cookie(running_app, project_folder):
    answer = request(running_app, "GET", urls.HOME)

    assert answer.status == 401
    assert "Open wfm from a terminal" in answer.text


def test_the_login_link_works_once_and_asks_to_trust_a_new_folder(running_app, project_folder):
    link = path_of(open_link(running_app, project_folder))

    first = request(running_app, "GET", link)
    second = request(running_app, "GET", link)

    assert first.status == 303
    assert first.headers["Location"] == urls.setup(project_id(project_folder.resolve()), setup.TRUST_PAGE)
    assert "HttpOnly" in first.headers["Set-Cookie"]
    assert "SameSite=Strict" in first.headers["Set-Cookie"]
    assert second.status == 403
    assert "Set-Cookie" not in second.headers


def test_a_folder_becomes_a_project_only_after_trust(running_app, project_folder):
    cookie = log_in(running_app, project_folder)
    folder_id = project_id(project_folder.resolve())

    assert running_app.projects.all() == []
    assert not paths.projects_file().exists()
    refused = send_action(running_app, cookie, "wfm.settings.set", {"key": "ai", "value": "codex", "project": folder_id})
    assert refused.status == 404
    assert not paths.local_settings_file(folder_id).exists()

    trusted = send_action(running_app, cookie, setup.TRUST_ACTION, {"project": folder_id})

    assert trusted.status == 200, trusted.text
    assert [project.id for project in running_app.projects.all()] == [folder_id]
    assert [project.id for project in ProjectList().all()] == [folder_id]


def test_not_now_adds_nothing(running_app, project_folder):
    cookie = log_in(running_app, project_folder)

    answer = send_action(running_app, cookie, setup.NOT_NOW_ACTION, {"project": project_id(project_folder.resolve())})

    assert answer.status == 200
    assert running_app.projects.all() == []
    assert send_action(running_app, cookie, setup.TRUST_ACTION, {"project": project_id(project_folder.resolve())}).status == 404


@pytest.mark.parametrize("foreign_cookies", ['theme={"dark":true}', "greeting=hello world", "broken; =; x"])
def test_cookies_of_other_local_apps_dont_hide_the_login(running_app, project_folder, foreign_cookies):
    """Cookies ignore ports, so the browser sends the cookies of every app on 127.0.0.1 with ours."""
    cookie = log_in(running_app, project_folder)

    answer = request(running_app, "GET", urls.HOME, {"Cookie": f"{foreign_cookies}; {cookie}"})

    assert answer.status == 200


def test_an_action_needs_the_cookie_and_this_origin(running_app, project_folder):
    cookie = log_in(running_app, project_folder)
    body = {"name": "wfm.unknown"}
    no_cookie = request(running_app, "POST", API_ACTION_PATH, {"Origin": origin_of(running_app)}, body)
    no_origin = request(running_app, "POST", API_ACTION_PATH, {"Cookie": cookie}, body)
    other_origin = request(running_app, "POST", API_ACTION_PATH, {"Cookie": cookie, "Origin": "http://evil.test"}, body)
    allowed = request(running_app, "POST", API_ACTION_PATH, {"Cookie": cookie, "Origin": origin_of(running_app)}, body)

    unknown_action = allowed

    assert [no_cookie.status, no_origin.status, other_origin.status] == [403, 403, 403]
    assert unknown_action.status == 404


def test_a_request_for_another_host_name_is_refused(running_app, project_folder):
    """A web page that points its own host name at 127.0.0.1 still names its own host."""
    cookie = log_in(running_app, project_folder)

    answer = request(running_app, "GET", urls.HOME, {"Cookie": cookie, "Host": "evil.test:7300"})

    assert answer.status == 403


def test_command_calls_need_the_key_and_no_browser_origin(running_app):
    key = {COMMAND_KEY_HEADER: running_app.command_key}

    assert request(running_app, "GET", COMMAND_PING_PATH, key).status == 200
    assert request(running_app, "GET", COMMAND_PING_PATH, {COMMAND_KEY_HEADER: "wrong"}).status == 403
    from_a_page = dict(key, Origin=origin_of(running_app))
    assert request(running_app, "GET", COMMAND_PING_PATH, from_a_page).status == 403


def test_settings_a_page_may_not_change_are_refused(running_app, project_folder):
    cookie = log_in(running_app, project_folder)

    for data in ({"key": "port", "value": 7301}, {"key": "_about", "value": "x"}, {"key": "theme", "value": "purple"}):
        assert send_action(running_app, cookie, "wfm.settings.set", data).status == 400, data
    assert not paths.user_settings_file().exists()


def test_a_page_that_fails_is_still_a_page(running_app, project_folder, monkeypatch):
    def fail(*arguments):
        raise RuntimeError("broken")

    cookie = log_in(running_app, project_folder)
    monkeypatch.setattr(routes, "home_page", fail)

    answer = request(running_app, "GET", urls.HOME, {"Cookie": cookie})

    assert answer.status == 500
    assert answer.headers["Content-Type"].startswith("text/html")


@pytest.mark.parametrize("page", ["0", "6", "\u00b2", "9" * 5000])
def test_a_setup_page_that_doesnt_exist_is_not_found(app, project_folder, page):
    proposed, _ = app.projects.find_folder(str(project_folder))
    app.projects.trust(proposed.id)

    assert routes.page(app, f"{urls.SETUP_PREFIX}{proposed.id}/{page}").status == 404


def test_static_files_stay_inside_their_folders(running_app):
    assert request(running_app, "GET", "/static/core/wfm.js").status == 200
    assert request(running_app, "GET", "/static/builtin/theme/colors.css").status == 200
    for escape in ("/static/builtin/../../../core/app.py", "/static/builtin/%2e%2e/%2e%2e/%2e%2e/core/app.py",
                   "/static/core/..%5capp.py"):
        assert request(running_app, "GET", escape).status == 404, escape


def test_the_app_starts_without_asking_for_the_computers_name(app_home, no_programs, monkeypatch):
    """On macOS that lookup takes about 30 seconds, so wfm didn't start in time."""
    asked = []
    monkeypatch.setattr(socket, "getfqdn", lambda name="": asked.append(name) or name)

    App(port=0).server.server_close()

    assert not asked
