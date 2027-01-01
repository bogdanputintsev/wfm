"""The AI connectors, both with a fake AI that speaks the real protocol: what a task gets out of each of them."""

from __future__ import annotations

import ctypes
import os
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import pytest

from wfm.connectors.ai import claude, codex
from wfm.core import agents, ai, diffs, tasks
from wfm.core.agents import AgentRunner
from wfm.core.ai import Answer, ChatOptions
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
    all_tasks = Tasks(Events(), AgentRunner(Config(), chats))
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

    assert wait_for(all_tasks, task, tasks.STOPPED) and all_tasks._runs[task.id] is run


def test_a_message_after_a_failed_start_brings_the_first_one_along(all_tasks, ask):
    task = wait_for(all_tasks, ask("crash"), tasks.FAILED)

    all_tasks.say(task.id, "go on")

    assert wait_for(all_tasks, task, tasks.ANSWERED).step.text == "Done: crash\n\ngo on"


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
        resume = adapter.read({"id": adapter.begin()[0]["id"], "result": {}})[1][-1]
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
    assert (step.text, step.conversation) == ("Done: crash\n\nhello", f"{ai_name}-chat")


def test_the_ai_says_its_models_and_their_efforts(ai_name, project_folder):
    models = agents.ask_info(ai_name, project_folder).models

    assert [(model.id, model.efforts) for model in models] == [("big", ("low", "high")), ("small", ())]


def test_always_ask_and_auto_reach_the_ai():
    def options(permissions):
        return ChatOptions(Path("."), permissions=permissions)

    def codex_thread(permissions):
        adapter = codex.CodexAdapter(options(permissions))
        begin = adapter.begin()[0]
        return adapter.read({"id": begin["id"], "result": {}})[1][-1]["params"]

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
