#!/usr/bin/env python3
"""
req-check.py — Check requirement files against the URD/PRD they were written from.

Usage:
    ./_meta/scripts/req-check.py check [REQ-0042 ...]     # default: every REQ in the backlog
    ./_meta/scripts/req-check.py diff <old.md> <new.md>   # changed sections + REQs they affect

``check`` verifies the id, status and Given/When/Then form. For a REQ with a ``source_ref`` it
also requires every acceptance criterion to quote its source (`> Nguồn: "…"`), looks the quote
up in that section. Where the document is silent or wrong, `> Quyết định: <who, date, ticket>`
stands in for the quote; `> Suy luận: …` marks a guess and is refused once the REQ is approved.

The source file is replaced in place when BA sends a new copy, so a quote that no longer matches
means the requirement changed, whatever version number the document carries.
"""
from __future__ import annotations

import argparse
import html
import re
import sys
from collections import Counter
from pathlib import Path

import yaml

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from kb_tools.roots import kb_root
from kb_tools.sections import composed, matching, sections

BACKLOG = "09-requirements/backlog"
AGREED = ("approved", "in-development", "done", "verified")
STATUSES = ("draft", "reviewing", *AGREED, "rejected", "archived")
QUOTE = re.compile(r'^>\s*Nguồn:\s*["“](.+)["”]\s*$', re.MULTILINE)
INFERRED = re.compile(r"^>\s*Suy luận:\s*\S", re.MULTILINE)
DECIDED = re.compile(r"^>\s*Quyết định:\s*\S", re.MULTILINE)
OPEN_QUESTION = re.compile(r"^\s*- \[ \]", re.MULTILINE)


def plain(text: str) -> str:
    """Text without Markdown marks, so a quote matches however the source was exported."""
    text = re.sub(r"<[^>]+>", " ", html.unescape(composed(text)))
    return " ".join(re.sub(r"[\\*_`|#]", " ", text).casefold().split())


def load(path: Path) -> "tuple[dict, str]":
    text = path.read_text(encoding="utf-8")
    match = re.search(r"^---\n(.*?)\n---\n", text, re.DOTALL | re.MULTILINE)
    if not match:
        return {}, text
    try:
        front = yaml.safe_load(match[1])
    except yaml.YAMLError:
        front = None
    return (front if isinstance(front, dict) else {}), text[match.end():]


def criteria(body: str) -> "list[tuple[str, str]]":
    lines = body.splitlines()
    return [(s.title.split()[0], "\n".join(lines[s.start + 1:s.end]))
            for s in sections(lines) if re.match(r"AC-\d+", s.title)]


def lost_quotes(text: str, source: str) -> "list[str]":
    return [q for q in QUOTE.findall(text)
            if not all(part.strip() in source for part in plain(q).split("…"))]


def _source_text(root: Path, ref: object) -> "tuple[str, str]":
    """(normalised source section, error)."""
    if not isinstance(ref, dict) or not ref.get("file") or not ref.get("section"):
        return "", "source_ref needs both `file` and `section`"
    path = root / str(ref["file"])
    if not path.is_file():
        return "", f"source file not found: {ref['file']}"
    lines = path.read_text(encoding="utf-8").splitlines()
    found = matching(lines, str(ref["section"]))
    if not found:
        return "", f"section '{ref['section']}' not found in {ref['file']}"
    return plain("\n".join("\n".join(lines[s.start:s.end]) for s in found)), ""


def check_req(root: Path, path: Path) -> "list[str]":
    front, body = load(path)
    if not front:
        return ["frontmatter missing or not valid YAML"]
    errors = []
    req_id, status = str(front.get("id") or ""), str(front.get("status") or "")
    if not req_id or not path.name.startswith(f"{req_id}-"):
        errors.append(f"id '{req_id}' does not match the file name")
    if status not in STATUSES:
        errors.append(f"unknown status '{status}'")
    acs = criteria(body)
    if status in AGREED and not acs:
        errors.append(f"status is {status} but there is no acceptance criterion")
    if front.get("acceptance_criteria_count") not in (None, len(acs)):
        errors.append(f"acceptance_criteria_count is {front['acceptance_criteria_count']}, found {len(acs)}")
    for name, count in Counter(name for name, _ in acs).items():
        if count > 1:
            errors.append(f"{name} is used {count} times")

    ref = front.get("source_ref")
    source, problem = _source_text(root, ref) if ref else ("", "")
    if problem:
        errors.append(problem)
    for name, text in acs:
        missing = [w for w in ("Given", "When", "Then") if not re.search(rf"\b{w}\b", text)]
        if missing:
            errors.append(f"{name}: missing {'/'.join(missing)}")
        if not ref or problem:
            continue
        for quote in lost_quotes(text, source):
            errors.append(f"{name}: quote is not in the source section: \"{quote[:80]}\"")
        if INFERRED.search(text):
            if status in AGREED:
                errors.append(f"{name}: still marked 'Suy luận' although the REQ is {status}")
        elif not QUOTE.search(text) and not DECIDED.search(text):
            errors.append(f"{name}: needs `> Nguồn: \"…\"`, `> Quyết định: …` or `> Suy luận: …`")
    return errors


def _bodies(path: Path) -> "dict[tuple[str, ...], str]":
    """Own text of each section (without sub-sections), keyed by its heading path."""
    lines = path.read_text(encoding="utf-8").splitlines()
    heads = sections(lines)
    out: "dict[tuple[str, ...], str]" = {}
    for n, s in enumerate(heads):
        key = tuple(p.title for p in heads[:n] if p.start < s.start < p.end) + (s.title,)
        end = heads[n + 1].start if n + 1 < len(heads) else len(lines)
        out[key] = out.get(key, "") + " " + plain("\n".join(lines[s.start + 1:end]))
    return out


def diff(old: Path, new: Path) -> "list[tuple[str, tuple[str, ...]]]":
    before, after = _bodies(old), _bodies(new)
    return ([("changed", k) for k in after if k in before and before[k] != after[k]]
            + [("added", k) for k in after if k not in before]
            + [("removed", k) for k in before if k not in after])


def affected(root: Path, old: Path, new: Path, changes: "list[tuple[str, tuple[str, ...]]]") -> "list[str]":
    hits = []
    for path in sorted((root / BACKLOG).glob("REQ-*.md")):
        front, body = load(path)
        ref = front.get("source_ref")
        if not isinstance(ref, dict) or (root / str(ref.get("file"))).resolve() != old.resolve():
            continue
        wanted = str(ref.get("section") or "").casefold()
        if any(wanted in title.casefold() for _, key in changes for title in key):
            source, problem = _source_text(root, {**ref, "file": new})
            lost = [name for name, text in criteria(body) if lost_quotes(text, source)]
            verdict = problem or (f"wording changed: {', '.join(lost)}" if lost else "quotes unchanged")
            hits.append(f"{front.get('id')}  [{front.get('status')}]  {front.get('title')} — {verdict}")
    return hits


def main(argv: "list[str] | None" = None) -> int:
    parser = argparse.ArgumentParser(description=(__doc__ or "").split("\n\n")[0])
    parser.add_argument("--root", type=Path, default=None)
    sub = parser.add_subparsers(dest="cmd", required=True)
    sub.add_parser("check", help="validate REQ files").add_argument("ids", nargs="*")
    p_diff = sub.add_parser("diff", help="compare two versions of a source document")
    p_diff.add_argument("old", type=Path)
    p_diff.add_argument("new", type=Path)
    args = parser.parse_args(argv)
    root = args.root or kb_root(Path(__file__).resolve())

    if args.cmd == "diff":
        old, new = root / args.old, root / args.new
        for path in (old, new):
            if not path.is_file():
                sys.stderr.write(f"no such file: {path}\n")
                return 1
        changes = diff(old, new)
        for kind, key in changes:
            print(f"{kind:8} {' > '.join(key[-3:])}")
        reqs = affected(root, old, new, changes)
        print(f"\n{len(changes)} section(s) differ; {len(reqs)} REQ(s) to review")
        for line in reqs:
            print(f"  {line}")
        return 0

    paths = sorted((root / BACKLOG).glob("REQ-*.md"))
    ids = Counter(str(load(p)[0].get("id")) for p in paths)
    chosen = [p for p in paths if not args.ids or any(p.name.startswith(f"{i}-") for i in args.ids)]
    unknown = [i for i in args.ids if not any(p.name.startswith(f"{i}-") for p in paths)]
    failed = len(unknown)
    for i in unknown:
        print(f"✗ {i}: no such REQ")
    for path in chosen:
        errors = check_req(root, path)
        front, body = load(path)
        if ids[str(front.get("id"))] > 1:
            errors.append(f"id {front.get('id')} is used by more than one file")
        failed += bool(errors)
        questions = len(OPEN_QUESTION.findall(body))
        print(f"{'✗' if errors else '✓'} {path.name}  [{front.get('status')}]  "
              f"{len(criteria(body))} AC, {questions} open question(s)")
        for error in errors:
            print(f"    {error}")
    return 1 if failed else 0


if __name__ == "__main__":
    for _stream in (sys.stdout, sys.stderr):  # Windows defaults to cp1252 + CRLF
        _stream.reconfigure(encoding="utf-8", newline="\n")  # type: ignore[union-attr]
    raise SystemExit(main())
