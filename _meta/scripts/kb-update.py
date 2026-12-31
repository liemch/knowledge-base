#!/usr/bin/env python3
"""
kb-update.py — Bring improvements of the KB base (the template) into a KB cloned from it.

Usage:
    ./_meta/scripts/kb-update.py check  [--source PATH_OR_URL] [--ref REF]   # what is new; changes nothing
    ./_meta/scripts/kb-update.py apply  [--source PATH_OR_URL] [--ref REF]   # on a new branch, nothing committed
    ./_meta/scripts/kb-update.py pin <commit> [--source ...]                 # set where this KB stands

The KB needs no shared git history with the base and may have its own `origin`: the base and the
last commit taken from it are recorded in _meta/config/kb-base.yml. Each file is merged three ways
(base then, base now, this KB), so the team's edits stay. Project knowledge is never written, and
what the team removed is not brought back.
"""
from __future__ import annotations

import argparse
import os
import re
import subprocess
import sys
import tempfile
from dataclasses import dataclass
from pathlib import Path

import yaml

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from kb_tools.roots import kb_root

CONFIG = "_meta/config/kb-base.yml"
LATEST = "refs/kb-base/latest"  # local only: `git push` does not send refs outside heads and tags
LINK = "120000"
# The team's knowledge. A README, a `_template` or an example in these folders belongs to the base.
DATA = re.compile(
    r"^(?:[01]\d-[^/]+\.md|CHANGELOG\.md|CLAUDE\.local\.md|_meta/manifest\.yml|_meta/config/[^/]+\.yml|_meta/versions/[^/]+\.yml"
    r"|_meta/(?:state|snapshots|upgrade-evidence|kb-graph)/.+|services/.+|docs/(?:features|lessons)/.+|diagrams/.+|runbooks/.+"
    r"|10-adr/.+|workdocs/.+|09-requirements/(?:backlog|business-rules|sources|traceability-matrix).*"
    r"|_sync/drive/(?:inbound|outbound)/(?:state/.+|[^/]+\.yml))$")
SHARED = re.compile(r"(?:^|/)(?:README\.md|_[^/]*|[^/]+\.example\.[^/]+|[^/]+\.schema\.json|\.gitkeep)$")


def is_data(path: str) -> bool:
    return bool(DATA.match(path)) and not SHARED.search(path)


class Git:
    def __init__(self, root: Path) -> None:
        self.root = root

    def raw(self, *args: str, ok: "tuple[int, ...]" = (0,)) -> bytes:
        proc = subprocess.run(["git", "-c", "core.quotepath=false", "-C", str(self.root), *args],
                              capture_output=True, timeout=600)
        if proc.returncode not in ok:
            raise ValueError(f"git {args[0]}: {proc.stderr.decode('utf-8', 'replace').strip()[:300]}")
        return proc.stdout

    def text(self, *args: str) -> str:
        return self.raw(*args).decode("utf-8", errors="replace").strip()

    def tree(self, commit: str) -> "dict[str, tuple[str, str]]":
        """path → (mode, blob)"""
        out = {}
        for entry in self.raw("ls-tree", "-r", "-z", commit).decode("utf-8", errors="replace").split("\0"):
            if entry:
                meta, path = entry.split("\t", 1)
                mode, kind, blob = meta.split()
                if kind == "blob":
                    out[path] = (mode, blob)
        return out


def config(root: Path) -> dict:
    path = root / CONFIG
    return (yaml.safe_load(path.read_text(encoding="utf-8")) or {}) if path.exists() else {}


def write_config(root: Path, source: str, ref: str, commit: str, skip: "list[str]") -> None:
    body = yaml.safe_dump({"source": source, "ref": ref, "commit": commit, "skip": skip}, sort_keys=False, allow_unicode=True)
    (root / CONFIG).parent.mkdir(parents=True, exist_ok=True)
    (root / CONFIG).write_text(
        "# Bộ KB base mà KB này lấy công cụ về. `kb-update.py` đọc và ghi file này.\n"
        "# skip: đường dẫn team tự giữ, không nhận từ base (vd `README.md`, `agents/`).\n" + body,
        encoding="utf-8", newline="\n")


def fetch(git: Git, source: str, ref: str) -> str:
    if re.search(r"://[^/@]+:[^/@]+@", source):
        raise ValueError("the source URL contains a password or token — use a credential helper instead")
    git.raw("fetch", "--no-tags", "--quiet", "--", source, f"+{ref}:{LATEST}")
    return git.text("rev-parse", LATEST)


def guess(git: Git, latest: str) -> "tuple[str, int]":
    """The base commit sharing the most identical files with this KB, for a KB that recorded none."""
    mine = {(p, blob) for p, (_, blob) in git.tree("HEAD").items() if not is_data(p)}
    best, most = "", 0
    for commit in git.text("rev-list", "--max-count=300", latest).split():
        same = len(mine & {(p, blob) for p, (_, blob) in git.tree(commit).items()})
        if same > most:
            best, most = commit, same
    return best, most


@dataclass
class Change:
    path: str
    kind: str  # update | add | merge | conflict | delete | data | removed-here | skipped
    mode: str = ""
    content: bytes = b""


def merge(git: Git, old: "str | None", mine: str, new: str) -> "tuple[bytes, bool]":
    """(merged text, has conflicts)"""
    with tempfile.TemporaryDirectory() as folder:
        names = []
        for label, blob in (("mine", mine), ("old", old), ("new", new)):
            path = Path(folder) / label
            path.write_bytes(git.raw("cat-file", "blob", blob) if blob else b"")
            names.append(str(path))
        proc = subprocess.run(["git", "merge-file", "-p", "-L", "this KB", "-L", "base before", "-L", "base now", *names],
                              capture_output=True, timeout=60)
    if proc.returncode < 0 or proc.returncode > 127:  # binary files
        return git.raw("cat-file", "blob", mine), True
    return proc.stdout, proc.returncode > 0


def plan(git: Git, old_commit: str, new_commit: str, skip: "list[str]") -> "list[Change]":
    old, new, mine = git.tree(old_commit), git.tree(new_commit), git.tree("HEAD")
    folders_here = {parent.as_posix() for p in mine for parent in Path(p).parents}
    folders_then = {parent.as_posix() for p in old for parent in Path(p).parents}
    changes = []
    for path in sorted(old.keys() | new.keys()):
        before, after, here = old.get(path), new.get(path), mine.get(path)
        if before == after or here == after:
            continue
        folder = Path(path).parent.as_posix()
        if any(path == s or path.startswith(s.rstrip("/") + "/") for s in skip):
            changes.append(Change(path, "skipped"))
        elif is_data(path):
            changes.append(Change(path, "data"))
        elif after is None:
            changes.append(Change(path, "delete" if here == before else "conflict"))
        elif here is None:
            # Gone here, or new inside a folder the team removed: a deliberate choice, keep it.
            gone = before is not None or (folder in folders_then and folder not in folders_here)
            changes.append(Change(path, "removed-here") if gone
                           else Change(path, "add", after[0], git.raw("cat-file", "blob", after[1])))
        elif before == here or (before and before[1] == here[1]):
            changes.append(Change(path, "update", after[0], git.raw("cat-file", "blob", after[1])))
        elif LINK in (here[0], after[0]):
            changes.append(Change(path, "conflict"))
        else:
            content, conflict = merge(git, before[1] if before else None, here[1], after[1])
            changes.append(Change(path, "conflict" if conflict else "merge", after[0], content))
    return changes


def write(git: Git, change: Change) -> None:
    target = git.root / change.path
    if change.kind == "delete":
        git.raw("rm", "-q", "--", change.path)
        return
    if not change.content:  # a conflict without a merged text: leave the file as it is
        return
    target.parent.mkdir(parents=True, exist_ok=True)
    if change.mode == LINK:
        target.unlink(missing_ok=True)
        try:
            os.symlink(change.content.decode(), target)
        except OSError:  # Windows without symlink rights: git keeps the link, the file holds its target
            target.write_bytes(change.content)
    else:
        target.write_bytes(change.content)
    if change.kind != "conflict":
        blob = subprocess.run(["git", "-C", str(git.root), "hash-object", "-w", "--stdin"], input=change.content,
                              capture_output=True, check=True).stdout.decode().strip()
        git.raw("update-index", "--add", "--cacheinfo", f"{change.mode},{blob},{change.path}")
        if change.mode == "100755" and os.name != "nt":
            target.chmod(0o755)


LABELS = {
    "add": "New files", "update": "Updated", "merge": "Merged with your team's edits",
    "conflict": "Needs a decision (both sides changed)", "delete": "Dropped by the base",
    "removed-here": "Not brought back (your team removed it)", "skipped": "Skipped (listed in kb-base.yml)",
    "data": "Your project's knowledge, not touched (the base changed its sample)",
}


def show(git: Git, old: str, new: str, changes: "list[Change]") -> None:
    commits = git.text("log", "--no-merges", "--format=%h %s", "--max-count=30", f"{old}..{new}").splitlines()
    print(f"Base {old[:8]} → {new[:8]}: {len(commits)}{'+' if len(commits) == 30 else ''} commit(s)")
    for line in commits:
        print(f"  {line}")
    for kind, label in LABELS.items():
        names = [c.path for c in changes if c.kind == kind]
        if names:
            print(f"\n{label}: {len(names)}")
            limit = 40 if kind == "conflict" else 12
            for name in names[:limit]:
                print(f"  {name}")
            if len(names) > limit:
                print(f"  … {len(names) - limit} more")


def main(argv: "list[str] | None" = None) -> int:
    parser = argparse.ArgumentParser(description=(__doc__ or "").split("\n\n")[0])
    parser.add_argument("--root", type=Path, default=None)
    sub = parser.add_subparsers(dest="cmd", required=True)
    for name in ("check", "apply", "pin"):
        command = sub.add_parser(name)
        command.add_argument("--source", help="git URL or local folder of the base, for this run")
        command.add_argument("--ref", help="branch, tag or commit of the base, for this run")
        if name == "pin":
            command.add_argument("commit")
    args = parser.parse_args(argv)
    root = (args.root or kb_root(Path(__file__).resolve())).resolve()
    git, saved = Git(root), config(root)
    source, ref = args.source or saved.get("source") or "", args.ref or saved.get("ref") or "main"
    skip = [str(s) for s in saved.get("skip") or []]
    try:
        if not source:
            raise ValueError(f"no base known: pass --source <url or folder>, or fill in {CONFIG}")
        latest = fetch(git, source, ref)
        if args.cmd == "pin":
            commit = git.text("rev-parse", "--verify", f"{args.commit}^{{commit}}")
            write_config(root, saved.get("source") or source, saved.get("ref") or ref, commit, skip)
            print(f"This KB stands at base {commit[:8]} ({CONFIG})")
            return 0
        old = str(saved.get("commit") or "")
        if not old:
            old, same = guess(git, latest)
            if not old:
                raise ValueError("this KB shares no file with the base — is the source right?")
            print(f"No base commit recorded. Closest: {old[:8]} ({same} identical files). If that is right:\n"
                  f"  kb-update.py pin {old[:12]} --source {source}\n")
            if args.cmd == "apply":
                return 2
        try:
            git.raw("cat-file", "-e", f"{old}^{{commit}}")
        except ValueError:
            raise ValueError(f"the base has no commit {old[:12]} — was its history rewritten? Use `pin`.") from None
        if old == latest:
            print(f"✓ Already at the latest base ({latest[:8]})")
            return 0
        changes = plan(git, old, latest, skip)
        if args.cmd == "check":
            show(git, old, latest, changes)
            return 0
        if git.text("status", "--porcelain"):
            raise ValueError("commit or stash your changes first, so the update can be undone")
        branch = f"kb-update/{latest[:8]}"
        git.raw("switch", "-q", "-c", branch)
        for change in changes:
            if change.kind in ("add", "update", "merge", "conflict", "delete"):
                write(git, change)
        write_config(root, saved.get("source") or source, saved.get("ref") or ref, latest, skip)
        git.raw("add", "--", CONFIG)
    except (ValueError, OSError, subprocess.SubprocessError, yaml.YAMLError) as exc:
        sys.stderr.write(f"✗ {exc}\n")
        return 2
    show(git, old, latest, changes)
    conflicts = sum(c.kind == "conflict" for c in changes)
    print(f"\nOn branch {branch}; nothing is committed." + (f" Resolve {conflicts} file(s) first." if conflicts else ""))
    return 1 if conflicts else 0


if __name__ == "__main__":
    for _stream in (sys.stdout, sys.stderr):  # Windows defaults to cp1252 + CRLF
        _stream.reconfigure(encoding="utf-8", newline="\n")  # type: ignore[union-attr]
    raise SystemExit(main())
