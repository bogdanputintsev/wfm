"""A long-running program that talks over stdin and stdout, and ends together with everything it started.

On Windows it runs in a job object, which Windows also ends when wfm crashes. Elsewhere it is a
process group, and the groups of what it started: an AI may give each of its commands a group of its own.
"""

from __future__ import annotations

import ctypes
import json
import logging
import os
import queue
import shutil
import signal
import subprocess
import threading
from pathlib import Path

from wfm.core.processes import IS_WINDOWS, NO_WINDOW_FLAGS, NOT_FROM_CURRENT_FOLDER

log = logging.getLogger(__name__)

END_WAIT_SECONDS = 5
CREATE_SUSPENDED = 0x00000004
EXTENDED_LIMIT_INFORMATION = 9
KILL_ON_JOB_CLOSE = 0x00002000
KILLED_EXIT_CODE = 1
LIST_PROCESSES = ["ps", "-A", "-o", "pid=,ppid=,pgid="]
BATCH_SUFFIXES = (".cmd", ".bat")
BATCH_SPECIAL_CHARACTERS = set('&|<>^%"!\r\n')


class ProgramMissing(Exception):
    """The program isn't installed."""


class _BasicLimits(ctypes.Structure):
    _fields_ = [("process_time", ctypes.c_int64), ("job_time", ctypes.c_int64), ("flags", ctypes.c_uint32),
                ("min_working_set", ctypes.c_size_t), ("max_working_set", ctypes.c_size_t),
                ("active_processes", ctypes.c_uint32), ("affinity", ctypes.c_size_t),
                ("priority", ctypes.c_uint32), ("scheduling", ctypes.c_uint32)]


class _ExtendedLimits(ctypes.Structure):
    _fields_ = [("basic", _BasicLimits), ("io_counters", ctypes.c_uint64 * 6),
                ("process_memory", ctypes.c_size_t), ("job_memory", ctypes.c_size_t),
                ("peak_process_memory", ctypes.c_size_t), ("peak_job_memory", ctypes.c_size_t)]


class _Job:
    """A Windows job object that ends everything in it when it is closed."""

    def __init__(self):
        self._kernel = ctypes.WinDLL("kernel32", use_last_error=True)
        self._kernel.CreateJobObjectW.restype = ctypes.c_void_p
        self._kernel.CreateJobObjectW.argtypes = [ctypes.c_void_p, ctypes.c_wchar_p]
        self._kernel.SetInformationJobObject.argtypes = [ctypes.c_void_p, ctypes.c_int, ctypes.c_void_p, ctypes.c_uint32]
        self._kernel.AssignProcessToJobObject.argtypes = [ctypes.c_void_p, ctypes.c_void_p]
        self._kernel.TerminateJobObject.argtypes = [ctypes.c_void_p, ctypes.c_uint]
        self._kernel.CloseHandle.argtypes = [ctypes.c_void_p]
        self._handle = self._kernel.CreateJobObjectW(None, None)
        if not self._handle:
            raise ctypes.WinError(ctypes.get_last_error())
        limits = _ExtendedLimits()
        limits.basic.flags = KILL_ON_JOB_CLOSE
        if not self._kernel.SetInformationJobObject(self._handle, EXTENDED_LIMIT_INFORMATION, ctypes.byref(limits),
                                                    ctypes.sizeof(limits)):
            self._fail()

    def _fail(self) -> None:
        error = ctypes.WinError(ctypes.get_last_error())
        self.close()
        raise error

    def add_and_resume(self, process: subprocess.Popen) -> None:
        """Takes in a process that was created suspended, then lets it run: nothing it starts can slip out."""
        process_handle = int(process._handle)
        if not self._kernel.AssignProcessToJobObject(self._handle, process_handle):
            self._fail()
        resume = ctypes.WinDLL("ntdll").NtResumeProcess
        resume.argtypes = [ctypes.c_void_p]
        status = resume(process_handle)
        if status != 0:
            self.close()
            raise OSError(f"Windows couldn't start the process (NTSTATUS {status & 0xFFFFFFFF:#x})")

    def end(self) -> None:
        if self._handle:
            self._kernel.TerminateJobObject(self._handle, KILLED_EXIT_CODE)
            self.close()

    def close(self) -> None:
        self._kernel.CloseHandle(self._handle)
        self._handle = None


def _full_command(command: list[str]) -> list[str]:
    program = shutil.which(command[0])
    if not program:
        raise ProgramMissing(command[0])
    is_batch = program.lower().endswith(BATCH_SUFFIXES)
    if is_batch and any(BATCH_SPECIAL_CHARACTERS & set(argument) for argument in command[1:]):
        raise OSError(f"{program} is a batch file, and Windows can't pass it these arguments safely: {command[1:]}")

    return [program, *command[1:]]


def groups_below(root: int, listing: str) -> set[int]:
    """The process groups of everything a process started, from lines of "process parent group"."""
    children: dict[int, list[tuple[int, int]]] = {}
    for line in listing.splitlines():
        process, parent, group = (int(number) for number in line.split())
        children.setdefault(parent, []).append((process, group))

    groups, to_visit = set(), [root]
    while to_visit:
        for process, group in children.pop(to_visit.pop(), []):
            groups.add(group)
            to_visit.append(process)

    return groups


def _kill_groups(root: int) -> None:
    try:
        listing = subprocess.run(LIST_PROCESSES, capture_output=True, text=True, timeout=END_WAIT_SECONDS, check=True).stdout
        below = groups_below(root, listing)
    except (OSError, ValueError, subprocess.SubprocessError) as error:
        log.error("What process %s started can't be listed, so some of it may still run: %s", root, error)
        below = set()
    for group in [root, *(below - {root, os.getpgrp()})]:
        try:
            os.killpg(group, signal.SIGKILL)
        except ProcessLookupError:
            pass
        except PermissionError:
            log.debug("Everything in the process group %s has ended", group)


class ProcessTree:
    """The running program. Raises ProgramMissing or OSError when it can't start."""

    def __init__(self, command: list[str], folder: Path, environment: dict[str, str], left_out: tuple[str, ...] = ()):
        """left_out: variables of wfm's own environment the program must not see."""
        inherited = {name: value for name, value in os.environ.items() if name not in left_out}
        self._messages: queue.SimpleQueue[dict | None] = queue.SimpleQueue()
        self._end_lock = threading.Lock()
        self._is_ended = False
        self._job = _Job() if IS_WINDOWS else None
        try:
            self.process = subprocess.Popen(
                _full_command(command),
                cwd=folder,
                stdin=subprocess.PIPE,
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                env={**inherited, **NOT_FROM_CURRENT_FOLDER, **environment},
                creationflags=NO_WINDOW_FLAGS | (CREATE_SUSPENDED if IS_WINDOWS else 0),
                start_new_session=not IS_WINDOWS,
            )
        except BaseException:
            if self._job:
                self._job.close()
            raise
        if self._job:
            try:
                self._job.add_and_resume(self.process)
            except OSError:
                self.process.kill()
                raise
        threading.Thread(target=self._write_messages, daemon=True, name="program-input").start()
        threading.Thread(target=self._end_with_program, daemon=True, name="program-end").start()

    def send(self, message: dict) -> None:
        """Writes one line of JSON to the program. Never waits, also when the program doesn't read."""
        self._messages.put(message)

    def close_input(self) -> None:
        """Tells the program that nothing more comes, after everything sent before."""
        self._messages.put(None)

    def _write_messages(self) -> None:
        try:
            with self.process.stdin as program_input:
                while (message := self._messages.get()) is not None:
                    program_input.write(json.dumps(message).encode("utf-8") + b"\n")
                    program_input.flush()
        except OSError as error:
            log.info("Process %s doesn't read its input any more: %s", self.process.pid, error)

    def _end_with_program(self) -> None:
        """A program that ended by itself may leave others behind, which would hold its output open."""
        self.process.wait()
        self.end()

    def finish(self, wait_seconds: float) -> None:
        """Lets the program end by itself first, and ends it when it doesn't."""
        try:
            self.process.wait(wait_seconds)
        except subprocess.TimeoutExpired:
            log.warning("Process %s didn't end by itself", self.process.pid)
        self.end()

    def end(self) -> None:
        """Ends the program and everything it started, also when the program itself has ended already."""
        with self._end_lock:
            if self._is_ended:
                return
            self._is_ended = True
            self.close_input()
            self._kill()

    def _kill(self) -> None:
        if self._job:
            self._job.end()
        else:
            _kill_groups(self.process.pid)
        try:
            self.process.wait(END_WAIT_SECONDS)
        except subprocess.TimeoutExpired:
            log.error("Process %s is still running", self.process.pid)
