"""
test_add_anchors_roundtrip.py — Round-trip / idempotency tests for add-anchors.py.

add-anchors.py is the *highest blast-radius* KB write script: it injects the
four standard `<!-- BEGIN: scan-* -->` … `<!-- END: scan-* -->` anchor blocks
into `services/<id>.md` (and the catalog anchors into 12-api-catalog.md). A bug
here — a wrong marker, a non-idempotent append, or clobbered free-form prose —
silently corrupts every doc the engine later writes into.

These tests prove the three guarantees the script promises in its docstring:
  (a) STRUCTURE   — injecting into a doc that lacks anchors produces exactly the
                    four balanced BEGIN/END blocks (plus optional route/state).
  (b) IDEMPOTENCY — running it AGAIN is a no-op: byte-identical output, no
                    duplicate anchors. (the "round-trip" guarantee)
  (c) PRESERVATION — free-form prose outside the anchor regions is untouched.

The script's I/O is keyed off module-level path constants (KNOWLEDGE_ROOT /
SERVICES_DIR) derived from __file__; we call the importable functions directly
and monkeypatch those constants at an isolated temp KB.
"""
from __future__ import annotations

import pytest

from conftest import load_script

add_anchors = load_script("add-anchors")

BACKEND_KINDS = ("scan-endpoints", "scan-grpc", "scan-workers", "scan-permissions")

FREEFORM = (
    "# Service Deep-Dive — `orders`\n\n"
    "## 1. Quick facts\n\n"
    "FREE-FORM human prose that must survive untouched.\n\n"
    "## 2. Responsibilities\n\n"
    "`orders` owns the order lifecycle.\n"
)


@pytest.fixture
def kb(tmp_path, monkeypatch):
    """An isolated temp KB with add-anchors' path constants pointed at it."""
    services = tmp_path / "services"
    services.mkdir(parents=True)
    monkeypatch.setattr(add_anchors, "KNOWLEDGE_ROOT", tmp_path)
    monkeypatch.setattr(add_anchors, "SERVICES_DIR", services)
    return tmp_path


def _anchors_present(text: str, kind: str, sid: str) -> bool:
    anchor = f"{kind}-{sid}"
    return f"<!-- BEGIN: {anchor} -->" in text and f"<!-- END: {anchor} -->" in text


def _count(text: str, needle: str) -> int:
    return text.count(needle)


# ---------------------------------------------------------------------------
# (a) STRUCTURE
# ---------------------------------------------------------------------------

class TestStructure:
    def test_injects_four_backend_anchors(self, kb):
        doc = kb / "services" / "orders.md"
        doc.write_text(FREEFORM, encoding="utf-8")

        msg = add_anchors.ensure_anchors("orders", dry_run=False)
        assert "added 4 anchor" in msg

        text = doc.read_text(encoding="utf-8")
        for kind in BACKEND_KINDS:
            assert _anchors_present(text, kind, "orders"), f"missing {kind}"
        # The auto-managed heading is added exactly once.
        assert _count(text, "## Auto-managed scan output") == 1
        # No optional route/state anchors unless requested.
        assert not _anchors_present(text, "scan-routes", "orders")
        assert not _anchors_present(text, "scan-state", "orders")

    def test_balanced_begin_end(self, kb):
        doc = kb / "services" / "orders.md"
        doc.write_text(FREEFORM, encoding="utf-8")
        add_anchors.ensure_anchors("orders", dry_run=False)
        text = doc.read_text(encoding="utf-8")
        assert _count(text, "<!-- BEGIN:") == _count(text, "<!-- END:") == 4

    def test_optional_anchors_when_requested(self, kb):
        doc = kb / "services" / "webui.md"
        doc.write_text(FREEFORM.replace("orders", "webui"), encoding="utf-8")
        msg = add_anchors.ensure_anchors(
            "webui", dry_run=False, extra_kinds=("scan-routes", "scan-state")
        )
        assert "added 6 anchor" in msg
        text = doc.read_text(encoding="utf-8")
        assert _anchors_present(text, "scan-routes", "webui")
        assert _anchors_present(text, "scan-state", "webui")
        assert _count(text, "<!-- BEGIN:") == 6

    def test_missing_doc_reports_and_does_not_create(self, kb):
        msg = add_anchors.ensure_anchors("nope", dry_run=False)
        assert "missing" in msg
        assert not (kb / "services" / "nope.md").exists()

    def test_dry_run_does_not_write(self, kb):
        doc = kb / "services" / "orders.md"
        doc.write_text(FREEFORM, encoding="utf-8")
        msg = add_anchors.ensure_anchors("orders", dry_run=True)
        assert "would add 4 anchor" in msg
        assert doc.read_text(encoding="utf-8") == FREEFORM  # unchanged on disk


# ---------------------------------------------------------------------------
# (b) IDEMPOTENCY — the round-trip guarantee
# ---------------------------------------------------------------------------

class TestIdempotency:
    def test_second_run_is_byte_identical_noop(self, kb):
        doc = kb / "services" / "orders.md"
        doc.write_text(FREEFORM, encoding="utf-8")

        add_anchors.ensure_anchors("orders", dry_run=False)
        after_first = doc.read_text(encoding="utf-8")

        msg2 = add_anchors.ensure_anchors("orders", dry_run=False)
        after_second = doc.read_text(encoding="utf-8")

        assert "all anchors present" in msg2  # nothing to add
        assert after_first == after_second       # byte-identical: no drift

    def test_no_duplicate_anchors_after_repeated_runs(self, kb):
        doc = kb / "services" / "orders.md"
        doc.write_text(FREEFORM, encoding="utf-8")
        for _ in range(3):
            add_anchors.ensure_anchors("orders", dry_run=False)
        text = doc.read_text(encoding="utf-8")
        for kind in BACKEND_KINDS:
            assert _count(text, f"<!-- BEGIN: {kind}-orders -->") == 1
        assert _count(text, "## Auto-managed scan output") == 1

    def test_partial_anchors_only_fills_the_gap(self, kb):
        """A doc that already has SOME anchors gains only the missing ones."""
        seed = (
            FREEFORM
            + "\n## Auto-managed scan output\n\n"
            + "### Endpoints\n\n<!-- BEGIN: scan-endpoints-orders -->\n\n"
            + "_(populated by gen-knowledge.py)_\n\n<!-- END: scan-endpoints-orders -->\n"
        )
        doc = kb / "services" / "orders.md"
        doc.write_text(seed, encoding="utf-8")

        msg = add_anchors.ensure_anchors("orders", dry_run=False)
        assert "added 3 anchor" in msg  # grpc/workers/permissions only

        text = doc.read_text(encoding="utf-8")
        assert _count(text, "<!-- BEGIN: scan-endpoints-orders -->") == 1  # not duplicated
        for kind in BACKEND_KINDS:
            assert _anchors_present(text, kind, "orders")
        # Heading was already present → not added a second time.
        assert _count(text, "## Auto-managed scan output") == 1


# ---------------------------------------------------------------------------
# (c) PRESERVATION
# ---------------------------------------------------------------------------

class TestPreservation:
    def test_freeform_prose_survives(self, kb):
        doc = kb / "services" / "orders.md"
        doc.write_text(FREEFORM, encoding="utf-8")
        add_anchors.ensure_anchors("orders", dry_run=False)
        text = doc.read_text(encoding="utf-8")
        # Original prose is a verbatim prefix — anchors are only appended.
        assert text.startswith(FREEFORM)
        assert "FREE-FORM human prose that must survive untouched." in text
        assert "`orders` owns the order lifecycle." in text


# ---------------------------------------------------------------------------
# Catalog anchors — same round-trip guarantee for 12-api-catalog.md
# ---------------------------------------------------------------------------

class TestCatalogAnchors:
    def test_injects_then_idempotent(self, kb):
        cat = kb / "12-api-catalog.md"
        cat.write_text("# 12 — API Catalog\n\nFREE-FORM preamble.\n", encoding="utf-8")

        msg1 = add_anchors.ensure_catalog_anchors(dry_run=False)
        assert "added 3 catalog anchor" in msg1
        text1 = cat.read_text(encoding="utf-8")
        for anchor in ("scan-catalog-http", "scan-catalog-grpc", "scan-catalog-events"):
            assert f"<!-- BEGIN: {anchor} -->" in text1
        assert "FREE-FORM preamble." in text1
        assert _count(text1, "## Auto-managed catalog output") == 1

        msg2 = add_anchors.ensure_catalog_anchors(dry_run=False)
        assert "all catalog anchors present" in msg2
        assert cat.read_text(encoding="utf-8") == text1  # byte-identical no-op
