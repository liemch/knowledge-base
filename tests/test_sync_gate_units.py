"""sync-gate.py, comment stripping in permission scans, per-service manifest diff."""
from __future__ import annotations

import importlib.util
from pathlib import Path

import pytest

from kb_tools.scanners.regex_scanners import strip_comments

SCRIPTS = Path(__file__).resolve().parents[1] / "_meta" / "scripts"


def _load(name: str):
    spec = importlib.util.spec_from_file_location(name.replace("-", "_"), SCRIPTS / f"{name}.py")
    assert spec and spec.loader
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


gate = _load("sync-gate")
drift = _load("diff-manifest")


@pytest.mark.parametrize(
    ("pattern", "path", "ok"),
    [
        ("**/*Controller*.cs", "PayController.cs", True),
        ("**/*Controller*.cs", "a/b/PayController.cs", True),
        ("services/*.md", "services/generated/x.md", False),
        ("**/Migrations/**", "db/Migrations/1/x.sql", True),
    ],
)
def test_glob(pattern, path, ok):
    assert bool(gate.glob_re(pattern).match(path)) is ok


def test_gate_reports_only_uncovered_rules_and_skips_ignored():
    rules = [
        {"source": "**/*Controller.cs", "docs": ["docs/features/*.md"]},
        {"source": "**/*DbContext.cs", "docs": ["13-data-dictionary.md"]},
    ]
    source = ["a/PayController.cs", "a/PayDbContext.cs", "t/XTests.cs"]
    out = gate.evaluate(rules, source, {"docs/features/pay.md"}, ["**/*Tests.cs"])
    assert [m["source"] for m in out] == ["**/*DbContext.cs"]
    assert gate.evaluate(rules, ["t/XTests.cs"], set(), ["**/*Tests.cs"]) == []


def test_strip_comments_keeps_strings():
    code = 'var u = "http://x"; // "a.old"\n/* "b.old" */ var k = "c.new"; var v = @"d//e";'
    out = strip_comments(code)
    assert '"http://x"' in out and '"c.new"' in out and '@"d//e"' in out
    assert "a.old" not in out and "b.old" not in out


def _scan(**services):
    return {"services": {
        sid: {"endpoints": [{"method": "GET", "path": p} for p in paths]} for sid, paths in services.items()
    }}


def test_route_documented_for_one_service_does_not_hide_another():
    manifest = {"features": [{"owner_service": "a", "endpoints": ["GET /health"]}]}
    out = drift.diff(manifest, _scan(a=["/health"], b=["/health"]))["endpoints"]
    assert out["matches"] == ["GET /health  [a]"]
    assert out["in_code_not_in_manifest"] == ["GET /health  [b]"]


def test_owner_that_is_not_a_scanned_service_matches_any():
    manifest = {"features": [{"owner_service": "some-module", "endpoints": ["GET /x", "GET /gone"]}]}
    out = drift.diff(manifest, _scan(api=["/x"]))["endpoints"]
    assert out["matches"] == ["GET /x"] and out["in_manifest_not_in_code"] == ["GET /gone"]


def test_portal_feature_may_list_an_api_route():
    manifest = {"features": [{"owner_service": "web", "endpoints": ["GET /x"]}]}
    out = drift.diff(manifest, _scan(api=["/x"], web=[]))["endpoints"]
    assert out["matches"] == ["GET /x"]
    assert out["in_code_not_in_manifest"] == out["in_manifest_not_in_code"] == []
