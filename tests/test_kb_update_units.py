"""kb-update.py — improvements arrive, the team's work stays."""
from __future__ import annotations

import subprocess
from pathlib import Path

import pytest
import yaml

from conftest import load_script

update = load_script("kb-update")

BASE = {
    "CLAUDE.md": "one\ntwo\nthree\nfour\nfive\n",
    "_meta/scripts/tool.py": "v1\n",
    "_meta/scripts/old.py": "old\n",
    "guide.md": "same line\n",
    "agents/unwanted.md": "x\n",
    "services/README.md": "services\n",
    "docs/features/pay.md": "sample\n",
    "CHANGELOG.md": "base log\n",
}


def _git(repo: Path, *args: str) -> str:
    return subprocess.run(["git", "-C", str(repo), "-c", "user.name=t", "-c", "user.email=t@t", *args],
                          check=True, capture_output=True, text=True, encoding="utf-8").stdout.strip()


def _commit(repo: Path, files: "dict[str, str | None]") -> str:
    for name, text in files.items():
        path = repo / name
        if text is None:
            path.unlink(missing_ok=True)
        else:
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(text, encoding="utf-8", newline="\n")
    _git(repo, "add", "-A")
    _git(repo, "commit", "-qm", "x")
    return _git(repo, "rev-parse", "HEAD")


@pytest.fixture
def repos(tmp_path: Path) -> "tuple[Path, Path, str]":
    """A base with one improvement, and a KB copied from its first commit without shared history."""
    base, kb = tmp_path / "base", tmp_path / "kb"
    for repo in (base, kb):
        repo.mkdir()
        _git(repo, "init", "-q", "-b", "main")
        _git(repo, "config", "core.autocrlf", "false")
    first = _commit(base, dict(BASE))
    _commit(kb, {**BASE, "CLAUDE.md": "one\ntwo\nthree\nfour\nTEAM\n", "guide.md": "team line\n",
                 "docs/features/pay.md": "real knowledge\n", "agents/unwanted.md": None})  # type: ignore[arg-type]
    _commit(base, {"CLAUDE.md": "ONE\ntwo\nthree\nfour\nfive\n", "guide.md": "base line\n", "_meta/scripts/tool.py": "v2\n",
                   "_meta/scripts/new.py": "new\n", "_meta/scripts/old.py": None, "agents/unwanted.md": "y\n",
                   "agents/more.md": "z\n", "services/README.md": "services v2\n",
                   "docs/features/pay.md": "sample v2\n", "CHANGELOG.md": "base log 2\n"})
    return base, kb, first


def _run(capsys, kb: Path, *args: str) -> "tuple[int, str]":
    code = update.main(["--root", str(kb), *args])
    done = capsys.readouterr()
    return code, done.out + done.err


def _pin(capsys, repos) -> None:
    base, kb, first = repos
    assert _run(capsys, kb, "pin", first, "--source", base.as_posix())[0] == 0
    _git(kb, "add", "-A")
    _git(kb, "commit", "-qm", "pin")


def test_check_finds_the_starting_point_and_changes_nothing(repos, capsys):
    base, kb, first = repos
    code, out = _run(capsys, kb, "check", "--source", base.as_posix())
    assert code == 0 and f"pin {first[:12]}" in out
    assert _git(kb, "status", "--porcelain") == "" and _git(kb, "branch", "--show-current") == "main"
    assert _run(capsys, kb, "apply", "--source", base.as_posix())[0] == 2


def test_apply_takes_improvements_and_keeps_team_work(repos, capsys):
    base, kb, _ = repos
    _pin(capsys, repos)
    code, out = _run(capsys, kb, "apply")

    def text(name: str) -> str:
        return (kb / name).read_text(encoding="utf-8")

    assert code == 1 and "Resolve 1 file(s)" in out
    assert text("CLAUDE.md") == "ONE\ntwo\nthree\nfour\nTEAM\n"
    assert text("_meta/scripts/tool.py") == "v2\n" and text("_meta/scripts/new.py") == "new\n"
    assert not (kb / "_meta/scripts/old.py").exists()
    assert text("services/README.md") == "services v2\n"
    assert text("docs/features/pay.md") == "real knowledge\n" and text("CHANGELOG.md") == "base log\n"
    assert not (kb / "agents").exists()
    assert "team line" in text("guide.md") and "base line" in text("guide.md") and "<<<<<<<" in text("guide.md")
    assert _git(kb, "branch", "--show-current").startswith("kb-update/")
    saved = yaml.safe_load(text("_meta/config/kb-base.yml"))
    assert saved["commit"] == _git(base, "rev-parse", "HEAD")
    _git(kb, "add", "-A")
    _git(kb, "commit", "-qm", "update")
    assert "Already at the latest" in _run(capsys, kb, "check")[1]


def test_apply_respects_skip_and_uncommitted_work(repos, capsys):
    _, kb, _ = repos
    _pin(capsys, repos)
    path = kb / "_meta/config/kb-base.yml"
    path.write_text(path.read_text(encoding="utf-8").replace("skip: []", "skip: [guide.md]"), encoding="utf-8")
    code, out = _run(capsys, kb, "apply")
    assert code == 2 and "commit or stash" in out
    _git(kb, "commit", "-qam", "skip")
    assert _run(capsys, kb, "apply")[0] == 0
    assert (kb / "guide.md").read_text(encoding="utf-8") == "team line\n"


def test_bad_source_is_an_error(repos, capsys):
    kb = repos[1]
    assert "no base known" in _run(capsys, kb, "check")[1]
    code, out = _run(capsys, kb, "check", "--source", "https://u:s3cret@host/x.git")
    assert code == 2 and "s3cret" not in out


@pytest.mark.parametrize("path, data", [
    ("services/api.md", True), ("services/README.md", False), ("docs/lessons/pay.md", True),
    ("04-business-domain.md", True), ("09-requirements/backlog/REQ-0001-x.md", True),
    ("09-requirements/_templates/srs.md.template", False), ("_meta/config/scan-config.yml", True),
    ("_meta/config/scan-config.example.yml", False), ("_meta/scripts/x.py", False), ("CLAUDE.md", False),
    ("_sync/drive/outbound/drive-sync.yml", True), ("_sync/drive/outbound/scripts/a.py", False),
])
def test_project_knowledge_is_recognised(path, data):
    assert update.is_data(path) is data
