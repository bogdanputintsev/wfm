"""The app's own process, started by the `wfm` command without a window. Everything it does goes to the log."""

from __future__ import annotations

import logging

from wfm.core import logs
from wfm.core.agents import AgentRunner
from wfm.core.ai_infos import AiInfos
from wfm.core.app import App
from wfm.core.chat_log import ChatLogs
from wfm.core.cli import EXIT_FAILED, EXIT_OK, EXIT_PORT_BUSY, find_running_app, port_busy_message
from wfm.core.config import Config, SettingsError
from wfm.core.server import PortBusyError

log = logging.getLogger(__name__)

LOG_FORMAT = "%(asctime)s %(levelname)s %(message)s"


def main() -> int:
    logs.setup(logging.INFO, LOG_FORMAT)
    try:
        port = Config().port()
    except SettingsError as error:
        log.error("%s", error)
        return EXIT_FAILED

    if find_running_app():
        log.error("wfm already runs. Run wfm in a project folder to open it.")
        return EXIT_FAILED

    try:
        chats, infos = ChatLogs(), AiInfos()
        app = App(port, AgentRunner(Config(), chats, infos), chats, infos)
    except PortBusyError:
        log.error("%s", port_busy_message(port))
        return EXIT_PORT_BUSY
    except OSError:
        log.exception("wfm couldn't start")
        return EXIT_FAILED

    app.serve()

    return EXIT_OK


if __name__ == "__main__":
    raise SystemExit(main())
