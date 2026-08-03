"""
test_scanner_empty_warning.py — Silent false-negative warning (GitLab issue #6).

The regex scanners' default failure mode is a SILENT miss: a wrong router-var
(Go), a file not named ``*Controller*`` (C#), or a framework mismatch (Python)
makes the detector return 0 results with no warning, and the drift report then
reports "in sync / nothing wrong".

This suite proves the GENERAL fix (not per-detector patching):

  1. scan_all emits a clear, greppable note + structured flag for a service
     that HAS scan-config but produced ZERO artifacts.
  2. A service WITH artifacts gets NO false warning.
  3. diff-manifest distinguishes "possible miss" from "in sync".

Proof-of-teeth: temporarily reverting the scan_all warning logic makes the
empty-service assertions go RED (see commit / issue notes).
"""
from __future__ import annotations

import textwrap
from pathlib import Path

import pytest

from conftest import load_script

# kb_tools is an importable package in this repo; scan_all lives there.
from kb_tools import scan as kb_scan
from kb_tools.inventory import ServiceInventory

diff_manifest = load_script("diff-manifest")


# ---------------------------------------------------------------------------
# Fixtures: a tiny code root + scan-config the scanner can load.
# ---------------------------------------------------------------------------

def _write_config(kb_dir: Path, services: list[dict], code_root: str = "code") -> None:
    """Write a minimal _meta/config/scan-config.yml under an isolated KB dir."""
    meta = kb_dir / "_meta" / "config"
    meta.mkdir(parents=True, exist_ok=True)
    import yaml  # local import; PyYAML is a hard dep of the scanner anyway

    cfg = {"code_root": code_root, "ignore": [], "services": services}
    (meta / "scan-config.yml").write_text(yaml.safe_dump(cfg), encoding="utf-8")


@pytest.fixture
def kb_dir(tmp_path: Path) -> Path:
    return tmp_path / "kb"


# ---------------------------------------------------------------------------
# 1. Empty inventory helper + note builder
# ---------------------------------------------------------------------------

class TestEmptyInventoryHelpers:
    def test_blank_inventory_is_empty(self):
        inv = ServiceInventory(id="x", language="go", path="x")
        assert kb_scan._is_empty_inventory(inv) is True

    def test_inventory_with_endpoints_is_not_empty(self):
        inv = ServiceInventory(id="x", language="go", path="x")
        from kb_tools.inventory import Endpoint

        inv.endpoints.append(Endpoint(method="GET", path="/x", handler="h", file="f"))
        assert kb_scan._is_empty_inventory(inv) is False

    def test_inventory_with_only_state_modules_is_not_empty(self):
        inv = ServiceInventory(id="x", language="ts", path="x")
        inv.state_modules.append("cartSlice")
        assert kb_scan._is_empty_inventory(inv) is False

    def test_note_contains_stable_marker(self):
        note = kb_scan._empty_scan_note("orders", "go")
        assert kb_scan.EMPTY_SCAN_MARKER in note
        assert "orders" in note and "go" in note
        assert "SILENT MISS" in note


# ---------------------------------------------------------------------------
# 2. scan_all: configured-but-empty service → warning note + structured flag
# ---------------------------------------------------------------------------

class TestScanAllEmptyWarning:
    def test_empty_go_service_gets_warning(self, kb_dir: Path):
        """A Go service whose code uses a NON-standard router var → 0 results.

        The Go detector keys off a standard router variable; this file uses an
        unconventional one, so the detector matches nothing — the classic
        silent miss. scan_all must flag it.
        """
        code = kb_dir / "code" / "go_svc"
        code.mkdir(parents=True)
        (code / "main.go").write_text(
            textwrap.dedent(
                """
                package main
                // Uses a router var the detector does not recognise → silent miss.
                func main() {
                    weirdRouterName.SomethingUnmatched("/orders", handler)
                }
                """
            ),
            encoding="utf-8",
        )
        _write_config(kb_dir, [{"id": "go-svc", "language": "go", "path": "go_svc"}])

        scan = kb_scan.scan_all(root=kb_dir)

        svc = scan["services"]["go-svc"]
        # Human note present + greppable marker.
        assert any(kb_scan.EMPTY_SCAN_MARKER in n for n in svc["notes"]), svc["notes"]
        # Structured per-service flag.
        assert scan["stats"]["go-svc"]["empty"] is True
        # Top-level machine-readable signal.
        assert "go-svc" in scan["warnings"]["empty_services"]

    def test_service_with_artifacts_no_false_warning(self, kb_dir: Path):
        """A Go service with a real route → NO warning, NO empty flag."""
        code = kb_dir / "code" / "go_svc"
        code.mkdir(parents=True)
        (code / "main.go").write_text(
            'package main\nfunc main() { r.HandleFunc("/ping", pingHandler) }\n',
            encoding="utf-8",
        )
        _write_config(kb_dir, [{"id": "go-svc", "language": "go", "path": "go_svc"}])

        scan = kb_scan.scan_all(root=kb_dir)

        svc = scan["services"]["go-svc"]
        assert svc["endpoints"], "fixture should produce at least one endpoint"
        assert not any(kb_scan.EMPTY_SCAN_MARKER in n for n in svc["notes"])
        assert scan["stats"]["go-svc"]["empty"] is False
        assert "go-svc" not in scan["warnings"]["empty_services"]

    def test_mixed_services_only_empty_one_flagged(self, kb_dir: Path):
        """One empty + one populated service → only the empty one flagged."""
        good = kb_dir / "code" / "good_svc"
        good.mkdir(parents=True)
        (good / "main.go").write_text(
            'package main\nfunc main() { r.HandleFunc("/ok", h) }\n', encoding="utf-8"
        )
        empty = kb_dir / "code" / "empty_svc"
        empty.mkdir(parents=True)
        (empty / "main.go").write_text(
            "package main\n// nothing the detector recognises\n", encoding="utf-8"
        )
        _write_config(
            kb_dir,
            [
                {"id": "good-svc", "language": "go", "path": "good_svc"},
                {"id": "empty-svc", "language": "go", "path": "empty_svc"},
            ],
        )

        scan = kb_scan.scan_all(root=kb_dir)

        assert scan["warnings"]["empty_services"] == ["empty-svc"]
        assert scan["stats"]["good-svc"]["empty"] is False
        assert scan["stats"]["empty-svc"]["empty"] is True


# ---------------------------------------------------------------------------
# 2b. scan_all: wrong code_root → one actionable stderr hint (no silent 0 results)
# ---------------------------------------------------------------------------

class TestScanAllCodeRootHint:
    def test_missing_code_root_warns_once_pointing_at_config(self, kb_dir, capsys):
        """code_root pointing at a non-existent dir → a single clear stderr
        warning that names the config key, instead of a silent empty scan."""
        # No `code` dir is created under kb_dir, so the configured code_root is missing.
        _write_config(
            kb_dir,
            [{"id": "go-svc", "language": "go", "path": "go_svc"}],
            code_root="code",
        )

        scan = kb_scan.scan_all(root=kb_dir)

        err = capsys.readouterr().err
        assert "code_root does not exist" in err
        assert "scan-config.yml" in err
        # The missing-code_root service is skipped entirely (never reaches output).
        assert scan["services"] == {}

    def test_all_empty_services_emit_aggregate_hint(self, kb_dir, capsys):
        """When every configured service scans empty, an aggregate hint nudges
        the user toward code_root rather than leaving a silent 0-result scan."""
        empty = kb_dir / "code" / "empty_svc"
        empty.mkdir(parents=True)
        (empty / "main.go").write_text(
            "package main\n// nothing the detector recognises\n", encoding="utf-8"
        )
        _write_config(kb_dir, [{"id": "empty-svc", "language": "go", "path": "empty_svc"}])

        kb_scan.scan_all(root=kb_dir)

        err = capsys.readouterr().err
        assert "scan found NOTHING" in err
        assert "code_root" in err

    def test_populated_service_emits_no_aggregate_hint(self, kb_dir, capsys):
        """A service that produces artifacts → no false code_root hint."""
        code = kb_dir / "code" / "go_svc"
        code.mkdir(parents=True)
        (code / "main.go").write_text(
            'package main\nfunc main() { r.HandleFunc("/ping", h) }\n', encoding="utf-8"
        )
        _write_config(kb_dir, [{"id": "go-svc", "language": "go", "path": "go_svc"}])

        kb_scan.scan_all(root=kb_dir)

        err = capsys.readouterr().err
        assert "scan found NOTHING" not in err


# ---------------------------------------------------------------------------
# 3. diff-manifest: distinguishes "possible miss" from "in sync"
# ---------------------------------------------------------------------------

def _scan_dict(services: dict, warnings: dict | None = None, stats: dict | None = None) -> dict:
    d: dict = {"services": services}
    if warnings is not None:
        d["warnings"] = warnings
    if stats is not None:
        d["stats"] = stats
    return d


class TestDiffManifestPossibleMiss:
    def test_extracts_from_top_level_warnings(self):
        scan = _scan_dict({"svc": {}}, warnings={"empty_services": ["svc"]})
        assert diff_manifest.possible_miss_services(scan) == ["svc"]

    def test_extracts_from_stats_empty_flag(self):
        scan = _scan_dict({"svc": {}}, stats={"svc": {"empty": True}})
        assert diff_manifest.possible_miss_services(scan) == ["svc"]

    def test_extracts_from_note_marker_legacy(self):
        scan = _scan_dict(
            {"svc": {"notes": [f"⚠ {diff_manifest.EMPTY_SCAN_MARKER} — silent miss"]}}
        )
        assert diff_manifest.possible_miss_services(scan) == ["svc"]

    def test_populated_service_not_flagged(self):
        scan = _scan_dict(
            {"svc": {"notes": []}},
            warnings={"empty_services": []},
            stats={"svc": {"empty": False}},
        )
        assert diff_manifest.possible_miss_services(scan) == []

    def test_diff_includes_possible_miss_bucket(self):
        manifest = {"features": [], "services": []}
        scan = _scan_dict({"svc": {}}, warnings={"empty_services": ["svc"]})
        result = diff_manifest.diff(manifest, scan)
        assert result["possible_miss_services"] == ["svc"]

    def test_text_report_flags_possible_miss_not_in_sync(self):
        manifest = {"features": [], "services": []}
        scan = _scan_dict({"svc": {}}, warnings={"empty_services": ["svc"]})
        report = diff_manifest.text_report(diff_manifest.diff(manifest, scan))
        assert "POSSIBLE MISS" in report
        assert "possible scanner miss" in report
        assert "svc" in report
        # Must NOT silently claim the empty service is fine.
        assert "every configured service produced artifacts" not in report

    def test_text_report_clean_when_no_miss(self):
        manifest = {"features": [], "services": []}
        scan = _scan_dict(
            {"svc": {"endpoints": [{"method": "GET", "path": "/x"}]}},
            warnings={"empty_services": []},
        )
        report = diff_manifest.text_report(diff_manifest.diff(manifest, scan))
        assert "every configured service produced artifacts" in report
