"""
test_gen_knowledge_golden.py — Golden-output regression test for gen-knowledge.py.

gen-knowledge.py is one of the highest-blast-radius scripts in the engine: it
rewrites the auto-managed `<!-- BEGIN: scan-* -->` … `<!-- END: scan-* -->`
blocks inside `services/<id>.md` and `12-api-catalog.md` from a code scan. A
broken render or anchor-replacement bug here corrupts generated docs silently.

This test:
  1. Builds an isolated temp KB (service docs with empty scan anchors, an
     api-catalog with catalog anchors, a manifest with events) from the checked-in
     fixture under tests/fixtures/gen_knowledge/.
  2. Points gen-knowledge's module-level path constants at that temp KB
     (the script's I/O is keyed off KNOWLEDGE_ROOT / SERVICES_DIR / API_CATALOG,
     derived from __file__ — we monkeypatch them).
  3. Calls the importable functions directly (update_service_doc / update_api_catalog),
     concatenates the resulting docs into one normalised blob.
  4. Asserts byte-equality against the checked-in golden under tests/fixtures/golden/.

Regenerate the golden (after a *reviewed* intentional change) with:

    UPDATE_GOLDEN=1 python3 -m pytest tests/test_gen_knowledge_golden.py
    # or
    python3 -m pytest tests/test_gen_knowledge_golden.py --update-golden
"""
from __future__ import annotations

import json
import os
from pathlib import Path

import pytest

from conftest import FIXTURES_DIR, GOLDEN_DIR, load_script

gen_knowledge = load_script("gen-knowledge")

GK_FIXTURE = FIXTURES_DIR / "gen_knowledge"
GOLDEN_NAME = "gen_knowledge_output.md"


def _empty_anchor(kind: str, sid: str) -> str:
    anchor = f"{kind}-{sid}"
    return (
        f"<!-- BEGIN: {anchor} -->\n\n"
        f"_(populated by gen-knowledge.py)_\n\n"
        f"<!-- END: {anchor} -->\n"
    )


def _service_doc(sid: str, kinds: list[str]) -> str:
    """A minimal service doc: a free-form intro + empty scan anchor blocks."""
    parts = [
        f"# Service Deep-Dive — `{sid}`\n",
        "## 1. Quick facts\n",
        f"FREE-FORM intro for {sid} — must survive untouched.\n",
        "## Auto-managed scan output\n",
    ]
    for kind in kinds:
        parts.append(f"### {kind.replace('scan-', '').title()}\n")
        parts.append(_empty_anchor(kind, sid))
    return "\n".join(parts)


def _catalog_doc() -> str:
    parts = [
        "# 12 — API Catalog\n",
        "FREE-FORM catalog preamble — must survive untouched.\n",
        "## Auto-managed catalog output\n",
    ]
    for anchor in ("scan-catalog-http", "scan-catalog-grpc", "scan-catalog-events"):
        title = anchor.replace("scan-catalog-", "").upper()
        parts.append(f"### {title}\n")
        parts.append(
            f"<!-- BEGIN: {anchor} -->\n\n_(populated by gen-knowledge.py)_\n\n"
            f"<!-- END: {anchor} -->\n"
        )
    return "\n".join(parts)


def _build_temp_kb(tmp_path: Path) -> Path:
    """Materialise an isolated KB whose docs carry empty scan anchors."""
    services = tmp_path / "services"
    services.mkdir(parents=True)
    (tmp_path / "_meta").mkdir(parents=True)

    # orders: backend → endpoints/grpc/workers/permissions only
    (services / "orders.md").write_text(
        _service_doc("orders", ["scan-endpoints", "scan-grpc", "scan-workers", "scan-permissions"]),
        encoding="utf-8",
    )
    # webui: frontend → also routes + state
    (services / "webui.md").write_text(
        _service_doc(
            "webui",
            ["scan-endpoints", "scan-grpc", "scan-workers", "scan-permissions",
             "scan-routes", "scan-state"],
        ),
        encoding="utf-8",
    )
    (tmp_path / "12-api-catalog.md").write_text(_catalog_doc(), encoding="utf-8")
    (tmp_path / "_meta" / "manifest.yml").write_text(
        (GK_FIXTURE / "manifest.yml").read_text(encoding="utf-8"), encoding="utf-8"
    )
    return tmp_path


def _run_gen(tmp_path: Path, monkeypatch) -> str:
    kb = _build_temp_kb(tmp_path)
    monkeypatch.setattr(gen_knowledge, "KNOWLEDGE_ROOT", kb)
    monkeypatch.setattr(gen_knowledge, "SERVICES_DIR", kb / "services")
    monkeypatch.setattr(gen_knowledge, "API_CATALOG", kb / "12-api-catalog.md")

    scan = json.loads((GK_FIXTURE / "scan.json").read_text(encoding="utf-8"))

    # Deterministic order: sorted service ids, then catalog.
    blobs = []
    for sid in sorted(scan["services"]):
        gen_knowledge.update_service_doc(sid, scan["services"][sid], dry_run=False)
        blobs.append(f"===== services/{sid}.md =====\n"
                     + (kb / "services" / f"{sid}.md").read_text(encoding="utf-8"))
    gen_knowledge.update_api_catalog(scan, dry_run=False)
    blobs.append("===== 12-api-catalog.md =====\n"
                 + (kb / "12-api-catalog.md").read_text(encoding="utf-8"))
    return "\n".join(blobs)


def _maybe_update_golden(actual: str) -> None:
    if os.environ.get("UPDATE_GOLDEN") == "1":
        path = GOLDEN_DIR / GOLDEN_NAME
        path.write_text(actual, encoding="utf-8")
        pytest.skip(f"Updated golden file: {path}")


def test_gen_knowledge_golden(tmp_path, monkeypatch):
    actual = _run_gen(tmp_path, monkeypatch)
    _maybe_update_golden(actual)
    golden = (GOLDEN_DIR / GOLDEN_NAME).read_text(encoding="utf-8")
    assert actual == golden, (
        "gen-knowledge output changed — fix the script OR, if intentional, "
        "regenerate with UPDATE_GOLDEN=1 and re-inspect the golden."
    )


def test_gen_knowledge_preserves_freeform(tmp_path, monkeypatch):
    """Free-form text outside the anchor regions is never touched."""
    actual = _run_gen(tmp_path, monkeypatch)
    assert "FREE-FORM intro for orders — must survive untouched." in actual
    assert "FREE-FORM intro for webui — must survive untouched." in actual
    assert "FREE-FORM catalog preamble — must survive untouched." in actual


def test_gen_knowledge_renders_scanned_data(tmp_path, monkeypatch):
    """Spot-check that scanned rows actually land inside the rendered tables."""
    actual = _run_gen(tmp_path, monkeypatch)
    # endpoint with a permission, and one with a missing permission (→ em-dash)
    assert "`GET` | `/api/v1/orders` | `OrdersController.List` | `orders.read`" in actual
    assert "`POST` | `/api/v1/orders` | `OrdersController.Create` | `—`" in actual
    # worker with and without a schedule
    assert "`ExpireStaleOrders` | `0 */5 * * *`" in actual
    assert "`AdhocReconcile` | `—`" in actual
    # frontend route + state
    assert "`/orders` | `OrdersPage`" in actual
    assert "`ordersSlice`" in actual
    # catalog events from manifest (consumers joined / empty → em-dash)
    assert "`order.created` | domain | `orders` | webui, billing | `kafka`" in actual
    assert "`order.shipped` | domain | `orders` | — | `kafka`" in actual
