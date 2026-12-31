#!/usr/bin/env python3
"""
kb-dashboard.py — One read-only HTML page showing the state of the KB, for the tech lead, PM and BA.

Usage:
    ./_meta/scripts/kb-dashboard.py [--fetch] [--out FILE] [--open]

Shows the features fixed most often, docs whose cited code changed, requirements, and a feature
lookup. Reads the KB and the local source repos as last fetched (`--fetch` updates them first, without
touching files or branches); writes only the page. The page holds commit titles and file names of
the project: it is git-ignored, share it with care.
"""
from __future__ import annotations

import argparse
import importlib.util
import json
import os
import re
import subprocess
import sys
import webbrowser
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime
from pathlib import Path
from types import ModuleType

import yaml

sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from citations import (
    MAX_AMBIGUOUS,
    Repo,
    candidates,
    citations,
    docs,
    ignored,
    kb_own_files,
    status_of,
)

from kb_tools.roots import kb_root
from kb_tools.sections import sections

PAGE = Path(__file__).with_suffix(".html")
OUT = "_meta/state/kb-dashboard.html"
DAYS = 90
MAX_CODE = 60
FETCH_SECONDS = 60
# Written for people who know the business, unlike API lists and code maps.
RULE_DOCS = ("00-glossary.md", "04-business-domain.md")
RULE_SECTIONS = re.compile(r"business (?:rules?|intent)|main flow|edge cases|actors|quy tắc|nghiệp vụ|luồng chính", re.IGNORECASE)
NO_TEST = {"", "-", "—", "n/a", "tbd"}


def _sibling(name: str) -> ModuleType:
    """Load a script whose file name is not a module name."""
    key = name.replace("-", "_")
    if key not in sys.modules:
        spec = importlib.util.spec_from_file_location(key, Path(__file__).with_name(f"{name}.py"))
        assert spec and spec.loader
        sys.modules[key] = module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
    return sys.modules[key]


task, req = _sibling("kb-task"), _sibling("req-check")


def doc_state(root: Path, repos: "list[Repo]") -> "tuple[dict[str, list[dict]], dict[str, list[str]]]":
    """(citations to review per doc, code files per doc). Unchanged files are never opened."""
    stale: "dict[str, list[dict]]" = {}
    code: "dict[str, list[str]]" = {}
    own = kb_own_files(root)
    for doc in docs(root):
        text = (root / doc).read_text(encoding="utf-8")
        lines = text.splitlines()
        history = {n + 1 for s in sections(lines) if task.SKIPPED_SECTIONS.search(s.title) for n in range(s.start, s.end)}
        files: "dict[str, None]" = {}
        for m in citations(text):
            cited, first, last = m[1], m[2], m[3]
            found = candidates(repos, cited)
            if 0 < len(found) <= MAX_AMBIGUOUS:
                files.update(dict.fromkeys(f"{Path(r.path).name}/{p}" for r, p in found))
            if found and not any(p in r.changed for r, p in found) or ignored(repos, own, cited, first):
                continue
            number = text.count("\n", 0, m.start()) + 1
            if number in history:  # a changelog row describes the past
                continue
            status = status_of(repos, cited, int(first) if first else None, int(last) if last else None)[0]
            if status in ("changed", "missing", "out-of-range"):
                stale.setdefault(doc, []).append({"line": number, "cited": m[0], "status": status})
        code[doc] = list(files)[:MAX_CODE]
    return stale, code


def tested(root: Path) -> "set[str]":
    """REQ ids having a test file in the traceability matrix; sample rows sit in code fences."""
    path = root / "09-requirements/traceability-matrix.md"
    if not path.exists():
        return set()
    text = re.sub(r"^```.*?^```", "", path.read_text(encoding="utf-8"), flags=re.DOTALL | re.MULTILINE)
    out, column = set(), None
    for line in text.splitlines():
        cells = [c.strip() for c in line.strip().strip("|").split("|")] if line.lstrip().startswith("|") else []
        if not cells:
            column = None
        elif "Test file" in cells:
            column = cells.index("Test file")
        elif column is not None and cells[0].startswith("REQ-") and len(cells) > column and cells[column].casefold() not in NO_TEST:
            out.add(cells[0])
    return out


def requirements(root: Path) -> "list[dict]":
    done = tested(root)
    out = []
    for path in sorted((root / req.BACKLOG).glob("REQ-*.md")):
        front, body = req.load(path)
        rid = str(front.get("id") or path.stem)
        out.append({"id": rid, "title": str(front.get("title") or ""), "status": str(front.get("status") or "?"),
                    "priority": str(front.get("priority") or ""), "ac": len(req.criteria(body)), "tested": rid in done,
                    "file": path.relative_to(root).as_posix()})
    return out


def rules(root: Path) -> "list[list]":
    """[doc, line number, section, text] of every business line, word for word."""
    out: "list[list]" = []
    fenced: "dict[str, set[int]]" = {}
    for line in task.lines_of(root):
        folder = line.doc.rpartition("/")[0]
        if not (line.doc in RULE_DOCS or folder in ("docs/lessons", "09-requirements/business-rules")
                or folder == "docs/features" and RULE_SECTIONS.search(line.heading)):
            continue
        if line.doc not in fenced:  # diagrams and samples are not sentences
            body = (root / line.doc).read_text(encoding="utf-8")
            fenced[line.doc] = {n for m in re.finditer(r"^\s*```.*?^\s*```", body, re.DOTALL | re.MULTILINE)
                                for n in range(body.count("\n", 0, m.start()) + 1, body.count("\n", 0, m.end()) + 2)}
        if line.number in fenced[line.doc]:
            continue
        text = line.text
        if text.startswith("|"):
            text = " · ".join(c.strip() for c in text.strip("|").split("|") if c.strip())
        text = re.sub(r"^(?:[-*>]|\d+\.)\s+", "", text)
        if len(text) > 15 and not re.match(r"#|[\s·:-]+$", text):
            out.append([line.doc, line.number, line.heading, text])
    return out


def _title(path: Path) -> str:
    match = re.search(r"^# +(.+)$", path.read_text(encoding="utf-8"), re.MULTILINE)
    return match[1].strip() if match else path.stem


def features(root: Path, manifest: dict, code: "dict[str, list[str]]") -> "list[dict]":
    """One entry per feature doc, joined with the manifest; manifest features without a doc come last."""
    out: "dict[str, dict]" = {}
    for path in sorted((root / "docs/features").glob("*.md")):
        if path.name != "README.md" and not path.name.startswith("_"):
            doc = path.relative_to(root).as_posix()
            out[doc] = {"name": path.stem, "title": _title(path), "doc": doc, "code": code.get(doc, []),
                        "lessons": task.lessons(root, doc), "ids": [], "about": [], "services": [], "endpoints": [], "reqs": []}
    for item in manifest.get("features") or []:
        owner = next((a["file"] for a in item.get("knowledge_anchors") or [] if a.get("file") in out), None)
        entry = out[owner] if owner else out.setdefault(str(item.get("id")), {
            "name": str(item.get("id")), "title": str(item.get("id")), "doc": "", "code": [], "lessons": [],
            "ids": [], "about": [], "services": [], "endpoints": [], "reqs": []})
        for key, values in (("ids", [item.get("id")]), ("about", [item.get("description")]), ("services", [item.get("owner_service")]),
                            ("endpoints", item.get("endpoints") or []), ("reqs", item.get("requirement_ids") or [])):
            entry[key] += [str(v) for v in values if v and str(v) not in entry[key]]
    return list(out.values())


def fetch(repo: Path) -> bool:
    """Update the remote branches of one repo. Never asks for a password: offline means the old data is used."""
    try:
        return subprocess.run(["git", "-C", str(repo), "fetch", "--quiet", "origin"], capture_output=True, timeout=FETCH_SECONDS,
                              stdin=subprocess.DEVNULL,
                              env={**os.environ, "GIT_TERMINAL_PROMPT": "0", "GCM_INTERACTIVE": "never"}).returncode == 0
    except subprocess.TimeoutExpired:
        return False


def fetch_all(root: Path) -> "list[str]":
    """Names of the source repos that could not be updated."""
    paths = sorted({s.path for s in task.services(root, None)})
    with ThreadPoolExecutor(max_workers=4) as pool:
        return [p.name for p, ok in zip(paths, pool.map(fetch, paths)) if not ok]


def collect(root: Path, now: str) -> dict:
    manifest = yaml.safe_load((root / "_meta/manifest.yml").read_text(encoding="utf-8")) or {}
    found = task.services(root, None)
    repos, sources = [], []
    for service in found:
        current = task.head(service)
        repo = task.compare(service, current)
        if repo:
            repos.append(repo)
        sources.append({"repo": service.path.name, "ref": service.ref or "HEAD", "commit": current[:8],
                        "day": task.git(service.path, "log", "-1", "--format=%cs", current).strip(),
                        "synced": service.synced[:8] if repo else "",
                        "behind": int(task.git(service.path, "rev-list", "--count", f"{service.synced}..{current}"))
                        if repo and service.synced else None})
    names = {s.path.name for s in found}
    listed = [str(s.get("repo") or s.get("id")).rstrip("/").rsplit("/", 1)[-1] for s in manifest.get("services") or []]
    stale, code = doc_state(root, repos) if repos else ({}, {})
    commits = [{"sha": c.sha, "day": c.day, "title": c.title, "repo": c.repo, "fix": c.is_fix,
                "docs": sorted(c.docs), "uncited": c.uncited} for c in task.activity(root, found, DAYS)]
    return {"project": str((manifest.get("project") or {}).get("name") or root.name), "generated": now, "sources": sources,
            "absent": [n for n in listed if n not in names], "features": features(root, manifest, code),
            "kb": root.name, "rules": rules(root), "stale": stale, "commits": commits, "reqs": requirements(root)}


def page(data: dict) -> str:
    # "<" is escaped so that no commit title can close the script element.
    text = json.dumps(data, ensure_ascii=False, separators=(",", ":")).replace("<", "\\u003c")
    return PAGE.read_text(encoding="utf-8").replace("__DATA__", text)


def main(argv: "list[str] | None" = None) -> int:
    parser = argparse.ArgumentParser(description=(__doc__ or "").split("\n\n")[0])
    parser.add_argument("--root", type=Path, default=None)
    parser.add_argument("--out", type=Path, default=None, help=f"page to write (default: {OUT})")
    parser.add_argument("--fetch", action="store_true", help="first get new commits of the source repos")
    parser.add_argument("--open", action="store_true", help="open the page in the browser")
    args = parser.parse_args(argv)
    root = (args.root or kb_root(Path(__file__).resolve())).resolve()
    out = (args.out or root / OUT).resolve()
    try:
        old = fetch_all(root) if args.fetch else []
        data = collect(root, datetime.now().strftime("%Y-%m-%d %H:%M"))
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(page(data), encoding="utf-8", newline="\n")
    except (ValueError, OSError, yaml.YAMLError) as exc:
        sys.stderr.write(f"✗ {exc}\n")
        return 2
    print(f"✓ {out}\n  {len(data['features'])} features, {len(data['stale'])} docs to review, "
          f"{sum(c['fix'] for c in data['commits'])} fix commits in {DAYS} days, {len(data['reqs'])} REQ")
    for name in data["absent"]:
        print(f"⚠ source repo {name} is not next to the KB: its history is missing from the page")
    for name in old:
        print(f"⚠ could not fetch {name} (offline, VPN or sign-in?): the page uses its last fetched commits")
    if args.open:
        webbrowser.open(out.as_uri())
    return 0


if __name__ == "__main__":
    for _stream in (sys.stdout, sys.stderr):  # Windows defaults to cp1252 + CRLF
        _stream.reconfigure(encoding="utf-8", newline="\n")  # type: ignore[union-attr]
    raise SystemExit(main())
