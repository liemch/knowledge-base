#!/usr/bin/env python3
"""
kb-task.py — What the KB knows before a code change, and what the change makes wrong in it.

Run it from the source repo you are working in:
    <kb>/_meta/scripts/kb-task.py before "<phrase>" ["<phrase>" ...]   # rules, code, warnings
    <kb>/_meta/scripts/kb-task.py after [--base REF] [--strict]        # KB lines to correct
    <kb>/_meta/scripts/kb-task.py learn <feature> "<lesson>" --ref T-1 # remember it for next time
    <kb>/_meta/scripts/kb-task.py report [--days 30]                   # for the tech lead

``before`` takes business terms and identifiers, best ones first. A cited file that changed
after the KB was synced is marked, so a stale rule is never read as a fact.
``after`` compares the working tree with the merge base of ``--base`` (default: the branch the
KB scans, then origin/HEAD). No agent and no tokens are used to find anything.
"""
from __future__ import annotations

import argparse
import math
import re
import subprocess
import sys
import time
from collections import Counter, defaultdict
from dataclasses import dataclass
from datetime import date
from difflib import SequenceMatcher
from pathlib import Path

import yaml

sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from citations import _TEST_RE, MAX_AMBIGUOUS, Repo, candidates, citations, docs, shift, status_of

from kb_tools.roots import kb_root
from kb_tools.sections import composed, sections

SEARCHED = ("[01][0-9]-*.md", "services/*.md", "docs/features/*.md", "docs/lessons/*.md",
            "09-requirements/backlog/REQ-*.md", "09-requirements/business-rules/BR-*.md", "10-adr/*.md")
AGREED = ("approved", "in-development", "done", "verified")
SKIPPED_SECTIONS = re.compile(r"changelog|lịch sử thay đổi", re.IGNORECASE)
SOURCE_RE = re.compile(r"\.(?:cs|tsx?|jsx?|py|java|kt|go|dart|sql)$")
SHOWN, PER_DOC, EXCERPT = 8, 3, 500
SAME_LINE = 0.7  # similarity above which a removed and an added line are one edited line


def git(repo: Path, *args: str) -> str:
    proc = subprocess.run(["git", "-c", "core.quotepath=false", "-C", str(repo), *args],
                          capture_output=True, timeout=120)
    if proc.returncode != 0:
        raise ValueError(f"git {args[0]} failed in {repo}: {proc.stderr.decode('utf-8', 'replace').strip()[:200]}")
    return proc.stdout.decode("utf-8", errors="replace")


def _yaml(path: Path) -> dict:
    return (yaml.safe_load(path.read_text(encoding="utf-8")) or {}) if path.exists() else {}


# --- source repos --------------------------------------------------------------------------


@dataclass
class Service:
    sid: str
    path: Path
    synced: str  # commit the KB describes; "" when never synced
    ref: str  # branch the KB scans


def _repo_names(path: Path) -> "set[str]":
    """Folder name and remote name: a worktree or renamed clone still matches."""
    names = {path.name}
    try:
        names.add(re.sub(r"\.git$", "", git(path, "config", "--get", "remote.origin.url").strip()).rsplit("/", 1)[-1])
    except ValueError:
        pass
    return names


def services(root: Path, here: "Path | None") -> "list[Service]":
    """Source repos next to the KB; ``here`` (the repo being edited) replaces its sibling."""
    synced = {s["id"]: s.get("scanned_at_commit") or ""
              for s in _yaml(root / "_meta/state/kb-sync-state.yml").get("services") or []}
    refs = {s.get("id"): s.get("ref") or "" for s in _yaml(root / "_meta/config/scan-config.yml").get("services") or []
            if isinstance(s, dict)}
    listed = [s for s in _yaml(root / "_meta/manifest.yml").get("services") or [] if s.get("id")]
    names = _repo_names(here) if here else set()
    found = []
    for item in listed:
        name = str(item.get("repo") or item["id"]).rstrip("/").rsplit("/", 1)[-1]
        path = here if here and (name in names or len(listed) == 1) else root.parent / name
        if (path / ".git").exists():
            found.append(Service(item["id"], path, synced.get(item["id"], ""), refs.get(item["id"], "")))
    return found


def current_repo(root: Path, given: "Path | None") -> "Path | None":
    try:
        top = Path(git(given or Path.cwd(), "rev-parse", "--show-toplevel").strip()).resolve()
    except (ValueError, OSError):
        return None
    return None if top == root.resolve() else top


def snapshot(repo: Path) -> str:
    """A commit holding the tracked working tree. `stash create` touches neither files nor the stash list."""
    for wait in (0.3, 0.7, 1.5, 3.0, 0.0):
        try:
            return git(repo, "stash", "create").strip() or git(repo, "rev-parse", "HEAD").strip()
        except ValueError as exc:  # an editor or a second agent holds the lock for a moment
            silent = str(exc).endswith(": ")  # some git versions fail on the lock without a message
            if not silent and ("index.lock" not in str(exc) or not wait):
                raise
            if not wait:
                raise ValueError(f"{exc}git gave no reason. If no other git is running, look for a leftover "
                                 "index.lock in its .git folder") from exc
            time.sleep(wait)
    raise AssertionError("unreachable")


def compare(service: Service, current: str) -> "Repo | None":
    try:
        return Repo(service.sid, str(service.path), current, service.synced or current)
    except ValueError:  # the synced commit was never fetched here
        return None


# --- before --------------------------------------------------------------------------------


@dataclass
class Line:
    doc: str
    number: int
    heading: str
    text: str
    score: float = 0.0


def _status(text: str) -> str:
    match = re.search(r"^status:\s*[\"']?([\w-]+)", text, re.MULTILINE)
    return match[1] if match else ""


def lines_of(root: Path) -> "list[Line]":
    out = []
    for path in sorted({p for pattern in SEARCHED for p in root.glob(pattern)}):
        text = composed(path.read_text(encoding="utf-8"))
        name = path.relative_to(root).as_posix()
        if path.name.startswith("REQ-") and _status(text) not in AGREED:
            continue
        body = text.splitlines()
        heads = sections(body)
        for n, s in enumerate(heads):
            if SKIPPED_SECTIONS.search(s.title):
                continue
            end = heads[n + 1].start if n + 1 < len(heads) else len(body)
            out += [Line(name, i + 1, s.title, body[i].strip()) for i in range(s.start, end)
                    if len(body[i].strip()) > 3 and not body[i].startswith("<!--")]
    return out


def phrases(words: "list[str]") -> "list[str]":
    """Arguments as given; a single long sentence is cut into word pairs."""
    cleaned = [composed(" ".join(w.casefold().split())) for w in words if w.strip()]
    if len(cleaned) != 1 or len(cleaned[0].split()) <= 3:
        return cleaned
    parts = re.findall(r"[\w.-]+", cleaned[0])
    return list(dict.fromkeys(f"{a} {b}" for a, b in zip(parts, parts[1:])))


def rank(lines: "list[Line]", wanted: "list[str]") -> "list[Line]":
    texts = [line.text.casefold() for line in lines]
    weight = {}
    for phrase in wanted:
        seen = sum(phrase in t for t in texts)
        if seen:
            weight[phrase] = math.log(1 + len(texts) / seen)
    for line, text in zip(lines, texts):
        context = f"{line.doc} {line.heading}".casefold()
        inside = sum(w for p, w in weight.items() if p in text)
        if inside:
            line.score = inside + sum(w for p, w in weight.items() if p in context and p not in text) / 2
    # Longest first among equals: a rule says more than a heading or a table label.
    ordered = sorted((x for x in lines if x.score), key=lambda x: (-x.score, -min(len(x.text), EXCERPT)))
    shown: "list[Line]" = []
    per_doc: "Counter[str]" = Counter()
    for line in ordered:
        if per_doc[line.doc] < PER_DOC:
            per_doc[line.doc] += 1
            shown.append(line)
        if len(shown) == SHOWN:
            break
    return shown


def excerpt(text: str, wanted: "list[str]" = ()) -> str:  # type: ignore[assignment]
    text = " ".join(text.split())
    if len(text) <= EXCERPT:
        return text
    at = min((i for i in (text.casefold().find(p) for p in wanted) if i >= 0), default=0)
    start = max(0, min(at - 80, len(text) - EXCERPT))
    return ("…" if start else "") + text[start:start + EXCERPT] + ("…" if start + EXCERPT < len(text) else "")


def lessons(root: Path, doc: str) -> "list[str]":
    path = root / "docs/lessons" / Path(doc).name
    if not doc.startswith("docs/features/") or not path.exists():
        return []
    return [x for x in path.read_text(encoding="utf-8").splitlines() if x.startswith("- ")]


def before(root: Path, here: "Path | None", words: "list[str]") -> str:
    wanted = phrases(words)
    hits = rank(lines_of(root), wanted)
    if not hits:
        return "The KB has nothing on this. Read the code, and ask before assuming a business rule."
    repos = [r for r in (compare(s, snapshot(s.path)) for s in services(root, here)) if r]
    out = ["## Known rules"]
    files: "dict[str, bool]" = {}  # path → changed since the sync
    for line in hits:
        stale = []
        for m in citations(line.text):
            found = candidates(repos, m[1]) if repos else []
            if 0 < len(found) <= MAX_AMBIGUOUS:
                state, _ = status_of(repos, m[1], int(m[2]) if m[2] else None, int(m[3]) if m[3] else None)
                touched = state == "changed" or (not m[2] and any(p in r.changed for r, p in found))
                files.update({p: files.get(p, False) or touched for _, p in found})
                if touched and m[1] not in stale:
                    stale.append(m[1])
        out.append(f"- {line.doc}:{line.number} § {line.heading}\n    {excerpt(line.text, wanted)}")
        if stale:
            out.append(f"    ⚠ may be outdated: {', '.join(stale)} changed after the KB was synced — trust the code")
    shown = list(dict.fromkeys(line.doc for line in hits))
    learned = [f"- [{Path(d).stem}] {x[2:]}" for d in shown for x in lessons(root, d)[-5:]]
    if learned:
        out += ["", "## Lessons from earlier tasks", *learned]
    if files:
        out += ["", "## Code", *(f"- {p}{'  (changed since sync)' if t else ''}" for p, t in sorted(files.items())[:15])]
        names = {p.rsplit("/", 1)[-1] for p in files}
        shared = Counter({d: len(names & {m[1].rsplit("/", 1)[-1] for m in citations((root / d).read_text(encoding="utf-8"))})
                          for d in docs(root) if d.startswith("docs/features/") and d not in shown})
        users = [f"- {d} ({n} shared file(s))" for d, n in shared.most_common(5) if n]
        if users:
            out += ["", "## Other features using this code", *users]
    if not repos:
        out += ["", "⚠ No source repo found, so outdated rules could not be marked. Use --repo."]
    out += ["", "The code is what runs. If the request contradicts a rule above, ask before coding."]
    return "\n".join(out)


# --- after ---------------------------------------------------------------------------------


def base_commit(service: Service, given: "str | None") -> str:
    for ref in [given] if given else [service.ref, "origin/HEAD", "HEAD"]:
        if ref:
            try:
                return git(service.path, "merge-base", ref, "HEAD").strip()
            except ValueError:
                if given:
                    raise
    raise ValueError(f"no base commit in {service.path}")


def _values(line: str) -> "set[str]":
    """Numbers from 10 up and quoted strings; smaller numbers appear everywhere."""
    return {v.strip('"') for v in re.findall(r"(?<![\w.])\d{2,}(?:\.\d+)?(?![\w.])|\"[^\"\n]{4,60}\"", line)}


def dropped_values(repo: Repo, path: str) -> "set[str]":
    """Values replaced in place: the line is still there, the value is not. Moved or deleted code says nothing."""
    diff = git(Path(repo.path), "diff", "-U0", "--no-renames", repo.baseline, repo.current, "--", path)
    found: "set[str]" = set()
    for hunk in re.split(r"^@@.*$", diff, flags=re.MULTILINE)[1:]:
        old, new = ([x[1:].strip() for x in hunk.splitlines() if x.startswith(sign)] for sign in "-+")
        for line in old if len(old) * len(new) <= 400 else []:
            if values := _values(line):
                twin = max(new, key=lambda x: SequenceMatcher(None, line, x).ratio(), default="")
                if SequenceMatcher(None, line, twin).ratio() >= SAME_LINE:
                    found |= values - _values(twin)
    if found and path in {f for group in repo.files.values() for f in group}:
        found -= _values(git(Path(repo.path), "show", f"{repo.current}:{path}"))
    return found


def _mentions(value: str, text: str) -> bool:
    return re.search(rf"(?<![\w.]){re.escape(value)}(?![\w]|\.\d)", text) is not None


@dataclass
class Finding:
    doc: str
    number: int
    text: str
    reason: str
    certain: bool  # still states a value the change removed


def after(root: Path, service: Service, base: str) -> "tuple[list[Finding], list[str]]":
    """KB lines the change touches, and changed source files the KB never cites."""
    change = Repo(service.sid, str(service.path), snapshot(service.path), base)
    try:
        known = Repo(service.sid, str(service.path), base, service.synced or base)
    except ValueError:
        known = Repo(service.sid, str(service.path), base, base)
    changed = {p for p in change.changed if SOURCE_RE.search(p) and not _TEST_RE.search(p)}
    dropped = {p: dropped_values(change, p) for p in changed}
    # `HardCopyNo.cs` is also what CHARDCOPYNO or "hardCopyNo" talk about.
    # One-word names (Contract.cs) are too common to mean the file.
    stems = {p: s.casefold() for p in changed
             if len(s := Path(p).name.split(".")[0]) >= 8 and re.search(r"[a-z\d][A-Z]|-", s)}
    findings, cited_files = [], set()
    own = {p.as_posix() for p in (root / "docs/lessons").glob("*.md")}
    for doc in docs(root):
        if doc in own:
            continue
        body = (root / doc).read_text(encoding="utf-8").splitlines()
        skipped = {i for s in sections(body) if SKIPPED_SECTIONS.search(s.title) for i in range(s.start, s.end)}
        for i, text in enumerate(body):
            touched, about = set(), set()
            for m in citations(text):
                found = [p for _, p in candidates([known], m[1])]
                if not 0 < len(found) <= MAX_AMBIGUOUS:
                    continue
                for path in set(found) & changed:
                    cited_files.add(path)
                    about.add(path)
                    if m[2]:
                        first, last = int(m[2]), int(m[3] or m[2])
                        moved = shift(known.hunks(path), first, last) if path in known.changed else 0
                        if moved is None or shift(change.hunks(path), first + moved, last + moved) is None:
                            touched.add(path)
            if i in skipped:
                continue
            folded = text.casefold()
            about |= {p for p, stem in stems.items() if stem in folded}
            plain = re.sub(r"[\w./-]*\.\w+:[\d,:\s–-]+|`:\d[^`]*`", " ", text)  # line numbers are not values
            values = sorted({v for p in about for v in dropped[p] if _mentions(v, plain)})
            if values:
                findings.append(Finding(doc, i + 1, text, "still says " + ", ".join(f'"{v}"' for v in values), True))
            elif touched:
                names = ", ".join(sorted(p.rsplit("/", 1)[-1] for p in touched))
                findings.append(Finding(doc, i + 1, text, f"cites edited lines of {names}", False))
    return sorted(findings, key=lambda f: not f.certain), sorted(changed - cited_files)


def kb_changes(root: Path, base: "str | None") -> "set[str]":
    names = git(root, "diff", "--name-only", "--relative", "HEAD")
    if base:
        names += git(root, "diff", "--name-only", "--relative", f"{base}...HEAD")
    return set(names.splitlines())


# --- learn + report ------------------------------------------------------------------------


def feature_doc(root: Path, name: str) -> Path:
    path = root / "docs/features" / f"{Path(name).name.removesuffix('.md')}.md"
    if path.exists():
        return path
    for item in _yaml(root / "_meta/manifest.yml").get("features") or []:
        if item.get("id") == name:
            for anchor in item.get("knowledge_anchors") or []:
                if str(anchor.get("file", "")).startswith("docs/features/"):
                    return root / anchor["file"]
    raise ValueError(f"no feature doc for '{name}' — use a manifest feature id or a docs/features file name")


def learn(root: Path, feature: str, text: str, ref: str, today: str) -> str:
    path = root / "docs/lessons" / feature_doc(root, feature).name
    text = " ".join(text.split())
    old = path.read_text(encoding="utf-8") if path.exists() else f"# Lessons — {path.stem}\n\n"
    if text.casefold() in old.casefold():
        return f"already known: {path.relative_to(root).as_posix()}"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(f"{old.rstrip()}\n{'' if chr(10) + '- ' in old else chr(10)}- {today} · {ref} · {text}\n",
                    encoding="utf-8", newline="\n")
    return f"saved to {path.relative_to(root).as_posix()}"


@dataclass
class Commit:
    sha: str
    day: str
    title: str
    repo: str
    docs: "set[str]"  # feature docs citing a file it changed
    uncited: "list[str]"  # source files no doc cites

    @property
    def is_fix(self) -> bool:
        return bool(re.match(r"(?:fix|bugfix|hotfix)\b", self.title))


def head(service: Service) -> str:
    """Tip of the branch the KB scans, so a feature branch checked out here changes nothing."""
    for ref in (service.ref, "HEAD"):
        try:
            return git(service.path, "rev-parse", "--verify", f"{ref}^{{commit}}").strip()
        except ValueError:
            continue
    raise ValueError(f"no commit in {service.path}")


def activity(root: Path, found: "list[Service]", days: int) -> "list[Commit]":
    cited: "dict[str, set[str]]" = defaultdict(set)  # base name → docs
    for doc in docs(root):
        for m in citations((root / doc).read_text(encoding="utf-8")):
            cited[m[1].rsplit("/", 1)[-1]].add(doc)
    out = []
    for service in found:
        log = git(service.path, "-c", "core.quotepath=false", "log", "--no-merges", f"--since={days} days ago", "--name-only",
                  "--format=\x01%h %cs %s", head(service))
        for entry in log.split("\x01")[1:]:
            first, *names = [x for x in entry.splitlines() if x]
            sha, day, title = (first.split(" ", 2) + [""])[:3]
            commit = Commit(sha, day, title, service.path.name, set(), [])
            for name in names:
                if not SOURCE_RE.search(name) or _TEST_RE.search(name):
                    continue
                known = cited.get(name.rsplit("/", 1)[-1], set())
                users = {d for d in known if d.startswith("docs/features/")}
                if not known:
                    commit.uncited.append(name)
                if len(users) <= MAX_AMBIGUOUS:
                    commit.docs |= users
            out.append(commit)
    return out


def report(root: Path, found: "list[Service]", days: int) -> str:
    fixes: "Counter[str]" = Counter()
    hot: "Counter[str]" = Counter()
    for commit in activity(root, found, days):
        hot.update(f"{commit.repo}/{name}" for name in commit.uncited)
        if commit.is_fix:
            fixes.update(commit.docs)
    ranked = sorted(fixes.items(), key=lambda kv: (-kv[1], kv[0]))
    out = [f"## Features fixed most often ({days} days)"]
    out += [f"- {Path(d).stem}: {n} fix commit(s), {len(lessons(root, d))} lesson(s) recorded" for d, n in ranked[:10]] or ["- none"]
    out += ["", "## Code that keeps changing but no KB doc mentions"]
    out += [f"- {n} ({c} commits)" for n, c in hot.most_common(10) if c >= 3] or ["- none"]
    return "\n".join(out)


def main(argv: "list[str] | None" = None) -> int:
    parser = argparse.ArgumentParser(description=(__doc__ or "").split("\n\n")[0])
    parser.add_argument("--root", type=Path, default=None, help="KB folder (default: the one holding this script)")
    parser.add_argument("--repo", type=Path, default=None, help="source repo (default: current folder)")
    sub = parser.add_subparsers(dest="cmd", required=True)
    sub.add_parser("before", help="what the KB knows about a task").add_argument("words", nargs="+")
    p_after = sub.add_parser("after", help="KB lines a change makes wrong")
    p_after.add_argument("--base", help="ref to compare with")
    p_after.add_argument("--kb-base", help="also count KB commits since this KB ref")
    p_after.add_argument("--strict", action="store_true", help="exit 1 while a removed value is still in the KB")
    p_learn = sub.add_parser("learn", help="record what the code cannot say")
    p_learn.add_argument("feature")
    p_learn.add_argument("text")
    p_learn.add_argument("--ref", required=True, help="ticket, MR or person behind it")
    sub.add_parser("report", help="weak spots, for the tech lead").add_argument("--days", type=int, default=30)
    args = parser.parse_args(argv)
    root = (args.root or kb_root(Path(__file__).resolve())).resolve()
    here = current_repo(root, args.repo)
    try:
        if args.cmd == "before":
            print(before(root, here, args.words))
            return 0
        if args.cmd == "learn":
            print(learn(root, args.feature, args.text, args.ref, date.today().isoformat()))
            return 0
        found = services(root, here)
        if args.cmd == "report":
            print(report(root, found, args.days))
            return 0
        service = next((s for s in found if here and s.path == here), None)
        if not service:
            raise ValueError("run this inside a source repo listed in the manifest, or pass --repo")
        findings, uncited = after(root, service, base_commit(service, args.base))
        edited = kb_changes(root, args.kb_base) if (root / ".git").exists() else set()
    except (ValueError, OSError, yaml.YAMLError) as exc:
        sys.stderr.write(f"✗ {exc}\n")
        return 2
    wrong = [f for f in findings if f.certain]
    review = [f for f in findings if not f.certain and f.doc not in edited]
    for title, group in ((f"## Likely wrong ({len(wrong)}) — still states the old value", wrong),
                         (f"## Check ({len(review)}) — cites code this change edited", review)):
        if group:
            print(title)
            for f in group[:20]:
                print(f"- {f.doc}:{f.number} {f.reason}\n    {excerpt(f.text)[:200]}")
            if len(group) > 20:
                print(f"… {len(group) - 20} more")
    if not wrong and not review:
        print("✓ No KB line is affected by this change")
    if uncited:
        print(f"\n{len(uncited)} changed file(s) are not in the KB: " + ", ".join(p.rsplit('/', 1)[-1] for p in uncited[:8]))
    return 1 if wrong and args.strict else 0


if __name__ == "__main__":
    for _stream in (sys.stdout, sys.stderr):  # Windows defaults to cp1252 + CRLF
        _stream.reconfigure(encoding="utf-8", newline="\n")  # type: ignore[union-attr]
    raise SystemExit(main())
