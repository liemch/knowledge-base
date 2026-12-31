#!/usr/bin/env python3
"""
doc-read.py — Read one section of a Markdown doc instead of the whole file.

Usage:
    ./_meta/scripts/doc-read.py outline <doc>             # sections + token cost of each
    ./_meta/scripts/doc-read.py get <doc> <heading words> # only the matching section(s)
    ./_meta/scripts/doc-read.py find <word> [<word> ...]  # which section of which doc mentions them
"""
from __future__ import annotations

import argparse
import re
import sys
from dataclasses import dataclass
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from kb_tools.roots import kb_root

SEARCHED = ("[01][0-9]-*.md", "services/**/*.md", "docs/features/*.md", "09-requirements/**/*.md",
            "10-adr/*.md", "runbooks/*.md", "playbooks/*.md")
SUBSECTIONS_ABOVE = 1500  # tokens: a larger section also lists its sub-headings
HEADING = re.compile(r"(#{1,6})\s+(.*?)\s*#*\s*$")
FENCE = re.compile(r"\s*(```|~~~)")


@dataclass
class Section:
    level: int
    title: str
    start: int  # 0-based index of the heading line
    end: int  # exclusive; includes sub-sections


def tokens(text: str) -> int:
    """Same estimate as doc-size.py."""
    return len(text) // 3


def sections(lines: "list[str]") -> "list[Section]":
    found: "list[Section]" = []
    fence = ""
    for i, line in enumerate(lines):
        if mark := FENCE.match(line):
            if not fence:
                fence = mark[1]
            elif mark[1] == fence:
                fence = ""
        elif not fence and (head := HEADING.match(line)):
            level = len(head[1])
            for open_section in found:
                if open_section.end == -1 and open_section.level >= level:
                    open_section.end = i
            found.append(Section(level, head[2], i, -1))
    for section in found:
        if section.end == -1:
            section.end = len(lines)
    return found


def outline(lines: "list[str]") -> str:
    out = []
    parent_large = False
    for s in sections(lines):
        cost = tokens("\n".join(lines[s.start:s.end]))
        if s.level == 1:
            out.append(f"# {s.title}  (~{cost} tokens)")
        elif s.level == 2:
            parent_large = cost > SUBSECTIONS_ABOVE
            out.append(f"  {s.title}  ~{cost}  L{s.start + 1}")
        elif s.level == 3 and parent_large:
            out.append(f"    {s.title}  ~{cost}  L{s.start + 1}")
    return "\n".join(out)


def get(lines: "list[str]", words: str) -> "list[Section]":
    """Sections whose heading contains ``words``; a match inside another match is dropped."""
    wanted = words.casefold()
    hits: "list[Section]" = []
    for s in sections(lines):
        if s.level > 1 and wanted in s.title.casefold() and not any(h.start < s.start < h.end for h in hits):
            hits.append(s)
    return hits


def find(root: Path, words: "list[str]") -> "list[str]":
    """One line per innermost section that contains every word."""
    wanted = [w.casefold() for w in words]
    hits: "list[tuple[int, str]]" = []
    for path in sorted({p for pattern in SEARCHED for p in root.glob(pattern)}):
        lines = path.read_text(encoding="utf-8").splitlines()
        heads = sections(lines)
        for n, s in enumerate(heads):
            own_end = heads[n + 1].start if n + 1 < len(heads) else len(lines)
            body = [line.casefold() for line in lines[s.start:own_end]]
            if not all(any(w in line for line in body) for w in wanted):
                continue
            scores = [sum(w in line for w in wanted) for line in body]
            best = scores.index(max(scores))
            text = " ".join(lines[s.start + best].split())
            where = f"{path.relative_to(root).as_posix()}:{s.start + best + 1} § {s.title}"
            hits.append((-max(scores), f"{where}\n    {text[:160]}"))
    return [line for _, line in sorted(hits, key=lambda h: h[0])]


def main(argv: "list[str] | None" = None) -> int:
    parser = argparse.ArgumentParser(description=(__doc__ or "").split("\n\n")[0])
    parser.add_argument("--root", type=Path, default=None)
    sub = parser.add_subparsers(dest="cmd", required=True)
    sub.add_parser("outline", help="sections and their token cost").add_argument("doc")
    p_get = sub.add_parser("get", help="print the sections whose heading matches")
    p_get.add_argument("doc")
    p_get.add_argument("heading", nargs="+")
    p_find = sub.add_parser("find", help="sections containing all words")
    p_find.add_argument("words", nargs="+")
    p_find.add_argument("--limit", type=int, default=12)
    args = parser.parse_args(argv)
    root = args.root or kb_root(Path(__file__).resolve())

    if args.cmd == "find":
        hits = find(root, args.words)
        for hit in hits[: args.limit]:
            print(hit)
        if len(hits) > args.limit:
            print(f"… {len(hits) - args.limit} more — add a word to narrow")
        if not hits:
            sys.stderr.write("no match\n")
        return 0 if hits else 1

    path = root / args.doc
    if not path.is_file():
        sys.stderr.write(f"no such doc: {args.doc}\n")
        return 1
    lines = path.read_text(encoding="utf-8").splitlines()
    if args.cmd == "outline":
        print(outline(lines))
        return 0
    matched = get(lines, " ".join(args.heading))
    if not matched:
        sys.stderr.write(f"no heading matches — available:\n{outline(lines)}\n")
        return 1
    for s in matched:
        print("\n".join(lines[s.start:s.end]).rstrip() + "\n")
    return 0


if __name__ == "__main__":
    for _stream in (sys.stdout, sys.stderr):  # Windows defaults to cp1252 + CRLF
        _stream.reconfigure(encoding="utf-8", newline="\n")  # type: ignore[union-attr]
    raise SystemExit(main())
