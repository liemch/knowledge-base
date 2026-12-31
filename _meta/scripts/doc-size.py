#!/usr/bin/env python3
"""
doc-size.py — Warn about docs so large that reading one costs too many tokens.

Usage:
    ./_meta/scripts/doc-size.py [--max-tokens 20000] [--strict]

Tokens are estimated as characters / 3. Generated files (services/generated/),
the changelog and requirement imports are not checked.
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from kb_tools.roots import kb_root

DOC_GLOBS = ("services/*.md", "docs/features/*.md", "[01][0-9]-*.md", "runbooks/*.md")
# Loaded into every session, so they get a much tighter limit.
ALWAYS_LOADED = ("CLAUDE.md", "AGENTS.md")
ALWAYS_LOADED_MAX = 5000


def oversized(root: Path, max_tokens: int) -> "list[tuple[str, int]]":
    found = {p for pattern in DOC_GLOBS for p in root.glob(pattern)}
    sizes = [(p.relative_to(root).as_posix(), len(p.read_text(encoding="utf-8")) // 3) for p in found]
    big = [s for s in sizes if s[1] > max_tokens]
    for name in ALWAYS_LOADED:
        path = root / name
        tokens = len(path.read_text(encoding="utf-8")) // 3 if path.exists() else 0
        if tokens > min(ALWAYS_LOADED_MAX, max_tokens):
            big.append((name, tokens))
    return sorted(big, key=lambda s: -s[1])


def main(argv: "list[str] | None" = None) -> int:
    parser = argparse.ArgumentParser(description=(__doc__ or "").split("\n\n")[0])
    parser.add_argument("--root", type=Path, default=None)
    parser.add_argument("--max-tokens", type=int, default=20000)
    parser.add_argument("--strict", action="store_true", help="exit 1 when any doc is too large")
    args = parser.parse_args(argv)
    big = oversized(args.root or kb_root(Path(__file__).resolve()), args.max_tokens)
    for name, tokens in big:
        print(f"⚠ {name}  ~{tokens} tokens (too large) — split it, or move generated tables out")
    if not big:
        print("✓ no oversized doc")
    return 1 if big and args.strict else 0


if __name__ == "__main__":
    for _stream in (sys.stdout, sys.stderr):  # Windows defaults to cp1252 + CRLF
        _stream.reconfigure(encoding="utf-8", newline="\n")  # type: ignore[union-attr]
    raise SystemExit(main())
