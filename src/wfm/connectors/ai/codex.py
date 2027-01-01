"""Codex as `codex app-server`: JSON-RPC lines in both directions (docs/architecture/test-findings.md)."""

from __future__ import annotations

import itertools
import json
from pathlib import Path

from wfm import __version__
from wfm.core import ai, diffs
from wfm.core.ai import AiInfo, Answer, AskedQuestion, ChatOptions, Choice, CommandNotSupported, Model, Question
from wfm.core.processes import IS_WINDOWS

COMMAND = ["codex", "app-server"]
PERMISSION_FIELDS = {
    ai.FOLLOW_AI: {},
    ai.ALWAYS_ASK: {"approvalPolicy": "untrusted", "approvalsReviewer": "user"},
    ai.AUTO: {"approvalPolicy": "on-request", "approvalsReviewer": "auto_review"},
}
PLAN_MODE = "plan"
NO_CONVERSATION_WORDS = "no rollout found"
APPROVAL_FIELDS = ("additionalPermissions", "networkApprovalContext", "grantRoot")
"""What an approval allows besides the command or the change itself."""
MESSAGE_QUESTIONS = "messageQuestions"
"""Codex asks in two ways: a request that waits, or questions on its last message, answered by the next one."""
DEFAULT_MODE = "default"
IMPLEMENT_PLAN = "Implement the plan."
KEEP_PLANNING = "Keep planning. Ask me what to change."
METHOD_NOT_FOUND = -32601
SANDBOX_NOT_SET_UP = "notConfigured"
FULL_PERCENT = 100
REASON_OF_ERROR = {"usageLimitExceeded": ai.LIMIT, "unauthorized": ai.LOGIN, "modelNotFound": ai.MODEL}
COMMANDS = {"compact": "Summarize the conversation to free context", "review": "Review the uncommitted changes"}

COMMAND_APPROVAL = "item/commandExecution/requestApproval"
FILE_APPROVAL = "item/fileChange/requestApproval"
PERMISSIONS_APPROVAL = "item/permissions/requestApproval"
USER_INPUT = "item/tool/requestUserInput"
MCP_QUESTION = "mcpServer/elicitation/request"

ACCEPT = "accept"
ACCEPT_FOR_SESSION = "acceptForSession"
ACCEPT_WITH_RULE = "acceptWithExecpolicyAmendment"
DECLINE = "decline"
USUAL_DECISIONS = (ACCEPT, ACCEPT_FOR_SESSION, DECLINE)

TODO_STATES = {"pending": "todo", "inProgress": "running", "completed": "done"}
ITEM_ACTIONS = {"fileChange": ai.EDIT, "webSearch": ai.SEARCH, "imageView": ai.READ}
COMMAND_ACTIONS = {"read": ai.READ, "listFiles": ai.READ, "search": ai.SEARCH}
BACKGROUND_LIST = "thread/backgroundTerminals/list"
BACKGROUND_STOP = "thread/backgroundTerminals/terminate"
STEER = "turn/steer"
START_TURN = "turn/start"

INFO_METHODS = ("model/list", "skills/list", "windowsSandbox/readiness")
START_METHODS = ("initialize", "thread/start", "thread/resume", "turn/start")
TOOL_ITEMS = ("commandExecution", "fileChange", "mcpToolCall", "webSearch", "dynamicToolCall", "imageView",
              "imageGeneration")
QUIET_ITEMS = ("userMessage", "hookPrompt", "functionCallOutput", "enteredReviewMode", "exitedReviewMode", "sleep",
               "collabAgentToolCall")
QUIET_METHODS = (
    "thread/started", "thread/status/changed", "thread/name/updated", "thread/settings/updated",
    "thread/readState/changed", "thread/closed", "thread/compacted", "thread/goal/cleared", "turn/diff/updated", "skills/changed",
    "hook/started", "hook/completed", "item/plan/delta", "item/reasoning/summaryTextDelta",
    "item/reasoning/summaryPartAdded", "item/reasoning/textDelta", "item/commandExecution/outputDelta",
    "item/commandExecution/terminalInteraction", "item/fileChange/outputDelta", "item/fileChange/patchUpdated",
    "item/mcpToolCall/progress", "item/autoApprovalReview/started", "mcpServer/startupStatus/updated",
    "account/updated", "app/list/updated", "remoteControl/status/changed", "project/changed", "thread/project/updated",
    "model/verification", "turn/moderationMetadata",
)
NOTE_METHODS = ("warning", "guardianWarning", "deprecationNotice", "configWarning")


def _note(text: str, unknown: bool = False) -> dict:
    return {"kind": "note", "text": text, **({"unknown": True} if unknown else {})}


def _unknown(what: str) -> dict:
    return _note(f"Codex sent a message this version of wfm doesn't know: {what}", unknown=True)


def _refused(title: str, text: str) -> dict:
    return {"kind": "refused", "title": title, "text": text}


def _failed(error: str, reason: str | None, resets_at: int | None = None) -> dict:
    return {"kind": "turnEnded", "state": ai.FAILED, "reason": reason, "error": error, "resetsAt": resets_at}


def _changes(item: dict) -> list[dict]:
    """Codex gives the whole content of a new or deleted file, and hunks for a changed one."""
    changes = []
    for change in item.get("changes") or []:
        kind, diff = (change.get("kind") or {}).get("type"), change.get("diff") or ""
        is_content = kind in ("add", "delete") and not diff.startswith("@@")
        changes.append({"path": str(change.get("path")),
                        "diff": diffs.whole_file(diff, is_removed=kind == "delete") if is_content else diff})

    return changes


def _action(item: dict) -> str:
    """A command that only reads or searches counts as that, as in Codex's own terminal."""
    if item["type"] != "commandExecution":
        return ITEM_ACTIONS.get(item["type"], ai.OTHER)
    parsed = {COMMAND_ACTIONS.get(action.get("type"), ai.RUN) for action in item.get("commandActions") or []}

    return parsed.pop() if len(parsed) == 1 else ai.RUN


def _item_title(item: dict) -> str:
    if item["type"] == "commandExecution":
        actions = item.get("commandActions") or []
        if _action(item) != ai.RUN:
            return ", ".join(str(action.get("query") or action.get("name") or action.get("path") or action.get("command"))
                             for action in actions)
        return str((actions[0].get("command") if len(actions) == 1 else None) or item.get("command") or "")
    if item["type"] == "fileChange":
        return ", ".join(str(change.get("path")) for change in item.get("changes") or [])

    return str(item.get("tool") or item.get("query") or item.get("path") or "")


def _item_output(item: dict) -> str:
    if item["type"] == "commandExecution":
        return item.get("aggregatedOutput") or ""
    if item["type"] == "fileChange":
        return ""
    result = item.get("error") or item.get("result")

    return json.dumps(result, ensure_ascii=False) if result else ""


def _decisions(parameters: dict) -> tuple[dict, tuple[Choice, ...]]:
    """The answers Codex offers: what to send back for each choice, and the choices for the page.
    Deny is always a decline, also when Codex lists only cancel: cancel would end its whole turn."""
    offered = parameters.get("availableDecisions") or USUAL_DECISIONS
    decisions, choices = {}, []
    for decision in offered:
        if decision == ACCEPT:
            choice = Choice(ai.ALLOW)
        elif decision == ACCEPT_FOR_SESSION:
            choice = Choice(ai.ALLOW_FOR_SESSION)
        elif isinstance(decision, dict) and ACCEPT_WITH_RULE in decision:
            choice = Choice(ai.ALLOW_ALWAYS, " ".join(decision[ACCEPT_WITH_RULE]["execpolicy_amendment"]))
        else:
            continue
        if choice.id not in decisions:
            decisions[choice.id] = decision
            choices.append(choice)
    decisions[ai.DENY] = DECLINE

    return decisions, (*choices, Choice(ai.DENY))


def _questions(parameters: dict) -> tuple[AskedQuestion, ...]:
    return tuple(
        AskedQuestion(asked["id"], asked["question"],
                      tuple((option["label"], option.get("description") or "") for option in asked.get("options") or []))
        for asked in parameters.get("questions") or []
    )


def _efforts(model: dict) -> tuple[str, ...]:
    return tuple(option["reasoningEffort"] for option in model.get("supportedReasoningEfforts") or [])


def _info(answers: dict[str, dict]) -> AiInfo:
    listed = answers["model/list"].get("data") or []
    models = tuple(
        Model(model["model"], model.get("displayName") or model["model"], model.get("description") or "", _efforts(model))
        for model in listed if not model.get("hidden")
    )
    default = next((model for model in listed if model.get("isDefault")), {})
    skills = [(skill["name"], skill.get("description") or "")
              for entry in answers["skills/list"].get("data") or [] for skill in entry.get("skills") or []
              if skill.get("enabled")]
    needs_sandbox = answers.get("windowsSandbox/readiness", {}).get("status") == SANDBOX_NOT_SET_UP

    return AiInfo(models, _efforts(default), (*COMMANDS.items(), *skills), needs_sandbox)


class CodexAdapter:
    left_out_variables = ()

    def __init__(self, options: ChatOptions):
        self._options = options
        self._mode = options.mode
        self._model = options.model
        self._effort = options.effort
        self._numbers = itertools.count(1)
        self._own_requests: dict[int, str] = {}
        self._steered: dict[int, list[dict]] = {}
        self._background: list[dict] = []
        self._subagent_turns: dict[str, str] = {}
        self._is_turn_starting = False
        self._is_interrupt_wanted = False
        self._stopped_items: set[str] = set()
        self._left_items: set[str] = set()
        self._asked: dict[str, dict] = {}
        self._waiting_texts: list[str] = []
        self._running_items: dict[str, dict] = {}
        self._limits: dict = {}
        self._thread: str | None = None
        self._turn: str | None = None
        self._last_error: dict | None = None
        self._plan: str | None = None
        self._message_questions: list[dict] = []
        self._wants_only_info = False
        self._info_answers: dict[str, dict] = {}
        self.info: AiInfo | None = None

    def command(self) -> list[str]:
        return list(COMMAND)

    @staticmethod
    def info_command() -> list[str]:
        return list(COMMAND)

    def environment(self) -> dict[str, str]:
        return {}

    def _request(self, method: str, parameters: dict | None = None) -> dict:
        number = next(self._numbers)
        self._own_requests[number] = method

        return {"id": number, "method": method, "params": parameters or {}}

    def begin(self) -> list[dict]:
        client = {"name": "wfm", "title": "wfm", "version": __version__}

        return [self._request("initialize", {"clientInfo": client, "capabilities": {"experimentalApi": True}})]

    def ask_info(self) -> list[dict]:
        self._wants_only_info = True

        return self.begin()

    def must_be_understood(self, message: dict) -> bool:
        return "id" in message or message.get("method") == "turn/completed"

    def has_lost_conversation(self, errors: str) -> bool:
        """Codex says so in its answer to thread/resume instead of ending."""
        return False

    def _open_thread(self) -> dict:
        options = self._options
        parameters = {"cwd": str(options.folder), **PERMISSION_FIELDS[options.permissions]}
        if options.extra_folders:
            parameters["runtimeWorkspaceRoots"] = [str(folder) for folder in (options.folder, *options.extra_folders)]
        if options.model:
            parameters["model"] = options.model
        if options.extra_rules:
            parameters["developerInstructions"] = options.extra_rules
        if options.conversation:
            return self._request("thread/resume", {**parameters, "threadId": options.conversation, "excludeTurns": True})

        return self._request("thread/start", parameters)

    def say(self, text: str) -> list[dict]:
        """Before the thread is open, or while a turn is starting, the text waits; during a turn it goes into that turn."""
        if not self._thread or self._is_turn_starting:
            self._waiting_texts.append(text)
            return []
        user_input = [{"type": "text", "text": text}]
        if self._turn:
            steer = self._request(STEER, {"threadId": self._thread, "input": user_input, "expectedTurnId": self._turn})
            self._steered[steer["id"]] = user_input
            return [steer]

        return [self._start_turn(user_input)]

    def _start_turn(self, user_input: list[dict]) -> dict:
        parameters = {"threadId": self._thread, "input": user_input}
        if self._model:
            parameters["model"] = self._model
        if self._effort:
            parameters["effort"] = self._effort
        had_plan_mode = self._options.mode == ai.PLAN_MODE or self._mode == ai.PLAN_MODE
        if self._model and had_plan_mode:
            settings = {"model": self._model, "reasoning_effort": self._effort, "developer_instructions": None}
            mode = PLAN_MODE if self._mode == ai.PLAN_MODE else DEFAULT_MODE
            parameters["collaborationMode"] = {"mode": mode, "settings": settings}

        self._is_turn_starting = True

        return self._request(START_TURN, parameters)

    def interrupt(self) -> list[dict] | None:
        """A turn that is only starting has no id yet, so it is interrupted once it has. Codex lets the turn's commands run
        on, so wfm ends them after it."""
        if self._is_turn_starting:
            self._is_interrupt_wanted = True
            return []
        if not self._turn:
            return None
        self._stopped_items = set(self._running_items) - self._left_items

        return [self._request("turn/interrupt", {"threadId": self._thread, "turnId": self._turn})]

    def stop_background(self, item_id: str) -> list[dict]:
        if item_id in self._subagent_turns:
            return [self._request("turn/interrupt", {"threadId": item_id, "turnId": self._subagent_turns[item_id]})]

        return [self._request(BACKGROUND_STOP, {"threadId": self._thread, "processId": item_id}), self._ask_background()]

    def _ask_background(self) -> dict:
        return self._request(BACKGROUND_LIST, {"threadId": self._thread})

    def set_mode(self, mode: str) -> list[dict]:
        """Counts from the next message."""
        self._mode = mode

        return []

    def set_model(self, model: str | None, effort: str | None) -> list[dict]:
        """Counts from the next message."""
        self._model = model or self._model
        self._effort = effort

        return []

    def run_command(self, name: str, arguments: str = "") -> list[dict]:
        if name == "compact":
            return [self._request("thread/compact/start", {"threadId": self._thread})]
        if name == "review":
            target = {"type": "custom", "instructions": arguments} if arguments else {"type": "uncommittedChanges"}
            return [self._request("review/start", {"threadId": self._thread, "target": target})]

        raise CommandNotSupported(name)

    def answer(self, question_id: str, answer: Answer) -> list[dict]:
        asked = self._asked.pop(question_id)
        if asked["method"] == MESSAGE_QUESTIONS:
            return self.say("\n".join(f"{title}: {', '.join(picked)}" for title, picked in answer.answers.items()))
        if asked["method"] != PLAN_MODE:
            return [{"id": asked["id"], "result": self._result_for(asked, answer)}]
        if answer.choice == ai.DENY:
            return self.say(answer.why or KEEP_PLANNING)
        self._mode = ai.NORMAL_MODE

        return self.say(IMPLEMENT_PLAN)

    @staticmethod
    def _result_for(asked: dict, answer: Answer) -> dict:
        is_denied = answer.choice == ai.DENY
        if asked["method"] == USER_INPUT:
            return {"answers": {name: {"answers": picked} for name, picked in answer.answers.items()}}
        if asked["method"] == MCP_QUESTION:
            return {"action": DECLINE if is_denied else ACCEPT, "content": None if is_denied else {}}
        if asked["method"] == PERMISSIONS_APPROVAL:
            scope = "session" if answer.choice == ai.ALLOW_FOR_SESSION else "turn"
            return {"permissions": {} if is_denied else asked["params"]["permissions"], "scope": scope}

        return {"decision": asked["decisions"][answer.choice]}

    def read(self, message: dict) -> tuple[list[dict], list[dict]]:
        happened, replies = self._read(message)
        if self._turn and self._is_turn_starting:
            replies = replies + self._on_turn_started()

        return happened, replies

    def _on_turn_started(self) -> list[dict]:
        """Sends what waited for the turn's id."""
        self._is_turn_starting = False
        texts, self._waiting_texts = self._waiting_texts, []
        messages = [message for text in texts for message in self.say(text)]
        if self._is_interrupt_wanted:
            self._is_interrupt_wanted = False
            messages += self.interrupt() or []

        return messages

    def _read(self, message: dict) -> tuple[list[dict], list[dict]]:
        if "method" in message and "id" in message:
            return self._read_request(message)
        if "method" in message:
            happened = self._read_notification(message["method"], message.get("params") or {})
            return happened, self._after_notification(message["method"])

        method = self._own_requests.pop(message.get("id"), None)
        steered = self._steered.pop(message.get("id"), None)
        if "error" in message and steered:
            self._turn = None
            return [], [self._start_turn(steered)]
        if "error" in message:
            return self._read_refusal(method, message["error"] or {}), []

        return self._read_result(method, message.get("result") or {})

    def _after_notification(self, method: str) -> list[dict]:
        """Codex doesn't tell which commands run on by themselves, so wfm asks after each turn and when one ends."""
        is_between_turns = self._thread is not None and self._turn is None
        if method == "turn/completed" and is_between_turns:
            return [self._ask_background()]
        if method == "item/completed" and is_between_turns and self._background:
            return [self._ask_background()]

        return []

    def _read_background(self, result: dict) -> tuple[list[dict], list[dict]]:
        """During a turn the list also holds the commands of that turn, which aren't left running yet."""
        terminals = result.get("data") or []
        stopped = [terminal for terminal in terminals if terminal.get("itemId") in self._stopped_items]
        is_between_turns = self._turn is None and not self._is_turn_starting
        left = [terminal for terminal in terminals
                if terminal not in stopped and (is_between_turns or terminal.get("itemId") in self._left_items)]
        self._left_items = {terminal.get("itemId") for terminal in left}
        self._background = [{"id": terminal["processId"], "title": terminal.get("command") or "",
                             "tool": terminal.get("itemId")} for terminal in left]
        self._stopped_items = set()
        stops = [self._request(BACKGROUND_STOP, {"threadId": self._thread, "processId": terminal["processId"]})
                 for terminal in stopped]

        return [{"kind": "background", "items": self._background}], stops

    def _read_refusal(self, method: str | None, error: dict) -> list[dict]:
        text = str(error.get("message") or error)
        if method in INFO_METHODS:
            self._add_info(method, {})
        if method == BACKGROUND_LIST:
            return []
        if method == START_TURN:
            self._is_turn_starting = self._is_interrupt_wanted = False
        if method in START_METHODS:
            is_lost = method == "thread/resume" and NO_CONVERSATION_WORDS in text
            return [_failed(text, ai.NO_CONVERSATION if is_lost else None)]

        return [_note(f"Codex refused {method}: {text}")]

    def _read_result(self, method: str | None, result: dict) -> tuple[list[dict], list[dict]]:
        if method == "initialize":
            requests = self._info_requests() if self._wants_only_info else [self._open_thread()]
            return [], [{"method": "initialized"}, *requests]
        if method in ("thread/start", "thread/resume"):
            self._thread = result["thread"]["id"]
            self._model = self._model or result.get("model")
            texts, self._waiting_texts = self._waiting_texts, []
            started = {"kind": "started", "conversation": self._thread, "model": result.get("model")}
            return [started], self.say("\n\n".join(texts)) if texts else []
        if method in INFO_METHODS:
            self._add_info(method, result)
        if method == BACKGROUND_LIST:
            return self._read_background(result)
        if method == START_TURN and not self._turn:
            self._turn = (result.get("turn") or {}).get("id")

        return [], []

    def _info_requests(self) -> list[dict]:
        requests = [self._request("model/list"), self._request("skills/list", {"cwds": [str(self._options.folder)]})]
        if IS_WINDOWS:
            requests.append(self._request("windowsSandbox/readiness"))

        return requests

    def _add_info(self, method: str, result: dict) -> None:
        """Keeps one answer; `info` is there once every question has its answer."""
        self._info_answers[method] = result
        if not self._own_requests:
            self.info = _info(self._info_answers)

    def _read_request(self, message: dict) -> tuple[list[dict], list[dict]]:
        """What Codex wants to know. What wfm can't show is refused at once, so Codex never waits for nothing."""
        method, parameters = message["method"], message.get("params") or {}
        asked = {"id": message["id"], "method": method, "params": parameters}
        if method in (COMMAND_APPROVAL, FILE_APPROVAL):
            asked["decisions"], choices = _decisions(parameters)
            question = self._approval(asked, choices)
        elif method == PERMISSIONS_APPROVAL:
            detail = ai.fields_text({name: parameters.get(name) for name in ("permissions", "cwd")})
            choices = (Choice(ai.ALLOW), Choice(ai.ALLOW_FOR_SESSION), Choice(ai.DENY))
            question = Question(str(message["id"]), ai.PERMISSION, "Permissions", detail,
                                str(parameters.get("reason") or ""), choices)
        elif method == USER_INPUT:
            if any(one.get("isSecret") for one in parameters.get("questions") or []):
                refused = _refused("requestUserInput", "Codex asked for a secret. wfm never asks for passwords or keys.")
                return [refused], [{"id": message["id"], "result": {"answers": {}}}]
            question = Question(str(message["id"]), ai.QUESTIONS, questions=_questions(parameters))
        elif method == MCP_QUESTION:
            is_yes_or_no = "requestedSchema" in parameters and not parameters["requestedSchema"].get("properties")
            server, text = str(parameters.get("serverName")), str(parameters.get("message") or "")
            if not is_yes_or_no:
                return [_refused(server, text)], [{"id": message["id"], "result": {"action": DECLINE, "content": None}}]
            about = parameters.get("_meta") or {}
            detail = "\n\n".join(part for part in (text, ai.fields_text(about.get("tool_params") or about)) if part)
            question = Question(str(message["id"]), ai.PERMISSION, server, detail,
                                choices=(Choice(ai.ALLOW), Choice(ai.DENY)))
        else:
            error = {"code": METHOD_NOT_FOUND, "message": "wfm doesn't support this request"}
            return [_unknown(method)], [{"id": message["id"], "error": error}]

        self._asked[question.id] = asked

        return [{"kind": "asks", "question": question}], []

    def _approval(self, asked: dict, choices: tuple[Choice, ...]) -> Question:
        parameters = asked["params"]
        is_command = asked["method"] == COMMAND_APPROVAL
        main = str(parameters.get("command") or "") if is_command else ""
        changes = [] if is_command else _changes(self._running_items.get(parameters.get("itemId"), {}))
        others = {name: parameters[name] for name in APPROVAL_FIELDS if parameters.get(name)}
        folder = parameters.get("cwd")
        if folder and Path(folder) != self._options.folder:
            others["cwd"] = folder
        detail = "\n\n".join(part for part in (main, ai.fields_text(others)) if part)
        if not detail and not changes:
            detail = ai.fields_text(parameters)

        return Question(str(asked["id"]), ai.PERMISSION, "Shell" if is_command else "Edit", detail,
                        str(parameters.get("reason") or ""), choices, tool=parameters.get("itemId"), changes=tuple(changes))

    def _is_own_thread(self, parameters: dict) -> bool:
        """A subagent has a thread of its own."""
        return parameters.get("threadId") in (None, self._thread)

    def _read_notification(self, method: str, parameters: dict) -> list[dict]:
        if method in ("item/started", "item/completed"):
            return self._read_item(parameters, is_completed=method == "item/completed")
        if method == "serverRequest/resolved":
            question_id = str(parameters.get("requestId"))
            was_waiting = self._asked.pop(question_id, None) is not None
            return [{"kind": "questionGone", "id": question_id}] if was_waiting else []
        if method == "account/rateLimits/updated":
            limits = parameters.get("rateLimits") or {}
            self._limits.update({name: value for name, value in limits.items() if value is not None})
            return []
        if method in NOTE_METHODS:
            return [_note(str(parameters.get("message") or parameters.get("summary")))]
        if method == "item/autoApprovalReview/completed":
            review = parameters.get("review") or {}
            is_denied = review.get("status") == "denied"
            return [_refused("auto_review", str(review.get("rationale") or ""))] if is_denied else []
        if method == "turn/started" and not self._is_own_thread(parameters):
            self._subagent_turns[parameters["threadId"]] = parameters["turn"]["id"]
            return []
        if method in QUIET_METHODS or not self._is_own_thread(parameters):
            return []

        return self._read_own_thread(method, parameters)

    def _read_own_thread(self, method: str, parameters: dict) -> list[dict]:
        if method == "turn/started":
            self._turn = parameters["turn"]["id"]
            self._last_error = None
            self._plan = None
            self._message_questions = []
            return [{"kind": "turnStarted"}]
        if method == "turn/completed":
            return self._read_turn_end(parameters["turn"])
        if method == "item/agentMessage/delta":
            return [{"kind": "textPart", "text": parameters.get("delta") or ""}]
        if method == "turn/plan/updated":
            items = [{"id": str(number), "text": step["step"], "state": TODO_STATES.get(step["status"], "todo")}
                     for number, step in enumerate(parameters.get("plan") or [])]
            return [{"kind": "todo", "items": items}]
        if method == "thread/tokenUsage/updated":
            usage = parameters["tokenUsage"]
            return [{"kind": "usage", "input": usage["total"].get("inputTokens"),
                     "output": usage["total"].get("outputTokens"), "cost": None,
                     "used": (usage.get("last") or {}).get("totalTokens"), "context": usage.get("modelContextWindow")}]
        if method == "error":
            self._last_error = parameters.get("error") or {}
            return [_note(str(self._last_error.get("message")))] if parameters.get("willRetry") else []
        if method == "model/rerouted":
            return [_note(f"Codex switched to the model {parameters.get('toModel')}")]

        return [_unknown(method)]

    def _read_item(self, parameters: dict, is_completed: bool) -> list[dict]:
        item = parameters["item"]
        kind = item["type"]
        is_own = self._is_own_thread(parameters)
        if is_completed:
            self._running_items.pop(item["id"], None)
        else:
            self._running_items[item["id"]] = item

        if kind in TOOL_ITEMS and not is_completed:
            subagent = None if is_own else parameters.get("threadId")
            started = {"kind": "toolStarted", "id": item["id"], "name": kind, "action": _action(item),
                       "title": _item_title(item), "subagent": subagent}
            return [started | ({"changes": _changes(item)} if kind == "fileChange" else {})]
        if kind in TOOL_ITEMS:
            ended = {"kind": "toolEnded", "id": item["id"], "output": _item_output(item),
                     "failed": item.get("status") in ("failed", "declined"), "exitCode": item.get("exitCode")}
            return [ended | ({"changes": _changes(item)} if kind == "fileChange" else {})]
        if kind == "subAgentActivity":
            return self._read_subagent(item) if is_completed else []
        if kind in QUIET_ITEMS or not is_completed or not is_own:
            return []
        if kind == "agentMessage":
            self._message_questions = item.get("questions") or []
            return [{"kind": "text", "text": item.get("text") or ""}]
        if kind == "reasoning":
            summary = "\n\n".join(item.get("summary") or [])
            return [{"kind": "thinking", "text": summary}] if summary else []
        if kind == "plan":
            self._plan = item.get("text") or ""
            return []
        if kind == "contextCompaction":
            return [{"kind": "compacted"}]

        return [_unknown(f"item {kind}")]

    @staticmethod
    def _read_subagent(item: dict) -> list[dict]:
        kinds = {"started": "subagentStarted", "completed": "subagentEnded", "interrupted": "subagentEnded"}
        kind = kinds.get(item.get("kind"))
        if not kind:
            return []

        return [{"kind": kind, "id": item.get("agentThreadId") or item["id"], "title": str(item.get("agentPath") or "")}]

    def _read_turn_end(self, turn: dict) -> list[dict]:
        self._turn = None
        status = turn.get("status")
        if status == "completed" and self._message_questions:
            questions = tuple(AskedQuestion(asked["title"], asked["title"],
                                            tuple((option, "") for option in asked.get("options") or []))
                              for asked in self._message_questions)
            question = Question(f"questions-{turn['id']}", ai.QUESTIONS, questions=questions)
            self._asked[question.id] = {"id": question.id, "method": MESSAGE_QUESTIONS, "params": {}}
            return [{"kind": "asks", "question": question}]
        if status == "completed" and self._plan is not None and self._mode == ai.PLAN_MODE:
            question = Question(f"plan-{turn['id']}", ai.PLAN, detail=self._plan, can_say_why=True,
                                choices=(Choice(ai.ALLOW), Choice(ai.DENY)))
            self._asked[question.id] = {"id": question.id, "method": PLAN_MODE, "params": {}}
            return [{"kind": "asks", "question": question}]
        if status == "completed":
            return [{"kind": "turnEnded", "state": ai.DONE}]
        if status == "interrupted":
            return [{"kind": "turnEnded", "state": ai.INTERRUPTED}]

        error = turn.get("error") or self._last_error or {}
        info = error.get("codexErrorInfo")
        reason = REASON_OF_ERROR.get(info) if isinstance(info, str) else None
        lines = [str(line) for line in (error.get("message"), error.get("additionalDetails")) if line]

        return [_failed("\n".join(lines) or str(status), reason, self._reset_time() if reason == ai.LIMIT else None)]

    def _reset_time(self) -> int | None:
        """When the plan lets the user go on: the latest reset of the windows that are used up."""
        windows = [self._limits.get("primary") or {}, self._limits.get("secondary") or {}]
        resets = [window["resetsAt"] for window in windows
                  if (window.get("usedPercent") or 0) >= FULL_PERCENT and window.get("resetsAt")]

        return max(resets, default=None)
