"""kb-task.py — what the KB knows before a change, and what the change makes wrong."""
from __future__ import annotations

import subprocess
from pathlib import Path

import pytest

from conftest import load_script

task = load_script("kb-task")

CODE = ["class PayLimit {", "  // note", "  int Days = 15;", '  string Text = "at most 15 days";', "  void Refund() {}", "}"]
DOC = """# Pay

## Business Rules

- Refund window is 15 days (`PayLimit.cs:3`).
- PAYLIMIT column keeps 15 as default.
- Refund is logged (`PayLimit.cs:5`).
- Unrelated: 15 items per page.

## Changelog

- window set to 15 (`PayLimit.cs:3`)
"""


def _git(repo: Path, *args: str) -> str:
    return subprocess.run(["git", "-C", str(repo), "-c", "user.name=t", "-c", "user.email=t@t", *args],
                          check=True, capture_output=True, text=True, encoding="utf-8").stdout.strip()


def _write(repo: Path, lines: "list[str]", message: str = "") -> str:
    (repo / "PayLimit.cs").write_text("\n".join(lines) + "\n", encoding="utf-8")
    if message:
        _git(repo, "add", "-A")
        _git(repo, "commit", "-qm", message)
    return _git(repo, "rev-parse", "HEAD")


@pytest.fixture
def work(tmp_path: Path) -> "tuple[Path, Path]":
    repo, root = tmp_path / "api", tmp_path / "kb"
    repo.mkdir()
    _git(repo, "init", "-q", "-b", "main")
    synced = _write(repo, CODE, "feat: pay")
    for sub in ("docs/features", "09-requirements/backlog", "_meta/state"):
        (root / sub).mkdir(parents=True)
    (root / "CLAUDE.md").write_text("", encoding="utf-8")
    (root / "_meta/manifest.yml").write_text(
        "services:\n  - {id: api, repo: api}\nfeatures:\n  - id: pay.refund\n"
        "    knowledge_anchors: [{file: docs/features/pay.md}]\n", encoding="utf-8")
    (root / "_meta/state/kb-sync-state.yml").write_text(
        f"services:\n  - {{id: api, scanned_at_commit: '{synced}'}}\n", encoding="utf-8")
    (root / "docs/features/pay.md").write_text(DOC, encoding="utf-8")
    return root, repo


def _run(capsys, work, *args: str) -> "tuple[int, str]":
    root, repo = work
    code = task.main(["--root", str(root), "--repo", str(repo), *args])
    return code, capsys.readouterr().out


def _edited(days: str = "30") -> "list[str]":
    return [line.replace("15", days) for line in CODE]


@pytest.mark.parametrize("committed", [False, True])
def test_after_finds_the_lines_that_state_the_old_value(work, capsys, committed):
    base = _git(work[1], "rev-parse", "HEAD")
    _write(work[1], _edited(), "fix: window" if committed else "")
    code, out = _run(capsys, work, "after", "--base", base, "--strict")
    assert code == 1 and "Likely wrong (2)" in out
    assert "pay.md:5" in out and "pay.md:6" in out
    assert "pay.md:7" not in out and "pay.md:8" not in out and "pay.md:12" not in out
    assert _git(work[1], "stash", "list") == ""


def test_after_ignores_moved_code_but_asks_to_check_edited_lines(work, capsys):
    _write(work[1], ["// header", *CODE])
    assert "No KB line is affected" in _run(capsys, work, "after")[1]
    _write(work[1], ["// header", *CODE[:4], "  void Refund(int id) {}", "}"])
    code, out = _run(capsys, work, "after", "--strict")
    assert code == 0 and "Check (1)" in out and "pay.md:7" in out


def test_before_marks_rules_whose_code_changed(work, capsys):
    assert "may be outdated" not in _run(capsys, work, "before", "refund window")[1]
    _write(work[1], _edited(), "fix: window")
    out = _run(capsys, work, "before", "refund window")[1]
    assert "pay.md:5" in out and "may be outdated: PayLimit.cs" in out and "changed since sync" in out
    assert "nothing on this" in _run(capsys, work, "before", "zzz")[1]


def test_before_shows_only_agreed_requirements(work, capsys):
    req = work[0] / "09-requirements/backlog/REQ-0001-x.md"
    for status, shown in (("draft", False), ("approved", True)):
        req.write_text(f'---\nid: REQ-0001\nstatus: "{status}"\n---\n# X\n\nChargeback needs a manager.\n', encoding="utf-8")
        assert ("REQ-0001" in _run(capsys, work, "before", "chargeback")[1]) is shown


def test_lessons_come_back_next_time(work, capsys):
    assert "saved" in _run(capsys, work, "learn", "pay.refund", "Bank rejects weekend refunds", "--ref", "T-1")[1]
    assert "already known" in _run(capsys, work, "learn", "pay", "Bank rejects weekend refunds", "--ref", "T-2")[1]
    assert _run(capsys, work, "learn", "nope", "x", "--ref", "T-1")[0] == 2
    out = _run(capsys, work, "before", "refund window")[1]
    assert "Lessons from earlier tasks" in out and "T-1 · Bank rejects weekend refunds" in out


def test_report_ranks_fixed_features(work, capsys):
    _write(work[1], _edited(), "fix(pay): window")
    assert "pay: 1 fix commit(s), 0 lesson(s)" in _run(capsys, work, "report")[1]


def test_unknown_repo_and_base_are_errors(work, capsys, tmp_path):
    assert task.main(["--root", str(work[0]), "--repo", str(tmp_path), "after"]) == 2
    assert _run(capsys, work, "after", "--base", "nope")[0] == 2


def test_long_sentence_is_cut_into_pairs():
    assert task.phrases(["sửa số bản cứng"]) == ["sửa số", "số bản", "bản cứng"]
    assert task.phrases(["số bản cứng", "HardCopyNo"]) == ["số bản cứng", "hardcopyno"]


def test_a_short_git_lock_is_waited_for(work, monkeypatch):
    lock = work[1] / ".git/index.lock"
    _write(work[1], ["class Changed {}"])
    lock.write_text("", encoding="utf-8")
    monkeypatch.setattr(task.time, "sleep", lambda _: lock.unlink(missing_ok=True))
    assert task.snapshot(work[1]) != _git(work[1], "rev-parse", "HEAD")


def test_a_lock_that_stays_is_an_error(work, monkeypatch):
    _write(work[1], ["class Changed {}"])
    (work[1] / ".git/index.lock").write_text("", encoding="utf-8")
    monkeypatch.setattr(task.time, "sleep", lambda _: None)
    with pytest.raises(ValueError, match="index.lock"):
        task.snapshot(work[1])


@pytest.fixture
def silent_git(monkeypatch):
    """The git on the CI runner: `stash create` on a locked index exits 1 and prints nothing."""
    real = task.git

    def run(repo, *args):
        if args[0] == "stash" and (repo / ".git/index.lock").exists():
            raise ValueError(f"git stash failed in {repo}: ")
        return real(repo, *args)

    monkeypatch.setattr(task, "git", run)


def test_a_silent_lock_is_waited_for(work, silent_git, monkeypatch):
    test_a_short_git_lock_is_waited_for(work, monkeypatch)


def test_a_silent_lock_that_stays_is_explained(work, silent_git, monkeypatch):
    test_a_lock_that_stays_is_an_error(work, monkeypatch)


def test_other_git_errors_are_not_retried(work, monkeypatch):
    def fail(repo, *args):
        raise ValueError("git stash failed in x: fatal: bad object")

    monkeypatch.setattr(task, "git", fail)
    monkeypatch.setattr(task.time, "sleep", lambda _: pytest.fail("waited"))
    with pytest.raises(ValueError, match="bad object"):
        task.snapshot(work[1])
