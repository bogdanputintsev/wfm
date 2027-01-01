"""The AI's markdown as a tree the page draws (`wfm.blocks.prose`). The text is untrusted, so no HTML is ever made from it.

A node is a text, or a list: [tag, children], for a link [tag, children, address].
"""

from __future__ import annotations

import re

Node = str | list

FENCE = re.compile(r"^(\s*)(`{3,}|~{3,})")
HEADING = re.compile(r"^(#{1,6})\s+(.*)$")
HEADING_END = re.compile(r"(?:^|\s)#+$")
LIST_ITEM = re.compile(r"^(\s*)([-*+]|\d+[.)])\s+(.*)$")
QUOTE = re.compile(r"^\s{0,3}>\s?(.*)$")
RULE = re.compile(r"^\s{0,3}([-*_])(\s*\1){2,}\s*$")
TABLE_SEPARATOR = re.compile(r"^\s*\|?\s*:?-+:?\s*(\|\s*:?-+:?\s*)*\|?\s*$")
CELL_BORDER = re.compile(r"(?<!\\)\|")
INLINE = re.compile(
    r"(?<!`)(?P<ticks>`+)(?!`)(?P<code>.+?)(?<!`)(?P=ticks)(?!`)"
    r"|\[(?P<label>[^\[\]\n]+)\]\((?P<address>https?://[^\s()]+(?:\([^\s()]*\)[^\s()]*)*)\)"
    r"|(?P<bare>https?://[^\s<>\"'`]*[^\s<>\"'`.,;:!?)\]*_])"
    r"|\*\*(?P<bold>\S(?:.*?\S)?)\*\*"
    r"|~~(?P<struck>\S(?:.*?\S)?)~~"
    r"|(?<![*\w])\*(?P<italic>[^\s*](?:[^*\n]*[^\s*])?)\*(?![*\w])",
    re.DOTALL,
)
HIGHEST_HEADING, LOWEST_HEADING = 2, 4
MAX_INLINE_CHARACTERS = 10_000
"""A longer paragraph shows as plain text: looking for emphasis in it could take seconds."""
MAX_DEPTH = 20
"""How deep lists and quotes may nest; deeper ones stay plain text."""


def inline_nodes(text: str) -> list[Node]:
    """A line's code, links and emphasis."""
    if len(text) > MAX_INLINE_CHARACTERS:
        return [text]
    nodes: list[Node] = []
    position = 0
    for match in INLINE.finditer(text):
        if match.start() > position:
            nodes.append(text[position:match.start()])
        position = match.end()
        found = match.groupdict()
        if found["code"] is not None:
            nodes.append(["code", [found["code"].strip() or found["code"]]])
        elif found["label"] is not None:
            nodes.append(["a", inline_nodes(found["label"]), found["address"]])
        elif found["bare"] is not None:
            nodes.append(["a", [found["bare"]], found["bare"]])
        elif found["bold"] is not None:
            nodes.append(["strong", inline_nodes(found["bold"])])
        elif found["struck"] is not None:
            nodes.append(["del", inline_nodes(found["struck"])])
        else:
            nodes.append(["em", inline_nodes(found["italic"])])
    if position < len(text):
        nodes.append(text[position:])

    return nodes


def _indent_of(line: str) -> int:
    return len(line) - len(line.lstrip())


def _cells(line: str) -> list[str]:
    row = line.strip().removeprefix("|")
    row = row[:-1] if row.endswith("|") and not row.endswith("\\|") else row

    return [cell.strip().replace("\\|", "|") for cell in CELL_BORDER.split(row)]


class _Reader:
    """Reads blocks from lines, one after another."""

    def __init__(self, lines: list[str], depth: int):
        self._lines = lines
        self._depth = depth
        self._at = 0

    def blocks(self) -> list[Node]:
        found = []
        while self._at < len(self._lines):
            line = self._lines[self._at]
            if not line.strip():
                self._at += 1
            elif FENCE.match(line):
                found.append(self._code())
            elif heading := HEADING.match(line):
                level = min(len(heading[1]) + HIGHEST_HEADING - 1, LOWEST_HEADING)
                found.append([f"h{level}", inline_nodes(HEADING_END.sub("", heading[2].rstrip()).rstrip())])
                self._at += 1
            elif RULE.match(line):
                found.append(["hr", []])
                self._at += 1
            elif self._is_table():
                found.append(self._table())
            elif QUOTE.match(line) and self._depth < MAX_DEPTH:
                found.append(self._quote())
            elif LIST_ITEM.match(line) and self._depth < MAX_DEPTH:
                found.append(self._list())
            else:
                found.append(self._paragraph())

        return found

    def _inner(self, lines: list[str]) -> list[Node]:
        return _Reader(lines, self._depth + 1).blocks()

    def _code(self) -> Node:
        """Code goes on to its closing fence, or to the end while the AI still writes it."""
        opening = FENCE.match(self._lines[self._at])
        indent, fence = len(opening[1]), opening[2]
        self._at += 1
        code = []
        while self._at < len(self._lines):
            line = self._lines[self._at]
            self._at += 1
            if line.strip().startswith(fence) and not line.strip().strip(fence[0]):
                break
            code.append(line[min(indent, _indent_of(line)):])

        return ["pre", [["code", ["\n".join(code)]]]]

    def _is_table(self) -> bool:
        following = self._lines[self._at + 1] if self._at + 1 < len(self._lines) else ""

        return "|" in self._lines[self._at] and "|" in following and bool(TABLE_SEPARATOR.match(following))

    def _table(self) -> Node:
        head = _cells(self._lines[self._at])
        self._at += 2
        rows = []
        while self._at < len(self._lines) and "|" in self._lines[self._at]:
            cells = _cells(self._lines[self._at])
            rows.append(["tr", [["td", inline_nodes(cell)] for cell in cells]])
            self._at += 1

        return ["table", [["thead", [["tr", [["th", inline_nodes(cell)] for cell in head]]]], ["tbody", rows]]]

    def _quote(self) -> Node:
        quoted = []
        while self._at < len(self._lines) and (match := QUOTE.match(self._lines[self._at])):
            quoted.append(match[1])
            self._at += 1

        return ["blockquote", self._inner(quoted)]

    def _list(self) -> Node:
        """Items of one list; what is indented under an item belongs to it."""
        first = LIST_ITEM.match(self._lines[self._at])
        is_numbered = first[2][0].isdigit()
        base_indent = len(first[1])
        items = []
        while self._at < len(self._lines):
            match = LIST_ITEM.match(self._lines[self._at])
            if not match or len(match[1]) > base_indent + 1 or len(match[1]) < base_indent:
                break
            if match[2][0].isdigit() != is_numbered:
                break
            self._at += 1
            content = [match[3], *self._lines_under(base_indent)]
            items.append(["li", self._item(content)])
            while self._next_is_blank_before_item(base_indent):
                self._at += 1

        return ["ol" if is_numbered else "ul", items]

    def _lines_under(self, base_indent: int) -> list[str]:
        lines = []
        while self._at < len(self._lines):
            line = self._lines[self._at]
            if not line.strip():
                following = next((later for later in self._lines[self._at:] if later.strip()), "")
                if _indent_of(following) <= base_indent + 1:
                    break
            elif _indent_of(line) <= base_indent + 1 and (self._starts_block(line) or lines and not lines[-1].strip()):
                break
            lines.append(line)
            self._at += 1
        inner_indent = min((_indent_of(line) for line in lines if line.strip() and _indent_of(line) > base_indent), default=0)

        return [line[min(inner_indent, _indent_of(line)):] for line in lines]

    def _next_is_blank_before_item(self, base_indent: int) -> bool:
        if self._at >= len(self._lines) or self._lines[self._at].strip():
            return False
        following = next((later for later in self._lines[self._at:] if later.strip()), "")
        match = LIST_ITEM.match(following)

        return bool(match) and base_indent <= len(match[1]) <= base_indent + 1

    def _item(self, lines: list[str]) -> list[Node]:
        """An item's only paragraph needs no paragraph of its own."""
        blocks = self._inner(lines)
        if blocks and blocks[0][0] == "p":
            return [*blocks[0][1], *blocks[1:]]

        return blocks

    @staticmethod
    def _starts_block(line: str) -> bool:
        return any(pattern.match(line) for pattern in (FENCE, HEADING, RULE, QUOTE, LIST_ITEM))

    def _paragraph(self) -> Node:
        lines = [self._lines[self._at].strip()]
        self._at += 1
        while self._at < len(self._lines):
            line = self._lines[self._at]
            if not line.strip() or self._starts_block(line) or self._is_table():
                break
            lines.append(line.strip())
            self._at += 1

        return ["p", inline_nodes("\n".join(lines))]


def nodes(text: str) -> list[Node]:
    """The blocks of a markdown text."""
    return _Reader(text.replace("\r\n", "\n").replace("\r", "\n").expandtabs(4).split("\n"), 0).blocks()
