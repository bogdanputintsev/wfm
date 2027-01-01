"""Claude Code as `claude -p` with JSON lines in both directions (docs/architecture/test-findings.md)."""

from __future__ import annotations

import itertools
import json
import re

from wfm.core import ai, diffs
from wfm.core.ai import AiInfo, Answer, AskedQuestion, ChatOptions, Choice, Model, Question

PROGRAM = "claude"
CHAT_COMMAND = [PROGRAM, "-p", "--input-format", "stream-json", "--output-format", "stream-json", "--verbose",
                "--include-partial-messages", "--permission-prompt-tool", "stdio"]
PERMISSION_FLAGS = {ai.ALWAYS_ASK: "manual", ai.AUTO: "auto"}
PLAN_FLAG = "plan"
DEFAULT_MODE = "default"
DEFAULT_MODEL = "default"
ENVIRONMENT = {"CLAUDE_CODE_ADDITIONAL_DIRECTORIES_CLAUDE_MD": "1"}
LEFT_OUT_VARIABLES = ("CLAUDECODE", "CLAUDE_CODE_ENTRYPOINT", "CLAUDE_CODE_SSE_PORT", "CLAUDE_CODE_SESSION_ID")
"""What Claude Code sets for the programs it starts: wfm may have been started from a chat, and isn't part of it."""

ASK_USER_TOOL = "AskUserQuestion"
PLAN_TOOL = "ExitPlanMode"
PERMISSION_NOTES = ("decision_reason", "blocked_path")
TITLE_FIELDS = ("command", "file_path", "notebook_path", "path", "pattern", "url", "query", "skill", "description")
REASON_OF_ERROR = {"rate_limit": ai.LIMIT, "authentication_failed": ai.LOGIN, "model_not_found": ai.MODEL}
NO_CONVERSATION_WORDS = "No conversation found"
KEEP_PLANNING = "The user wants to keep planning. Ask what to change, or improve the plan."
DENIED = "The user said no to this."
USER_WORDS = "The user said no to this, and wrote: {}"
ACTIONS = {"Read": ai.READ, "NotebookRead": ai.READ, "LS": ai.READ, "Glob": ai.SEARCH, "Grep": ai.SEARCH,
           "WebSearch": ai.SEARCH, "Edit": ai.EDIT, "MultiEdit": ai.EDIT, "Write": ai.EDIT,
           "Bash": ai.RUN, "PowerShell": ai.RUN, "Agent": ai.DELEGATE, "Task": ai.DELEGATE}
TODO_CREATE_TOOL = "TaskCreate"
TODO_UPDATE_TOOL = "TaskUpdate"
TODO_LIST_TOOL = "TodoWrite"
TODO_STATES = {"pending": "todo", "in_progress": "running", "completed": "done"}
TODO_DELETED = "deleted"
HIDDEN_TOOLS = (TODO_CREATE_TOOL, TODO_UPDATE_TOOL, TODO_LIST_TOOL, "TaskList", "TaskGet", ASK_USER_TOOL, PLAN_TOOL,
                "EnterPlanMode", "ToolSearch")
"""Tools the page shows in its own way (the to-do list, a question, a plan), and the AI's search for its own tools."""
EDIT_FIELDS = ("file_path", "old_string", "new_string", "content")
CREATED_TODO = re.compile(r"Task #(\S+) created")
EXIT_CODE = re.compile(r"\AExit code (\d+)\n?")
SUBAGENT_TASKS = ("local_agent", "remote_agent")
QUIET_TYPES = ("keep_alive", "tool_progress", "tool_use_summary", "auth_status")
QUIET_SUBTYPES = ("task_started", "task_progress", "task_updated", "hook_started",
                  "hook_progress", "hook_response", "status", "session_state_changed", "files_persisted",
                  "thinking_tokens", "commands_changed")


def _title(tool_input: dict) -> str:
    """The one line that says what a tool call is about."""
    return next((str(tool_input[name]) for name in TITLE_FIELDS if tool_input.get(name)), "")


def _detail(tool_input: dict) -> str:
    """Exactly what the AI wants to do: the command first, then every other field of the call."""
    command = tool_input.get("command")
    if not isinstance(command, str):
        return ai.fields_text(tool_input)
    others = {name: value for name, value in tool_input.items() if name not in ("command", "description")}

    return f"{command}\n\n{ai.fields_text(others)}" if others else command


def _changes(tool_input: dict) -> list[dict]:
    """What an edit will change, from the call itself; a file it replaces shows as all new."""
    path = str(tool_input.get("file_path") or "")
    if isinstance(tool_input.get("content"), str):
        return [{"path": path, "diff": diffs.whole_file(tool_input["content"])}]
    edits = tool_input.get("edits") or [tool_input]
    hunks = [diffs.between(str(edit.get("old_string") or ""), str(edit.get("new_string") or "")) for edit in edits]

    return [{"path": path, "diff": "\n".join(hunks)}]


def _real_changes(result) -> list[dict]:
    """What an edit changed, with its line numbers, from what the tool gave back. Empty when it doesn't say."""
    hunks = result.get("structuredPatch") if isinstance(result, dict) else None
    if not hunks:
        return []
    lines = []
    for hunk in hunks:
        lines += [f"@@ -{hunk['oldStart']},{hunk['oldLines']} +{hunk['newStart']},{hunk['newLines']} @@", *hunk["lines"]]

    return [{"path": str(result.get("filePath") or ""), "diff": "\n".join(lines)}]


def _permission_detail(request: dict, tool_input: dict) -> str:
    """The call, and what Claude Code itself says about it: the AI writes its own description."""
    notes = {name: request[name] for name in PERMISSION_NOTES if request.get(name)}

    return "\n\n".join(part for part in (_detail(tool_input), ai.fields_text(notes)) if part)


def _result_text(content) -> str:
    if isinstance(content, str):
        return content

    return "\n".join(block.get("text", f"[{block.get('type')}]") for block in content or [] if isinstance(block, dict))


def _rule_text(rule: dict) -> str:
    return f"{rule.get('toolName')}({rule['ruleContent']})" if rule.get("ruleContent") else str(rule.get("toolName"))


def _suggestion_text(suggestion: dict) -> str:
    """What Claude's "don't ask again" would change, in Claude's own words."""
    kind = suggestion.get("type")
    if kind == "addRules":
        subject = ", ".join(_rule_text(rule) for rule in suggestion.get("rules") or [])
    elif kind == "setMode":
        subject = str(suggestion.get("mode"))
    elif kind == "addDirectories":
        subject = ", ".join(suggestion.get("directories") or [])
    else:
        subject = str(kind)

    return f"{subject} [{suggestion['destination']}]" if suggestion.get("destination") else subject


def _response(request_id: str, answer: dict) -> dict:
    return {"type": "control_response", "response": {"subtype": "success", "request_id": request_id, "response": answer}}


def _refusal(request_id: str) -> dict:
    error = "wfm doesn't support this request"

    return {"type": "control_response", "response": {"subtype": "error", "request_id": request_id, "error": error}}


def _unknown(what: str) -> dict:
    return {"kind": "note", "text": f"Claude Code sent a message this version of wfm doesn't know: {what}", "unknown": True}


def _denial(tool: str, why: str) -> str:
    """Says that it was the user: Claude takes a bare reason for an error of the tool."""
    if why:
        return USER_WORDS.format(why)

    return KEEP_PLANNING if tool == PLAN_TOOL else DENIED


def _questions(tool_input: dict) -> tuple[AskedQuestion, ...]:
    """Claude knows its questions by their text, so the text is the id."""
    return tuple(
        AskedQuestion(asked["question"], asked["question"],
                      tuple((option["label"], option.get("description") or "") for option in asked.get("options") or []),
                      asked.get("multiSelect") is True)
        for asked in tool_input.get("questions") or []
    )


def _question(request_id: str, request: dict) -> Question:
    tool = str(request.get("tool_name"))
    tool_input = request.get("input") or {}
    if tool == ASK_USER_TOOL:
        return Question(request_id, ai.QUESTIONS, questions=_questions(tool_input))
    if tool == PLAN_TOOL:
        return Question(request_id, ai.PLAN, detail=str(tool_input.get("plan") or ""), can_say_why=True,
                        choices=(Choice(ai.ALLOW), Choice(ai.DENY)))

    suggestions = request.get("permission_suggestions") or []
    always = [Choice(ai.ALLOW_ALWAYS, "; ".join(_suggestion_text(one) for one in suggestions))] if suggestions else []
    why = tool_input.get("description") or request.get("description") or ""

    changes = ()
    if ACTIONS.get(tool) == ai.EDIT and "edits" not in tool_input:
        changes = tuple(_changes(tool_input))
        tool_input = {name: value for name, value in tool_input.items() if name not in EDIT_FIELDS}

    return Question(request_id, ai.PERMISSION, title=tool, detail=_permission_detail(request, tool_input), why=str(why),
                    choices=(Choice(ai.ALLOW), *always, Choice(ai.DENY)), can_say_why=True,
                    tool=request.get("tool_use_id"), changes=changes)


def _tokens_sent(usage: dict) -> int:
    names = ("input_tokens", "cache_read_input_tokens", "cache_creation_input_tokens")

    return sum(usage.get(name) or 0 for name in names)


def _info(answer: dict) -> AiInfo:
    models = tuple(
        Model(model["value"], model.get("displayName") or model["value"], model.get("description") or "",
              tuple(model.get("supportedEffortLevels") or ()))
        for model in answer.get("models") or [] if model.get("value") and model["value"] != DEFAULT_MODEL
    )
    commands = tuple((command["name"], command.get("description") or "")
                     for command in answer.get("commands") or [] if command.get("name"))

    default = next((model for model in answer.get("models") or [] if model.get("value") == DEFAULT_MODEL), {})

    return AiInfo(models, tuple(default.get("supportedEffortLevels") or ()), commands)


class ClaudeAdapter:
    left_out_variables = LEFT_OUT_VARIABLES

    def __init__(self, options: ChatOptions):
        self._options = options
        self._numbers = itertools.count(1)
        self._asked: dict[str, dict] = {}
        self._own_requests: dict[str, str] = {}
        self._failure: str | None = None
        self._resets_at: int | None = None
        self._was_interrupted = False
        self._subagents: set[str] = set()
        self._conversation: str | None = None
        self._todo: dict[str, dict] = {item["id"]: dict(item) for item in options.todo}
        self._new_todos: dict[str, dict] = {}
        self._used_tokens: int | None = None
        self.info: AiInfo | None = None

    def command(self) -> list[str]:
        options = self._options
        command = list(CHAT_COMMAND)
        if options.mode == ai.PLAN_MODE:
            command += ["--permission-mode", PLAN_FLAG]
        elif options.permissions in PERMISSION_FLAGS:
            command += ["--permission-mode", PERMISSION_FLAGS[options.permissions]]
        if options.model:
            command += ["--model", options.model]
        if options.effort:
            command += ["--effort", options.effort]
        if options.conversation:
            command += ["--resume", options.conversation]
        for folder in options.extra_folders:
            command += ["--add-dir", str(folder)]

        return command

    @staticmethod
    def info_command() -> list[str]:
        """Without the user's plugins and hooks: asking for the models must not run anything of theirs."""
        return [*CHAT_COMMAND, "--safe-mode"]

    def environment(self) -> dict[str, str]:
        return dict(ENVIRONMENT)

    def _request(self, subtype: str, **values) -> dict:
        request_id = f"wfm-{next(self._numbers)}"
        self._own_requests[request_id] = subtype

        return {"type": "control_request", "request_id": request_id, "request": {"subtype": subtype, **values}}

    def begin(self) -> list[dict]:
        return [self._request("initialize", hooks=None)]

    def ask_info(self) -> list[dict]:
        return self.begin()

    def must_be_understood(self, message: dict) -> bool:
        return message.get("type") in ("control_request", "result")

    def has_lost_conversation(self, errors: str) -> bool:
        return NO_CONVERSATION_WORDS in errors

    def say(self, text: str) -> list[dict]:
        message = {"role": "user", "content": [{"type": "text", "text": text}]}

        return [{"type": "user", "message": message, "parent_tool_use_id": None}]

    def interrupt(self) -> list[dict] | None:
        self._was_interrupted = True

        return [self._request("interrupt")]

    def stop_background(self, item_id: str) -> list[dict]:
        return [self._request("stop_task", task_id=item_id)]

    def set_mode(self, mode: str) -> list[dict]:
        usual_mode = PERMISSION_FLAGS.get(self._options.permissions, DEFAULT_MODE)

        return [self._request("set_permission_mode", mode=PLAN_FLAG if mode == ai.PLAN_MODE else usual_mode)]

    def set_model(self, model: str | None, effort: str | None) -> list[dict]:
        """Claude takes the effort only when it starts, so a new effort counts from the next start."""
        return [self._request("set_model", model=model or DEFAULT_MODEL)]

    def run_command(self, name: str, arguments: str = "") -> list[dict]:
        return self.say(f"/{name} {arguments}".strip())

    def answer(self, question_id: str, answer: Answer) -> list[dict]:
        request = self._asked.pop(question_id)
        tool = request.get("tool_name")
        tool_input = request.get("input") or {}
        if answer.choice == ai.DENY:
            decision = {"behavior": "deny", "message": _denial(tool, answer.why)}
        elif tool == ASK_USER_TOOL:
            answers = {text: ", ".join(picked) for text, picked in answer.answers.items()}
            decision = {"behavior": "allow", "updatedInput": {**tool_input, "answers": answers}}
        else:
            decision = {"behavior": "allow", "updatedInput": tool_input}
            if answer.choice == ai.ALLOW_ALWAYS:
                decision["updatedPermissions"] = request.get("permission_suggestions") or []

        return [_response(question_id, decision)]

    def read(self, message: dict) -> tuple[list[dict], list[dict]]:
        kind = message.get("type")
        if kind == "control_request":
            return self._read_request(message)

        readers = {"control_response": self._read_response, "control_cancel_request": self._read_cancel,
                   "system": self._read_system, "assistant": self._read_assistant, "user": self._read_user,
                   "result": self._read_result, "stream_event": self._read_stream,
                   "rate_limit_event": self._read_limit}
        if kind in readers:
            return readers[kind](message), []

        return ([] if kind in QUIET_TYPES else [_unknown(str(kind))]), []

    def _read_request(self, message: dict) -> tuple[list[dict], list[dict]]:
        request_id = message["request_id"]
        request = message.get("request") or {}
        if request.get("subtype") != "can_use_tool":
            return [_unknown(f"request {request.get('subtype')}")], [_refusal(request_id)]

        self._asked[request_id] = request

        return [{"kind": "asks", "question": _question(request_id, request)}], []

    def _read_cancel(self, message: dict) -> list[dict]:
        request_id = message.get("request_id")
        self._asked.pop(request_id, None)

        return [{"kind": "questionGone", "id": request_id}]

    def _read_response(self, message: dict) -> list[dict]:
        response = message.get("response") or {}
        subtype = self._own_requests.pop(response.get("request_id"), None)
        if response.get("subtype") == "error":
            return [{"kind": "note", "text": f"Claude Code refused {subtype}: {response.get('error')}"}]
        if subtype == "initialize":
            self.info = _info(response.get("response") or {})

        return []

    def _read_system(self, message: dict) -> list[dict]:
        subtype = message.get("subtype")
        if subtype == "init":
            is_new = message.get("session_id") != self._conversation
            self._conversation = message.get("session_id")
            started = {"kind": "started", "conversation": self._conversation, "model": message.get("model")}
            return [*([started] if is_new else []), {"kind": "turnStarted"}]
        if subtype == "task_started" and message.get("task_type") in SUBAGENT_TASKS:
            self._subagents.add(message.get("task_id"))
            return [{"kind": "subagentStarted", "id": message.get("task_id"), "title": message.get("description") or "",
                     "tool": message.get("tool_use_id")}]
        if subtype == "background_tasks_changed":
            return [{"kind": "background", "items": [
                {"id": task.get("task_id"), "title": str(task.get("description") or task.get("task_type") or "")}
                for task in message.get("tasks") or [] if task.get("task_type") not in SUBAGENT_TASKS]}]
        if subtype == "task_notification":
            if message.get("task_id") not in self._subagents:
                return []
            self._subagents.discard(message.get("task_id"))
            return [{"kind": "subagentEnded", "id": message.get("task_id"), "title": message.get("summary") or ""}]
        if subtype == "permission_denied":
            return [{"kind": "refused", "title": str(message.get("tool_name")), "text": str(message.get("message") or "")}]
        if subtype == "compact_boundary":
            return [{"kind": "compacted"}]
        if subtype == "conversation_reset":
            return [{"kind": "cleared"}]

        return [] if subtype in QUIET_SUBTYPES else [_unknown(f"system {subtype}")]

    def _read_assistant(self, message: dict) -> list[dict]:
        """A message about an error says the same as the turn's end, so only that one shows."""
        if message.get("error"):
            self._failure = str(message["error"])
            return []
        content = message.get("message") or {}
        subagent = message.get("parent_tool_use_id")
        if not subagent and content.get("usage"):
            self._used_tokens = _tokens_sent(content["usage"]) + (content["usage"].get("output_tokens") or 0)
        events = []
        for block in content.get("content") or []:
            if block.get("type") == "tool_use":
                events += self._read_tool(block, subagent)
            elif block.get("type") == "text" and not subagent:
                events.append({"kind": "text", "text": block["text"]})
            elif block.get("type") == "thinking" and not subagent:
                events.append({"kind": "thinking", "text": block.get("thinking") or ""})

        return events

    def _read_tool(self, block: dict, subagent: str | None) -> list[dict]:
        name, tool_input = block["name"], block.get("input") or {}
        if name in HIDDEN_TOOLS:
            return [] if subagent else self._read_todo(block["id"], name, tool_input)
        action = ACTIONS.get(name, ai.OTHER)
        started = {"kind": "toolStarted", "id": block["id"], "name": name, "action": action, "title": _title(tool_input),
                   "subagent": subagent}
        if action == ai.EDIT:
            started["changes"] = _changes(tool_input)
        if action == ai.DELEGATE:
            started |= {"agent": str(tool_input.get("subagent_type") or ""), "title": str(tool_input.get("description") or "")}

        return [started]

    def _read_todo(self, tool_id: str, name: str, tool_input: dict) -> list[dict]:
        """A new item gets its number only in the tool's result, so it waits for that."""
        if name == TODO_CREATE_TOOL:
            self._new_todos[tool_id] = {"text": str(tool_input.get("subject") or ""), "state": "todo"}
            return []
        if name == TODO_LIST_TOOL:
            self._todo = {str(number): {"id": str(number), "text": str(item.get("content") or ""),
                                        "state": TODO_STATES.get(item.get("status"), "todo")}
                          for number, item in enumerate(tool_input.get("todos") or [])}
            return self._todo_event()
        item = self._todo.get(str(tool_input.get("taskId")))
        if name != TODO_UPDATE_TOOL or not item:
            return []
        if tool_input.get("status") == TODO_DELETED:
            del self._todo[item["id"]]
        else:
            item["state"] = TODO_STATES.get(tool_input.get("status"), item["state"])
            item["text"] = str(tool_input.get("subject") or item["text"])

        return self._todo_event()

    def _todo_event(self) -> list[dict]:
        return [{"kind": "todo", "items": [dict(item) for item in self._todo.values()]}]

    def _read_user(self, message: dict) -> list[dict]:
        content = (message.get("message") or {}).get("content")
        events = []
        for block in content if isinstance(content, list) else []:
            if isinstance(block, dict) and block.get("type") == "tool_result":
                events += self._read_tool_result(block, message.get("tool_use_result"))

        return events

    def _read_tool_result(self, block: dict, result) -> list[dict]:
        """A call the user stopped has no result of its own: Claude only sends a note to itself."""
        output = _result_text(block.get("content"))
        new_todo = self._new_todos.pop(block.get("tool_use_id"), None)
        if new_todo:
            created = CREATED_TODO.search(output)
            if not created:
                return []
            self._todo[created[1]] = {"id": created[1], **new_todo}
            return self._todo_event()

        is_failed = block.get("is_error") is True
        if is_failed and self._was_interrupted:
            return []
        exit_code = EXIT_CODE.match(output) if is_failed else None
        ended = {"kind": "toolEnded", "id": block.get("tool_use_id"), "failed": is_failed,
                 "output": output[exit_code.end():] if exit_code else output}
        if exit_code:
            ended["exitCode"] = int(exit_code[1])
        changes = _real_changes(result)
        if changes:
            ended["changes"] = changes

        return [ended]

    def _read_stream(self, message: dict) -> list[dict]:
        delta = (message.get("event") or {}).get("delta") or {}
        if message.get("parent_tool_use_id") or delta.get("type") != "text_delta":
            return []

        return [{"kind": "textPart", "text": delta["text"]}]

    def _read_limit(self, message: dict) -> list[dict]:
        limit = message.get("rate_limit_info") or {}
        if limit.get("status") == "rejected":
            self._resets_at = limit.get("resetsAt")

        return []

    def _read_result(self, message: dict) -> list[dict]:
        usage = message.get("usage") or {}
        windows = [model.get("contextWindow") for model in (message.get("modelUsage") or {}).values()]
        usage_event = {"kind": "usage", "input": _tokens_sent(usage), "output": usage.get("output_tokens") or 0,
                       "cost": message.get("total_cost_usd"), "used": self._used_tokens,
                       "context": max((window for window in windows if window), default=None)}
        failure, self._failure = self._failure, None
        was_interrupted, self._was_interrupted = self._was_interrupted, False
        is_failed = message.get("is_error") is True or message.get("subtype") != "success"
        if not is_failed:
            return [usage_event, {"kind": "turnEnded", "state": ai.DONE}]
        if was_interrupted:
            return [usage_event, {"kind": "turnEnded", "state": ai.INTERRUPTED}]

        problems = message.get("errors") or [message.get("result") or message.get("subtype")]
        error = "\n".join(str(problem) for problem in problems)
        reason = ai.NO_CONVERSATION if NO_CONVERSATION_WORDS in error else REASON_OF_ERROR.get(failure)
        resets_at = self._resets_at if reason == ai.LIMIT else None

        return [usage_event,
                {"kind": "turnEnded", "state": ai.FAILED, "reason": reason, "error": error, "resetsAt": resets_at}]
