"""The health check: is git there, is the AI installed and logged in, is each project's host CLI logged in,
and can wfm read its own files. Every problem comes with the exact fix."""

from __future__ import annotations

import json
import logging
import threading
import time
from concurrent.futures import Future
from concurrent.futures import TimeoutError as FutureTimeout
from dataclasses import asdict, dataclass, field, replace
from pathlib import Path
from typing import Callable

from wfm.core import agents, git, paths, processes, storage, urls
from wfm.core.ai import AiInfo, Model
from wfm.core.config import Config
from wfm.core.connectors import AI_NAMES, HOST_NAMES, HOST_PROGRAMS, NO_HOST
from wfm.core.process_tree import ProgramMissing
from wfm.core.projects import Project, ProjectList
from wfm.core.tasks import Tasks

log = logging.getLogger(__name__)

CLI_TIMEOUT_SECONDS = 20
ANSWER_MAX_AGE_SECONDS = 5 * 60
INFO_SHOWN_WAIT_SECONDS = 5
"""How long a page waits for what an AI can do; without it the page offers only the AI's defaults."""
AI_INFO_FILE_NAME = "ai-info.json"
OK = "ok"
ERROR = "error"
INFO = "info"

AI_LOGIN_COMMANDS = {"claude": "claude auth login", "codex": "codex login"}
CODEX_SANDBOX_GUIDE = "https://learn.chatgpt.com/docs/windows/windows-sandbox"
AZURE_GIT_LOGIN_FIX = "git config --global credential.azreposCredentialType oauth"


@dataclass(frozen=True)
class Check:
    """One line of the health check. subject is a product or project name; text_key and values make the sentence;
    settings_url is the Settings page where it can be fixed."""

    subject: str
    state: str
    text_key: str
    values: dict = field(default_factory=dict)
    command: str | None = None
    settings_url: str | None = None

    @property
    def ok(self) -> bool:
        return self.state == OK


CRASHED = Check("", ERROR, "health.checkFailed")


def check_git() -> Check:
    if not processes.is_installed("git"):
        return Check("git", ERROR, "health.git.missing")

    return Check("git", OK, "health.git.ok")


def _is_claude_logged_in(result: processes.Result) -> bool | None:
    """Reads only "loggedIn" from `claude auth status`; the rest of its answer (the account) is never kept."""
    try:
        logged_in = json.loads(result.output).get("loggedIn")
    except (ValueError, AttributeError):
        return None

    return logged_in if isinstance(logged_in, bool) else None


def check_ai(ai: str) -> Check:
    name = AI_NAMES[ai]
    status_command = ["claude", "auth", "status"] if ai == "claude" else ["codex", "login", "status"]
    result = processes.run(status_command, Path.home(), CLI_TIMEOUT_SECONDS)
    if result is None:
        return Check(name, ERROR, "health.ai.missing")
    if result.timed_out or result.could_not_start:
        return _no_answer(name, result, status_command)

    logged_in = _is_claude_logged_in(result) if ai == "claude" else result.worked
    if logged_in is None:
        log.warning("%s didn't say whether it is logged in (exit code %s)", name, result.exit_code)
        return Check(name, ERROR, "health.ai.unknown", command=" ".join(status_command))
    if not logged_in:
        return Check(name, ERROR, "health.ai.notLoggedIn", command=AI_LOGIN_COMMANDS[ai])

    return Check(name, OK, "health.ai.ok")


def read_ai_info(ai: str) -> AiInfo | None:
    """What the AI can do, None when it doesn't say; the AI's own check tells the user why."""
    try:
        return agents.ask_info(ai, Path.home())
    except ProgramMissing:
        return None
    except OSError as error:
        log.warning("%s", error)
        return None


def _saved_ai_infos() -> dict[str, AiInfo]:
    """What each AI said about itself last time, so a page doesn't have to wait for it."""
    info_file = paths.data_folder() / AI_INFO_FILE_NAME
    try:
        saved = storage.read_json(info_file)
        return {
            ai: AiInfo(
                tuple(Model(model["id"], model["name"], model["detail"], tuple(model["efforts"])) for model in info["models"]),
                tuple(info["default_efforts"]), tuple((name, detail) for name, detail in info["commands"]),
                info["needs_sandbox"] is True)
            for ai, info in saved.items()
        }
    except FileNotFoundError:
        return {}
    except (OSError, ValueError, KeyError, TypeError, AttributeError) as error:
        log.error("%s can't be used (%s); the AIs are asked again", info_file, error)
        return {}


def _no_answer(subject: str, result: processes.Result, command: list[str]) -> Check:
    if result.could_not_start:
        return Check(subject, ERROR, "health.couldNotStart", command=" ".join(command))

    return Check(subject, ERROR, "health.timedOut", {"seconds": CLI_TIMEOUT_SECONDS}, " ".join(command))


def _host_login(host: str, server: str) -> tuple[list[str], str]:
    """The command that checks the host CLI's login, and the one that logs it in."""
    if host == "azure-devops":
        return ["az", "account", "show"], "az login --allow-no-subscriptions"
    program = HOST_PROGRAMS[host]

    return [program, "auth", "status", "--hostname", server], f"{program} auth login --hostname {server}"


def check_host(host: str, folder: Path) -> Check:
    """The host CLI of a trusted project folder, and on Azure DevOps also real git access."""
    subject = HOST_NAMES[host]
    program = HOST_PROGRAMS[host]
    guess = git.guess_host(git.remote_url(folder))
    if not guess.server:
        return Check(subject, INFO, "health.host.noRemote")

    status_command, login_command = _host_login(host, guess.server)
    values = {"program": program, "server": guess.server}
    result = processes.run(status_command, folder, CLI_TIMEOUT_SECONDS)
    if result is None:
        return Check(subject, ERROR, "health.host.missing", {"program": program})
    if result.timed_out or result.could_not_start:
        return _no_answer(subject, result, status_command)
    is_ssh_config_name = "." not in guess.server
    if not result.worked and is_ssh_config_name:
        return Check(subject, INFO, "health.host.unknownServer", values)
    if not result.worked:
        return Check(subject, ERROR, "health.host.notLoggedIn", values, login_command)
    if host == "azure-devops" and not git.can_reach_remote(folder):
        return Check(subject, ERROR, "health.host.noGitAccess", values, AZURE_GIT_LOGIN_FIX)

    return Check(subject, OK, "health.host.ok", values)


@dataclass
class KeptAnswer:
    """An answer of a check with its start time; previous is shown while a newer one is still running."""

    started_at: float
    answer: Future
    previous: Future | None

    @property
    def is_old(self) -> bool:
        return time.monotonic() - self.started_at > ANSWER_MAX_AGE_SECONDS

    @property
    def shown(self) -> Future:
        return self.previous if self.previous and not self.answer.done() else self.answer


class HealthCheck:
    """The health check. Each check's answer is kept for a while and shared by every page that needs it. An old
    answer is shown while a new one runs, so only the very first page waits. Check again forgets the answers.
    on_change is called when a check has an answer."""

    def __init__(self, config: Config, projects: ProjectList, tasks: Tasks, on_change: Callable[[], None] = lambda: None):
        self._on_change = on_change
        self._config = config
        self._projects = projects
        self._tasks = tasks
        self._lock = threading.Lock()
        self._answers: dict[tuple, KeptAnswer] = {}
        self._infos_lock = threading.Lock()
        self._infos = _saved_ai_infos()

    def report(self) -> list[Check]:
        """Every check of the whole app: git, each AI that is on, each project's host, and wfm's own files."""
        running = self._start_all()
        for answer in running:
            answer.result()

        return self._checks()

    def known(self) -> list[Check]:
        """The checks that have their answer, without waiting for the others."""
        self._start_all()

        return self._checks()

    def _hosts(self) -> dict[str, str | None]:
        return {project.id: self._config.local_value(project.id, "host") for project in self._projects.all()}

    def _start_all(self) -> list[Future]:
        hosts = self._hosts()
        answers = [self._start_git()]
        for ai in self._config.ais_on():
            answers += [self._start_ai(ai), self._start_info(ai)]
        for project in self._projects.all():
            if hosts[project.id] in HOST_PROGRAMS and not project.is_missing:
                answers.append(self._start_host(project, hosts[project.id]))

        return answers

    def _checks(self) -> list[Check]:
        """What is known now; a check that still runs is left out."""
        projects, hosts, ais = self._projects.all(), self._hosts(), self._config.ais_on()
        checks = [self.git()] if self._start_git().done() else []
        checks += [self.ai(ai) for ai in ais if self._start_ai(ai).done()]
        checks += [self._sandbox(ai) for ai in ais]
        for project in projects:
            host = hosts[project.id]
            is_running = host in HOST_PROGRAMS and not project.is_missing and not self._start_host(project, host).done()
            if not is_running:
                checks.append(self.host(project, host, f"{project.name} · {HOST_NAMES.get(host, '')}".rstrip(" ·")))
        checks += self._file_problems([project.id for project in projects])

        return [check for check in checks if check is not None]

    def start(self, project: Project, ai: str, host: str | None) -> None:
        """Starts the checks a page will show soon, without waiting for them."""
        self._start_ai(ai)
        if host in HOST_PROGRAMS:
            self._start_host(project, host)

    def git(self) -> Check:
        return self._start_git().result()

    def _start_git(self) -> Future:
        return self._answer(("git",), "git", check_git)

    def ai(self, ai: str) -> Check:
        return replace(self._start_ai(ai).result(), settings_url=urls.settings_group("ai"))

    def ai_info(self, ai: str) -> AiInfo:
        """What the AI can do; while it doesn't say, what it said last time."""
        try:
            return self._start_info(ai).result(INFO_SHOWN_WAIT_SECONDS) or self._infos.get(ai, AiInfo())
        except FutureTimeout:
            log.warning("%s hasn't said yet what it can do", AI_NAMES[ai])
            return self._infos.get(ai, AiInfo())

    def known_ai_info(self, ai: str) -> AiInfo:
        """The same without waiting."""
        answer = self._start_info(ai)
        info = answer.result() if answer.done() else None

        return info or self._infos.get(ai, AiInfo())

    def _read_and_keep_info(self, ai: str) -> AiInfo | None:
        info = read_ai_info(ai)
        if not info:
            return None
        with self._infos_lock:
            if self._infos.get(ai) == info:
                return info
            self._infos[ai] = info
            try:
                storage.write_json_atomic(paths.data_folder() / AI_INFO_FILE_NAME,
                                          {name: asdict(known) for name, known in self._infos.items()})
            except OSError as error:
                log.error("What the AIs can do couldn't be saved: %s", error)

        return info

    def _sandbox(self, ai: str) -> Check | None:
        if not self.known_ai_info(ai).needs_sandbox:
            return None

        return Check(AI_NAMES[ai], INFO, "health.ai.noSandbox", {"guide": CODEX_SANDBOX_GUIDE})

    def host(self, project: Project, host: str | None, subject: str) -> Check | None:
        """The project's host line: None when it has no host on purpose (local only or not supported)."""
        git_page = urls.project_settings(project.id, "git")
        if project.is_missing:
            return Check(project.name, ERROR, "health.folderMissing", {"folder": str(project.folder)},
                         settings_url=urls.settings_group(urls.PROJECTS_GROUP))
        if host is None:
            return Check(subject, INFO, "health.host.notSet", settings_url=git_page)
        if host == NO_HOST:
            return None

        return replace(self._start_host(project, host).result(), subject=subject, settings_url=git_page)

    def recheck(self, project: Project | None = None) -> None:
        """Check again: the next page asks anew. With a project, only what its own page shows."""
        with self._lock:
            if project:
                kept = {key: answer for key, answer in self._answers.items()
                        if key[0] == "host" and key[2] != str(project.folder)}
            else:
                kept = {}
            self._answers = kept
        log.info("Check again%s", f" for {project.name}" if project else "")

    def _start_ai(self, ai: str) -> Future:
        return self._answer(("ai", ai), AI_NAMES[ai], lambda: check_ai(ai))

    def _start_info(self, ai: str) -> Future:
        return self._answer(("info", ai), AI_NAMES[ai], lambda: self._read_and_keep_info(ai), on_crash=None)

    def _start_host(self, project: Project, host: str) -> Future:
        key = ("host", host, str(project.folder))

        return self._answer(key, HOST_NAMES[host], lambda: check_host(host, project.folder))

    def _answer(self, key: tuple, subject: str, check, on_crash: Check | None = CRASHED) -> Future:
        """The kept answer, or a new run in its own thread; until that is done, the old answer if there is one."""
        with self._lock:
            kept = self._answers.get(key)
            if kept and not (kept.answer.done() and kept.is_old):
                return kept.shown
            answer = Future()
            self._answers[key] = KeptAnswer(time.monotonic(), answer, kept.answer if kept else None)
            shown = self._answers[key].shown

        threading.Thread(target=self._run, args=(key, subject, check, answer, on_crash), daemon=True, name="health").start()

        return shown

    def _run(self, key: tuple, subject: str, check, answer: Future, on_crash: Check | None) -> None:
        """A check that fails is a red line on the page, never a broken page."""
        try:
            result = check()
        except Exception:
            log.exception("The health check %s failed", key)
            result = replace(on_crash, subject=subject) if on_crash else None
        if isinstance(result, Check):
            log.info("Health check %s: %s", " ".join(key), result.state)
        answer.set_result(result)
        self._on_change()

    def _file_problems(self, project_ids: list[str]) -> list[Check]:
        checks = []
        for problem in self._config.problems(project_ids):
            if problem.setting is None:
                checks.append(Check("settings.json", ERROR, "health.settingsBroken", {"file": str(problem.file)}))
            else:
                values = {"setting": problem.setting, "file": str(problem.file), "allowed": problem.allowed}
                checks.append(Check("settings.json", ERROR, "health.settingBad", values))
        problem = self._projects.load_problem
        if problem:
            checks.append(Check("projects.json", ERROR, f"health.projects.{problem.kind}", {"file": str(problem.file)}))
        if self._tasks.unreadable_folder:
            values = {"folder": str(self._tasks.unreadable_folder)}
            checks.append(Check("wfm", ERROR, "health.tasksUnreadable", values))
        for broken_file in self._tasks.broken_files:
            checks.append(Check(broken_file.name, ERROR, "health.taskBroken", {"file": str(broken_file)}))

        return checks
