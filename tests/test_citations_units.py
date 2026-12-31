"""citations.py, doc-size.py and the generated-file split in gen-knowledge.py."""
from __future__ import annotations

import importlib.util
import json
import subprocess
from pathlib import Path

import pytest

SCRIPTS = Path(__file__).resolve().parents[1] / "_meta" / "scripts"


def _load(name: str):
    spec = importlib.util.spec_from_file_location(name.replace("-", "_"), SCRIPTS / f"{name}.py")
    assert spec and spec.loader
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


cite = _load("citations")
size = _load("doc-size")
gen = _load("gen-knowledge")


def _git(repo: Path, *args: str) -> str:
    return subprocess.run(
        ["git", "-C", str(repo), "-c", "user.name=t", "-c", "user.email=t@t", *args],
        check=True, capture_output=True, text=True, encoding="utf-8",
    ).stdout.strip()


def _commit(repo: Path, files: "dict[str, list[str]]") -> str:
    for name, lines in files.items():
        (repo / name).write_text("\n".join(lines) + "\n", encoding="utf-8")
    _git(repo, "add", "-A")
    _git(repo, "commit", "-qm", "x")
    return _git(repo, "rev-parse", "HEAD")


@pytest.fixture
def kb(tmp_path: Path) -> Path:
    repo = tmp_path / "api"
    repo.mkdir()
    _git(repo, "init", "-q", "-b", "main")
    code = [f"line {i}" for i in range(1, 11)]
    old = _commit(repo, {"Pay.cs": code, "Same.cs": code, "Gone.cs": code})
    (repo / "Gone.cs").unlink()
    edited = ["new header", *code[:7], "line 8 changed", *code[8:]]
    new = _commit(repo, {"Pay.cs": edited, "Extra.cs": code})
    root = tmp_path / "kb"
    for sub in ("docs/features", "_meta/snapshots", "_meta/state"):
        (root / sub).mkdir(parents=True)
    (root / "docs/features/pay.md").write_text(
        "`Pay.cs:2-4` `Pay.cs:8` `Same.cs:3` `Same.cs:99` `Gone.cs:1`", encoding="utf-8"
    )
    (root / "docs/features/other.md").write_text("`Same.cs:1`", encoding="utf-8")
    snap = {"code_root": str(tmp_path), "services": {"api": {"path": "api", "source_commit": new}}}
    (root / "_meta/snapshots/latest.json").write_text(json.dumps(snap), encoding="utf-8")
    (root / "_meta/state/kb-sync-state.yml").write_text(
        f"services:\n  - id: api\n    scanned_at_commit: '{old}'\n", encoding="utf-8"
    )
    return root


def test_check_tells_apart_moved_changed_missing_and_past_the_end(kb):
    report = cite.check(kb, cite.load_repos(kb))["docs/features/pay.md"]
    got = {p["cited"]: p["status"] for p in report["problems"]}
    assert got == {"Pay.cs:2-4": "moved", "Pay.cs:8": "changed", "Same.cs:99": "out-of-range", "Gone.cs:1": "missing"}
    assert [p["now"] for p in report["problems"] if p["status"] == "moved"] == ["Pay.cs:3-5"]
    assert report["counts"]["ok"] == 1


def test_naming_patterns_are_not_citations():
    text = "`*.service.ts` `{Name}Command.cs` `<Name>Dto.cs` `*Dialog.tsx` `.spec.ts` but `.../Pay.cs:3`"
    assert [m.group(0) for m in cite.citations(text)] == [".../Pay.cs:3"]


def test_the_kbs_own_scripts_are_not_source_citations(kb):
    (kb / "_meta/scripts").mkdir(parents=True)
    (kb / "_meta/scripts/gen-knowledge.py").write_text("", encoding="utf-8")
    (kb / "docs/features/other.md").write_text("run `_meta/scripts/gen-knowledge.py`", encoding="utf-8")
    repos = cite.load_repos(kb)
    assert cite.check(kb, repos)["docs/features/other.md"]["problems"] == []
    assert "docs/features/other.md" not in cite.impact(kb, repos)["docs"]


def test_a_new_or_moved_file_is_never_shifted(kb):
    (kb / "docs/features/other.md").write_text("`Extra.cs:4` `Extra.cs:99`", encoding="utf-8")
    problems = cite.check(kb, cite.load_repos(kb))["docs/features/other.md"]["problems"]
    assert [p["status"] for p in problems] == ["changed", "out-of-range"]


def test_config_files_are_checked_only_when_they_mean_source(kb):
    repo = kb.parent / "api"
    new = _commit(repo, {".gitlab-ci.yml": ["a", "b"]})
    snap = {"code_root": str(kb.parent), "services": {"api": {"path": "api", "source_commit": new}}}
    (kb / "_meta/snapshots/latest.json").write_text(json.dumps(snap), encoding="utf-8")
    (kb / "docs/features/other.md").write_text("`.gitlab-ci.yml:9` `latest.json` `gone.yml:3`", encoding="utf-8")
    problems = cite.check(kb, cite.load_repos(kb))["docs/features/other.md"]["problems"]
    assert [(p["cited"], p["status"]) for p in problems] == [(".gitlab-ci.yml:9", "out-of-range"), ("gone.yml:3", "missing")]


def test_stamp_changes_only_the_header(kb):
    doc = kb / "docs/features/other.md"
    doc.write_text(
        "> Source Commit: `api@0123456` (dev)\n> Last Audited: `2000-01-01`\n\nhistory api@0123456\n",
        encoding="utf-8",
    )
    repos = cite.load_repos(kb)
    assert cite.stamp(kb, repos, ["docs/features/other.md"], "2026-12-31") == ["docs/features/other.md"]
    text = doc.read_text(encoding="utf-8")
    assert f"Source Commit: `api@{repos[0].current[:8]}`" in text and "`2026-12-31`" in text
    assert "history api@0123456" in text


def test_impact_lists_only_affected_docs_and_uncited_changes(kb):
    result = cite.impact(kb, cite.load_repos(kb))
    assert list(result["docs"]) == ["docs/features/pay.md"]
    assert result["uncited"]["api"] == ["Extra.cs"]


@pytest.mark.parametrize(
    ("hunks", "expected"),
    [
        ([(2, 0, 3, 2)], 2),      # inserted above
        ([(20, 1, 20, 1)], 0),    # edited below
        ([(6, 0, 7, 3)], None),   # inserted inside the range
        ([(5, 1, 5, 1)], None),   # first cited line edited
        ([(1, 3, 1, 0)], -3),     # deleted above
    ],
)
def test_shift(hunks, expected):
    assert cite.shift(hunks, 5, 8) == expected


def test_doc_size_flags_large_docs_only(tmp_path):
    (tmp_path / "services").mkdir()
    (tmp_path / "services/big.md").write_text("x" * 300, encoding="utf-8")
    (tmp_path / "services/small.md").write_text("x", encoding="utf-8")
    assert size.oversized(tmp_path, 50) == [("services/big.md", 100)]


def test_split_moves_endpoints_and_keeps_them_updated(tmp_path, monkeypatch):
    services = tmp_path / "services"
    services.mkdir()
    monkeypatch.setattr(gen, "SERVICES_DIR", services)
    monkeypatch.setattr(gen, "KNOWLEDGE_ROOT", tmp_path)
    doc = services / "api.md"
    doc.write_text("intro\n<!-- BEGIN: scan-endpoints-api -->\nold\n<!-- END: scan-endpoints-api -->\ntail\n", encoding="utf-8")
    gen.split_endpoints("api")
    scan = {"endpoints": [{"method": "GET", "path": "/new", "file": "a.cs"}],
            "tables": [{"entity": "Pay", "schema": "S", "table": "PAY", "source": "attribute", "context": "C", "file": "p.cs"}]}
    gen.update_service_doc("api", scan, dry_run=False)
    assert "/new" in (services / "generated/api-endpoints.md").read_text(encoding="utf-8")
    assert "`PAY`" in (services / "generated/api-tables.md").read_text(encoding="utf-8")
    text = doc.read_text(encoding="utf-8")
    assert "old" not in text and "generated/api-endpoints.md" in text and text.endswith("tail\n")


def _commit_kb(kb: Path) -> None:
    _git(kb, "init", "-q", "-b", "main")
    _git(kb, "add", "-A")
    _git(kb, "commit", "-qm", "sync")


def test_fix_rewrites_moved_lines_once_and_keeps_the_rest_open(kb):
    _commit_kb(kb)
    repos = cite.load_repos(kb)
    outcome = cite.fix(kb, repos)
    text = (kb / "docs/features/pay.md").read_text(encoding="utf-8")
    assert "`Pay.cs:3-5`" in text and "`Pay.cs:8`" in text  # moved fixed, changed untouched
    assert outcome["fixed"] == {"docs/features/pay.md": 1}
    assert cite.fix(kb, repos)["fixed"] == {}
    assert (kb / "docs/features/pay.md").read_text(encoding="utf-8") == text
    statuses = cite.check(kb, repos)["docs/features/pay.md"]["counts"]
    assert "moved" not in statuses and statuses["changed"] == 1


def test_fix_leaves_lines_written_after_the_sync(kb):
    _commit_kb(kb)
    doc = kb / "docs/features/pay.md"
    doc.write_text(doc.read_text(encoding="utf-8") + "\nnewer `Pay.cs:2-4`", encoding="utf-8")
    cite.fix(kb, cite.load_repos(kb))
    assert doc.read_text(encoding="utf-8").endswith("newer `Pay.cs:2-4`")
