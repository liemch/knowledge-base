"""
test_kb_sync_status_units.py — Unit tests for the pure engine-staleness logic in
kb-sync-status.py.

`engine_changed()` is the deterministic signal behind the ENGINE_CHANGED verdict:
after the KB engine is upgraded, the scanner may have changed, so an existing
scan/docs are stale even when the source commit is unchanged — the reason a plain
re-run of /kb-generate silently skips the scan and never applies an engine fix.
"""
from __future__ import annotations

from conftest import load_script

kb_sync_status = load_script("kb-sync-status")
engine_changed = kb_sync_status.engine_changed


class TestEngineChanged:
    def test_fires_when_engine_version_differs(self):
        """Engine upgraded since the scan → stale even if source unchanged."""
        assert engine_changed("1.5.0", "1.4.0", has_snapshot=True) is True

    def test_no_fire_when_engine_version_matches(self):
        assert engine_changed("1.5.0", "1.5.0", has_snapshot=True) is False

    def test_absent_recorded_version_counts_as_stale(self):
        """Legacy checkpoints predate scan_engine_version → force one re-scan."""
        assert engine_changed("1.5.0", "", has_snapshot=True) is True

    def test_no_snapshot_never_fires(self):
        """No scan yet → INIT handles it, not ENGINE_CHANGED."""
        assert engine_changed("1.5.0", "1.4.0", has_snapshot=False) is False

    def test_unknown_current_engine_never_fires(self):
        """kb-version.yml missing / no engine_version → cannot compare → no false alarm."""
        assert engine_changed("", "1.4.0", has_snapshot=True) is False

    def test_whitespace_is_normalised(self):
        assert engine_changed(" 1.5.0 ", "1.5.0", has_snapshot=True) is False
