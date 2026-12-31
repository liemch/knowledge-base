"""audit-cache.py (incremental Panel B) and manifest-query.py."""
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


cache = _load("audit-cache")
query = _load("manifest-query")


def _git(repo: Path, *args: str) -> str:
    return subprocess.run(
        ["git", "-C", str(repo), "-c", "user.name=t", "-c", "user.email=t@t", *args],
        check=True, capture_output=True, text=True,
    ).stdout.strip()


def _commit(repo: Path, name: str, text: str) -> str:
    (repo / name).write_text(text, encoding="utf-8")
    _git(repo, "add", "-A")
    _git(repo, "commit", "-qm", "x")
    return _git(repo, "rev-parse", "HEAD")


def _snapshot(kb: Path, commit: str) -> None:
    snap = {"code_root": str(kb.parent), "services": {"api": {"path": "api", "source_commit": commit}}}
    (kb / "_meta" / "snapshots" / "latest.json").write_text(json.dumps(snap), encoding="utf-8")


@pytest.fixture
def kb(tmp_path: Path) -> Path:
    repo = tmp_path / "api"
    repo.mkdir()
    _git(repo, "init", "-q", "-b", "main")
    root = tmp_path / "kb"
    for sub in ("services", "docs/features", "agents", "_meta/snapshots"):
        (root / sub).mkdir(parents=True)
    (root / "docs/benchmark.md").write_text("rubric", encoding="utf-8")
    (root / "services/api.md").write_text("see `OrderService.cs:10`", encoding="utf-8")
    (root / "docs/features/pay.md").write_text("see `PayService.cs:3`", encoding="utf-8")
    _commit(repo, "PayService.cs", "1")
    _snapshot(root, _commit(repo, "OrderService.cs", "1"))
    return root


def _record_all(kb: Path) -> None:
    cache.record(kb, {doc: {"result": "10 PASS"} for doc in cache.docs(kb)})


def test_everything_is_judged_first_then_cached(kb):
    assert len(cache.plan(kb)["judge"]) == 2
    _record_all(kb)
    assert cache.plan(kb)["judge"] == {}
    assert len(cache.plan(kb, judge_all=True)["judge"]) == 2


def test_only_the_edited_doc_is_judged_again(kb):
    _record_all(kb)
    (kb / "services/api.md").write_text("new", encoding="utf-8")
    assert list(cache.plan(kb)["judge"]) == ["services/api.md"]


def test_changed_cited_code_invalidates_only_docs_citing_it(kb):
    _record_all(kb)
    _snapshot(kb, _commit(kb.parent / "api", "PayService.cs", "2"))
    assert list(cache.plan(kb)["judge"]) == ["docs/features/pay.md"]


def test_rubric_change_invalidates_all(kb):
    _record_all(kb)
    (kb / "docs/benchmark.md").write_text("stricter", encoding="utf-8")
    assert len(cache.plan(kb)["judge"]) == 2


def test_unknown_old_commit_is_judged_again(kb):
    _record_all(kb)
    path = kb / "_meta/state/audit-cache.json"
    data = json.loads(path.read_text(encoding="utf-8"))
    for entry in data.values():
        entry["commits"]["api"] = "0" * 40
    path.write_text(json.dumps(data), encoding="utf-8")
    assert len(cache.plan(kb)["judge"]) == 2


def test_record_rejects_unknown_doc(kb):
    with pytest.raises(ValueError):
        cache.record(kb, {"nope.md": {"result": "x"}})


def test_manifest_find_and_get(tmp_path, capsys):
    path = tmp_path / "manifest.yml"
    path.write_text(
        "services:\n  - id: api\nfeatures:\n"
        "  - id: order.pay\n    owner_service: api\n    description: Thanh toan\n"
        "    endpoints: ['POST /pay']\n  - id: order.list\n    owner_service: api\n",
        encoding="utf-8",
    )
    assert query.main(["--file", str(path), "find", "post /PAY"]) == 0
    assert capsys.readouterr().out.strip() == "features  order.pay  api  Thanh toan"
    assert query.main(["--file", str(path), "get", "order.list"]) == 0
    out = capsys.readouterr().out
    assert "order.list" in out and "order.pay" not in out
    assert query.main(["--file", str(path), "get", "missing"]) == 1
