"""The running app: one per user, serving every project from one port."""

from __future__ import annotations

import logging
import os
import secrets
import threading

from wfm import __version__
from wfm.core import paths, processes, run_file
from wfm.core.config import Config
from wfm.core.health import HealthCheck
from wfm.core.login import Login
from wfm.core.pages import PageAssets
from wfm.core.projects import ProjectList
from wfm.core.server import BIND_HOST, AppServer

log = logging.getLogger(__name__)

COMMAND_KEY_BYTES = 32
LOGIN_FILE_NAME = "login.json"


class App:
    def __init__(self, port: int):
        self.home = paths.app_home()
        self.config = Config()
        self.projects = ProjectList()
        self.health = HealthCheck(self.config, self.projects)
        self.assets = PageAssets.load()
        self.login = Login(paths.data_folder() / LOGIN_FILE_NAME, port)
        self.command_key = secrets.token_urlsafe(COMMAND_KEY_BYTES)
        self.server = AppServer(self, port)
        self.run_info = run_file.RunInfo(pid=os.getpid(), port=self.server.server_port, command_key=self.command_key)

    @property
    def url(self) -> str:
        return f"http://{BIND_HOST}:{self.server.server_port}"

    def serve(self) -> None:
        """Serves until Stop wfm, with the run file in place the whole time."""
        run_file.write(paths.run_folder(), self.run_info)
        log.info("wfm %s runs at %s with its files in %s", __version__, self.url, self.home)
        threading.Thread(target=self._first_health_check, daemon=True).start()
        try:
            self.server.serve_forever()
        finally:
            run_file.remove_if_ours(paths.run_folder(), self.run_info)
            self.server.server_close()
            processes.stop_all()
            log.info("wfm stopped")

    def _first_health_check(self) -> None:
        """Runs the health check once at start, so Home doesn't wait for it."""
        try:
            self.health.report()
        except Exception:
            log.exception("The health check at start failed")
