"""audit-cache.py (incremental Panel B) and manifest-query.py."""
from __future__ import annotations

import importlib.util
import json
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


@pytest.fixture
def kb(tmp_path: Path) -> Path:
    root = tmp_path / "kb"
    for sub in ("services", "docs/features", "agents"):
        (root / sub).mkdir(parents=True)
    (root / "docs/benchmark.md").write_text("rubric", encoding="utf-8")
    (root / "services/api.md").write_text("see `OrderService.cs:10`", encoding="utf-8")
    (root / "docs/features/pay.md").write_text("see `PayService.cs:3`", encoding="utf-8")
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


def test_rubric_change_invalidates_all(kb):
    _record_all(kb)
    (kb / "docs/benchmark.md").write_text("stricter", encoding="utf-8")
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
