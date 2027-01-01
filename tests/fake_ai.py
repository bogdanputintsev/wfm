"""Stands in for Claude Code and Codex: speaks their protocols and does what the user's message says.

Started as `python fake_ai.py claude|codex ...`. The message picks the behavior: ask, questions, two-questions (Claude only), message-questions and mcp (Codex only), plan, state (its mode, model, effort and folders), hang, limit, login,
crash, orphan, nonsense, half-emoji, subagent, silent-subagent, lone-subagent (works until it is stopped), wait (until the next message or an interrupt), long (a command until an interrupt), background,
write (a new file made.txt in its folder), enter-worktree and exit-worktree (Claude only),
wake (one more turn by itself), work (reads, edits, a to-do list and commands, slowly with FAKE_AI_STEP_SECONDS);
anything else is answered with "Done: <message>".
"""

import json
import os
import subprocess
import sys
import time

GONE_CONVERSATION = "gone"
RESET_TIME = int(os.environ.get("FAKE_AI_RESET_TIME", "2000000000"))
FOREVER_SECONDS = 600
STEP_SECONDS = float(os.environ.get("FAKE_AI_STEP_SECONDS", "0"))
DIFF_LINES = [" first", "-old", "+new", " last"]


class Interrupted(Exception):
    """The user stopped the answer while a question waited."""


def send(message):
    sys.stdout.write(json.dumps(message) + "\n")
    sys.stdout.flush()


def receive():
    line = sys.stdin.readline()
    if not line:
        raise SystemExit(0)

    return json.loads(line)


def hang():
    """Works forever, with a child and one in a process group of its own; their process ids go to a file."""
    command = [sys.executable, "-c", f"import time; time.sleep({FOREVER_SECONDS})"]
    children = [subprocess.Popen(command), subprocess.Popen(command, start_new_session=True)]
    with open("new.pid", "w", encoding="utf-8") as pid_file:
        pid_file.write(" ".join(str(child.pid) for child in children))
    os.replace("new.pid", "child.pid")
    time.sleep(FOREVER_SECONDS)


def git(*arguments):
    subprocess.run(["git", *arguments], check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)


def make_claude_worktree(name):
    """Where and how Claude Code makes one: it stays locked after Claude has ended."""
    folder = os.path.join(os.getcwd(), ".claude", "worktrees", name)
    if not os.path.isdir(folder):
        git("worktree", "add", "--lock", "-b", f"worktree-{name}", folder)

    return folder


class Claude:
    def __init__(self, arguments):
        self.running_tool = None
        if "--worktree" in arguments:
            make_claude_worktree(arguments[arguments.index("--worktree") + 1])
        self.conversation = "claude-chat"
        if "--resume" in arguments:
            self.conversation = arguments[arguments.index("--resume") + 1]
        if self.conversation == GONE_CONVERSATION:
            print(f"No conversation found with session ID: {GONE_CONVERSATION}", file=sys.stderr)
            raise SystemExit(1)
        self.mode, self.model, self.effort = [
            arguments[arguments.index(flag) + 1] if flag in arguments else None
            for flag in ("--permission-mode", "--model", "--effort")]
        self.mode = {"manual": "default", None: "default"}.get(self.mode, self.mode)
        self.folders = [os.getcwd(), *[arguments[place + 1] for place, flag in enumerate(arguments) if flag == "--add-dir"]]

    def control(self, message):
        """What the user changes between and during answers. It can't work in the mode auto here."""
        request = message["request"]
        response = {"subtype": "success", "response": {}, "request_id": message["request_id"]}
        if request["subtype"] == "set_permission_mode" and request["mode"] == "auto":
            response |= {"subtype": "error", "error": "auto is not available"}
        elif request["subtype"] == "set_permission_mode":
            self.mode = request["mode"]
            response["response"] = {"mode": self.mode}
        elif request["subtype"] == "set_model":
            self.model = request["model"]
        elif request["subtype"] == "apply_flag_settings":
            self.effort = request["settings"]["effortLevel"]
        else:
            return False
        send({"type": "control_response", "response": response})

        return True

    def plan(self):
        answer = self._ask("ExitPlanMode", {"plan": "1. Do it"})
        if answer["behavior"] == "deny":
            return f"Still planning: {answer['message']}"
        self.mode = answer["updatedPermissions"][0]["mode"]
        send({"type": "system", "subtype": "status", "status": None, "permissionMode": self.mode})

        return f"Built it in {self.mode}"

    def next_message(self):
        while True:
            message = receive()
            if message["type"] == "user":
                return message["message"]["content"][0]["text"]
            if message["type"] == "control_request" and self.control(message):
                continue
            if message["type"] == "control_request" and message["request"]["subtype"] == "stop_task":
                if message["request"]["task_id"] == "sub-1":
                    self.end_subagent()
                    self.begin()
                    said = self.wait()
                    if said:
                        self.say(f"Done: {said}")
                        self.end()
                else:
                    self.background([])
            elif message["type"] == "control_request":
                answer = {"models": [{"value": "default", "displayName": "Default"},
                                     {"value": "big", "displayName": "Big", "supportedEffortLevels": ["low", "high"]},
                                     {"value": "small", "displayName": "Small"}],
                          "current_permission_mode": "default",
                          "commands": [{"name": "compact", "description": "Compact", "builtin": True},
                                       {"name": "tools:deploy", "description": "(tools) Ship it", "source": "plugin"}]}
                send({"type": "control_response", "response": {"subtype": "success", "response": answer,
                                                               "request_id": message["request_id"]}})

    def wait(self):
        """The next message of the user, None when they interrupt."""
        while True:
            message = receive()
            if message["type"] == "user":
                return message["message"]["content"][0]["text"]
            if message["type"] == "control_request" and self.control(message):
                continue
            if message["type"] == "control_request" and message["request"]["subtype"] == "interrupt":
                if self.running_tool:
                    block = {"type": "tool_result", "tool_use_id": self.running_tool, "content": "STOP", "is_error": True}
                    send({"type": "user", "message": {"content": [block]}})
                send({"type": "result", "subtype": "error_during_execution", "is_error": True, "usage": {}})
                return None

    def start_long(self):
        self.running_tool = "long-1"
        block = {"type": "tool_use", "id": "long-1", "name": "Bash", "input": {"command": "sleep"}}
        send({"type": "assistant", "message": {"content": [block]}})

    def stream(self, text):
        for part in text.splitlines(keepends=True):
            event = {"type": "content_block_delta", "delta": {"type": "text_delta", "text": part}}
            send({"type": "stream_event", "event": event})
            time.sleep(STEP_SECONDS / 4)
        self.say(text)

    def use(self, tool_id, tool, tool_input, output="", is_error=False, result=None):
        block = {"type": "tool_use", "id": tool_id, "name": tool, "input": tool_input}
        send({"type": "assistant", "message": {"content": [block]}})
        time.sleep(STEP_SECONDS)
        result = result() if callable(result) else result
        block = {"type": "tool_result", "tool_use_id": tool_id, "content": output, "is_error": is_error}
        send({"type": "user", "message": {"content": [block]}, "tool_use_result": result})

    def read_and_edit(self):
        file = os.path.join(os.getcwd(), "src", "app.py")
        self.use("read-1", "Read", {"file_path": file})
        self.use("search-1", "Grep", {"pattern": "old"})
        patch = [{"oldStart": 7, "oldLines": 3, "newStart": 7, "newLines": 3, "lines": DIFF_LINES}]
        self.use("edit-1", "Edit", {"file_path": file, "old_string": "old", "new_string": "new"},
                 result={"filePath": file, "structuredPatch": patch})

    def enter_worktree(self, name):
        def enter():
            self.worktree = make_claude_worktree(name)

            return {"worktreePath": self.worktree, "worktreeBranch": f"worktree-{name}"}

        self.use("enter-1", "EnterWorktree", {"name": name}, "Created worktree", result=enter)

    def exit_worktree(self, action):
        self.use("exit-1", "ExitWorktree", {"action": action}, "Exited worktree",
                 result={"action": action, "worktreePath": self.worktree})

    def todo(self):
        self.use("todo-1", "TaskCreate", {"subject": "Fix it"}, "Task #1 created successfully: Fix it")
        self.use("todo-2", "TaskCreate", {"subject": "Test it"}, "Task #2 created successfully: Test it")
        self.use("todo-3", "TaskUpdate", {"taskId": "1", "status": "completed"}, "Updated task #1")
        self.use("todo-4", "TaskUpdate", {"taskId": "2", "status": "in_progress"}, "Updated task #2")

    def run(self, tool_id, command, output, exit_code):
        text = f"Exit code {exit_code}\n{output}" if exit_code else output
        self.use(tool_id, "Bash", {"command": command}, text, exit_code != 0)

    def background(self, titles):
        tasks = [{"task_id": f"back-{title}", "task_type": "local_bash", "description": title} for title in titles]
        send({"type": "system", "subtype": "background_tasks_changed", "tasks": tasks})

    def begin(self):
        send({"type": "system", "subtype": "init", "session_id": self.conversation, "model": "big",
              "permissionMode": self.mode, "terminal_slash_commands": ["theme"]})

    def say(self, text):
        send({"type": "assistant", "message": {"content": [{"type": "text", "text": text}]}})

    def tool(self, command):
        block = {"type": "tool_use", "id": "tool-1", "name": "Bash", "input": {"command": command}}
        send({"type": "assistant", "message": {"content": [block]}})

    def end(self):
        send({"type": "result", "subtype": "success", "is_error": False, "usage": {}})

    def fail(self, error, text):
        if error == "limit":
            send({"type": "rate_limit_event", "rate_limit_info": {"status": "rejected", "resetsAt": RESET_TIME}})
        code = {"limit": "rate_limit", "login": "authentication_failed"}[error]
        send({"type": "assistant", "error": code, "message": {"content": [{"type": "text", "text": text}]}})
        send({"type": "result", "subtype": "success", "is_error": True, "result": text, "usage": {}})

    def _ask(self, tool, tool_input, **more):
        request = {"subtype": "can_use_tool", "tool_name": tool, "input": tool_input, **more}
        send({"type": "control_request", "request_id": "ask-1", "request": request})
        answer = receive()
        if answer["type"] == "control_request":
            send({"type": "result", "subtype": "error_during_execution", "is_error": True, "usage": {}})
            raise Interrupted

        return answer["response"]["response"]

    def ask(self, command):
        rule = {"type": "addRules", "rules": [{"toolName": "Bash", "ruleContent": "npm test"}],
                "behavior": "allow", "destination": "localSettings"}
        answer = self._ask("Bash", {"command": command}, permission_suggestions=[rule])
        if answer["behavior"] == "deny":
            return "deny"

        return "always" if answer.get("updatedPermissions") == [rule] else "allow"

    def questions(self):
        asked = {"question": "Which color?", "options": [{"label": "Red"}, {"label": "Blue"}], "multiSelect": False}

        return self._ask("AskUserQuestion", {"questions": [asked]})["updatedInput"]["answers"]["Which color?"]

    def two_questions(self):
        asked = [{"question": question, "options": [{"label": "Red"}, {"label": "Blue"}], "multiSelect": False}
                 for question in ("First color?", "Second color?")]

        return self._ask("AskUserQuestion", {"questions": asked})["updatedInput"]["answers"]

    def nonsense(self):
        send({"type": "control_request", "request_id": "ask-1", "request": 5})

    def start_subagent(self):
        send({"type": "system", "subtype": "task_started", "task_id": "sub-1", "task_type": "local_agent",
              "description": "Look around"})

    def end_subagent(self):
        send({"type": "system", "subtype": "task_notification", "task_id": "sub-1", "summary": "Looked"})


class Codex:
    def __init__(self, arguments):
        self.conversation = "codex-chat"
        self.mode, self.model, self.effort, self.folders = "default", None, None, []
        self.left_running = []

    def next_message(self):
        while True:
            message = receive()
            method = message.get("method")
            if method == "turn/start":
                self.reply(message, {"turn": {"id": "turn-1"}})
                wanted = message["params"]
                self.mode = wanted.get("collaborationMode", {"mode": self.mode})["mode"]
                self.model, self.effort = wanted.get("model", self.model), wanted.get("effort")
                return wanted["input"][0]["text"]
            if method in ("thread/compact/start", "review/start"):
                self.reply(message, {} if "compact" in method else {"turn": {"id": "turn-1"}})
                self.begin()
                done = {"type": "contextCompaction", "id": "compact-1"}
                self.notify("item/completed", item=done) if "compact" in method else self.say("Reviewed")
                self.end()
                continue
            if method == "thread/resume" and message["params"]["threadId"] == GONE_CONVERSATION:
                send({"id": message["id"], "error": {"code": -32600, "message": "no rollout found"}})
            elif method in ("thread/start", "thread/resume"):
                self.conversation = message["params"].get("threadId", self.conversation)
                self.folders = message["params"].get("runtimeWorkspaceRoots", [message["params"]["cwd"]])
                self.reply(message, {"thread": {"id": self.conversation}, "model": "big"})
            elif method == "collaborationMode/list":
                self.reply(message, {"data": [{"name": "Plan", "mode": "plan"}, {"name": "Default", "mode": "default"}]})
            elif method == "skills/list":
                skills = [{"name": "deploy", "description": "Ship it", "enabled": True, "scope": "repo"},
                          {"name": "off", "description": "Off", "enabled": False, "scope": "repo"}]
                self.reply(message, {"data": [{"cwd": message["params"]["cwds"][0], "skills": skills}]})
            elif method == "model/list":
                efforts = [{"reasoningEffort": "low"}, {"reasoningEffort": "high"}]
                self.reply(message, {"data": [{"model": "big", "displayName": "Big", "supportedReasoningEfforts": efforts},
                                              {"model": "small", "displayName": "Small"},
                                              {"model": "old", "displayName": "Old", "hidden": True}]})
            elif method == "turn/interrupt" and message["params"]["threadId"] == "sub-1":
                self.reply(message, {})
                self.end_subagent()
            elif method == "turn/steer":
                send({"id": message["id"], "error": {"code": -32600, "message": "no active turn to steer"}})
            elif method == "thread/backgroundTerminals/terminate":
                stopped = [left for left in self.left_running if left["processId"] == message["params"]["processId"]][0]
                ended = {"type": "commandExecution", "id": stopped["itemId"], "status": "failed", "exitCode": 1}
                self.left_running.remove(stopped)
                self.reply(message, {})
                self.notify("item/completed", item=ended)
            elif method == "thread/backgroundTerminals/list":
                self.reply(message, {"data": self.left_running})
            elif method == "windowsSandbox/readiness":
                self.reply(message, {"status": "notConfigured"})
            elif "id" in message:
                self.reply(message, {})

    def wait(self):
        """The next message of the user, None when they interrupt."""
        while True:
            message = receive()
            if message["method"] == "thread/backgroundTerminals/terminate":
                self.left_running = [left for left in self.left_running
                                     if left["processId"] != message["params"]["processId"]]
            self.reply(message, {"data": self.left_running} if message["method"].endswith("/list") else {})
            if message["method"] == "turn/steer":
                return message["params"]["input"][0]["text"]
            if message["method"] == "turn/interrupt":
                self.notify("turn/completed", turn={"id": "turn-1", "status": "interrupted"})
                return None

    def stream(self, text):
        for part in text.splitlines(keepends=True):
            self.notify("item/agentMessage/delta", delta=part)
            time.sleep(STEP_SECONDS / 4)
        self.say(text)

    def use(self, item, **ended):
        self.notify("item/started", item=item)
        time.sleep(STEP_SECONDS)
        self.notify("item/completed", item={**item, **ended})

    def read_and_edit(self):
        file = os.path.join(os.getcwd(), "src", "app.py")
        for number, action in enumerate([{"type": "read", "command": "cat", "name": "app.py", "path": file},
                                         {"type": "search", "command": "rg old", "query": "old"}]):
            self.use({"type": "commandExecution", "id": f"look-{number}", "command": "sh", "commandActions": [action]})
        change = {"path": file, "kind": {"type": "update"}, "diff": "\n".join(["@@ -7,3 +7,3 @@", *DIFF_LINES])}
        self.use({"type": "fileChange", "id": "edit-1", "changes": [change]}, status="completed")

    def start_long(self):
        """Codex lets it run on after an interrupt."""
        self.notify("item/started", item={"type": "commandExecution", "id": "long-1", "command": "sleep"})
        self.left_running += [{"itemId": "long-1", "processId": "back-long", "command": "sleep", "cwd": "."}]

    def todo(self):
        plan = [{"step": "Fix it", "status": "completed"}, {"step": "Test it", "status": "inProgress"}]
        self.notify("turn/plan/updated", plan=plan)

    def run(self, tool_id, command, output, exit_code):
        self.use({"type": "commandExecution", "id": tool_id, "command": command}, aggregatedOutput=output,
                 exitCode=exit_code, status="failed" if exit_code else "completed")

    def background(self, titles):
        """Codex only says it when it is asked, after the turn."""
        self.left_running = [{"itemId": title, "processId": f"back-{title}", "command": title, "cwd": "."} for title in titles]
        for title in titles:
            self.notify("item/started", item={"type": "commandExecution", "id": title, "command": title})

    def reply(self, message, result):
        send({"id": message["id"], "result": result})

    def notify(self, method, **parameters):
        send({"method": method, "params": {"threadId": self.conversation, **parameters}})

    def begin(self):
        self.notify("turn/started", turn={"id": "turn-1"})

    def say(self, text):
        self.notify("item/completed", item={"type": "agentMessage", "id": "text-1", "text": text})

    def tool(self, command):
        self.notify("item/started", item={"type": "commandExecution", "id": "tool-1", "command": command})

    def end(self):
        self.notify("turn/completed", turn={"id": "turn-1", "status": "completed"})

    def fail(self, error, text):
        if error == "limit":
            send({"method": "account/rateLimits/updated",
                  "params": {"rateLimits": {"primary": {"usedPercent": 100, "resetsAt": RESET_TIME}}}})
        code = {"limit": "usageLimitExceeded", "login": "unauthorized"}[error]
        self.notify("turn/completed", turn={"id": "turn-1", "status": "failed",
                                            "error": {"message": text, "codexErrorInfo": code}})

    def _ask(self, method, **parameters):
        send({"id": 900, "method": method, "params": {"threadId": self.conversation, **parameters}})
        answer = receive()
        if "method" in answer:
            self.reply(answer, {})
            self.notify("turn/completed", turn={"id": "turn-1", "status": "interrupted"})
            raise Interrupted

        return answer["result"]

    def ask(self, command):
        rule = {"acceptWithExecpolicyAmendment": {"execpolicy_amendment": ["npm", "test"]}}
        decision = self._ask("item/commandExecution/requestApproval", command=command, itemId="tool-1",
                             availableDecisions=["accept", rule, "cancel"])["decision"]
        if decision == rule:
            return "always"

        return {"accept": "allow", "decline": "deny"}[decision]

    def plan(self):
        self.notify("item/completed", item={"type": "plan", "id": "plan-1", "text": "1. Do it"})

    def mcp(self):
        about = {"persist": ["session", "always"], "tool_params": {"channel": "team"}}
        answer = self._ask("mcpServer/elicitation/request", serverName="chat", message="Run send?",
                           requestedSchema={"type": "object", "properties": {}}, _meta=about)

        return f"{answer['action']} {(answer.get('_meta') or {}).get('persist')}"

    def questions(self):
        asked = {"id": "color", "question": "Which color?", "options": [{"label": "Red"}, {"label": "Blue"}]}
        answer = self._ask("item/tool/requestUserInput", questions=[asked])

        return answer["answers"]["color"]["answers"][0]

    def nonsense(self):
        self.notify("turn/completed")

    def start_subagent(self):
        self.notify("item/completed", item={"type": "subAgentActivity", "id": "item-1", "kind": "started",
                                            "agentThreadId": "sub-1"})
        send({"method": "turn/started", "params": {"threadId": "sub-1", "turn": {"id": "turn-sub"}}})

    def end_subagent(self):
        self.notify("item/completed", item={"type": "subAgentActivity", "id": "item-2", "kind": "completed",
                                            "agentThreadId": "sub-1"})


def work(fake):
    """A bit of everything the chat shows."""
    fake.stream("I'll look at **the code** first.\n")
    fake.todo()
    fake.read_and_edit()
    fake.run("run-1", "npm test", "\n".join(f"test {number} failed" for number in range(1, 9)), 1)
    fake.run("run-2", "npm test -- --fix", "all passed", 0)
    fake.stream("It works now:\n\n- `app.py` is *fixed*\n- <b>nothing</b> else changed\n\n```\nnew\n```\n")


def main():
    kind, arguments = sys.argv[1], sys.argv[2:]
    fake = {"claude": Claude, "codex": Codex}[kind](arguments)
    while True:
        text = fake.next_message()
        fake.begin()
        try:
            answer(fake, text)
        except Interrupted:
            pass


def answer(fake, text):
    if text in ("wait", "long"):
        if text == "long":
            fake.start_long()
        said = fake.wait()
        if said is None:
            return
        fake.say(f"Also: {said}")
        fake.end()
    elif text == "work":
        work(fake)
        fake.end()
    elif text == "background":
        fake.background(["npm run dev"])
        fake.end()
    elif text == "write":
        with open("made.txt", "w", encoding="utf-8") as made_file:
            made_file.write("one\ntwo\n")
        fake.run("write-1", "make a file", "", 0)
        fake.end()
    elif text.startswith("enter-worktree "):
        fake.enter_worktree(text.split()[1])
        fake.end()
    elif text.startswith("exit-worktree "):
        fake.exit_worktree(text.split()[1])
        fake.end()
    elif text == "wake":
        fake.say("Waiting")
        fake.end()
        fake.begin()
        fake.say("Woke up")
        fake.end()
    else:
        other_answer(fake, text)


def other_answer(fake, text):
    if text == "ask":
        fake.say(f"The user said {fake.ask('npm test')}")
    elif text == "questions":
        fake.say(f"The user picked {fake.questions()}")
    elif text == "plan":
        said = fake.plan()
        if said:
            fake.say(said)
    elif text == "mcp":
        fake.say(f"The user said {fake.mcp()}")
    elif text == "state":
        folders = ",".join(os.path.basename(folder) for folder in fake.folders)
        fake.say(f"mode={fake.mode} model={fake.model} effort={fake.effort} folders={folders}")
    elif text == "two-questions":
        fake.say(f"The user picked {fake.two_questions()}")
    elif text == "message-questions":
        asked = [{"title": "Which color?", "options": ["Red", "Blue"]}]
        fake.notify("item/completed", item={"type": "agentMessage", "id": "text-1", "text": "Color?", "questions": asked})
    elif text == "hang":
        fake.tool("sleep forever")
        hang()
    elif text in ("limit", "login"):
        fake.fail(text, f"Problem: {text}")
        return
    elif text == "crash":
        print("something broke", file=sys.stderr)
        raise SystemExit(3)
    elif text == "orphan":
        subprocess.Popen([sys.executable, "-c", f"import time; time.sleep({FOREVER_SECONDS})"])
        raise SystemExit(3)
    elif text == "nonsense":
        print("not JSON", flush=True)
        fake.nonsense()
        time.sleep(FOREVER_SECONDS)
    elif text == "half-emoji":
        fake.ask("echo \ud83d")
    elif text == "lone-subagent":
        fake.start_subagent()
        fake.say("Waiting")
    elif text in ("subagent", "silent-subagent"):
        fake.start_subagent()
        fake.say("Waiting")
        fake.end()
        fake.end_subagent()
        if text == "silent-subagent":
            return
        fake.begin()
        fake.say("Report")
    else:
        fake.say(f"Done: {text}")
    fake.end()


main()
