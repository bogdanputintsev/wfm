"""What each AI can do, as it said last: in general, in a project, and in a chat. A page never waits for it."""

from __future__ import annotations

import logging
import threading
from dataclasses import asdict
from pathlib import Path

from wfm.core import paths, storage
from wfm.core.ai import AiInfo, info_from_json

log = logging.getLogger(__name__)

AI_INFO_FILE_NAME = "ai-info.json"


def _read(info_file: Path) -> dict[str, AiInfo]:
    try:
        return {ai: info_from_json(info) for ai, info in storage.read_json(info_file).items()}
    except FileNotFoundError:
        return {}
    except (OSError, ValueError, KeyError, TypeError, AttributeError) as error:
        log.warning("%s can't be used (%s); the AIs are asked again", info_file, error)
        return {}


class AiInfos:
    """The general answer comes from a question without a chat. A chat also hears the commands of its projects, and
    they are kept for the next chat there. Every AI has its own entry in each file."""

    def __init__(self):
        self._lock = threading.Lock()
        self._files: dict[Path, dict[str, AiInfo]] = {}
        self._chats: dict[tuple[str, str], AiInfo] = {}

    @staticmethod
    def _general_file() -> Path:
        return paths.data_folder() / AI_INFO_FILE_NAME

    @staticmethod
    def _project_file(project_id: str) -> Path:
        return paths.local_layer_folder(project_id) / AI_INFO_FILE_NAME

    def _known(self, info_file: Path) -> dict[str, AiInfo]:
        if info_file not in self._files:
            self._files[info_file] = _read(info_file)

        return self._files[info_file]

    def _keep(self, info_file: Path, ai: str, info: AiInfo) -> None:
        known = self._known(info_file)
        if known.get(ai) == info:
            return
        known[ai] = info
        try:
            storage.write_json_atomic(info_file, {name: asdict(kept) for name, kept in known.items()})
        except OSError as error:
            log.error("What the AIs can do couldn't be saved: %s", error)

    def keep_general(self, ai: str, info: AiInfo) -> None:
        with self._lock:
            self._keep(self._general_file(), ai, info)

    def keep_of_chat(self, ai: str, project_id: str, task_id: str, info: AiInfo) -> None:
        with self._lock:
            self._chats[ai, task_id] = info
            self._keep(self._project_file(project_id), ai, info)

    def general(self, ai: str) -> AiInfo:
        with self._lock:
            return self._known(self._general_file()).get(ai, AiInfo())

    def of_project(self, ai: str, project_id: str) -> AiInfo:
        with self._lock:
            known = self._known(self._project_file(project_id)).get(ai)

        return known or self.general(ai)

    def of_chat(self, ai: str, project_id: str, task_id: str) -> AiInfo:
        with self._lock:
            known = self._chats.get((ai, task_id))

        return known or self.of_project(ai, project_id)
