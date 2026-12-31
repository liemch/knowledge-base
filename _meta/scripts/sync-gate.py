#!/usr/bin/env python3
"""
sync-gate.py — Did a source change come with the matching KB change?

Rules live in _meta/config/sync-map.yml. Unlike citations.py this also catches
brand-new files, which no doc cites yet. No agent, no tokens.

Usage:
    ./_meta/scripts/sync-gate.py <base-ref> --repo ../<service> [--head REF] [--kb-base REF] [--strict]

Exit: 0 ok (or warnings without --strict) · 1 missing KB update with --strict · 2 usage error.
"""
from __future__ import annotations

import argparse
import re
import subprocess
import sys
from pathlib import Path

import yaml

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from kb_tools.roots import kb_root


def glob_re(pattern: str) -> "re.Pattern[str]":
    """`**/` = any depth (also none), `**` = anything, `*`/`?` stay inside one segment."""
    tokens = {"**/": "(?:.*/)?", "**": ".*", "*": "[^/]*", "?": "[^/]"}
    parts = re.split(r"(\*\*/|\*\*|\*|\?)", pattern)
    return re.compile("".join(tokens.get(p, re.escape(p)) for p in parts) + r"\Z")


def _git(repo: Path, *args: str) -> "list[str]":
    proc = subprocess.run(
        ["git", "-c", "core.quotepath=false", "-C", str(repo), *args],
        capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=120,
    )
    if proc.returncode != 0:
        raise ValueError(f"git {args[0]} failed in {repo}: {proc.stderr.strip()[:200]}")
    return [line for line in proc.stdout.splitlines() if line]


def kb_changes(root: Path, base: "str | None") -> "set[str]":
    """Files changed in the KB: working tree, plus commits since ``base``."""
    changed = set(_git(root, "diff", "--name-only", "--relative", "HEAD"))
    changed |= set(_git(root, "ls-files", "--others", "--exclude-standard"))
    if base:
        changed |= set(_git(root, "diff", "--name-only", "--relative", f"{base}...HEAD"))
    return changed


def evaluate(rules: "list[dict]", source: "list[str]", kb: "set[str]", ignore: "list[str]") -> "list[dict]":
    skipped = [glob_re(g) for g in ignore]
    source = [f for f in source if not any(r.match(f) for r in skipped)]
    missing = []
    for rule in rules:
        pattern = glob_re(rule["source"])
        hits = [f for f in source if pattern.match(f)]
        docs = [glob_re(d) for d in rule["docs"]]
        if hits and not any(d.match(f) for d in docs for f in kb):
            missing.append({"source": rule["source"], "files": hits, "docs": rule["docs"]})
    return missing


def main(argv: "list[str] | None" = None) -> int:
    parser = argparse.ArgumentParser(description=(__doc__ or "").split("\n\n")[0])
    parser.add_argument("base", help="source ref to compare from, e.g. origin/main")
    parser.add_argument("--repo", type=Path, required=True)
    parser.add_argument("--head", default="HEAD")
    parser.add_argument("--kb-base", help="also count KB commits since this KB ref")
    parser.add_argument("--root", type=Path, default=None)
    parser.add_argument("--strict", action="store_true")
    args = parser.parse_args(argv)
    root = args.root or kb_root(Path(__file__).resolve())
    path = root / "_meta" / "config" / "sync-map.yml"
    try:
        if not path.exists():
            raise ValueError(f"no rules: copy sync-map.example.yml to {path}")
        config = yaml.safe_load(path.read_text(encoding="utf-8")) or {}
        source = _git(args.repo, "diff", "--name-only", "--no-renames", f"{args.base}...{args.head}")
        missing = evaluate(config["rules"], source, kb_changes(root, args.kb_base), config.get("ignore") or [])
    except (ValueError, KeyError, yaml.YAMLError) as exc:
        sys.stderr.write(f"✗ {exc}\n")
        return 2
    for item in missing:
        print(f"⚠ {item['source']} changed ({len(item['files'])}): " + ", ".join(item["files"][:5]))
        print(f"    review: {', '.join(item['docs'])}")
    if not missing:
        print(f"✓ No sync-map rule broken by the {len(source)} changed source file(s)")
        print("  This checks file types only; `kb-task.py after` finds the KB lines a change makes wrong.")
    return 1 if missing and args.strict else 0


if __name__ == "__main__":
    for _stream in (sys.stdout, sys.stderr):  # Windows defaults to cp1252 + CRLF
        _stream.reconfigure(encoding="utf-8", newline="\n")  # type: ignore[union-attr]
    raise SystemExit(main())
