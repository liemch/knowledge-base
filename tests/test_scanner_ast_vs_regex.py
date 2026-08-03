"""test_scanner_ast_vs_regex.py — pin the C#/.NET scanner's AST path *and* its
regex fallback against a single golden inventory, and prove the two paths agree.

Why this exists
---------------
`scan-code.py` (now `kb_tools`) was upgraded from a regex C# detector to a
tree-sitter **AST** path with the regex detector kept as a fallback
(`kb_tools/scanners/csharp_ast.py`). Without a fixture that pins the AST output,
a regex→AST migration can silently regress, and — worse — the two code paths can
drift apart while each still "looks" plausible.

This test runs the scanner over `tests/fixtures/csharp-sample/` (a small but
representative mini-repo: controller + service + entity/model + worker +
permissions) in BOTH modes and asserts:

  1. the AST path matches the checked-in golden inventory,
  2. the regex-fallback path matches the same golden inventory,
  3. the two paths agree with each other.

It FAILS if the two paths diverge or if either drifts from the golden.

Forcing the regex fallback
--------------------------
`scan_dotnet_ast` re-checks `TREE_SITTER_AVAILABLE` at call time and delegates to
the regex detector when it is false. We exercise the fallback two ways:

  * call the regex detector directly (`scan_dotnet`, re-exported from scan-code),
  * monkeypatch `csharp_ast.TREE_SITTER_AVAILABLE = False` and call
    `scan_dotnet_ast`, proving the registry's transparent-fallback branch.

Regenerate the golden (only when a change is intentional) with:

    UPDATE_GOLDEN=1 python3 -m pytest tests/test_scanner_ast_vs_regex.py -q
"""
from __future__ import annotations

import json
import os
from pathlib import Path

import pytest

from conftest import FIXTURES_DIR, GOLDEN_DIR, load_script

scan_code = load_script("scan-code")  # re-exports regex scan_dotnet

# The AST module is imported directly so we can call it and toggle its
# availability flag regardless of the registry's import-time selection.
from kb_tools.scanners import csharp_ast  # noqa: E402

SAMPLE_DIR = FIXTURES_DIR / "csharp-sample"
GOLDEN_NAME = "csharp_sample"
SVC = {"id": "csharp-sample", "path": "csharp-sample", "route_prefix": "api/v1"}


# ---------------------------------------------------------------------------
# Normalisation (order-independent) — mirrors test_golden_fixtures._inv_to_norm
# ---------------------------------------------------------------------------

def _norm(inv) -> dict:
    return {
        "endpoints": sorted(
            [
                {
                    "method": e.method,
                    "path": e.path,
                    "handler": e.handler,
                    "file": e.file,
                    "permission": e.permission,
                }
                for e in inv.endpoints
            ],
            key=lambda x: (x["method"], x["path"], x["handler"]),
        ),
        "workers": sorted(
            [{"name": w.name, "schedule": w.schedule, "file": w.file} for w in inv.workers],
            key=lambda x: x["name"],
        ),
        "permissions": sorted(inv.permissions),
        "rpc_methods": sorted(
            [
                {"service": r.service, "method": r.method, "direction": r.direction, "file": r.file}
                for r in inv.rpc_methods
            ],
            key=lambda x: (x["service"], x["method"]),
        ),
        "web_routes": sorted(
            [{"path": r.path, "component": r.component, "file": r.file} for r in inv.web_routes],
            key=lambda x: x["path"],
        ),
        "state_modules": sorted(inv.state_modules),
    }


def _load_golden() -> dict:
    return json.loads((GOLDEN_DIR / f"{GOLDEN_NAME}.json").read_text(encoding="utf-8"))


def _maybe_update_golden(actual: dict) -> None:
    if os.environ.get("UPDATE_GOLDEN") == "1":
        path = GOLDEN_DIR / f"{GOLDEN_NAME}.json"
        path.write_text(json.dumps(actual, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
        pytest.skip(f"Updated golden file: {path}")


# --- scan helpers: one per mode -------------------------------------------

def _scan_regex() -> dict:
    """Pure regex C# detector (the documented fallback)."""
    return _norm(scan_code.scan_dotnet(SVC, SAMPLE_DIR, [], {}))


def _scan_ast() -> dict:
    """Real tree-sitter AST path."""
    return _norm(csharp_ast.scan_dotnet_ast(SVC, SAMPLE_DIR, [], {}))


def _scan_ast_forced_fallback(monkeypatch) -> dict:
    """AST entrypoint with tree-sitter forced off → exercises the fallback branch."""
    monkeypatch.setattr(csharp_ast, "TREE_SITTER_AVAILABLE", False)
    return _norm(csharp_ast.scan_dotnet_ast(SVC, SAMPLE_DIR, [], {}))


# ---------------------------------------------------------------------------
# Tests
# ---------------------------------------------------------------------------

# When KB_REQUIRE_TREE_SITTER=1 (set by the CI `test:pytest` job) a missing
# tree-sitter is a HARD FAILURE, not a skip — the AST path MUST be verified in
# the pipeline and must never ship broken behind a green-because-skipped suite
# (issue #9). Locally (var unset) it still skips for dev convenience when the
# grammar isn't installed.
def _ts_required() -> bool:
    return os.environ.get("KB_REQUIRE_TREE_SITTER") == "1"


def _require_or_skip_tree_sitter(available: bool, required: bool) -> None:
    """Pure decision used by the AST-test gate (extracted so it is unit-testable):
    available path → return; unavailable + required → hard FAIL; unavailable +
    not required → skip (issue #9)."""
    if available:
        return
    if required:
        pytest.fail(
            "tree-sitter / tree-sitter-c-sharp is not importable but "
            "KB_REQUIRE_TREE_SITTER=1 — the AST scanner path is UNVERIFIED. "
            "Install the grammar in CI (`uv pip install -e .`).",
            pytrace=False,
        )
    pytest.skip(
        "tree-sitter / tree-sitter-c-sharp not installed; AST path unavailable "
        "(set KB_REQUIRE_TREE_SITTER=1 to make this a hard failure instead of a skip)"
    )


@pytest.fixture
def tree_sitter_required():
    """Gate AST tests: skip locally if tree-sitter is absent, but FAIL when CI
    has declared it required (KB_REQUIRE_TREE_SITTER=1) — no silent skip."""
    _require_or_skip_tree_sitter(csharp_ast.TREE_SITTER_AVAILABLE, _ts_required())


def test_ast_gate_fails_when_required_but_unavailable():
    """Proof-of-teeth for issue #9: when tree-sitter is required (CI) but absent,
    the gate FAILS — it must not silently skip."""
    import _pytest.outcomes as _out
    with pytest.raises(_out.Failed):
        _require_or_skip_tree_sitter(available=False, required=True)
    # …and when not required, the same absence merely skips (dev convenience).
    with pytest.raises(_out.Skipped):
        _require_or_skip_tree_sitter(available=False, required=False)
    # available → no exception
    _require_or_skip_tree_sitter(available=True, required=True)


def test_fixture_is_representative():
    """Sanity: the mini-repo carries all the fixture files needed for parity tests."""
    assert (SAMPLE_DIR / "Controllers" / "ProductsController.cs").exists()
    assert (SAMPLE_DIR / "Services" / "ProductService.cs").exists()
    assert (SAMPLE_DIR / "Models" / "Product.cs").exists()
    # Gap-closure fixtures (added to exercise gRPC-server and worker parity)
    assert (SAMPLE_DIR / "Grpc" / "ProductGrpcService.cs").exists(), (
        "missing gRPC fixture (tests nested generic + reordered modifiers)"
    )
    assert (SAMPLE_DIR / "Workers" / "MultiWorker.cs").exists(), (
        "missing multi-worker fixture (tests per-class detection + comment false-positive)"
    )


def test_regex_matches_golden():
    actual = _scan_regex()
    _maybe_update_golden(actual)
    golden = _load_golden()
    assert actual == golden, "regex C# path drifted from the golden inventory"


def test_ast_matches_golden(tree_sitter_required):
    actual = _scan_ast()
    golden = _load_golden()
    assert actual == golden, "AST C# path drifted from the golden inventory"


def test_ast_and_regex_agree(tree_sitter_required):
    """The two paths MUST produce identical inventories. Fails if they diverge."""
    ast = _scan_ast()
    regex = _scan_regex()
    assert ast == regex, (
        "tree-sitter AST path and regex fallback diverged — one of them regressed"
    )


def test_forced_fallback_matches_golden(monkeypatch):
    """With tree-sitter forced off, scan_dotnet_ast routes through regex and still matches."""
    actual = _scan_ast_forced_fallback(monkeypatch)
    golden = _load_golden()
    assert actual == golden, "forced regex-fallback path drifted from the golden inventory"


def test_entity_and_service_produce_no_false_positives():
    """The plain model + service must contribute nothing to the inventory."""
    golden = _load_golden()
    files = [e["file"] for e in golden["endpoints"]] + [w["file"] for w in golden["workers"]]
    assert not any("Product.cs" in f or "ProductService.cs" in f for f in files), (
        "an entity/service file leaked into the inventory — false positive"
    )


# ---------------------------------------------------------------------------
# ORDER-SENSITIVE parity: the two paths must agree on the raw emitted order,
# not just on the set of records. This catches ordering-only regressions that
# _norm() (which sorts everything) would mask.
# ---------------------------------------------------------------------------

def _raw_rpc(inv) -> list[dict]:
    """rpc_methods in emission order (not sorted)."""
    return [
        {"service": r.service, "method": r.method, "direction": r.direction, "file": r.file}
        for r in inv.rpc_methods
    ]


def _raw_workers(inv) -> list[dict]:
    """workers in emission order (not sorted)."""
    return [{"name": w.name, "schedule": w.schedule, "file": w.file} for w in inv.workers]


def test_order_sensitive_rpc_methods_agree(tree_sitter_required):
    """Raw (un-sorted) rpc_methods lists must be identical between AST and regex.

    This catches ordering divergence that the normalised _norm() check would
    mask (because _norm sorts everything before comparing).
    """
    ast_inv = csharp_ast.scan_dotnet_ast(SVC, SAMPLE_DIR, [], {})
    from conftest import load_script
    scan_code_local = load_script("scan-code")
    rx_inv = scan_code_local.scan_dotnet(SVC, SAMPLE_DIR, [], {})

    ast_order = _raw_rpc(ast_inv)
    rx_order = _raw_rpc(rx_inv)
    assert ast_order == rx_order, (
        f"rpc_methods emission order diverged between AST and regex paths\n"
        f"  AST:   {ast_order}\n"
        f"  regex: {rx_order}"
    )


def test_order_sensitive_workers_agree(tree_sitter_required):
    """Raw (un-sorted) workers lists must be identical between AST and regex.

    Ensures that both paths visit classes in document (source) order — a
    pre-order DFS bug in _all_descendants would reverse nested classes.
    """
    ast_inv = csharp_ast.scan_dotnet_ast(SVC, SAMPLE_DIR, [], {})
    from conftest import load_script
    scan_code_local = load_script("scan-code")
    rx_inv = scan_code_local.scan_dotnet(SVC, SAMPLE_DIR, [], {})

    ast_order = _raw_workers(ast_inv)
    rx_order = _raw_workers(rx_inv)
    assert ast_order == rx_order, (
        f"workers emission order diverged between AST and regex paths\n"
        f"  AST:   {ast_order}\n"
        f"  regex: {rx_order}"
    )


# ---------------------------------------------------------------------------
# Gap-closure behavioral tests: verify the specific scenarios that triggered
# the parity gaps described in the engine audit.
# ---------------------------------------------------------------------------

def test_grpc_nested_generic_return_type(tree_sitter_required):
    """A gRPC server method with Task<List<…>> return type must be detected by
    both paths (the old regex ``Task<\\w+>`` would miss this).
    """
    ast_inv = csharp_ast.scan_dotnet_ast(SVC, SAMPLE_DIR, [], {})
    from conftest import load_script
    scan_code_local = load_script("scan-code")
    rx_inv = scan_code_local.scan_dotnet(SVC, SAMPLE_DIR, [], {})

    def server_methods(inv):
        return {r.method for r in inv.rpc_methods if r.direction == "server"}

    assert "ListProductSummaries" in server_methods(ast_inv), (
        "AST: gRPC method with Task<List<…>> return not detected"
    )
    assert "ListProductSummaries" in server_methods(rx_inv), (
        "regex: gRPC method with Task<List<…>> return not detected"
    )


def test_grpc_two_level_nested_generic_return_type(tree_sitter_required):
    """A gRPC server method with a TWO-LEVEL nested generic return type
    (``Task<Dictionary<string, List<ProductSummary>>>``) must be detected by both
    paths.

    The original regex ``Task<\\w+>`` could not match across ``<`` at all, so any
    nested generic was missed.  The replacement pattern ``Task<[^;{(]+>`` mirrors
    the AST path (which checks only ``startswith("Task<")``) and handles arbitrary
    nesting depth.
    """
    ast_inv = csharp_ast.scan_dotnet_ast(SVC, SAMPLE_DIR, [], {})
    from conftest import load_script
    scan_code_local = load_script("scan-code")
    rx_inv = scan_code_local.scan_dotnet(SVC, SAMPLE_DIR, [], {})

    def server_methods(inv):
        return {r.method for r in inv.rpc_methods if r.direction == "server"}

    assert "GetProductIndex" in server_methods(ast_inv), (
        "AST: gRPC method with Task<Dictionary<string, List<…>>> return not detected"
    )
    assert "GetProductIndex" in server_methods(rx_inv), (
        "regex: gRPC method with Task<Dictionary<string, List<…>>> return not detected — "
        "two-level nested generic parity gap not closed"
    )


def test_grpc_reordered_modifiers(tree_sitter_required):
    """A gRPC server method whose modifiers appear in non-standard order
    (``override public async`` instead of ``public override async``) must be
    detected by both paths.
    """
    ast_inv = csharp_ast.scan_dotnet_ast(SVC, SAMPLE_DIR, [], {})
    from conftest import load_script
    scan_code_local = load_script("scan-code")
    rx_inv = scan_code_local.scan_dotnet(SVC, SAMPLE_DIR, [], {})

    def server_methods(inv):
        return {r.method for r in inv.rpc_methods if r.direction == "server"}

    assert "DeleteProduct" in server_methods(ast_inv), (
        "AST: gRPC method with reordered modifiers not detected"
    )
    assert "DeleteProduct" in server_methods(rx_inv), (
        "regex: gRPC method with reordered modifiers not detected"
    )


def test_grpc_non_public_not_detected(tree_sitter_required):
    """A ``protected override async`` method must NOT appear in either path."""
    ast_inv = csharp_ast.scan_dotnet_ast(SVC, SAMPLE_DIR, [], {})
    from conftest import load_script
    scan_code_local = load_script("scan-code")
    rx_inv = scan_code_local.scan_dotnet(SVC, SAMPLE_DIR, [], {})

    all_methods = {r.method for r in ast_inv.rpc_methods} | {r.method for r in rx_inv.rpc_methods}
    assert "InternalMethod" not in all_methods, (
        "protected method leaked into rpc_methods — false positive"
    )


def test_two_workers_in_one_file(tree_sitter_required):
    """A file with two BackgroundService-derived classes must emit two Worker
    records (one per class), not one.
    """
    ast_inv = csharp_ast.scan_dotnet_ast(SVC, SAMPLE_DIR, [], {})
    from conftest import load_script
    scan_code_local = load_script("scan-code")
    rx_inv = scan_code_local.scan_dotnet(SVC, SAMPLE_DIR, [], {})

    multi_file = "Workers/MultiWorker.cs"
    ast_multi = [w for w in ast_inv.workers if w.file == multi_file]
    rx_multi = [w for w in rx_inv.workers if w.file == multi_file]

    assert len(ast_multi) == 2, (
        f"AST: expected 2 workers from {multi_file}, got {[w.name for w in ast_multi]}"
    )
    assert len(rx_multi) == 2, (
        f"regex: expected 2 workers from {multi_file}, got {[w.name for w in rx_multi]}"
    )
    # And both paths must agree on which classes they are
    assert {w.name for w in ast_multi} == {w.name for w in rx_multi}


def test_comment_only_worker_marker_ignored(tree_sitter_required):
    """A class that mentions BackgroundService only in a comment (not in its
    base-list) must NOT produce a Worker record in either path.
    """
    ast_inv = csharp_ast.scan_dotnet_ast(SVC, SAMPLE_DIR, [], {})
    from conftest import load_script
    scan_code_local = load_script("scan-code")
    rx_inv = scan_code_local.scan_dotnet(SVC, SAMPLE_DIR, [], {})

    worker_names = {w.name for w in ast_inv.workers} | {w.name for w in rx_inv.workers}
    assert "FakeWorker" not in worker_names, (
        "FakeWorker (marker in comment only) leaked into workers — false positive"
    )
