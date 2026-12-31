"""Setup's rules: what Continue needs, and which layer the answers are saved in."""

from __future__ import annotations

import pytest

from wfm.core import git, health, paths, processes, setup
from wfm.core.api import ApiError


def add_project(app, folder):
    folder.mkdir(exist_ok=True)
    proposed, _ = app.projects.find_folder(str(folder))

    return app.projects.trust(proposed.id)


def test_the_first_projects_ai_is_for_all_projects_and_a_later_ones_only_for_itself(app, tmp_path):
    first = add_project(app, tmp_path / "First")
    setup.go_on(app, {"project": first.id, "page": setup.AI_PAGE, "picked": "codex"})
    second = add_project(app, tmp_path / "Second")
    setup.go_on(app, {"project": second.id, "page": setup.AI_PAGE, "picked": "claude"})

    assert app.config.user_value("ai") == "codex"
    assert app.config.value("ai", first.id) == "codex"
    assert app.config.value("ai", second.id) == "claude"


def test_a_broken_settings_file_gets_a_clear_answer(app, project_folder):
    project = add_project(app, project_folder)
    paths.user_settings_file().parent.mkdir(parents=True, exist_ok=True)
    paths.user_settings_file().write_text("{ broken", encoding="utf-8")

    with pytest.raises(ApiError, match="settings.json can't be read"):
        setup.go_on(app, {"project": project.id, "page": setup.AI_PAGE, "picked": "claude"})


@pytest.mark.parametrize("answer, problem", [
    (None, git.NOT_INSTALLED),
    (processes.Result(128, "", "fatal: not a git repository (or any of the parent directories): .git"), git.NOT_REPOSITORY),
    (processes.Result(128, "", "fatal: detected dubious ownership in repository"), git.FAILED),
    (processes.Result(0, ".git", ""), None),
])
def test_a_new_repository_is_offered_only_when_there_is_none(app, project_folder, monkeypatch, answer, problem):
    project = add_project(app, project_folder)
    monkeypatch.setattr(processes, "run", lambda *arguments, **options: answer)

    assert git.repository_problem(project_folder) == problem
    page = repr(setup.host_page(app, project))
    assert ("wfm.projects.createRepository" in page) == (problem == git.NOT_REPOSITORY)


def test_setup_goes_on_only_when_git_and_the_ai_work(app, project_folder, monkeypatch):
    project = add_project(app, project_folder)
    page = {"project": project.id, "page": setup.HEALTH_PAGE}

    monkeypatch.setattr(health, "check_ai", lambda ai: health.Check(ai, health.ERROR, "health.ai.notLoggedIn"))
    with pytest.raises(ApiError):
        setup.go_on(app, page)

    monkeypatch.setattr(health, "check_ai", lambda ai: health.Check(ai, health.OK, "health.ai.ok"))
    app.health.recheck(project)
    assert setup.go_on(app, page)["go"].endswith(str(setup.LOOK_PAGE))
