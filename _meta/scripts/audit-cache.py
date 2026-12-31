#!/usr/bin/env python3
"""
audit-cache.py — Re-judge only the docs that need it in `/kb-audit` Panel B.

A cached result stays valid while the doc and the rubric (docs/benchmark.md +
the judge agent) are unchanged. Whether the code a doc cites has moved on is
checked by citations.py, without an agent.

Usage:
    ./_meta/scripts/audit-cache.py plan [--all] [--json]
    ./_meta/scripts/audit-cache.py record < results.json
        results.json: {"<doc path>": {"result": "9.5 PASS", "note": "..."}, ...}
"""
from __future__ import annotations

import argparse
import hashlib
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from kb_tools.roots import kb_root

DOC_GLOBS = ("services/*.md", "docs/features/*.md", "[01][0-9]-*.md")
RUBRIC_FILES = ("docs/benchmark.md", "agents/kb-benchmark-judge.md")

def _sha(*texts: str) -> str:
    digest = hashlib.sha256()
    for text in texts:
        digest.update(text.encode("utf-8"))
        digest.update(b"\0")
    return digest.hexdigest()


def _read(path: Path) -> str:
    return path.read_text(encoding="utf-8") if path.exists() else ""


def _cache_path(root: Path) -> Path:
    return root / "_meta" / "state" / "audit-cache.json"


def _load(path: Path) -> dict:
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return {}


def docs(root: Path) -> list[str]:
    found = {
        p.relative_to(root).as_posix()
        for pattern in DOC_GLOBS
        for p in root.glob(pattern)
        if p.name != "README.md"
    }
    return sorted(found)


def plan(root: Path, judge_all: bool = False) -> dict:
    cache = _load(_cache_path(root))
    rubric = _sha(*(_read(root / f) for f in RUBRIC_FILES))
    stale: dict[str, str] = {}
    cached: dict[str, dict] = {}

    for doc in docs(root):
        text = _read(root / doc)
        entry: dict = cache.get(doc) or {}
        reason = None
        if judge_all:
            reason = "--all"
        elif not entry:
            reason = "never judged"
        elif entry.get("doc") != _sha(text):
            reason = "doc changed"
        elif entry.get("rubric") != rubric:
            reason = "rubric changed"
        if reason:
            stale[doc] = reason
        else:
            cached[doc] = {"result": entry["result"], "note": entry.get("note", "")}
    return {"judge": stale, "cached": cached}


def record(root: Path, results: dict) -> int:
    known = set(docs(root))
    unknown = sorted(set(results) - known)
    if unknown:
        raise ValueError(f"not an audited doc: {', '.join(unknown)}")
    cache = {k: v for k, v in _load(_cache_path(root)).items() if k in known}
    rubric = _sha(*(_read(root / f) for f in RUBRIC_FILES))
    for doc, value in results.items():
        cache[doc] = {
            "doc": _sha(_read(root / doc)), "rubric": rubric,
            "result": value["result"], "note": value.get("note", ""),
        }
    path = _cache_path(root)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(cache, indent=1, sort_keys=True, ensure_ascii=False) + "\n", encoding="utf-8")
    return len(results)


def main(argv: "list[str] | None" = None) -> int:
    parser = argparse.ArgumentParser(description=(__doc__ or "").split("\n\n")[0])
    parser.add_argument("--root", type=Path, default=None, help="KB root (default: auto)")
    sub = parser.add_subparsers(dest="cmd", required=True)
    p_plan = sub.add_parser("plan", help="list docs to judge and cached results")
    p_plan.add_argument("--all", action="store_true", help="ignore the cache")
    p_plan.add_argument("--json", action="store_true")
    sub.add_parser("record", help="store judge results (JSON on stdin)")
    args = parser.parse_args(argv)
    root = args.root or kb_root(Path(__file__).resolve())

    if args.cmd == "record":
        try:
            count = record(root, json.load(sys.stdin))
        except (ValueError, KeyError, TypeError) as exc:
            sys.stderr.write(f"✗ {exc}\n")
            return 1
        print(f"OK: recorded {count} result(s)")
        return 0

    out = plan(root, args.all)
    if args.json:
        print(json.dumps(out, ensure_ascii=False, indent=1))
        return 0
    print(f"JUDGE {len(out['judge'])} · CACHED {len(out['cached'])}")
    for doc, reason in out["judge"].items():
        print(f"  judge   {doc}  ({reason})")
    for doc, value in out["cached"].items():
        print(f"  cached  {doc}  {value['result']}")
    return 0


if __name__ == "__main__":
    for _stream in (sys.stdout, sys.stderr):  # Windows defaults to cp1252 + CRLF
        _stream.reconfigure(encoding="utf-8", newline="\n")  # type: ignore[union-attr]
    raise SystemExit(main())
