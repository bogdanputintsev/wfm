"""File changes as text in the unified diff format (only the hunks), and as lines to draw."""

from __future__ import annotations

import difflib
import re
from dataclasses import dataclass

HUNK_HEADER = re.compile(r"^@@ -(\d+)(?:,\d+)? \+(\d+)(?:,\d+)? @@")
NO_NEWLINE_MARK = "\\"
CONTEXT_LINES = 3

SAME = "same"
ADDED = "added"
REMOVED = "removed"
GAP = "gap"
SIGNS = {SAME: " ", ADDED: "+", REMOVED: "-"}
KINDS = {sign: kind for kind, sign in SIGNS.items()}


@dataclass(frozen=True)
class DiffLine:
    """number: in the new file, for a removed line in the old one; None when it isn't known."""

    kind: str
    code: str
    number: int | None = None


def _split(text: str) -> list[str]:
    """Only a line feed ends a line here; other characters that look like one stay in the line, as in git."""
    lines = text.split("\n")

    return lines if lines[-1] else lines[:-1]


def between(old: str, new: str) -> str:
    """The diff of two texts. Where they are in their file isn't known, so the hunks have no numbers."""
    lines = list(difflib.unified_diff(_split(old), _split(new), lineterm="", n=CONTEXT_LINES))[2:]

    return "\n".join("@@" if HUNK_HEADER.match(line) else line for line in lines)


def whole_file(content: str, is_removed: bool = False) -> str:
    """The diff of a new or a deleted file."""
    sign = SIGNS[REMOVED if is_removed else ADDED]
    lines = _split(content)
    header = f"@@ -1,{len(lines)} +0,0 @@" if is_removed else f"@@ -0,0 +1,{len(lines)} @@"

    return "\n".join([header, *(sign + line for line in lines)])


def lines_of(diff: str) -> list[DiffLine]:
    """The lines to draw; between two hunks there is a gap."""
    found: list[DiffLine] = []
    old_number = new_number = None
    for line in _split(diff):
        if line.startswith("@@"):
            header = HUNK_HEADER.match(line)
            old_number, new_number = (int(header[1]), int(header[2])) if header else (None, None)
            if found:
                found.append(DiffLine(GAP, ""))
            continue
        if line.startswith(NO_NEWLINE_MARK):
            continue
        kind = KINDS.get(line[:1], SAME)
        found.append(DiffLine(kind, line[1:].rstrip("\r"), old_number if kind == REMOVED else new_number))
        if old_number is not None:
            old_number += kind != ADDED
            new_number += kind != REMOVED

    return found


def counts(diff: str) -> tuple[int, int]:
    """How many lines were added and removed."""
    kinds = [line.kind for line in lines_of(diff)]

    return kinds.count(ADDED), kinds.count(REMOVED)
