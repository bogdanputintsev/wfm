"""Stands in for Claude Code and Codex: speaks their protocols and does what the user's message says.

Started as `python fake_ai.py claude|codex ...`. The message picks the behavior: ask, questions, message-questions (Codex only), hang, limit, login,
crash, orphan, nonsense, half-emoji, subagent, silent-subagent; anything else is answered with "Done: <message>".
"""

import json
import os
import subprocess
import sys
import time

GONE_CONVERSATION = "gone"
RESET_TIME = int(os.environ.get("FAKE_AI_RESET_TIME", "2000000000"))
FOREVER_SECONDS = 600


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


class Claude:
    def __init__(self, arguments):
        self.conversation = "claude-chat"
        if "--resume" in arguments:
            self.conversation = arguments[arguments.index("--resume") + 1]
        if self.conversation == GONE_CONVERSATION:
            print(f"No conversation found with session ID: {GONE_CONVERSATION}", file=sys.stderr)
            raise SystemExit(1)

    def next_message(self):
        while True:
            message = receive()
            if message["type"] == "user":
                return message["message"]["content"][0]["text"]
            if message["type"] == "control_request":
                answer = {"models": [{"value": "default", "displayName": "Default"},
                                     {"value": "big", "displayName": "Big", "supportedEffortLevels": ["low", "high"]},
                                     {"value": "small", "displayName": "Small"}],
                          "commands": [{"name": "compact", "description": "Compact"}]}
                send({"type": "control_response", "response": {"subtype": "success", "response": answer,
                                                               "request_id": message["request_id"]}})

    def begin(self):
        send({"type": "system", "subtype": "init", "session_id": self.conversation, "model": "big"})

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

        return receive()["response"]["response"]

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

    def next_message(self):
        while True:
            message = receive()
            method = message.get("method")
            if method == "turn/start":
                self.reply(message, {"turn": {"id": "turn-1"}})
                return message["params"]["input"][0]["text"]
            if method == "thread/resume" and message["params"]["threadId"] == GONE_CONVERSATION:
                send({"id": message["id"], "error": {"code": -32600, "message": "no rollout found"}})
            elif method in ("thread/start", "thread/resume"):
                self.conversation = message["params"].get("threadId", self.conversation)
                self.reply(message, {"thread": {"id": self.conversation}, "model": "big"})
            elif method == "model/list":
                efforts = [{"reasoningEffort": "low"}, {"reasoningEffort": "high"}]
                self.reply(message, {"data": [{"model": "big", "displayName": "Big", "supportedReasoningEfforts": efforts},
                                              {"model": "small", "displayName": "Small"},
                                              {"model": "old", "displayName": "Old", "hidden": True}]})
            elif method == "windowsSandbox/readiness":
                self.reply(message, {"status": "notConfigured"})
            elif "id" in message:
                self.reply(message, {})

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

        return receive()["result"]

    def ask(self, command):
        rule = {"acceptWithExecpolicyAmendment": {"execpolicy_amendment": ["npm", "test"]}}
        decision = self._ask("item/commandExecution/requestApproval", command=command, itemId="tool-1",
                             availableDecisions=["accept", rule, "cancel"])["decision"]
        if decision == rule:
            return "always"

        return {"accept": "allow", "decline": "deny"}[decision]

    def questions(self):
        asked = {"id": "color", "question": "Which color?", "options": [{"label": "Red"}, {"label": "Blue"}]}
        answer = self._ask("item/tool/requestUserInput", questions=[asked])

        return answer["answers"]["color"]["answers"][0]

    def nonsense(self):
        self.notify("turn/completed")

    def start_subagent(self):
        self.notify("item/completed", item={"type": "subAgentActivity", "id": "item-1", "kind": "started",
                                            "agentThreadId": "sub-1"})

    def end_subagent(self):
        self.notify("item/completed", item={"type": "subAgentActivity", "id": "item-2", "kind": "completed",
                                            "agentThreadId": "sub-1"})


def main():
    kind, arguments = sys.argv[1], sys.argv[2:]
    fake = {"claude": Claude, "codex": Codex}[kind](arguments)
    while True:
        text = fake.next_message()
        fake.begin()
        if text == "ask":
            fake.say(f"The user said {fake.ask('npm test')}")
        elif text == "questions":
            fake.say(f"The user picked {fake.questions()}")
        elif text == "message-questions":
            asked = [{"title": "Which color?", "options": ["Red", "Blue"]}]
            fake.notify("item/completed", item={"type": "agentMessage", "id": "text-1", "text": "Color?", "questions": asked})
        elif text == "hang":
            fake.tool("sleep forever")
            hang()
        elif text in ("limit", "login"):
            fake.fail(text, f"Problem: {text}")
            continue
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
        elif text in ("subagent", "silent-subagent"):
            fake.start_subagent()
            fake.say("Waiting")
            fake.end()
            fake.end_subagent()
            if text == "silent-subagent":
                continue
            fake.begin()
            fake.say("Report")
        else:
            fake.say(f"Done: {text}")
        fake.end()


main()
