"""The running app: one per user, serving every project from one port."""

from __future__ import annotations

import logging
import os
import secrets
import threading

from wfm import __version__
from wfm.core import events, paths, processes, run_file
from wfm.core.ai_infos import AiInfos
from wfm.core.changes import Changes
from wfm.core.chat_log import ChatLogs
from wfm.core.config import Config
from wfm.core.events import Events
from wfm.core.health import HealthCheck
from wfm.core.login import Login
from wfm.core.pages import PageAssets
from wfm.core.projects import ProjectList
from wfm.core.server import BIND_HOST, AppServer
from wfm.core.suggestions import ProjectFiles
from wfm.core.tasks import Runner, Tasks

log = logging.getLogger(__name__)

COMMAND_KEY_BYTES = 32
START_ID_BYTES = 8
LOGIN_FILE_NAME = "login.json"
PAUSE_CHECK_SECONDS = 30


class App:
    """runner: what does the work of tasks (the AI connector); without one no task can start. chats: what it writes.
    infos: what the AIs can do.
    start_id: new on every start, so a page knows whether the events it saw are of this start.
    The port is taken before the tasks are read: another wfm on it may still be running them."""

    def __init__(self, port: int, runner: Runner | None = None, chats: ChatLogs | None = None,
                 infos: AiInfos | None = None):
        self.home = paths.app_home()
        self.config = Config()
        self.projects = ProjectList()
        self._has_stopped = threading.Event()
        self.start_id = secrets.token_hex(START_ID_BYTES)
        self.server = AppServer(self, port)
        self.events = Events()
        self.chats = chats or ChatLogs()
        self.chats.tell = lambda task_id: self.events.publish(events.CHAT_CHANGED, task_id=task_id)
        self.changes = Changes(self.chats.tell)
        self.chats.tell_work = self.changes.outdate
        self.infos = infos or AiInfos()
        self.files = ProjectFiles()
        self.tasks = Tasks(self.events, runner)
        self.health = HealthCheck(self.config, self.projects, self.tasks, self.infos,
                                  on_change=lambda: self.events.publish(events.HEALTH_CHANGED))
        self.assets = PageAssets.load()
        self.login = Login(paths.data_folder() / LOGIN_FILE_NAME, port)
        self.command_key = secrets.token_urlsafe(COMMAND_KEY_BYTES)
        self.run_info = run_file.RunInfo(pid=os.getpid(), port=self.server.server_port, command_key=self.command_key)

    @property
    def url(self) -> str:
        return f"http://{BIND_HOST}:{self.server.server_port}"

    def serve(self) -> None:
        """Serves until Stop wfm, with the run file in place the whole time."""
        run_file.write(paths.run_folder(), self.run_info)
        log.info("wfm %s runs at %s with its files in %s", __version__, self.url, self.home)
        threading.Thread(target=self._first_health_check, daemon=True).start()
        threading.Thread(target=self._continue_paused_tasks, daemon=True).start()
        try:
            self.server.serve_forever()
        finally:
            self._has_stopped.set()
            run_file.remove_if_ours(paths.run_folder(), self.run_info)
            self.tasks.interrupt_all()
            self.events.close()
            self.server.server_close()
            processes.stop_all()
            log.info("wfm stopped")

    def _continue_paused_tasks(self) -> None:
        while not self._has_stopped.wait(PAUSE_CHECK_SECONDS):
            try:
                self.tasks.continue_due()
            except Exception:
                log.exception("Paused tasks couldn't be checked")

    def _first_health_check(self) -> None:
        """Runs the health check once at start, so Home doesn't wait for it."""
        try:
            self.health.report()
        except Exception:
            log.exception("The health check at start failed")
