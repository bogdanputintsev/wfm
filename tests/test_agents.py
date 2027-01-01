"""The AI connectors, both with a fake AI that speaks the real protocol: what a task gets out of each of them."""

from __future__ import annotations

import ctypes
import os
import sys
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import pytest

from wfm.connectors.ai.claude import adapter as claude
from wfm.connectors.ai.codex import adapter as codex
from wfm.core import agents, ai, diffs, tasks
from wfm.core.agents import AgentRunner
from wfm.core.ai import Answer, ChatOptions
from wfm.core.ai_infos import AiInfos
from wfm.core.chat_log import ChatLogs, EventLog
from wfm.core.config import Config
from wfm.core.events import Events
from wfm.core.process_tree import groups_below
from wfm.core.projects import Project
from wfm.core.tasks import AiChoice, Tasks

FAKE_AI = str(Path(__file__).with_name("fake_ai.py"))
WAIT_SECONDS = 40
SETTLE_SECONDS = 0.5
POLL_SECONDS = 0.02
STILL_ACTIVE = 259
QUERY_LIMITED_INFORMATION = 0x1000


@pytest.fixture(params=["claude", "codex"])
def ai_name(request, app_home, monkeypatch):
    monkeypatch.setattr(claude, "CHAT_COMMAND", [sys.executable, FAKE_AI, "claude"])
    monkeypatch.setattr(codex, "COMMAND", [sys.executable, FAKE_AI, "codex"])
    monkeypatch.setattr(agents, "SUBAGENT_RESULT_WAIT_SECONDS", 0.2)
    monkeypatch.setattr(agents, "NEXT_TURN_WAIT_SECONDS", 0.2)
    monkeypatch.setattr(agents, "STOP_WAIT_SECONDS", 1)

    return request.param


@pytest.fixture
def chats():
    return ChatLogs()


@pytest.fixture
def all_tasks(ai_name, chats):
    all_tasks = Tasks(Events(), AgentRunner(Config(), chats, AiInfos()))
    yield all_tasks
    all_tasks.interrupt_all()


@pytest.fixture
def ask(all_tasks, ai_name, project_folder):
    """Starts a task with a message, like Start on Home."""
    project = Project("game", "MyGame", project_folder)

    return lambda message: all_tasks.create(message, [project], AiChoice(ai_name), message)


def wait_until(condition):
    deadline = time.monotonic() + WAIT_SECONDS
    while time.monotonic() < deadline:
        if condition():
            return
        time.sleep(POLL_SECONDS)
    raise AssertionError("It didn't happen in time")


def wait_for(all_tasks, task, state):
    wait_until(lambda: all_tasks.find(task.id).state == state or not all_tasks.find(task.id).is_active)
    found = all_tasks.find(task.id)
    assert found.state == state, found.step

    return found


def is_running(process_id: int) -> bool:
    if sys.platform != "win32":
        try:
            os.kill(process_id, 0)
        except ProcessLookupError:
            return False
        return True

    kernel = ctypes.WinDLL("kernel32")
    kernel.OpenProcess.restype = ctypes.c_void_p
    handle = kernel.OpenProcess(QUERY_LIMITED_INFORMATION, False, process_id)
    if not handle:
        return False
    exit_code = ctypes.c_ulong()
    kernel.GetExitCodeProcess(ctypes.c_void_p(handle), ctypes.byref(exit_code))
    kernel.CloseHandle(ctypes.c_void_p(handle))

    return exit_code.value == STILL_ACTIVE


def test_a_task_gets_its_answer_and_keeps_what_happened(all_tasks, ask, ai_name):
    task = wait_for(all_tasks, ask("hello"), tasks.ANSWERED)

    assert task.step.text == "Done: hello"
    assert task.step.conversation == f"{ai_name}-chat"
    kinds = [event["kind"] for event in EventLog(task.id).all()]
    assert kinds[0] == "message" and "text" in kinds and kinds[-2:] == ["turnEnded", "answered"]


@pytest.mark.parametrize("choice", [ai.ALLOW, ai.ALLOW_ALWAYS, ai.DENY])
def test_the_ai_gets_exactly_the_answer_the_user_gave(all_tasks, ask, choice):
    task = wait_for(all_tasks, ask("ask"), tasks.ASKS)
    question = all_tasks.question(task.id)

    assert question.detail == "npm test"
    assert choice in [offered.id for offered in question.choices]
    assert not all_tasks.answer(task.id, "another question", Answer(choice))
    assert all_tasks.answer(task.id, question.id, Answer(choice))

    assert wait_for(all_tasks, task, tasks.ANSWERED).step.text == f"The user said {choice}"
    assert all_tasks.question(task.id) is None


def test_the_ais_own_question_gets_the_picked_option(all_tasks, ask):
    task = wait_for(all_tasks, ask("questions"), tasks.ASKS)
    question = all_tasks.question(task.id)
    asked = question.questions[0]

    assert [label for label, _ in asked.options] == ["Red", "Blue"]
    all_tasks.answer(task.id, question.id, Answer(answers={asked.id: ["Blue"]}))

    assert wait_for(all_tasks, task, tasks.ANSWERED).step.text == "The user picked Blue"


@pytest.mark.parametrize("ai_name", ["codex"], indirect=True)
def test_questions_on_codexs_last_message_are_answered_by_the_next_one(all_tasks, ask):
    task = wait_for(all_tasks, ask("message-questions"), tasks.ASKS)

    all_tasks.answer(task.id, all_tasks.question(task.id).id, Answer(answers={"Which color?": ["Blue"]}))

    assert wait_for(all_tasks, task, tasks.ANSWERED).step.text == "Done: Which color?: Blue"


@pytest.mark.slow
def test_stop_ends_everything_the_ai_started_and_continue_goes_on(all_tasks, ask, project_folder, monkeypatch):
    task = ask("hang")
    pid_file = project_folder / "child.pid"
    wait_until(pid_file.is_file)
    wait_until(lambda: any(event["kind"] == "toolStarted" for event in EventLog(task.id).all()))
    children = [int(child) for child in pid_file.read_text(encoding="utf-8").split()]
    assert all(is_running(child) for child in children)

    all_tasks.stop(task.id)

    wait_until(lambda: not any(is_running(child) for child in children))
    all_tasks.resume(task.id)
    assert "sleep forever" in wait_for(all_tasks, task, tasks.ANSWERED).step.text


def test_a_used_up_plan_pauses_the_task_until_the_reset_and_then_goes_on(all_tasks, ask, monkeypatch):
    task = wait_for(all_tasks, ask("limit"), tasks.PAUSED)
    assert task.step.reason == ai.LIMIT
    all_tasks.continue_due()
    assert all_tasks.find(task.id).state == tasks.PAUSED

    monkeypatch.setattr(tasks.time, "time", lambda: task.step.resumes_at + tasks.LIMIT_MARGIN_SECONDS)
    all_tasks.continue_due()

    assert all_tasks.find(task.id).changed_at != task.changed_at


def test_a_lost_login_pauses_the_task_until_the_user_acts(all_tasks, ask):
    task = wait_for(all_tasks, ask("login"), tasks.PAUSED)

    assert (task.step.reason, task.step.resumes_at) == (ai.LOGIN, None)


def test_an_ai_that_dies_fails_the_task_with_what_it_printed(all_tasks, ask):
    assert "something broke" in wait_for(all_tasks, ask("crash"), tasks.FAILED).step.details


def test_an_ai_that_isnt_installed_is_said_plainly(all_tasks, ask, monkeypatch):
    monkeypatch.setattr(claude, "CHAT_COMMAND", ["wfm-no-such-program"])
    monkeypatch.setattr(codex, "COMMAND", ["wfm-no-such-program"])

    assert wait_for(all_tasks, ask("hello"), tasks.FAILED).step.reason == ai.NOT_INSTALLED


def test_stop_works_when_the_ai_never_reads(all_tasks, ask, monkeypatch):
    deaf = [sys.executable, "-c", "import time; time.sleep(600)"]
    monkeypatch.setattr(claude, "CHAT_COMMAND", deaf)
    monkeypatch.setattr(codex, "COMMAND", deaf)

    with ThreadPoolExecutor() as pool:
        task = pool.submit(ask, "long " * 100_000).result(WAIT_SECONDS)
        assert pool.submit(all_tasks.stop, task.id).result(WAIT_SECONDS)


def test_an_ai_that_dies_is_noticed_while_its_child_lives_on(all_tasks, ask):
    wait_for(all_tasks, ask("orphan"), tasks.FAILED)


def test_messages_go_to_the_same_program_also_while_it_works(all_tasks, ask):
    task = wait_for(all_tasks, ask("hello"), tasks.ANSWERED)
    run = all_tasks._runs[task.id]

    all_tasks.say(task.id, "wait")
    all_tasks.say(task.id, "be quick")

    assert wait_for(all_tasks, task, tasks.ANSWERED).step.text == "Also: be quick"
    assert all_tasks._runs[task.id] is run


@pytest.mark.parametrize("message", ["wait", "ask"])
def test_stop_ends_only_the_answer(all_tasks, ask, message):
    task = ask(message)
    wait_until(lambda: all_tasks.find(task.id).step.conversation)
    if message == "ask":
        wait_for(all_tasks, task, tasks.ASKS)
    run = all_tasks._runs[task.id]

    all_tasks.stop(task.id)
    wait_for(all_tasks, task, tasks.STOPPED)
    all_tasks.say(task.id, "go on")

    assert wait_for(all_tasks, task, tasks.ANSWERED).step.text == "Done: go on"
    assert all_tasks._runs[task.id] is run


def test_stop_also_ends_the_command_it_ran(all_tasks, chats, ask):
    task = ask("long")
    wait_until(lambda: any(item["kind"] == "command" for item in chats.of(task.id).latest(100)[0]))

    all_tasks.stop(task.id)
    wait_for(all_tasks, task, tasks.STOPPED)
    all_tasks.say(task.id, "go on")
    wait_for(all_tasks, task, tasks.ANSWERED)
    time.sleep(SETTLE_SECONDS)

    command = next(item for item in chats.of(task.id).latest(100)[0] if item["kind"] == "command")
    assert command["state"] == "stopped" and not chats.has_background(task.id)


def test_stop_keeps_what_an_earlier_answer_left_running(all_tasks, chats, ask):
    task = wait_for(all_tasks, ask("background"), tasks.ANSWERED)
    wait_until(lambda: chats.has_background(task.id))
    all_tasks.say(task.id, "long")
    wait_until(lambda: any(item.get("title") == "sleep" for item in chats.of(task.id).latest(100)[0]))

    all_tasks.stop(task.id)
    wait_for(all_tasks, task, tasks.STOPPED)
    all_tasks.say(task.id, "go on")
    wait_for(all_tasks, task, tasks.ANSWERED)
    time.sleep(SETTLE_SECONDS)

    assert [left["title"] for left in chats.of(task.id).background] == ["npm run dev"]


def test_stop_while_wfm_waits_for_one_more_turn_keeps_the_program(all_tasks, ask, monkeypatch):
    monkeypatch.setattr(agents, "NEXT_TURN_WAIT_SECONDS", WAIT_SECONDS)
    task = ask("wait")
    wait_until(lambda: all_tasks.find(task.id).step.conversation)
    run = all_tasks._runs[task.id]
    all_tasks.say(task.id, "be quick")
    wait_until(lambda: any(event["kind"] == "turnEnded" for event in EventLog(task.id).all()))

    all_tasks.stop(task.id)

    assert wait_for(all_tasks, task, tasks.STOPPED) and all_tasks._runs[task.id] is run


def test_stop_ends_a_subagent_that_works_alone_and_keeps_the_program(all_tasks, ask, monkeypatch):
    monkeypatch.setattr(agents, "STOP_WAIT_SECONDS", WAIT_SECONDS)
    task = ask("lone-subagent")
    wait_until(lambda: any(event["kind"] == "turnEnded" for event in EventLog(task.id).all()))
    run = all_tasks._runs[task.id]

    all_tasks.stop(task.id)
    wait_for(all_tasks, task, tasks.STOPPED)
    time.sleep(SETTLE_SECONDS)

    assert wait_for(all_tasks, task, tasks.STOPPED) and all_tasks._runs[task.id] is run


def test_a_message_after_a_failed_start_brings_the_first_one_along(all_tasks, ask):
    task = wait_for(all_tasks, ask("crash"), tasks.FAILED)

    all_tasks.say(task.id, "go on")

    assert wait_for(all_tasks, task, tasks.ANSWERED).step.text == f"Done: {agents.SEVERAL_TEXT}\n\ncrash\n\ngo on"


def unread_texts(events):
    return [message.text for message in agents._work_left(events)[0]]


def test_a_message_sent_during_a_turn_is_read_only_after_a_result_of_the_ai_itself():
    sent = [{"kind": "turnStarted"}, {"kind": "toolStarted", "id": "main"}, {"kind": "message", "text": "Also this"},
            {"kind": "toolStarted", "id": "helper", "subagent": "sub"}, {"kind": "toolEnded", "id": "helper"}, {"kind": "text"}]

    assert unread_texts(sent) == ["Also this"]
    assert unread_texts([*sent, {"kind": "toolEnded", "id": "main"}, {"kind": "text"}]) == []
    assert unread_texts([*sent, {"kind": "turnEnded"}, {"kind": "answered"}]) == []


def test_a_second_message_before_the_first_turn_isnt_read_by_it():
    sent = [{"kind": "message", "text": "One"}, {"kind": "message", "text": "Two"}, {"kind": "turnStarted"}, {"kind": "text"}]

    assert unread_texts(sent) == ["Two"]


def test_a_message_the_user_stopped_comes_back_only_as_context():
    left = agents._work_left([{"kind": "message", "text": "Delete it"}, {"kind": "stopped"}])[0]

    assert agents._said_again(left) == "Delete it"
    said = agents._said_again([*left, agents._Unread("What is this?")])
    assert said == f"{agents.STOPPED_TEXT}\n\nDelete it\n\n{agents.WANTED_TEXT}\n\nWhat is this?"


@pytest.mark.parametrize("ai_name", ["codex"], indirect=True)
def test_stop_ends_the_current_command_after_an_older_one_was_stopped(all_tasks, chats, ask):
    task = wait_for(all_tasks, ask("background"), tasks.ANSWERED)
    wait_until(lambda: chats.has_background(task.id))
    all_tasks.say(task.id, "long")
    wait_until(lambda: any(item.get("title") == "sleep" for item in chats.of(task.id).latest(100)[0]))
    all_tasks.stop_background(task.id, chats.of(task.id).background[0]["id"])
    wait_until(lambda: not chats.has_background(task.id))

    all_tasks.stop(task.id)
    wait_for(all_tasks, task, tasks.STOPPED)
    all_tasks.say(task.id, "go on")
    wait_for(all_tasks, task, tasks.ANSWERED)
    time.sleep(SETTLE_SECONDS)

    assert not chats.has_background(task.id)


def test_an_ai_that_starts_again_by_itself_is_followed(all_tasks, ask):
    task = ask("wake")

    wait_until(lambda: all_tasks.find(task.id).step.text == "Woke up")


def test_what_the_ai_left_running_shows_until_the_user_stops_it(all_tasks, chats, ask):
    task = wait_for(all_tasks, ask("background"), tasks.ANSWERED)
    wait_until(lambda: chats.has_background(task.id))
    left = chats.of(task.id).background[0]
    assert left["title"] == "npm run dev"

    all_tasks.stop_background(task.id, left["id"])

    wait_until(lambda: not chats.has_background(task.id))


def test_closing_a_chat_ends_its_ai_and_a_message_opens_it_again(all_tasks, ask):
    task = wait_for(all_tasks, ask("hello"), tasks.ANSWERED)
    process = all_tasks._runner._agents[task.id]._tree.process

    all_tasks.close(task.id)
    wait_until(lambda: process.poll() is not None)
    all_tasks.say(task.id, "again")

    assert wait_for(all_tasks, task, tasks.ANSWERED).step.text == "Done: again"
    assert not all_tasks.find(task.id).is_closed


def test_the_chat_shows_the_same_from_both_ais_and_after_a_restart(all_tasks, chats, ask, project_folder):
    task = wait_for(all_tasks, ask("work"), tasks.ANSWERED)
    chat = chats.of(task.id)
    items = chat.latest(100)[0]

    assert [item["kind"] for item in items] == ["sent", "say", "look", "change", "command", "command", "say"]
    assert [action["action"] for action in items[2]["actions"]] == [ai.READ, ai.SEARCH]
    lines = diffs.lines_of(items[3]["changes"][0]["diff"])
    assert [(line.kind, line.number, line.code) for line in lines[1:3]] == [("removed", 8, "old"), ("added", 8, "new")]
    assert [(item["state"], item["exitCode"] or 0) for item in items[4:6]] == [("failed", 1), ("done", 0)]
    assert [(item["text"], item["state"]) for item in chat.todo] == [("Fix it", "done"), ("Test it", "running")]

    def shown(chat_log):
        return [{name: value for name, value in item.items() if name != "revision"} for item in chat_log.latest(100)[0]]

    assert shown(ChatLogs().of(task.id)) == shown(chat)


def test_a_message_wfm_cant_understand_never_leaves_the_task_hanging(all_tasks, ask):
    task = wait_for(all_tasks, ask("nonsense"), tasks.FAILED)

    assert "not JSON" in [event.get("output", "").strip() for event in EventLog(task.id).all()]


def test_half_an_emoji_in_a_question_can_be_shown(all_tasks, ask):
    task = wait_for(all_tasks, ask("half-emoji"), tasks.ASKS)

    all_tasks.question(task.id).detail.encode("utf-8")


def test_a_reset_time_no_clock_can_show_is_left_out(all_tasks, ask, monkeypatch):
    monkeypatch.setenv("FAKE_AI_RESET_TIME", "2000000000000000")

    assert wait_for(all_tasks, ask("limit"), tasks.PAUSED).step.resumes_at is None


def test_codex_keeps_the_conversation_when_resuming_fails_for_another_reason():
    def reason(error):
        adapter = codex.CodexAdapter(ChatOptions(Path("."), conversation="chat"))
        resume = adapter.read({"id": adapter.begin()[0]["id"], "result": {}})[1][1]
        return adapter.read({"id": resume["id"], "error": {"message": error}})[0][0]["reason"]

    assert reason("no rollout found for thread id chat") == ai.NO_CONVERSATION
    assert reason("failed to load configuration") is None


def test_a_permission_question_hides_nothing():
    claude_adapter = claude.ClaudeAdapter(ChatOptions(Path(".")))
    request = {"subtype": "can_use_tool", "tool_name": "Bash", "input": {"command": "ls", "dangerouslyDisableSandbox": True}}
    asked = claude_adapter.read({"type": "control_request", "request_id": "1", "request": request})[0][0]["question"]
    assert asked.detail.startswith("ls\n") and "dangerouslyDisableSandbox: true" in asked.detail

    codex_adapter = codex.CodexAdapter(ChatOptions(Path("project")))
    parameters = {"command": "ls", "cwd": "elsewhere", "networkApprovalContext": {"host": "example.com"}}
    asked = codex_adapter.read({"id": 1, "method": codex.COMMAND_APPROVAL, "params": parameters})[0][0]["question"]
    assert all(shown in asked.detail for shown in ("ls", "elsewhere", "example.com"))
    asked = codex_adapter.read({"id": 2, "method": codex.FILE_APPROVAL, "params": {"grantRoot": "whole-disk"}})[0][0]["question"]
    assert "whole-disk" in asked.detail
    parameters = {"serverName": "chat", "message": "Run send?", "requestedSchema": {"properties": {}},
                  "_meta": {"tool_params": {"channel": "public"}}}
    asked = codex_adapter.read({"id": 3, "method": codex.MCP_QUESTION, "params": parameters})[0][0]["question"]
    assert "channel: public" in asked.detail


def test_an_answer_to_a_question_of_an_earlier_run_is_refused(all_tasks, ask):
    task = wait_for(all_tasks, ask("ask"), tasks.ASKS)
    old = all_tasks.question(task.id).id
    all_tasks.interrupt_all()
    all_tasks._is_stopping = False
    all_tasks.resume(task.id)
    wait_for(all_tasks, task, tasks.ASKS)

    assert all_tasks.question(task.id).id != old
    assert not all_tasks.answer(task.id, old, Answer(ai.ALLOW))


def test_everything_below_a_process_is_found_in_its_own_groups():
    listing = "  10 1 10\n 11 10 10\n 12 11 12\n 13 12 12\n 20 1 20\n"

    assert groups_below(10, listing) == {10, 12}


def test_a_reset_that_is_over_already_waits_before_the_next_try(all_tasks, ask, monkeypatch):
    monkeypatch.setenv("FAKE_AI_RESET_TIME", "1000")

    assert wait_for(all_tasks, ask("limit"), tasks.PAUSED).step.resumes_at > time.time()


@pytest.mark.parametrize("message, answer", [("subagent", "Report"), ("silent-subagent", "Waiting")])
def test_a_task_waits_for_its_subagents(all_tasks, ask, message, answer):
    assert wait_for(all_tasks, ask(message), tasks.ANSWERED).step.text == answer


def test_a_conversation_the_ai_lost_starts_over(all_tasks, ask, ai_name):
    task = wait_for(all_tasks, ask("crash"), tasks.FAILED)
    all_tasks._save(tasks.replace(task, steps=(tasks.replace(task.step, conversation="gone"),)))

    all_tasks.say(task.id, "hello")

    step = wait_for(all_tasks, task, tasks.ANSWERED).step
    assert (step.text, step.conversation) == (f"Done: {agents.SEVERAL_TEXT}\n\ncrash\n\nhello", f"{ai_name}-chat")


def test_the_ai_says_its_models_and_their_efforts(ai_name, project_folder):
    models = agents.ask_info(ai_name, project_folder).models

    assert [(model.id, model.efforts) for model in models] == [("big", ("low", "high")), ("small", ())]


def test_always_ask_and_auto_reach_the_ai():
    def options(permissions):
        return ChatOptions(Path("."), permissions=permissions)

    def codex_thread(permissions):
        adapter = codex.CodexAdapter(options(permissions))
        begin = adapter.begin()[0]
        return adapter.read({"id": begin["id"], "result": {}})[1][1]["params"]

    assert "--permission-mode" not in claude.ClaudeAdapter(options(ai.FOLLOW_AI)).command()
    assert claude.ClaudeAdapter(options(ai.ALWAYS_ASK)).command()[-2:] == ["--permission-mode", "manual"]
    assert claude.ClaudeAdapter(options(ai.AUTO)).command()[-2:] == ["--permission-mode", "auto"]
    assert "approvalPolicy" not in codex_thread(ai.FOLLOW_AI)
    assert codex_thread(ai.ALWAYS_ASK)["approvalPolicy"] == "untrusted"
    assert codex_thread(ai.AUTO)["approvalsReviewer"] == "auto_review"


def test_codex_is_never_given_a_secret():
    adapter = codex.CodexAdapter(ChatOptions(Path(".")))
    asked = {"id": 5, "method": codex.USER_INPUT, "params": {"questions": [{"id": "key", "question": "Key?", "isSecret": True}]}}

    happened, replies = adapter.read(asked)

    assert happened[0]["kind"] == "refused"
    assert replies == [{"id": 5, "result": {"answers": {}}}]


@pytest.mark.parametrize("name", ["--dangerously-skip-permissions", "a b", "", "x&calc"])
def test_a_model_name_cant_smuggle_an_option_onto_the_command_line(app_home, name):
    with pytest.raises(ValueError):
        Config().set_user("claude.model", name)


def state_of(all_tasks, task):
    """What the AI itself says it works with."""
    all_tasks.say(task.id, "state")

    return dict(part.split("=") for part in wait_for(all_tasks, task, tasks.ANSWERED).step.text.split())


def test_a_chat_keeps_its_mode_model_and_effort_also_in_a_new_program(all_tasks, ask, project_folder):
    task = wait_for(all_tasks, ask("hello"), tasks.ANSWERED)
    assert all_tasks.find(task.id).choice.mode == "default"

    all_tasks.set_mode(task.id, "plan")
    all_tasks.set_model(task.id, "small", "low")
    now = state_of(all_tasks, task)
    assert (now["mode"], now["model"], now["effort"]) == ("plan", "small", "low")
    wait_until(lambda: all_tasks.find(task.id).choice.mode == "plan")

    other = project_folder.parent / "Tools"
    other.mkdir()
    all_tasks.set_projects(task.id, [*task.projects, Project("tools", "Tools", other)])
    now = state_of(all_tasks, task)
    assert now == {"mode": "plan", "model": "small", "effort": "low", "folders": "MyGame,Tools"}
    assert all_tasks.find(task.id).step.conversation == task.step.conversation


def test_what_changes_while_the_program_starts_still_counts(all_tasks, ask):
    task = ask("wait")
    all_tasks.set_mode(task.id, "plan")
    all_tasks.say(task.id, "be quick")
    wait_for(all_tasks, task, tasks.ANSWERED)

    assert state_of(all_tasks, task)["mode"] == "plan"


@pytest.mark.parametrize("ai_name", ["claude"], indirect=True)
def test_a_refused_mode_is_said_and_the_old_one_stays(all_tasks, chats, ask):
    task = wait_for(all_tasks, ask("hello"), tasks.ANSWERED)

    all_tasks.set_mode(task.id, "auto")

    wait_until(lambda: chats.of(task.id).latest(1)[0][0].get("mark") == "modeRefused")
    assert all_tasks.find(task.id).choice.mode == "default"


@pytest.mark.parametrize("ai_name, yes, mode, built", [
    ("claude", "acceptEdits", "acceptEdits", "Built it in acceptEdits"), ("claude", "default", "default", "Built it in default"),
    ("codex", ai.ALLOW, "default", "Done: Implement the plan.")], indirect=["ai_name"])
def test_an_approved_plan_is_built_in_the_mode_the_user_picked(all_tasks, project_folder, ai_name, yes, mode, built):
    project = Project("game", "MyGame", project_folder)
    task = all_tasks.create("Plan", [project], AiChoice(ai_name, mode="plan"), "plan")
    wait_for(all_tasks, task, tasks.ASKS)
    question = all_tasks.question(task.id)
    assert (question.kind, question.detail) == (ai.PLAN, "1. Do it")

    all_tasks.answer(task.id, question.id, Answer(yes))

    assert wait_for(all_tasks, task, tasks.ANSWERED).step.text == built
    wait_until(lambda: all_tasks.find(task.id).choice.mode == mode)


def test_keep_planning_stays_in_plan_mode(all_tasks, project_folder, ai_name):
    task = all_tasks.create("Plan", [Project("game", "MyGame", project_folder)], AiChoice(ai_name, mode="plan"), "plan")
    wait_for(all_tasks, task, tasks.ASKS)

    all_tasks.answer(task.id, all_tasks.question(task.id).id, Answer(ai.DENY, "Shorter"))

    assert "Shorter" in wait_for(all_tasks, task, tasks.ANSWERED).step.text
    assert state_of(all_tasks, task)["mode"] == "plan"


def test_another_ai_gets_what_it_missed_and_the_first_one_goes_on_in_its_own_chat(all_tasks, chats, ask, ai_name):
    other_ai = {"claude": "codex", "codex": "claude"}[ai_name]
    task = wait_for(all_tasks, ask("first words"), tasks.ANSWERED)

    all_tasks.hand_over(task.id, AiChoice(other_ai), len(chats.of(task.id).events()))
    all_tasks.say(task.id, "second words")
    got = wait_for(all_tasks, task, tasks.ANSWERED)
    assert got.step.conversation == f"{other_ai}-chat" and got.handover_from is None
    assert "User:\nfirst words" in got.step.text and got.step.text.endswith("second words")

    all_tasks.hand_over(task.id, AiChoice(ai_name), len(chats.of(task.id).events()))
    all_tasks.say(task.id, "third words")
    back = wait_for(all_tasks, task, tasks.ANSWERED)
    assert back.step.conversation == f"{ai_name}-chat"
    repeated_by_the_other_ai = 1
    assert "User:\nsecond words" in back.step.text
    assert back.step.text.count("User:\nfirst words") == repeated_by_the_other_ai


def test_another_ai_goes_on_after_a_limit_and_the_chat_doesnt_wait_for_the_reset(all_tasks, chats, ask, ai_name):
    other_ai = {"claude": "codex", "codex": "claude"}[ai_name]
    task = wait_for(all_tasks, ask("limit"), tasks.PAUSED)

    all_tasks.hand_over(task.id, AiChoice(other_ai), len(chats.of(task.id).events()))
    assert (all_tasks.find(task.id).state, all_tasks.find(task.id).step.resumes_at) == (tasks.STOPPED, None)
    all_tasks.resume(task.id)

    assert "User:\nlimit" in wait_for(all_tasks, task, tasks.ANSWERED).step.text


@pytest.mark.parametrize("ai_name", ["codex"], indirect=True)
def test_codexs_own_commands_are_never_sent_as_text(all_tasks, chats, ask):
    task = wait_for(all_tasks, ask("hello"), tasks.ANSWERED)

    all_tasks.say(task.id, "/review")
    wait_until(lambda: all_tasks.find(task.id).step.text == "Reviewed")
    wait_for(all_tasks, task, tasks.ANSWERED)
    all_tasks.say(task.id, "/compact")
    wait_until(lambda: any(item.get("mark") == "compacted" for item in chats.of(task.id).latest(100)[0]))
    wait_for(all_tasks, task, tasks.ANSWERED)
    all_tasks.say(task.id, "/plan state")
    assert "mode=plan" in wait_for(all_tasks, task, tasks.ANSWERED).step.text


@pytest.mark.parametrize("ai_name", ["codex"], indirect=True)
@pytest.mark.parametrize("choice, kept", [(ai.ALLOW, None), (ai.ALLOW_FOR_SESSION, "session"), (ai.ALLOW_ALWAYS, "always")])
def test_codex_remembers_a_yes_for_a_server_only_as_long_as_the_user_said(all_tasks, ask, choice, kept):
    task = wait_for(all_tasks, ask("mcp"), tasks.ASKS)

    all_tasks.answer(task.id, all_tasks.question(task.id).id, Answer(choice))

    assert wait_for(all_tasks, task, tasks.ANSWERED).step.text == f"The user said accept {kept}"


def started_codex(**options) -> codex.CodexAdapter:
    adapter = codex.CodexAdapter(ChatOptions(Path("."), **options))
    requests = adapter.read({"id": adapter.begin()[0]["id"], "result": {}})[1]
    opened = next(request for request in requests if request["method"] in ("thread/start", "thread/resume"))
    adapter.read({"id": opened["id"], "result": {"thread": {"id": "chat"}}})

    return adapter


def test_codex_is_stopped_only_once_its_turn_has_started():
    adapter = started_codex()
    started_turn = adapter.say("go")[1][0]
    adapter.read({"id": started_turn["id"], "result": {"turn": {"id": "turn"}}})
    assert adapter.interrupt() == []

    turn = {"id": "inner", "rootTurnId": "turn"}
    sent = adapter.read({"method": "turn/started", "params": {"threadId": "chat", "turn": turn}})[1]
    assert [(message["method"], message["params"]["turnId"]) for message in sent] == [("turn/interrupt", "inner")]


def test_codex_gets_the_rules_of_other_projects_also_in_an_old_conversation():
    for conversation in (None, "chat"):
        message = started_codex(conversation=conversation, extra_rules="Use tabs").say("go")[1][0]
        assert [context["value"] for context in message["params"]["additionalContext"].values()] == ["Use tabs"]


@pytest.mark.parametrize("is_auto_offered, first", [(True, "auto"), (False, "acceptEdits")])
def test_claude_offers_auto_mode_after_a_plan_only_when_it_can_work_in_it(is_auto_offered, first):
    request = {"subtype": "can_use_tool", "tool_name": "ExitPlanMode", "input": {}, "auto_mode_offered": is_auto_offered}
    happened = claude.ClaudeAdapter(ChatOptions(Path("."))).read({"type": "control_request", "request_id": "1", "request": request})[0]

    assert happened[0]["question"].choices[0].id == first


def codex_in_a_turn() -> codex.CodexAdapter:
    adapter = started_codex()
    adapter.say("go")
    adapter.read(codex_turn("started"))

    return adapter


def codex_turn(what: str, status: str = "completed") -> dict:
    return {"method": f"turn/{what}", "params": {"threadId": "chat", "turn": {"id": "turn", "status": status}}}


def texts_sent(messages: list[dict]) -> list[tuple[str, str]]:
    return [(message["method"], message["params"]["input"][0]["text"]) for message in messages if "input" in message["params"]]


def test_codexs_commands_also_work_with_their_text_on_a_new_line():
    happened, sent = started_codex(model="big").say("/plan\nbuild it")
    assert [event["mode"] for event in happened] == ["plan"]
    assert texts_sent(sent) == [("turn/start", "build it")]
    assert sent[0]["params"]["collaborationMode"]["mode"] == "plan"

    assert started_codex().say("/review\nsecurity")[1][0]["method"] == "review/start"


def test_a_message_after_stop_goes_into_the_next_turn_of_codex():
    adapter = codex_in_a_turn()
    adapter.interrupt()

    assert adapter.say("do this instead") == ([], [])
    assert texts_sent(adapter.read(codex_turn("completed", "interrupted"))[1]) == [("turn/start", "do this instead")]


def test_messages_codex_refuses_during_a_turn_start_one_turn_after_it():
    adapter = codex_in_a_turn()
    for text in ("one", "two"):
        steer = adapter.say(text)[1][0]
        assert adapter.read({"id": steer["id"], "error": {"message": "cannot steer a review"}}) == ([], [])

    assert texts_sent(adapter.read(codex_turn("completed"))[1]) == [("turn/start", "one")]
    assert texts_sent(adapter.read(codex_turn("started"))[1]) == [("turn/steer", "two")]


def test_a_message_goes_on_when_codex_refuses_the_command_before_it():
    adapter = started_codex()
    compact = adapter.say("/compact")[1][0]
    adapter.say("go on")

    happened, sent = adapter.read({"id": compact["id"], "error": {"message": "no"}})
    assert texts_sent(sent) == [("turn/start", "go on")]
    assert "turnEnded" not in [event["kind"] for event in happened]


def test_a_mode_picked_while_codex_works_says_that_it_counts_later():
    assert [event["kind"] for event in codex_in_a_turn().set_mode("plan")[0]] == ["mode", "modeWaits"]
    assert [event["kind"] for event in started_codex().set_mode("plan")[0]] == ["mode"]


def test_an_ai_knows_the_chat_only_up_to_the_first_message_it_never_began():
    read = [{"kind": "message", "text": "One"}, {"kind": "turnStarted"}, {"kind": "text"}, {"kind": "answered"}]

    assert agents.known_events(read) == len(read)
    assert agents.known_events([*read, {"kind": "message", "text": "Two"}, {"kind": "ended"}]) == len(read)


def test_a_mode_picked_before_the_ai_could_start_is_kept_for_the_next_try(all_tasks, ask, monkeypatch):
    begin, is_starting, may_fail = agents.ProcessTree, threading.Event(), threading.Event()

    def start_slowly_and_fail(*arguments):
        is_starting.set()
        may_fail.wait(WAIT_SECONDS)
        raise OSError("no")

    monkeypatch.setattr(agents, "ProcessTree", start_slowly_and_fail)
    asking = threading.Thread(target=lambda: ask("hello"))
    asking.start()
    is_starting.wait(WAIT_SECONDS)
    task = all_tasks.all()[0]
    all_tasks.set_mode(task.id, "plan")
    may_fail.set()
    wait_for(all_tasks, task, tasks.FAILED)

    monkeypatch.setattr(agents, "ProcessTree", begin)
    all_tasks.resume(task.id)
    wait_for(all_tasks, task, tasks.ANSWERED)
    assert state_of(all_tasks, task)["mode"] == "plan"


def test_messages_written_while_codex_starts_dont_become_part_of_a_command():
    adapter = codex.CodexAdapter(ChatOptions(Path("."), conversation="chat"))
    requests = adapter.read({"id": adapter.begin()[0]["id"], "result": {}})[1]
    resume = next(request for request in requests if request["method"] == "thread/resume")
    for text in ("/compact", "fix it"):
        assert adapter.say(text) == ([], [])

    opened = adapter.read({"id": resume["id"], "result": {"thread": {"id": "chat"}}})[1]
    assert [message["method"] for message in opened] == ["thread/compact/start"]
    adapter.read(codex_turn("started"))
    assert "fix it" in adapter._steered.values()


def test_several_unread_messages_never_begin_with_a_command():
    said = agents._said_again([agents._Unread("/compact"), agents._Unread("fix it")])

    assert said == f"{agents.SEVERAL_TEXT}\n\n/compact\n\nfix it"
    assert agents._said_again([agents._Unread("/compact")]) == "/compact"


@pytest.mark.parametrize("is_refused_late", [False, True])
def test_codex_never_goes_on_with_a_message_from_before_the_stop(is_refused_late):
    adapter = codex_in_a_turn()
    refusal = {"id": adapter.say("then fix it")[1][0]["id"], "error": {"message": "cannot steer a review"}}
    for step in (adapter.interrupt, lambda: adapter.read(refusal)) if is_refused_late else (lambda: adapter.read(refusal), adapter.interrupt):
        step()

    assert texts_sent(adapter.read(codex_turn("completed", "interrupted"))[1]) == []


def test_a_message_after_stop_goes_on_when_codex_refuses_to_start_the_turn_before_it():
    adapter = started_codex()
    start = adapter.say("go")[1][0]
    adapter.interrupt()
    adapter.say("do this instead")

    happened, sent = adapter.read({"id": start["id"], "error": {"message": "no"}})
    assert [event["state"] for event in happened if event["kind"] == "turnEnded"] == ["interrupted"]
    assert texts_sent(sent) == [("turn/start", "do this instead")]


@pytest.mark.parametrize("told_by", [{"type": "collabAgentToolCall", "tool": "spawnAgent", "status": "completed",
                                      "receiverThreadIds": ["helper"]},
                                     {"type": "subAgentActivity", "kind": "started", "agentThreadId": "helper"}])
def test_codexs_helper_shows_from_its_start_to_its_end_whatever_way_codex_tells_it(told_by):
    adapter = codex_in_a_turn()
    started = {"method": "item/completed", "params": {"threadId": "chat", "item": {"id": "1", **told_by}}}
    of_helper = [{**codex_turn(what), "params": {**codex_turn(what)["params"], "threadId": "helper"}} for what in ("started", "completed")]

    happened = [event["kind"] for message in (started, *of_helper, started) for event in adapter.read(message)[0]]
    assert happened == ["subagentStarted", "subagentEnded"]


def test_a_message_after_a_stop_before_codexs_turn_started_isnt_lost():
    adapter = started_codex()
    adapter.say("go")
    adapter.interrupt()
    adapter.say("do this instead")

    assert [message["method"] for message in adapter.read(codex_turn("started"))[1]] == ["turn/interrupt"]
    assert texts_sent(adapter.read(codex_turn("completed", "interrupted"))[1]) == [("turn/start", "do this instead")]


def test_a_message_right_after_the_stop_of_a_helper_gets_its_answer(all_tasks, ask):
    task = ask("lone-subagent")
    wait_until(lambda: any(event["kind"] == "turnEnded" for event in EventLog(task.id).all()))

    all_tasks.stop(task.id)
    all_tasks.say(task.id, "go on")

    wait_until(lambda: "go on" in (all_tasks.find(task.id).step.text or ""))
    assert wait_for(all_tasks, task, tasks.ANSWERED)
