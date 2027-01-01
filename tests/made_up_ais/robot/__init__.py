"""A made-up AI, to show that a new one needs nothing but its folder. It answers everything in its own program."""

from __future__ import annotations

import sys
from pathlib import Path

from wfm.core.ai import DONE, AiInfo, Command, Connector, Mode, Model

PROGRAM = [sys.executable, str(Path(__file__).with_name("program.py"))]
INFO = AiInfo((Model("tin", "Tin"),), commands=(Command("/beep", "Beeps"),),
              modes=(Mode("walk", "Walk", "mode.walk"), Mode("think", "Think", is_plan=True)), default_mode="walk")


class RobotAdapter:
    left_out_variables = ()
    info = INFO

    def __init__(self, options):
        self._options = options

    def command(self):
        return [*PROGRAM, self._options.mode or INFO.default_mode]

    def info_command(self):
        return PROGRAM

    def environment(self):
        return {}

    def begin(self):
        return [{"hello": True}]

    def ask_info(self):
        return self.begin()

    def read(self, message):
        if "mode" in message:
            return [{"kind": "mode", "mode": message["mode"]}], []
        if "conversation" in message:
            return [{"kind": "started", "conversation": message["conversation"], "model": "tin"}], []

        return [{"kind": "turnStarted"}, {"kind": "text", "text": message["said"]}, {"kind": "turnEnded", "state": DONE}], []

    def must_be_understood(self, message):
        return True

    def has_lost_conversation(self, errors):
        return False

    def say(self, text):
        return [], [{"text": text}]

    def answer(self, question_id, answer):
        return [], []

    def interrupt(self):
        return None

    def stop_background(self, item_id):
        return []

    def set_mode(self, mode):
        return [], [{"mode": mode}]

    def set_model(self, model, effort):
        return []


CONNECTOR = Connector(name="Robot", adapter=RobotAdapter, program="robot", login_status_command=("robot", "whoami"),
                      is_logged_in=lambda result: result.worked, login_command="robot login")
