"""Markdown sections: find headings and the lines each one covers."""
from __future__ import annotations

import re
import unicodedata
from dataclasses import dataclass

HEADING = re.compile(r"(#{1,6})\s+(.*?)\s*#*\s*$")
# Google Docs exports a heading inside a list as `1.  **\#\#\# \*\*Title\*\***`.
LISTED_HEADING = re.compile(r"\d+\.\s+\*+\\#")
FENCE = re.compile(r"\s*(```|~~~)")


@dataclass
class Section:
    level: int
    title: str
    start: int  # 0-based index of the heading line
    end: int  # exclusive; includes sub-sections


def composed(text: str) -> str:
    """Word often stores Vietnamese accents as separate characters; compare the composed form."""
    return unicodedata.normalize("NFC", text)


def tokens(text: str) -> int:
    """Rough estimate, shared by every token report."""
    return len(text) // 3


def _heading(line: str) -> "tuple[int, str] | None":
    if LISTED_HEADING.match(line):
        line = re.sub(r"[\\*]", "", line.split(".", 1)[1]).strip()
    match = HEADING.match(line)
    return (len(match[1]), composed(" ".join(match[2].strip("* ").split()))) if match and match[2] else None


def sections(lines: "list[str]") -> "list[Section]":
    found: "list[Section]" = []
    fence = ""
    for i, line in enumerate(lines):
        if mark := FENCE.match(line):
            if not fence:
                fence = mark[1]
            elif mark[1] == fence:
                fence = ""
        elif not fence and (head := _heading(line)):
            for section in found:
                if section.end == -1 and section.level >= head[0]:
                    section.end = i
            found.append(Section(*head, i, -1))
    for section in found:
        if section.end == -1:
            section.end = len(lines)
    return found


def matching(lines: "list[str]", words: str) -> "list[Section]":
    """Sections whose heading contains ``words`` (an exact title wins); nested matches are dropped."""
    wanted = composed(" ".join(words.casefold().split()))
    body = [s for s in sections(lines) if not (s.level == 1 and s.start == _title_line(lines))]
    exact = [s for s in body if s.title.casefold() == wanted]
    hits: "list[Section]" = []
    for s in exact or [s for s in body if wanted in s.title.casefold()]:
        if not any(h.start < s.start < h.end for h in hits):
            hits.append(s)
    return hits


def _title_line(lines: "list[str]") -> int:
    return next((s.start for s in sections(lines) if s.level == 1), -1)
