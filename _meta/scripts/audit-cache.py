#!/usr/bin/env python3
"""
audit-cache.py — Re-judge only the docs that need it in `/kb-audit` Panel B.

A cached result stays valid while ALL of these hold:
  * the doc itself is unchanged,
  * the rubric (docs/benchmark.md + the judge agent) is unchanged,
  * no source file the doc cites changed since the commit it was judged against
    (commits come from _meta/snapshots/latest.json).

Usage:
    ./_meta/scripts/audit-cache.py plan [--all] [--json]
    ./_meta/scripts/audit-cache.py record < results.json
        results.json: {"<doc path>": {"result": "9.5 PASS", "note": "..."}, ...}
"""
from __future__ import annotations

import argparse
import hashlib
import json
import re
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from kb_tools.roots import kb_root

DOC_GLOBS = ("services/*.md", "docs/features/*.md", "[01][0-9]-*.md")
RUBRIC_FILES = ("docs/benchmark.md", "agents/kb-benchmark-judge.md")
_CITED_RE = re.compile(r"([\w.-]+\.(?:cs|ts|tsx|js|jsx|py|java|kt|go|dart|sql))\b")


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


def sources(root: Path) -> dict[str, dict]:
    """service id -> {repo, commit} from the latest scan snapshot."""
    snap = _load(root / "_meta" / "snapshots" / "latest.json")
    code_root = Path(snap.get("code_root", "."))
    return {
        sid: {"repo": str(code_root / svc.get("path", "")), "commit": svc["source_commit"]}
        for sid, svc in (snap.get("services") or {}).items()
        if svc.get("source_commit") not in (None, "", "unknown")
    }


def changed_names(repo: str, old: str, new: str) -> "set[str] | None":
    """Base names of files changed between two commits; None when git cannot tell."""
    proc = subprocess.run(
        ["git", "-C", repo, "diff", "--name-only", "--no-renames", old, new],
        capture_output=True, text=True, timeout=120,
    )
    if proc.returncode != 0:
        return None
    return {Path(line).name for line in proc.stdout.splitlines() if line}


def plan(root: Path, judge_all: bool = False) -> dict:
    cache = _load(_cache_path(root))
    rubric = _sha(*(_read(root / f) for f in RUBRIC_FILES))
    current = sources(root)
    diffs: dict[tuple[str, str], "set[str] | None"] = {}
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
        else:
            cited = set(_CITED_RE.findall(text))
            for sid, now in current.items():
                old = entry.get("commits", {}).get(sid)
                if old == now["commit"] or not cited:
                    continue
                if not old:
                    reason = f"no judged commit for {sid}"
                    break
                key = (sid, old)
                if key not in diffs:
                    diffs[key] = changed_names(now["repo"], old, now["commit"])
                changed = diffs[key]
                if changed is None:
                    reason = f"cannot diff {sid}"
                    break
                hit = sorted(cited & changed)
                if hit:
                    reason = f"cited code changed: {', '.join(hit[:3])}"
                    break
        if reason:
            stale[doc] = reason
        else:
            cached[doc] = {"result": entry["result"], "note": entry.get("note", "")}
    return {"judge": stale, "cached": cached, "code_tracked": bool(current)}


def record(root: Path, results: dict) -> int:
    known = set(docs(root))
    unknown = sorted(set(results) - known)
    if unknown:
        raise ValueError(f"not an audited doc: {', '.join(unknown)}")
    cache = {k: v for k, v in _load(_cache_path(root)).items() if k in known}
    rubric = _sha(*(_read(root / f) for f in RUBRIC_FILES))
    commits = {sid: s["commit"] for sid, s in sources(root).items()}
    for doc, value in results.items():
        cache[doc] = {
            "doc": _sha(_read(root / doc)), "rubric": rubric, "commits": commits,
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
    print(f"JUDGE {len(out['judge'])} · CACHED {len(out['cached'])}"
          + ("" if out["code_tracked"] else " · ⚠ no scan snapshot: code changes not tracked"))
    for doc, reason in out["judge"].items():
        print(f"  judge   {doc}  ({reason})")
    for doc, value in out["cached"].items():
        print(f"  cached  {doc}  {value['result']}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
