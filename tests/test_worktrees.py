"""Worktrees and the changes of a chat, with real git: nothing the user has is lost or removed without their word."""

from __future__ import annotations

import stat
import subprocess
import sys
from dataclasses import replace

import pytest

from wfm.connectors.ai.claude import adapter as claude
from wfm.connectors.ai.codex import adapter as codex
from wfm.core import changes, changes_page, chat_controls, controls, home, processes, suggestions, task_pages, tasks, worktrees
from wfm.core.agents import AgentRunner
from wfm.core.ai_infos import AiInfos
from wfm.core.api import ApiError
from wfm.core.app import App
from wfm.core.chat_log import ChatLogs
from wfm.core.config import Config
from wfm.core.connectors import AIS
from wfm.core.projects import Project
from wfm.core.worktrees import Unsaved, WorktreeError

from test_agents import FAKE_AI, wait_for, wait_until

pytestmark = pytest.mark.slow
IDENTITY = ("-c", "user.name=Test", "-c", "user.email=test@example.com")


def git(folder, *arguments):
    done = subprocess.run(["git", *IDENTITY, *arguments], cwd=folder, capture_output=True, text=True, encoding="utf-8")
    assert done.returncode == 0, done.stderr

    return done.stdout


def new_repository(folder):
    folder.mkdir(exist_ok=True)
    git(folder, "init", "--initial-branch=main")
    (folder / "old.txt").write_text("one\ntwo\n", encoding="utf-8")
    git(folder, "add", ".")
    git(folder, "commit", "-m", "First")

    return folder


def fake_claude_worktree(name):
    return [sys.executable, FAKE_AI, "claude", "--worktree", name]


def move_away(folder):
    """Waits for programs that have just ended: Windows holds their folder a moment longer."""
    wait_until(lambda: not folder.exists() or _could_rename(folder))


def _could_rename(folder):
    try:
        folder.rename(folder.with_name(folder.name + "-moved"))
    except PermissionError:
        return False

    return True


def branches(folder):
    return git(folder, "branch", "--format=%(refname:short)").split()


@pytest.fixture
def repository(project_folder):
    return new_repository(project_folder)


@pytest.fixture
def app(app_home, monkeypatch):
    monkeypatch.setattr(claude, "CHAT_COMMAND", [sys.executable, FAKE_AI, "claude"])
    monkeypatch.setattr(codex, "COMMAND", [sys.executable, FAKE_AI, "codex"])
    chats, infos = ChatLogs(), AiInfos()
    app = App(0, AgentRunner(Config(), chats, infos), chats, infos)
    yield app
    app.tasks.interrupt_all()
    app.server.server_close()


@pytest.fixture(params=["claude", "codex"])
def start(request, app, repository):
    """Starts a chat like Home does and waits for the answer."""
    def start_chat(text, place="worktree", ai=request.param):
        app.config.set_user(f"{ai}.on", True)
        project, is_trusted = app.projects.find_folder(str(repository))
        if not is_trusted:
            app.projects.trust(project.id)
        home.start_task(app, {"text": text, "projects": project.id, "ai": ai, "place": place})

        return wait_for(app.tasks, app.tasks.all()[0], tasks.ANSWERED)

    return start_chat


only_claude = pytest.mark.parametrize("start", ["claude"], indirect=True)


def close(app, task, **data):
    return task_pages.close_task(app, {"task": task.id, **data})


def panel(app, task, **data):
    app.changes.now(app.tasks.find(task.id))

    return changes_page.panel(app, {"task": task.id, "opened": [], "whole": [], **data})["panel"]


def losses(app, task):
    buttons = panel(app, task, closing=True)["foot"]["buttons"]["buttons"]

    return next(button["send"]["loses"] for button in buttons if "loses" in button["send"])


def test_a_chat_works_in_its_worktree_and_the_project_stays_as_it_is(app, start, repository):
    task = start("write")
    worktree, = task.worktrees

    assert (worktree.folder / "made.txt").is_file() and not (repository / "made.txt").exists()
    assert worktree.folder != repository and worktree.name == task.worktree_name
    assert tasks.Tasks(app.events).find(task.id).worktrees == task.worktrees


def test_a_second_project_gets_its_own_worktree_and_both_are_listed(app, start, repository, tmp_path):
    task = start("hello")
    other = app.projects.trust(app.projects.find_folder(str(new_repository(tmp_path / "Tools")))[0].id)
    chat_controls.set_project(app, {"task": task.id, "project": other.id, "on": True, "ends": []})
    app.tasks.say(task.id, "state")
    task = wait_for(app.tasks, task, tasks.ANSWERED)

    folders = [worktree.folder for worktree in task.worktrees]
    assert len(folders) == 2
    assert task.step.text.endswith("folders=" + ",".join(folder.name for folder in folders))
    assert [section["title"] for section in panel(app, task)["sections"]] == ["MyGame", "Tools"]


def test_closing_shows_the_changes_first_and_removes_only_what_the_page_named(app, start, repository):
    task = start("write")
    folder = task.worktrees[0].folder
    assert close(app, task)["go"].endswith("#closing")
    named = losses(app, task)

    (folder / "late.txt").write_text("late", encoding="utf-8")
    with pytest.raises(ApiError):
        close(app, task, worktrees="remove", loses=named)
    assert (folder / "late.txt").is_file() and not app.tasks.find(task.id).is_closed

    close(app, task, worktrees="remove", loses=losses(app, task))
    assert app.tasks.find(task.id).is_closed and not folder.exists()
    assert branches(repository) == ["main"]
    assert (repository / "old.txt").is_file()


def test_a_worktree_nobody_changed_goes_by_itself_and_comes_back_with_the_next_message(app, start, repository):
    task = start("hello")
    folder = task.worktrees[0].folder
    close(app, task)
    assert app.tasks.find(task.id).is_closed and not folder.exists()

    app.tasks.say(task.id, "write")
    task = wait_for(app.tasks, task, tasks.ANSWERED)
    assert task.worktrees[0].folder == folder and (folder / "made.txt").is_file()


def test_a_kept_worktree_stays_when_the_chat_is_deleted_and_an_open_chat_takes_its_own_along(app, start):
    kept, gone = start("write"), start("write")
    close(app, kept, worktrees="keep")

    task_pages.delete_closed_tasks(app, {})
    task_pages.delete_task(app, {"task": gone.id})

    assert app.tasks.all() == []
    assert (kept.worktrees[0].folder / "made.txt").is_file()
    assert not gone.worktrees[0].folder.exists()


def test_a_chat_that_only_answered_closes_at_once_in_a_folder_with_changes(app, start, repository):
    (repository / "mine.txt").write_text("mine", encoding="utf-8")
    task = start("hello", place="")
    assert "go" not in close(app, task)

    task = start("write", place="")
    assert close(app, task)["go"].endswith("#closing")
    close(app, task, looked=True)
    assert app.tasks.find(task.id).is_closed and (repository / "made.txt").is_file()


@only_claude
def test_a_worktree_the_user_has_is_never_removed_when_the_ai_goes_into_it(app, start, repository):
    """The user makes it while the chat is open, and the AI opens it by its name, as if it were new."""
    task = start("hello", place="")
    folder = repository / ".claude" / "worktrees" / "mine"
    git(repository, "worktree", "add", "-b", "worktree-mine", str(folder))

    app.tasks.say(task.id, "enter-worktree mine")
    wait_until(lambda: app.tasks.find(task.id).worktrees)
    task = app.tasks.find(task.id)
    assert task.folder_of(task.projects[0]) == folder and not task.own_worktrees

    task_pages.delete_task(app, {"task": task.id})
    assert folder.is_dir() and "worktree-mine" in branches(repository)


@only_claude
def test_the_chat_follows_the_ai_into_a_worktree_and_back(app, start, repository):
    task = start("enter-worktree new", place="")
    project = task.projects[0]
    assert task.folder_of(project) == repository / ".claude" / "worktrees" / "new" and task.own_worktrees

    app.tasks.say(task.id, "exit-worktree keep")
    task = wait_for(app.tasks, task, tasks.ANSWERED)
    assert task.folder_of(project) == repository
    assert [worktree.is_left for worktree in task.worktrees] == [True]


def test_a_name_that_is_taken_is_never_taken_over(repository):
    mine = repository / ".claude" / "worktrees" / "fix"
    git(repository, "worktree", "add", "-b", "worktree-fix", str(mine))
    made = worktrees.make_with_program("game", repository, "fix", fake_claude_worktree, {}, ())

    assert made.folder != mine and made.name == "fix-2"


@pytest.fixture
def worktree(app_home, repository):
    return worktrees.make_with_git("game", repository, "fix-3f2a")


def test_only_work_that_is_nowhere_else_counts_as_lost(repository, worktree):
    assert not worktrees.unsaved_of(worktree)
    (worktree.folder / "new.txt").write_text("new", encoding="utf-8")
    assert worktrees.unsaved_of(worktree) == Unsaved(1, 0)

    git(worktree.folder, "add", ".")
    git(worktree.folder, "commit", "-m", "Work")
    assert worktrees.unsaved_of(worktree) == Unsaved(0, 1)
    git(repository, "merge", git(worktree.folder, "rev-parse", "HEAD").strip())
    assert not worktrees.unsaved_of(worktree)


def test_the_projects_own_folder_or_a_strange_one_is_never_removed(repository, worktree, tmp_path):
    strange = new_repository(tmp_path / "Strange")
    for folder in (repository, strange):
        with pytest.raises(WorktreeError):
            worktrees.remove(worktrees.Worktree("game", repository, "x", folder, "main"))
        assert (folder / "old.txt").is_file()


def test_a_branch_stays_when_its_folder_is_gone_or_it_is_used_elsewhere(app_home, repository):
    """Only a folder wfm looked into says what is lost with its branch."""
    for is_used in (False, True):
        made = worktrees.make_with_program("game", repository, f"work-{is_used}", fake_claude_worktree, {}, ())
        git(made.folder, "commit", "--allow-empty", "-m", "Work")
        if is_used:
            git(made.folder, "checkout", "--detach")
            git(repository, "checkout", made.branch)
        else:
            git(repository, "worktree", "remove", "--force", "--force", str(made.folder))
        worktrees.remove(made)
        assert not made.folder.exists() and made.branch in branches(repository)


def test_a_worktree_with_another_one_inside_is_never_removed(repository, worktree):
    (worktree.folder / ".gitignore").write_text("inner/\n", encoding="utf-8")
    inner = worktree.folder / "inner"
    git(worktree.folder, "worktree", "add", "--detach", str(inner))
    with pytest.raises(WorktreeError, match="inside"):
        worktrees.remove(worktree)
    assert (inner / "old.txt").is_file()


def test_commits_stay_when_the_folder_of_a_worktree_without_a_branch_is_gone(repository, worktree):
    git(worktree.folder, "commit", "--allow-empty", "-m", "Work")
    commit = git(worktree.folder, "rev-parse", "HEAD").strip()
    move_away(worktree.folder)

    worktrees.remove(worktree)
    assert commit in git(repository, "worktree", "list", "--porcelain")
    assert worktrees.make_with_git("game", repository, "fix-3f2a").folder != worktree.folder


def test_a_removal_that_was_cut_off_can_be_finished(app_home, repository):
    """Without its .git file, git would answer for the project around it."""
    made = worktrees.make_with_program("game", repository, "half", fake_claude_worktree, {}, ())
    (made.folder / ".git").unlink()
    (made.folder / "old.txt").chmod(stat.S_IREAD)
    assert not made.is_usable
    with pytest.raises(WorktreeError):
        worktrees.unsaved_of(made)

    worktrees.remove(made)
    assert not made.folder.exists() and git(repository, "worktree", "list").count("\n") == 1


def test_a_chat_whose_project_is_gone_can_be_closed_and_deleted(app, start, repository):
    closed, deleted = start("write"), start("write")
    app.tasks.interrupt_all()
    wait_until(lambda: not app.tasks.find(deleted.id).is_active)
    for folder in (repository, *(worktree.folder for task in (closed, deleted) for worktree in task.worktrees)):
        if folder.exists():
            move_away(folder)

    close(app, closed)
    task_pages.delete_task(app, {"task": deleted.id})
    assert [task.is_closed for task in app.tasks.all()] == [True]


def test_a_worktree_finished_while_the_others_are_removed_is_not_kept(app, start):
    task = start("write")
    late = replace(task.worktrees[0], folder=task.worktrees[0].folder.with_name("late"))
    answers = []
    app.tasks.remove_worktrees(task.id, lambda worktree: answers.append(app.tasks.keep_worktree(task.id, late)))

    assert answers == [False] and not app.tasks.find(task.id).worktrees


def test_a_worktree_that_was_cut_off_is_cleaned_up(app_home, repository, monkeypatch):
    def cut_off(*arguments, **options):
        result = run(*arguments, **options)
        return processes.Result(processes.TIMED_OUT, "", "") if {"add", "--worktree"} & set(arguments[0]) else result

    run = processes.run
    monkeypatch.setattr(processes, "run", cut_off)
    for make in (lambda: worktrees.make_with_git("game", repository, "fix-3f2a"),
                 lambda: worktrees.make_with_program("game", repository, "fix", fake_claude_worktree, {}, ())):
        with pytest.raises(WorktreeError, match="too long"):
            make()
    assert git(repository, "worktree", "list").count("\n") == 1 and branches(repository) == ["main"]


def test_two_projects_in_one_repository_show_each_change_once(repository):
    for name in ("a", "b"):
        (repository / name).mkdir()
    (repository / "a" / "new.txt").write_text("new", encoding="utf-8")
    projects = tuple(Project(name, name, repository / name) for name in ("a", "b"))
    task = tasks.Task("t", "T", projects, (tasks.Step("chat", "", tasks.ANSWERED),), "", "", "", tasks.AiChoice("claude"))

    assert [file.path for place in changes.read(task) for file in place.files] == ["a/new.txt"]


@pytest.mark.skipif(sys.platform != "win32", reason="Only Windows holds open files")
def test_a_worktree_in_use_stays_whole(worktree):
    with open(worktree.folder / "old.txt", encoding="utf-8"):
        with pytest.raises(worktrees.FolderInUse):
            worktrees.remove(worktree)
        assert (worktree.folder / ".git").exists()
    worktrees.remove(worktree)
    assert not worktree.folder.exists()


def test_ignored_files_come_along_only_when_the_project_asks(app_home, repository):
    (repository / ".gitignore").write_text("*.local\n", encoding="utf-8")
    for name in ("a.local", "b.local", "not-ignored.txt"):
        (repository / name).write_text(name, encoding="utf-8")
    (repository / ".worktreeinclude").write_text("a.local\nnot-ignored.txt\n", encoding="utf-8")

    folder = worktrees.make_with_git("game", repository, "fix-3f2a").folder

    assert [name for name in ("a.local", "b.local", "not-ignored.txt") if (folder / name).exists()] == ["a.local"]


def test_every_kind_of_change_is_listed_and_can_be_shown(repository, worktree):
    folder = worktree.folder
    git(folder, "mv", "old.txt", "moved.txt")
    git(folder, "commit", "-m", "Move")
    (folder / "moved.txt").write_text("one\ntwo\nthree\n", encoding="utf-8")
    (folder / "nový [1].txt").write_text("-- a\n", encoding="utf-8")
    (folder / "picture.bin").write_bytes(b"\0\1")
    task = tasks.Task("t", "T", (Project("game", "MyGame", repository),), (tasks.Step("chat", "", tasks.ANSWERED),), "", "", "",
                      tasks.AiChoice("claude"), worktrees=(worktree,))

    place, = changes.read(task)
    found = {file.path: (file.added, file.removed, file.old_path) for file in place.files}
    assert found == {"moved.txt": (1, 0, "old.txt"), "nový [1].txt": (1, 0, None), "picture.bin": (None, None, None)}
    shown = {file.path: changes.diff_of(place, file) for file in place.files}
    assert "+three" in shown["moved.txt"] and "+-- a" in shown["nový [1].txt"] and shown["picture.bin"] is None


def test_a_repository_without_a_commit_shows_its_files_but_gets_no_worktree(app, start, repository):
    git(repository, "update-ref", "-d", "HEAD")
    with pytest.raises(ApiError):
        start("hello")
    task = start("write", place="")

    assert [row["name"] for row in panel(app, task)["sections"][0]["files"]["files"]] == ["made.txt", "old.txt"]


def test_diff_opens_the_panel_for_every_ai_and_never_reaches_it(app, start):
    task = start("hello", place="")
    assert task_pages.say(app, {"task": task.id, "text": "/diff"})["go"].endswith("#changes")
    offered = suggestions.suggestions(app, {"kind": "commands", "query": "dif", "task": task.id})
    assert [item["insert"] for item in offered["items"]] == ["/diff"]


def test_every_ai_that_makes_worktrees_says_where_they_start():
    for ai, connector in AIS.items():
        if connector.make_worktree:
            assert controls.place_menu(ai)["items"][1]["detail"]


def test_a_failed_worktree_is_said_and_trying_again_makes_it(app, start, repository, monkeypatch):
    def fail(*arguments, **options):
        raise WorktreeError("the disk is full")

    with monkeypatch.context() as broken:
        broken.setattr(worktrees, "_listed", fail)
        broken.setattr(worktrees, "_inside", fail)
        with pytest.raises(AssertionError):
            start("write")
    task = app.tasks.all()[0]
    assert (task.step.reason, task.step.details) == ("noWorktree", "the disk is full")

    app.tasks.resume(task.id)
    assert wait_for(app.tasks, task, tasks.ANSWERED).worktrees
