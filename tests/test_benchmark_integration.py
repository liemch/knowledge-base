"""
test_benchmark_integration.py — REAL integration tests for kb-benchmark.py.

Unlike test_benchmark_units.py (which exercises pure helpers and *re-derives* a
copy of the verdict rules), this file calls the REAL `build_report` orchestrator
directly on a knowledge-base fixture built in `tmp_path`. It is the caller that
was referenced-but-missing for the Panel A verdict logic (issue #2).

How it works
------------
`build_report` and every `check_*` function read the KB through MODULE-LEVEL
path constants (`KNOWLEDGE_ROOT`, `SCRIPTS`, `MANIFEST`, `BACKLOG`, ...). The two
shell-outs it performs (`validate-manifest.sh`, `diff-manifest.py`) derive their
OWN root from `__file__`. So to run the real logic against an isolated KB we:

  1. Build a complete minimal KB tree under `tmp_path`.
  2. Copy the two shell-out scripts into the fixture's `_meta/scripts/` so they
     resolve their root to the fixture (not the live repo).
  3. Monkeypatch the module path constants to point inside the fixture.
  4. Call `kb_bench.build_report(expectations_path)` directly.

Because we call the real `build_report`, these tests genuinely break if the real
coverage / freshness / verdict computation drifts — proven by perturbing a real
threshold in kb-benchmark.py and watching this file go RED (see issue #2 report).
"""
from __future__ import annotations

import shutil
from pathlib import Path

import pytest

from conftest import REPO_ROOT, SCRIPTS_DIR, load_script

kb_bench = load_script("kb-benchmark")


# ---------------------------------------------------------------------------
# Fixture builder
# ---------------------------------------------------------------------------

# Expectations YAML is DATA the benchmark reads; reuse the real contract so the
# test scores against the SAME suite the tool ships with.
REAL_EXPECTATIONS = REPO_ROOT / "_meta" / "benchmark" / "kb-expectations.yml"

# `manifest-validity` is driven by validate-manifest.sh. Its ✗ MISSING-FILE /
# anchor checks now run via a python3+pyyaml fallback when `yq` is absent
# (issue #13 — they used to live inside an `if command -v yq` block, so without
# yq the validator could only ever exit 0 and manifest-validity stayed 10.0 no
# matter how broken the manifest was). The validity-DROP / FAIL-flip tests below
# therefore run in EVERY environment now, including the CI shell runner that
# installs only pytest + the package (pyyaml via `-e .`, no yq).

TAXONOMY_NAMES = {
    "00": "glossary", "01": "architecture", "02": "tech-stack",
    "03": "conventions", "04": "business-domain", "05": "flows",
    "06": "integrations", "07": "security-permissions", "08": "deployment-cicd",
    "11": "observability", "12": "api-catalog", "13": "data-dictionary",
    "14": "events",
}
# 09 and 10 are directories in the real KB; mirror that.
TAXONOMY_DIRS = {"09": "requirements", "10": "adr"}

_FILLER = ("Đây là nội dung tài liệu mẫu cho fixture benchmark. " * 30) + "\n"


def _service_doc(sid: str, anchor: str) -> str:
    body = (
        f"# Service Deep-Dive — `{sid}`\n\n"
        f"> Service {sid} owns its bounded context.\n\n"
        "## 1. Quick facts\n\n"
        f"Service `{sid}` handles its domain.\n\n"
        f"<!-- BEGIN: {anchor} -->\n"
        f"Feature anchor body for {sid}.\n"
        f"<!-- END: {anchor} -->\n\n"
        "## 2. Responsibilities\n\n" + _FILLER
    )
    return body


def build_kb_fixture(root: Path) -> Path:
    """Build a minimal-but-complete KB that scores a clean PASS verdict.

    Returns the fixture root. Designed so EVERY denominator meets min_sample (3)
    and no Critical check is N/A, so the verdict is PASS — giving us a healthy
    baseline to mutate in the negative tests.
    """
    (root / "_meta" / "scripts").mkdir(parents=True)
    (root / "_meta" / "snapshots").mkdir(parents=True)
    (root / "services").mkdir()
    (root / "09-requirements" / "backlog").mkdir(parents=True)

    # --- Copy the two shell-out scripts so they resolve THIS fixture as root ---
    for script in ("validate-manifest.sh", "diff-manifest.py"):
        shutil.copy2(SCRIPTS_DIR / script, root / "_meta" / "scripts" / script)
    (root / "_meta" / "scripts" / "validate-manifest.sh").chmod(0o755)

    # --- CLAUDE.md sentinel: kb_root() walks up looking for BOTH CLAUDE.md AND
    # _meta/manifest.yml; without CLAUDE.md the walk falls through to the legacy
    # fallback (the real KB root), making shell-out scripts (diff-manifest.py,
    # validate-manifest.sh copies) read the wrong root in subprocess calls. ---
    (root / "CLAUDE.md").write_text("# Fixture KB\n", encoding="utf-8")

    # --- manifest schema (validate-manifest.sh references it but ajv is absent) ---
    (root / "_meta" / "manifest.schema.json").write_text("{}\n", encoding="utf-8")

    # --- 3 services, each with a non-stub doc + a feature anchor ---
    services = ["alpha", "beta", "gamma"]
    feature_anchors = {s: f"feature-{s}-core" for s in services}
    for sid in services:
        (root / "services" / f"{sid}.md").write_text(
            _service_doc(sid, feature_anchors[sid]), encoding="utf-8")

    # --- 3 features, each with requirement_ids + a resolving knowledge_anchor ---
    features = []
    for i, sid in enumerate(services, 1):
        req_id = f"REQ-000{i}"
        features.append({
            "id": f"{sid}.core",
            "owner_service": sid,
            "description": f"Core capability of {sid}.",
            "type": "http-api",
            "endpoints": [f"GET /{sid}/items"],
            "permissions": [f"{sid.capitalize()}.Read"],
            "requirement_ids": [req_id],
            "knowledge_anchors": [
                {"file": f"services/{sid}.md", "anchor": feature_anchors[sid]},
            ],
        })

    manifest = {
        "version": "0.1.0",
        "project": {"name": "Fixture", "code": "FIX"},
        "services": [
            {"id": s, "knowledge_files": [f"services/{s}.md"],
             "grpc_methods_exposed": [], "grpc_clients": []}
            for s in services
        ],
        "features": features,
    }
    import yaml
    (root / "_meta" / "manifest.yml").write_text(
        yaml.safe_dump(manifest, sort_keys=False, allow_unicode=True),
        encoding="utf-8")

    # --- 3 REQs, all done/verified, referenced by features ---
    for i, sid in enumerate(services, 1):
        req_id = f"REQ-000{i}"
        (root / "09-requirements" / "backlog" / f"{req_id}-{sid}.md").write_text(
            f"---\nid: \"{req_id}\"\ntitle: \"{sid} core\"\n"
            f"status: \"done\"\n---\n# {req_id}\n\nAcceptance criteria here.\n",
            encoding="utf-8")

    # --- traceability matrix: every done REQ maps to a test artifact (.cs path) ---
    matrix_rows = "\n".join(
        f"| REQ-000{i} | {s} core | done | {s}.core | {s} | ✅ | {s.capitalize()}Service.cs#Core |"
        for i, s in enumerate(services, 1)
    )
    (root / "09-requirements" / "traceability-matrix.md").write_text(
        "# Traceability Matrix\n\n"
        "| REQ ID | Title | Status | Feature ID | Service | Tests | Code path |\n"
        "|--------|-------|--------|-----------|---------|-------|-----------|\n"
        + matrix_rows + "\n",
        encoding="utf-8")

    # --- taxonomy 00-14: files (>500 bytes) + the 09/10 directories ---
    for prefix, name in TAXONOMY_NAMES.items():
        (root / f"{prefix}-{name}.md").write_text(
            f"# {prefix} {name}\n\n" + _FILLER + _FILLER, encoding="utf-8")
    # 09-requirements already has backlog/*.md; 10-adr needs >=1 .md
    (root / "10-adr").mkdir()
    (root / "10-adr" / "ADR-0001-example.md").write_text(
        "# ADR-0001\n\n" + _FILLER, encoding="utf-8")

    # --- snapshot: endpoints MATCH the manifest so drift is NOT N/A ---
    # source_commit "unknown" keeps source-freshness N/A (no git needed in tmp).
    import json
    snapshot = {
        "code_root": str(root),
        "services": {
            s: {
                "path": s,
                "source_commit": "unknown",
                "endpoints": [{"method": "GET", "path": f"/{s}/items"}],
                "permissions": [f"{s.capitalize()}.Read"],
                "rpc_methods": [],
            }
            for s in services
        },
    }
    (root / "_meta" / "snapshots" / "latest.json").write_text(
        json.dumps(snapshot, indent=2), encoding="utf-8")

    # --- CHANGELOG (present; tmp is not a git repo so changelog-currency is N/A) ---
    (root / "CHANGELOG.md").write_text(
        "# Changelog\n\n## [Unreleased]\n\n- seed\n", encoding="utf-8")

    return root


def _point_module_at(monkeypatch, root: Path) -> None:
    """Repoint kb-benchmark module path constants at the fixture KB."""
    monkeypatch.setattr(kb_bench, "KNOWLEDGE_ROOT", root)
    monkeypatch.setattr(kb_bench, "SCRIPTS", root / "_meta" / "scripts")
    monkeypatch.setattr(kb_bench, "SNAPSHOTS", root / "_meta" / "snapshots")
    monkeypatch.setattr(kb_bench, "LATEST_SNAPSHOT",
                        root / "_meta" / "snapshots" / "latest.json")
    monkeypatch.setattr(kb_bench, "MANIFEST", root / "_meta" / "manifest.yml")
    monkeypatch.setattr(kb_bench, "BACKLOG",
                        root / "09-requirements" / "backlog")
    monkeypatch.setattr(kb_bench, "TRACE_MATRIX",
                        root / "09-requirements" / "traceability-matrix.md")
    monkeypatch.setattr(kb_bench, "CHANGELOG", root / "CHANGELOG.md")
    monkeypatch.setattr(kb_bench, "DEFAULT_EXPECTATIONS", REAL_EXPECTATIONS)


@pytest.fixture
def healthy_kb(tmp_path, monkeypatch):
    root = build_kb_fixture(tmp_path / "kb")
    _point_module_at(monkeypatch, root)
    return root


def _check(report: dict, cid: str) -> dict:
    return next(c for c in report["checks"] if c["id"] == cid)


# ---------------------------------------------------------------------------
# Healthy KB — verdict + individual check assertions (acceptance #1)
# ---------------------------------------------------------------------------

class TestHealthyKb:
    def test_build_report_returns_pass_verdict(self, healthy_kb):
        report = kb_bench.build_report(REAL_EXPECTATIONS)
        assert report["verdict"] == "PASS", (
            f"expected PASS on healthy fixture, got {report['verdict']}: "
            f"{[(c['id'], c['score'], c['na']) for c in report['checks']]}"
        )

    def test_manifest_validity_is_full(self, healthy_kb):
        report = kb_bench.build_report(REAL_EXPECTATIONS)
        c = _check(report, "manifest-validity")
        assert c["na"] is False
        assert c["score"] == 10.0

    def test_doc_coverage_is_perfect(self, healthy_kb):
        report = kb_bench.build_report(REAL_EXPECTATIONS)
        c = _check(report, "doc-coverage")
        # 3/3 services non-stub, 3/3 anchors resolve, 15/15 taxonomy present.
        assert c["na"] is False
        assert c["score"] == pytest.approx(10.0)

    def test_manifest_code_drift_not_na_and_matches(self, healthy_kb):
        report = kb_bench.build_report(REAL_EXPECTATIONS)
        c = _check(report, "manifest-code-drift")
        # snapshot endpoints+permissions match manifest → drift applicable, 10/10
        assert c["na"] is False
        assert c["score"] == pytest.approx(10.0)

    def test_requirement_traceability_perfect(self, healthy_kb):
        report = kb_bench.build_report(REAL_EXPECTATIONS)
        c = _check(report, "requirement-traceability")
        assert c["na"] is False
        assert c["score"] == pytest.approx(10.0)

    def test_source_freshness_na_unknown_commit(self, healthy_kb):
        report = kb_bench.build_report(REAL_EXPECTATIONS)
        c = _check(report, "source-freshness")
        assert c["na"] is True  # all source_commit == "unknown"

    def test_aggregate_high_and_no_watermark(self, healthy_kb):
        report = kb_bench.build_report(REAL_EXPECTATIONS)
        assert report["aggregate"] >= 9.5
        assert report["watermark"] is None
        assert report["insufficient_checks"] == []


# ---------------------------------------------------------------------------
# Mutated KB — verdict flips (acceptance #2: exercises the REAL check logic)
# ---------------------------------------------------------------------------

class TestVerdictFlipsOnBrokenRule:
    def test_broken_manifest_anchor_drops_validity_score(self, healthy_kb):
        """Delete ONE feature's anchor target → validate-manifest.sh emits a FATAL
        ✗ MISSING FILE plus its ✗ summary line → manifest-validity score drops
        below 10 via the real `10 - 2·(✗ count)` formula in kb-benchmark.py.

        This proves the real validity scoring is exercised, not a copy. A single
        Critical >0 does NOT flip the verdict away from PASS, so we assert on the
        check score here (see test_critical_validity_zero_yields_fail for the
        FAIL flip)."""
        report_before = kb_bench.build_report(REAL_EXPECTATIONS)
        assert _check(report_before, "manifest-validity")["score"] == 10.0

        # Break: delete services/alpha.md (manifest feature anchor points at it).
        (healthy_kb / "services" / "alpha.md").unlink()

        report = kb_bench.build_report(REAL_EXPECTATIONS)
        c = _check(report, "manifest-validity")
        assert c["na"] is False
        assert c["score"] < 10.0  # at least one FATAL ✗ → score penalised
        assert c["fault_tag"] == "missing_info"

    def test_critical_validity_zero_yields_fail(self, healthy_kb):
        """Make the manifest reference >=5 missing anchor files → >=5 FATAL ✗
        lines → validity score clamps to 0 → Critical-zero → verdict FAIL (the
        highest-precedence rule). Exercises the real verdict gate, not a copy."""
        import yaml
        manifest_path = healthy_kb / "_meta" / "manifest.yml"
        m = yaml.safe_load(manifest_path.read_text(encoding="utf-8"))
        # Point all three feature anchors at non-existent files, and add extra
        # bogus anchors so the validator emits >=5 FATAL ✗ MISSING FILE lines.
        for n, feat in enumerate(m["features"]):
            feat["knowledge_anchors"] = [
                {"file": f"services/ghost-{n}-a.md", "anchor": f"x-{n}-a"},
                {"file": f"services/ghost-{n}-b.md", "anchor": f"x-{n}-b"},
            ]
        manifest_path.write_text(yaml.safe_dump(m, sort_keys=False,
                                                allow_unicode=True),
                                 encoding="utf-8")
        report = kb_bench.build_report(REAL_EXPECTATIONS)
        c = _check(report, "manifest-validity")
        assert c["score"] == 0.0  # 6 errors → max(0, 10 - 12) == 0
        assert report["verdict"] == "FAIL"

    def test_coverage_drops_when_services_become_stubs(self, healthy_kb):
        """Truncate every service doc below SERVICE_DOC_MIN_BYTES → doc-coverage
        score drops (real svc_nonstub ratio falls). Proves doc-coverage runs the
        real byte-threshold logic, not a copied constant."""
        # Re-create stub docs that still contain the anchor (so validity stays ok)
        # but are under the 200-byte threshold for non-stub.
        for s in ("alpha", "beta", "gamma"):
            (healthy_kb / "services" / f"{s}.md").write_text(
                f"# {s}\n<!-- BEGIN: feature-{s}-core -->\n"
                f"x\n<!-- END: feature-{s}-core -->\n",
                encoding="utf-8")
        report = kb_bench.build_report(REAL_EXPECTATIONS)
        c = _check(report, "doc-coverage")
        # taxonomy + anchors still 1.0, but svc_nonstub now 0/3 → avg < 10.
        assert c["score"] < 10.0

    def test_drift_goes_na_when_snapshot_has_no_code(self, healthy_kb):
        """Empty the snapshot's scanned endpoints/permissions → matches+undoc=0
        → manifest-code-drift becomes N/A → verdict capped at UNVERIFIED. This is
        the marquee verdict rule (the 'most important fix' per kb-expectations)."""
        import json
        snap_path = healthy_kb / "_meta" / "snapshots" / "latest.json"
        snap = json.loads(snap_path.read_text(encoding="utf-8"))
        for svc in snap["services"].values():
            svc["endpoints"] = []
            svc["permissions"] = []
        snap_path.write_text(json.dumps(snap, indent=2), encoding="utf-8")

        report = kb_bench.build_report(REAL_EXPECTATIONS)
        c = _check(report, "manifest-code-drift")
        assert c["na"] is True
        assert c["na_noscan"] is True
        assert report["verdict"] == "UNVERIFIED"

    def test_insufficient_sample_flips_to_indicative_only(self, healthy_kb):
        """Shrink to a single service/feature/REQ (< min_sample=3) → every
        denominator falls below min_sample → INDICATIVE_ONLY (real
        data-sufficiency guard, not a copy)."""
        import yaml
        # Keep only one service+feature in the manifest.
        manifest_path = healthy_kb / "_meta" / "manifest.yml"
        m = yaml.safe_load(manifest_path.read_text(encoding="utf-8"))
        m["services"] = m["services"][:1]
        m["features"] = m["features"][:1]
        manifest_path.write_text(yaml.safe_dump(m, sort_keys=False,
                                                allow_unicode=True),
                                 encoding="utf-8")
        # Remove the extra REQ files so n_done shrinks too.
        for s, i in (("beta", 2), ("gamma", 3)):
            (healthy_kb / "09-requirements" / "backlog"
             / f"REQ-000{i}-{s}.md").unlink()
        # Snapshot only the surviving service (so drift stays applicable, 10/10).
        import json
        snap_path = healthy_kb / "_meta" / "snapshots" / "latest.json"
        snap = json.loads(snap_path.read_text(encoding="utf-8"))
        snap["services"] = {"alpha": snap["services"]["alpha"]}
        snap_path.write_text(json.dumps(snap, indent=2), encoding="utf-8")

        report = kb_bench.build_report(REAL_EXPECTATIONS)
        assert report["verdict"] == "INDICATIVE_ONLY"
        assert report["watermark"] == "INDICATIVE-ONLY"
