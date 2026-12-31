"""The server's promises: only the user's own browser and `wfm` command can use the app."""

from __future__ import annotations

import pytest

from conftest import log_in, open_link, path_of, request

from wfm.core import shell
from wfm.core.server import API_ACTION_PATH, COMMAND_KEY_HEADER, COMMAND_PING_PATH


def origin_of(app) -> str:
    return f"http://127.0.0.1:{app.server.server_port}"


def test_a_page_needs_the_login_cookie(running_app, project_folder):
    open_link(running_app, project_folder)
    project = running_app.projects.all()[0]

    answer = request(running_app, "GET", shell.project_url(project))

    assert answer.status == 401
    assert "Open wfm from a terminal" in answer.text
    assert str(project_folder) not in answer.text


def test_the_login_link_works_once_and_opens_the_project(running_app, project_folder):
    link = path_of(open_link(running_app, project_folder))

    first = request(running_app, "GET", link)
    second = request(running_app, "GET", link)

    project = running_app.projects.all()[0]
    assert first.status == 303
    assert first.headers["Location"] == shell.project_url(project)
    assert "HttpOnly" in first.headers["Set-Cookie"]
    assert "SameSite=Strict" in first.headers["Set-Cookie"]
    assert second.status == 403
    assert "Set-Cookie" not in second.headers


@pytest.mark.parametrize("foreign_cookies", ['theme={"dark":true}', "greeting=hello world", "broken; =; x"])
def test_cookies_of_other_local_apps_dont_hide_the_login(running_app, project_folder, foreign_cookies):
    """Cookies ignore ports, so the browser sends the cookies of every app on 127.0.0.1 with ours."""
    cookie = log_in(running_app, project_folder)
    project = running_app.projects.all()[0]

    answer = request(running_app, "GET", shell.project_url(project), {"Cookie": f"{foreign_cookies}; {cookie}"})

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
    project = running_app.projects.all()[0]

    answer = request(running_app, "GET", shell.project_url(project), {"Cookie": cookie, "Host": "evil.test:7300"})

    assert answer.status == 403


def test_command_calls_need_the_key_and_no_browser_origin(running_app):
    key = {COMMAND_KEY_HEADER: running_app.command_key}

    assert request(running_app, "GET", COMMAND_PING_PATH, key).status == 200
    assert request(running_app, "GET", COMMAND_PING_PATH, {COMMAND_KEY_HEADER: "wrong"}).status == 403
    from_a_page = dict(key, Origin=origin_of(running_app))
    assert request(running_app, "GET", COMMAND_PING_PATH, from_a_page).status == 403


def test_static_files_stay_inside_their_folders(running_app):
    assert request(running_app, "GET", "/static/core/wfm.js").status == 200
    assert request(running_app, "GET", "/static/builtin/theme/colors.css").status == 200
    for escape in ("/static/builtin/../../../core/app.py", "/static/builtin/%2e%2e/%2e%2e/%2e%2e/core/app.py",
                   "/static/core/..%5capp.py"):
        assert request(running_app, "GET", escape).status == 404, escape
