"""
test_snapshot_version_drift.py — Unit tests for stale_snapshots() (issue #7).

stale_snapshots(current_suite_version, snapshots_dir) is the version-drift guard
in kb-benchmark.py: it scans on-disk `kb-benchmark-*.json` snapshots and returns
the ones whose recorded suite_version drifts from the current suite. It must be
robust — malformed / non-JSON / missing-key files are skipped, never crash.

Covers:
- mix of stale + current snapshots → returns exactly the stale ones
- malformed / non-JSON / missing-key files are skipped without error
- no false positive when all snapshots match the current version
- latest.json (scan snapshot, no suite_version) is ignored (not matched by glob)
- empty / missing dir → []
- fallback to report.suite_version when envelope.suite_version is absent
"""
from __future__ import annotations

import json
from pathlib import Path

from conftest import load_script

kb_bench = load_script("kb-benchmark")


def _write_snapshot(d: Path, name: str, *, envelope_ver=None, report_ver=None) -> Path:
    """Write a kb-benchmark snapshot file with the given recorded suite_version(s)."""
    payload: dict = {}
    if envelope_ver is not None:
        payload["envelope"] = {"suite_version": envelope_ver}
    if report_ver is not None:
        payload["report"] = {"suite_version": report_ver, "verdict": "UNVERIFIED"}
    p = d / name
    p.write_text(json.dumps(payload, indent=2), encoding="utf-8")
    return p


class TestStaleSnapshots:
    def test_returns_exactly_the_stale_ones(self, tmp_path):
        old1 = _write_snapshot(tmp_path, "kb-benchmark-2026-06-16.json",
                               envelope_ver="1.0.0", report_ver="1.0.0")
        old2 = _write_snapshot(tmp_path, "kb-benchmark-2026-06-21.json",
                               envelope_ver="1.1.0", report_ver="1.1.0")
        _write_snapshot(tmp_path, "kb-benchmark-2026-06-23.json",
                        envelope_ver="1.1.1", report_ver="1.1.1")

        result = kb_bench.stale_snapshots("1.1.1", tmp_path)
        paths = {p for p, _ in result}
        assert paths == {old1, old2}
        # versions are reported back
        by_path = dict(result)
        assert by_path[old1] == "1.0.0"
        assert by_path[old2] == "1.1.0"

    def test_no_false_positive_when_all_match(self, tmp_path):
        _write_snapshot(tmp_path, "kb-benchmark-2026-06-22.json",
                        envelope_ver="1.1.1", report_ver="1.1.1")
        _write_snapshot(tmp_path, "kb-benchmark-2026-06-23.json",
                        envelope_ver="1.1.1", report_ver="1.1.1")
        assert kb_bench.stale_snapshots("1.1.1", tmp_path) == []

    def test_malformed_and_extra_json_skipped_without_error(self, tmp_path):
        # genuinely stale
        stale = _write_snapshot(tmp_path, "kb-benchmark-2026-06-10.json",
                                envelope_ver="1.0.0")
        # not JSON at all
        (tmp_path / "kb-benchmark-bad.json").write_text("{not json", encoding="utf-8")
        # JSON but no suite_version anywhere → skipped (not stale, not crash)
        (tmp_path / "kb-benchmark-empty.json").write_text("{}", encoding="utf-8")
        # JSON list, not a dict → skipped
        (tmp_path / "kb-benchmark-list.json").write_text("[1, 2, 3]", encoding="utf-8")
        # latest.json is a different scan snapshot → not matched by the glob
        (tmp_path / "latest.json").write_text(
            json.dumps({"code_root": "/x", "services": {}}), encoding="utf-8")

        result = kb_bench.stale_snapshots("1.1.1", tmp_path)
        assert result == [(stale, "1.0.0")]

    def test_fallback_to_report_when_envelope_missing(self, tmp_path):
        p = _write_snapshot(tmp_path, "kb-benchmark-2026-06-15.json",
                            report_ver="1.0.0")  # no envelope
        assert kb_bench.stale_snapshots("1.1.1", tmp_path) == [(p, "1.0.0")]

    def test_missing_dir_returns_empty(self, tmp_path):
        assert kb_bench.stale_snapshots("1.1.1", tmp_path / "does-not-exist") == []

    def test_empty_dir_returns_empty(self, tmp_path):
        assert kb_bench.stale_snapshots("1.1.1", tmp_path) == []
