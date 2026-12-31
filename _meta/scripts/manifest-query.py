#!/usr/bin/env python3
"""
manifest-query.py — Print only the manifest entries you need, never the whole file.

Usage:
    ./_meta/scripts/manifest-query.py find <word> [<word> ...]   # all words must match
    ./_meta/scripts/manifest-query.py get <id>                   # one full entry
    ./_meta/scripts/manifest-query.py list <section>             # ids only
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

import yaml

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from kb_tools.roots import kb_root


def entries(manifest: dict) -> "list[tuple[str, dict]]":
    """(section, entry) for every id-keyed list in the manifest."""
    return [
        (section, item)
        for section, value in manifest.items()
        if isinstance(value, list)
        for item in value
        if isinstance(item, dict) and "id" in item
    ]


def find(manifest: dict, words: "list[str]") -> "list[tuple[str, dict]]":
    wanted = [w.casefold() for w in words]
    hits = []
    for section, item in entries(manifest):
        text = json.dumps(item, ensure_ascii=False, default=str).casefold()
        if all(w in text for w in wanted):
            hits.append((section, item))
    return hits


def summary(section: str, item: dict) -> str:
    owner = item.get("owner_service") or item.get("bounded_context") or ""
    text = " ".join(str(item.get("description") or item.get("title") or item.get("name") or "").split())
    if len(text) > 100:
        text = text[:99] + "…"
    return f"{section}  {item['id']}  {owner}  {text}".rstrip()


def main(argv: "list[str] | None" = None) -> int:
    parser = argparse.ArgumentParser(description=(__doc__ or "").split("\n\n")[0])
    parser.add_argument("--file", type=Path, default=None, help="manifest path (default: KB manifest)")
    sub = parser.add_subparsers(dest="cmd", required=True)
    p_find = sub.add_parser("find", help="one line per entry containing all words")
    p_find.add_argument("words", nargs="+")
    p_find.add_argument("--limit", type=int, default=20)
    sub.add_parser("get", help="full entry by id").add_argument("id")
    sub.add_parser("list", help="ids of a section").add_argument("section")
    args = parser.parse_args(argv)
    path = args.file or kb_root(Path(__file__).resolve()) / "_meta" / "manifest.yml"
    manifest = yaml.safe_load(path.read_text(encoding="utf-8")) or {}

    if args.cmd == "find":
        hits = find(manifest, args.words)
        for section, item in hits[: args.limit]:
            print(summary(section, item))
        if len(hits) > args.limit:
            print(f"… {len(hits) - args.limit} more — add a word to narrow")
    elif args.cmd == "get":
        hits = [(s, i) for s, i in entries(manifest) if i["id"] == args.id]
        for section, item in hits:
            print(f"# {section}")
            print(yaml.safe_dump([item], allow_unicode=True, sort_keys=False, width=200).rstrip())
    else:
        hits = [(s, i) for s, i in entries(manifest) if s == args.section]
        for _, item in hits:
            print(item["id"])
    if not hits:
        sys.stderr.write("no match\n")
        return 1
    return 0


if __name__ == "__main__":
    for _stream in (sys.stdout, sys.stderr):  # Windows defaults to cp1252 + CRLF
        _stream.reconfigure(encoding="utf-8", newline="\n")  # type: ignore[union-attr]
    raise SystemExit(main())
