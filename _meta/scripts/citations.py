#!/usr/bin/env python3
"""
citations.py — Check the `File.ext:line` citations in the docs with git, not with an agent.

Baseline = the commit each service was last synced at (kb-sync-state.yml).
Current  = the commit of the latest scan (_meta/snapshots/latest.json).

Usage:
    ./_meta/scripts/citations.py check  [--json] [doc ...]   # which citations are still right
    ./_meta/scripts/citations.py impact [--json]             # which docs a sync must open
    ./_meta/scripts/citations.py fix    [--dry-run]          # rewrite moved line numbers
    ./_meta/scripts/citations.py stamp  <doc> [<doc> ...]    # header commit of reviewed docs

`fix` only rewrites doc lines untouched since the last sync (a newer line may already
carry current numbers), skips ambiguous file names, and runs once per commit range.
What it could not fix is remembered in _meta/state/citations-fixed.json.

Statuses: ok · moved (same code, new line number) · changed (cited lines edited)
          · missing (file gone) · out-of-range (line past end of file).
Only citations that name a file are checked; a bare ":123" is not.
"""
from __future__ import annotations

import argparse
import json
import re
import subprocess
import sys
from datetime import date
from pathlib import Path

import yaml

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from kb_tools.roots import kb_root

DOC_GLOBS = ("services/*.md", "docs/features/*.md", "[01][0-9]-*.md", "diagrams/*.md", "runbooks/*.md")
_EXT = r"(?:cs|tsx|ts|jsx|js|py|java|kt|go|dart|sql|yml|yaml|json)"
# Docs name many config files that are not source (snapshots, KB files), so these are
# only checked when the citation carries a line number or the file exists in a repo.
_CONFIG_EXT = (".yml", ".yaml", ".json")
CITATION_RE = re.compile(rf"([\w./…-]*[\w-]\.{_EXT})\b(?::(\d+)(?:\s*[-–]\s*(\d+))?)?")
_HUNK_RE = re.compile(r"^@@ -(\d+)(?:,(\d+))? \+(\d+)(?:,(\d+))? @@", re.MULTILINE)
_TEST_RE = re.compile(r"(^|/)(tests?|__tests__)/|\.test\.|\.spec\.|Tests?\.cs$", re.IGNORECASE)
MAX_AMBIGUOUS = 3


def _git(repo: str, *args: str) -> "str | None":
    proc = subprocess.run(["git", "-C", repo, *args], capture_output=True, timeout=300)
    return proc.stdout.decode("utf-8", errors="replace") if proc.returncode == 0 else None


class Repo:
    def __init__(self, sid: str, path: str, current: str, baseline: str):
        self.sid, self.path, self.current, self.baseline = sid, path, current, baseline
        listing = _git(path, "ls-tree", "-r", "--name-only", current)
        if listing is None:
            raise ValueError(f"{sid}: cannot read commit {current[:12]} in {path}")
        self.files: dict[str, list[str]] = {}
        for name in listing.splitlines():
            self.files.setdefault(name.rsplit("/", 1)[-1], []).append(name)
        changed = _git(path, "diff", "--name-only", "--no-renames", baseline, current)
        if changed is None:
            raise ValueError(f"{sid}: cannot diff {baseline[:12]}..{current[:12]}")
        self.changed = set(changed.splitlines())
        # New or moved since the baseline: there are no old line numbers to translate.
        before = set((_git(path, "ls-tree", "-r", "--name-only", baseline) or "").splitlines())
        self.added = self.changed - before
        self._lengths: dict[str, int] = {}
        self._hunks: dict[str, list[tuple[int, int, int, int]]] = {}

    def length(self, path: str) -> int:
        if path not in self._lengths:
            text = _git(self.path, "show", f"{self.current}:{path}") or ""
            self._lengths[path] = len(text.splitlines())
        return self._lengths[path]

    def hunks(self, path: str) -> "list[tuple[int, int, int, int]]":
        if path not in self._hunks:
            diff = _git(self.path, "diff", "-U0", "--no-renames", self.baseline, self.current, "--", path) or ""
            self._hunks[path] = [
                (int(a), 1 if b == "" else int(b), int(c), 1 if d == "" else int(d))
                for a, b, c, d in (m.groups("") for m in _HUNK_RE.finditer(diff))
            ]
        return self._hunks[path]


def shift(hunks: "list[tuple[int, int, int, int]]", first: int, last: int) -> "int | None":
    """Line offset of the cited range, or None when the range itself was edited."""
    offset = 0
    for old_start, old_len, _, new_len in hunks:
        if old_len == 0:  # pure insertion after old_start
            if old_start < first:
                offset += new_len
            elif old_start < last:
                return None
        elif old_start + old_len - 1 < first:
            offset += new_len - old_len
        elif old_start <= last:
            return None
    return offset


def load_repos(root: Path) -> "list[Repo]":
    snap = json.loads((root / "_meta" / "snapshots" / "latest.json").read_text(encoding="utf-8"))
    state_path = root / "_meta" / "state" / "kb-sync-state.yml"
    state = yaml.safe_load(state_path.read_text(encoding="utf-8")) if state_path.exists() else {}
    baseline = {s["id"]: s.get("scanned_at_commit") for s in (state or {}).get("services", [])}
    code_root = Path(snap.get("code_root", "."))
    repos = []
    for sid, svc in snap.get("services", {}).items():
        current = svc.get("source_commit")
        if current and current != "unknown":
            repos.append(Repo(sid, str(code_root / svc["path"]), current, baseline.get(sid) or current))
    if not repos:
        raise ValueError("no scanned git repo in the snapshot — run scan-code.py first")
    return repos


def citations(text: str) -> "list[re.Match[str]]":
    """Real citations only: `*.service.ts` or `{Name}Command.cs` are naming patterns."""
    return [
        m for m in CITATION_RE.finditer(text)
        if (not m.group(1).rsplit("/", 1)[-1].startswith(".") or m.group(1).endswith(_CONFIG_EXT))
        and text[max(m.start() - 1, 0): m.start()] not in ("*", "}", ">", "]", "{", "<")
    ]


def candidates(repos: "list[Repo]", cited: str) -> "list[tuple[Repo, str]]":
    """Files a citation may point at; a partial path narrows by suffix."""
    # Drop leading "./" and "../" only: ".gitlab-ci.yml" keeps its dot.
    tail = re.sub(r"^(?:\.{0,2}/)+", "", re.split(r"(?:\.\.\.|…)/?", cited)[-1])
    name = tail.rsplit("/", 1)[-1]
    found = [(r, p) for r in repos for p in r.files.get(name, [])]
    narrowed = [(r, p) for r, p in found if p == tail or p.endswith("/" + tail) or tail.endswith("/" + p)]
    return narrowed or found


def status_of(repos: "list[Repo]", cited: str, first: "int | None", last: "int | None") -> "tuple[str, str]":
    found = candidates(repos, cited)
    if not found:
        return "missing", ""
    if first is None:
        return "ok", ""
    end = last or first
    results = []
    for repo, path in found:
        if path in repo.added:
            results.append(("changed" if end <= repo.length(path) else "out-of-range", path))
            continue
        if path in repo.changed:
            offset = shift(repo.hunks(path), first, end)
            if offset is None:
                results.append(("changed", path))
                continue
            if offset:
                new = f"{first + offset}-{end + offset}" if last else str(first + offset)
                results.append(("moved", f"{path}:{new}"))
                continue
        results.append(("ok" if end <= repo.length(path) else "out-of-range", path))
    # An ambiguous base name counts as right when any candidate is right.
    for wanted in ("ok", "moved", "changed", "out-of-range"):
        for result in results:
            if result[0] == wanted:
                return result
    return results[0]


def docs(root: Path) -> "list[str]":
    return sorted({
        p.relative_to(root).as_posix()
        for pattern in DOC_GLOBS for p in root.glob(pattern)
        if p.name != "README.md" and not p.name.startswith("_")
    })


def kb_own_files(root: Path) -> "set[str]":
    """Docs also cite the KB's own scripts; those are not source citations."""
    folders = ("_meta", "kb_tools", "scripts", "tests", ".claude")
    return {
        p.name for folder in folders for pattern in ("*.py", "*.yml", "*.yaml", "*.json")
        for p in (root / folder).rglob(pattern)
    }


def ignored(repos: "list[Repo]", own: "set[str]", cited: str, line: "str | None") -> bool:
    name = cited.rsplit("/", 1)[-1]
    if not (name in own or (name.endswith(_CONFIG_EXT) and not line)):
        return False
    return not candidates(repos, cited)


def check(root: Path, repos: "list[Repo]", only: "list[str] | None" = None) -> dict:
    report = {}
    own = kb_own_files(root)
    record, key = _record(root), _range_key(repos)
    for doc in only or docs(root):
        if record.get(doc, {}).get("range") == key:
            counts: dict[str, int] = {}
            for item in record[doc]["open"]:
                counts[item["status"]] = counts.get(item["status"], 0) + 1
            report[doc] = {"counts": counts, "problems": record[doc]["open"]}
            continue
        text = (root / doc).read_text(encoding="utf-8")
        counts = {}
        problems = []
        for m in citations(text):
            cited, first, last = m.group(1), m.group(2), m.group(3)
            if ignored(repos, own, cited, first):
                continue
            status, where = status_of(repos, cited, int(first) if first else None, int(last) if last else None)
            counts[status] = counts.get(status, 0) + 1
            if status != "ok":
                problems.append({
                    "line": text.count("\n", 0, m.start()) + 1,
                    "cited": m.group(0), "status": status, "now": where,
                })
        report[doc] = {"counts": counts, "problems": problems}
    return report


def _record_path(root: Path) -> Path:
    return root / "_meta" / "state" / "citations-fixed.json"


def _record(root: Path) -> dict:
    path = _record_path(root)
    return json.loads(path.read_text(encoding="utf-8")) if path.exists() else {}


def _range_key(repos: "list[Repo]") -> str:
    return ",".join(sorted(f"{r.sid}:{r.baseline}..{r.current}" for r in repos))


def lines_unchanged_since_sync(root: Path, doc: str, repos: "list[Repo]") -> "set[int]":
    """Doc line numbers last written at or before the KB commit that recorded the baseline."""
    marks = [r.baseline for r in repos if r.baseline != r.current]
    state = "_meta/state/kb-sync-state.yml"
    synced = ""
    for mark in marks:
        found = (_git(str(root), "log", "-1", "--format=%H", f"-S{mark}", "--", state) or "").strip()
        synced = found or synced
    if not synced:
        raise ValueError(f"no KB commit recorded the sync baseline in {state}")
    older = set((_git(str(root), "rev-list", synced) or "").split())
    blame = _git(str(root), "blame", "--line-porcelain", "--", doc) or ""
    return {
        int(m.group(2)) for m in re.finditer(r"^([0-9a-f]{40}) \d+ (\d+)", blame, re.MULTILINE)
        if m.group(1) in older
    }


def fix(root: Path, repos: "list[Repo]", dry_run: bool = False) -> dict:
    """Rewrite moved line numbers; return what was fixed and what still needs a reader."""
    record, key, own = _record(root), _range_key(repos), kb_own_files(root)
    fixed: dict[str, int] = {}
    open_items: dict[str, list[dict]] = {}
    for doc in docs(root):
        if record.get(doc, {}).get("range") == key:
            open_items[doc] = record[doc]["open"]
            continue
        text = (root / doc).read_text(encoding="utf-8")
        safe: "set[int] | None" = None
        edits, remaining = [], []
        for m in citations(text):
            cited, first, last = m.group(1), m.group(2), m.group(3)
            if ignored(repos, own, cited, first):
                continue
            status, where = status_of(repos, cited, int(first) if first else None, int(last) if last else None)
            if status == "ok":
                continue
            line = text.count("\n", 0, m.start()) + 1
            if status == "moved" and len(candidates(repos, cited)) == 1:
                if safe is None:
                    safe = lines_unchanged_since_sync(root, doc, repos)
                if line in safe:
                    new_first, _, new_last = where.rsplit(":", 1)[1].partition("-")
                    edits.append((m.start(2), m.end(2), new_first))
                    if last:
                        edits.append((m.start(3), m.end(3), new_last))
                    fixed[doc] = fixed.get(doc, 0) + 1
                    continue
            remaining.append({"line": line, "cited": m.group(0), "status": status, "now": where})
        for start, end, value in sorted(edits, reverse=True):
            text = text[:start] + value + text[end:]
        open_items[doc] = remaining
        if not dry_run:
            (root / doc).write_text(text, encoding="utf-8")
            record[doc] = {"range": key, "open": remaining}
    if not dry_run:
        path = _record_path(root)
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(record, indent=1, sort_keys=True, ensure_ascii=False) + "\n", encoding="utf-8")
    return {"fixed": fixed, "open": {d: v for d, v in open_items.items() if v}}


def stamp(root: Path, repos: "list[Repo]", only: "list[str]", today: str) -> "list[str]":
    """Move the header of reviewed docs to the synced commits. Only header lines change."""
    short = {Path(r.path).name: r.current[:8] for r in repos}
    pattern = re.compile(r"\b(" + "|".join(map(re.escape, short)) + r")@[0-9a-f]{7,40}")
    done = []
    for doc in only:
        lines = (root / doc).read_text(encoding="utf-8").split("\n")
        stamped = False
        for i, line in enumerate(lines):
            if line.startswith("> Source Commit:") and pattern.search(line):
                lines[i] = pattern.sub(lambda m: f"{m.group(1)}@{short[m.group(1)]}", line)
                stamped = True
            elif stamped and line.startswith("> Last Audited:"):
                lines[i] = f"> Last Audited: `{today}`"
                break
        if stamped:
            (root / doc).write_text("\n".join(lines), encoding="utf-8")
            done.append(doc)
    return done


def impact(root: Path, repos: "list[Repo]") -> dict:
    """Docs citing changed files, and changed source files no doc mentions."""
    affected: dict[str, list[str]] = {}
    mentioned: set[tuple[str, str]] = set()
    gone: set[str] = set()  # cited names no longer in the code
    own = kb_own_files(root)
    for doc in docs(root):
        text = (root / doc).read_text(encoding="utf-8")
        hits: set[str] = set()
        for cited, line in {(m.group(1), m.group(2)) for m in citations(text)}:
            if ignored(repos, own, cited, line):
                continue
            found = candidates(repos, cited)
            # A vague base name (index.tsx) would pull in every doc: skip it.
            if len(found) > MAX_AMBIGUOUS:
                continue
            for repo, path in found:
                mentioned.add((repo.sid, path))
                if path in repo.changed:
                    hits.add(path)
            if not found:
                gone.add(cited.rsplit("/", 1)[-1])
                hits.add(f"{cited} (not in code)")
        if hits:
            affected[doc] = sorted(hits)
    source = re.compile(rf"\.{_EXT}$")
    uncited = {
        repo.sid: sorted(
            p for p in repo.changed
            if source.search(p) and not _TEST_RE.search(p) and (repo.sid, p) not in mentioned and p.rsplit("/", 1)[-1] not in gone
        )
        for repo in repos
    }
    return {"docs": affected, "uncited": uncited, "total_docs": len(docs(root))}


def main(argv: "list[str] | None" = None) -> int:
    parser = argparse.ArgumentParser(description=(__doc__ or "").split("\n\n")[0])
    parser.add_argument("--root", type=Path, default=None)
    sub = parser.add_subparsers(dest="cmd", required=True)
    p_check = sub.add_parser("check")
    p_check.add_argument("docs", nargs="*")
    p_check.add_argument("--json", action="store_true")
    sub.add_parser("impact").add_argument("--json", action="store_true")
    sub.add_parser("fix").add_argument("--dry-run", action="store_true")
    sub.add_parser("stamp", help="set Source Commit on docs you have reviewed").add_argument("docs", nargs="+")
    args = parser.parse_args(argv)
    root = args.root or kb_root(Path(__file__).resolve())
    try:
        repos = load_repos(root)
    except (OSError, ValueError) as exc:
        sys.stderr.write(f"✗ {exc}\n")
        return 1

    if args.cmd == "check":
        report = check(root, repos, args.docs or None)
        if args.json:
            print(json.dumps(report, ensure_ascii=False, indent=1))
            return 0
        total: dict[str, int] = {}
        for doc, data in report.items():
            for status, n in data["counts"].items():
                total[status] = total.get(status, 0) + n
            bad = {k: v for k, v in data["counts"].items() if k != "ok"}
            if bad:
                print(f"{doc}  " + " ".join(f"{k}={v}" for k, v in sorted(bad.items())))
        print("TOTAL " + " ".join(f"{k}={v}" for k, v in sorted(total.items())))
        return 0

    if args.cmd == "stamp":
        done = stamp(root, repos, args.docs, date.today().isoformat())
        print(f"Stamped {len(done)}/{len(args.docs)} doc(s)")
        for doc in sorted(set(args.docs) - set(done)):
            print(f"  no matching Source Commit header: {doc}")
        return 0

    if args.cmd == "fix":
        try:
            outcome = fix(root, repos, args.dry_run)
        except ValueError as exc:
            sys.stderr.write(f"✗ {exc}\n")
            return 1
        print(f"{'Would fix' if args.dry_run else 'Fixed'} {sum(outcome['fixed'].values())} citation(s) "
              f"in {len(outcome['fixed'])} doc(s)")
        totals: dict[str, int] = {}
        for items in outcome["open"].values():
            for item in items:
                totals[item["status"]] = totals.get(item["status"], 0) + 1
        print("Still open: " + (" ".join(f"{k}={v}" for k, v in sorted(totals.items())) or "none"))
        return 0

    result = impact(root, repos)
    if args.json:
        print(json.dumps(result, ensure_ascii=False, indent=1))
        return 0
    print(f"Docs to open: {len(result['docs'])}/{result['total_docs']}")
    for doc, hits in sorted(result["docs"].items(), key=lambda kv: -len(kv[1])):
        print(f"  {doc}  ({len(hits)}) " + ", ".join(h.rsplit('/', 1)[-1] for h in hits[:4]))
    for sid, files in result["uncited"].items():
        print(f"Changed but cited by no doc — {sid}: {len(files)}")
        for name in files[:15]:
            print(f"  {name}")
    return 0


if __name__ == "__main__":
    for _stream in (sys.stdout, sys.stderr):  # Windows defaults to cp1252 + CRLF
        _stream.reconfigure(encoding="utf-8", newline="\n")  # type: ignore[union-attr]
    raise SystemExit(main())
