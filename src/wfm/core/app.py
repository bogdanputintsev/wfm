"""The running app: one per user, serving every project from one port."""

from __future__ import annotations

import logging
import os
import secrets

from wfm import __version__
from wfm.core import paths, run_file
from wfm.core.login import Login
from wfm.core.pages import PageAssets
from wfm.core.projects import ProjectList
from wfm.core.server import BIND_HOST, AppServer

log = logging.getLogger(__name__)

COMMAND_KEY_BYTES = 32
LOGIN_FILE_NAME = "login.json"


class App:
    def __init__(self, port: int):
        self.projects = ProjectList()
        self.assets = PageAssets.load()
        self.login = Login(paths.data_folder() / LOGIN_FILE_NAME, port)
        self.command_key = secrets.token_urlsafe(COMMAND_KEY_BYTES)
        self.server = AppServer(self, port)
        self.run_info = run_file.RunInfo(pid=os.getpid(), port=self.server.server_port, command_key=self.command_key)

    @property
    def url(self) -> str:
        return f"http://{BIND_HOST}:{self.server.server_port}"

    def serve(self) -> None:
        """Serves until Stop wfm or Ctrl+C, with the run file in place the whole time."""
        run_file.write(paths.run_folder(), self.run_info)
        log.info("wfm %s runs at %s with its files in %s. Stop it with Ctrl+C or Stop wfm.",
                 __version__, self.url, paths.app_home())
        try:
            self.server.serve_forever()
        except KeyboardInterrupt:
            log.info("Ctrl+C was pressed")
        finally:
            run_file.remove_if_ours(paths.run_folder(), self.run_info)
            self.server.server_close()
            log.info("wfm stopped")
