"""Unit tests for the file-based knowledge graph (kb_tools.graph).

Hermetic: every test builds a graph from a synthetic manifest (+ optional scan
JSON) written into ``tmp_path`` and drives the library layer with an explicit
``root=`` — no dependency on the real KB tree, git, or install state.

Covers: manifest projection, the manifest↔scan endpoint merge (the Requirement→
Feature→Endpoint→file traceability bridge), the heuristic cross-service gRPC
CALLS edge, BFS trace, impact-by-file, orphan detection, freshness staleness,
and deterministic (byte-stable) output.
"""

from __future__ import annotations

import json
from pathlib import Path

import pytest
import yaml

from kb_tools.graph import build as gbuild
from kb_tools.graph import model as gmodel
from kb_tools.graph.query import Graph

MANIFEST = {
    "project": {"name": "test"},
    "services": [
        {"id": "ticket", "runtime": ".NET 8", "grpc_clients": [{"method": "SendMail"}]},
        {"id": "notification", "grpc_methods_exposed": ["SendMail"]},
    ],
    "bounded_contexts": [{"id": "ticket-lifecycle", "owner_service": "ticket"}],
    "features": [
        {
            "id": "ticket.comment",
            "owner_service": "ticket",
            "bounded_context": "ticket-lifecycle",
            "endpoints": ["POST /tickets/{id}/comments"],
            "permissions": ["Ticket.Comment.Create"],
            "requirement_ids": ["REQ-0001", "BR-001"],
            "cross_service_dependencies": ["notification"],
        },
        {"id": "ticket.orphan", "owner_service": "ticket"},  # no requirement_ids
    ],
    "adrs": [{"id": "ADR-0001", "title": "x", "related_services": ["ticket"]}],
    "runbooks": [{"id": "RB-001", "title": "y", "owner_service": "ticket"}],
}

SCAN = {
    "code_root": "/x",
    "services": {
        "ticket": {
            "id": "ticket",
            "language": "dotnet",
            "source_commit": "abc123",
            "endpoints": [
                {
                    "method": "post",
                    "path": "/tickets/{id}/comments",
                    "handler": "AddComment",
                    "file": "TicketController.cs",
                    "permission": "Ticket.Comment.Create",
                }
            ],
            "rpc_methods": [
                {"service": "N", "method": "SendMail", "direction": "client", "file": "C.cs"}
            ],
            "workers": [],
            "permissions": ["Ticket.Comment.Create"],
            "web_routes": [],
            "state_modules": [],
            "notes": [],
        },
        "notification": {
            "id": "notification",
            "language": "dotnet",
            "source_commit": "def456",
            "endpoints": [],
            "rpc_methods": [
                {"service": "N", "method": "SendMail", "direction": "server", "file": "S.cs"}
            ],
            "workers": [],
            "permissions": [],
            "web_routes": [],
            "state_modules": [],
            "notes": [],
        },
    },
}


def _make_root(tmp_path: Path, manifest: dict, scan: dict | None = None) -> tuple[Path, Path | None]:
    (tmp_path / "_meta").mkdir(parents=True, exist_ok=True)
    (tmp_path / "_meta" / "manifest.yml").write_text(yaml.safe_dump(manifest), encoding="utf-8")
    scan_path = None
    if scan is not None:
        scan_path = tmp_path / "scan.json"
        scan_path.write_text(json.dumps(scan), encoding="utf-8")
    return tmp_path, scan_path


def _build(tmp_path: Path, manifest: dict, scan: dict | None = None) -> Graph:
    root, scan_path = _make_root(tmp_path, manifest, scan)
    gbuild.build_and_write(root=root, scan_path=scan_path)
    return Graph.load(root=root)


# ── manifest projection ──
def test_feature_ownership_and_traceability(tmp_path):
    g = _build(tmp_path, MANIFEST)
    nbs = {(n.edge.type, n.node.id) for n in g.neighbors("feature:ticket.comment", direction="out")}
    assert ("OWNED_BY", "service:ticket") in nbs
    assert ("IMPLEMENTS", "requirement:REQ-0001") in nbs
    assert ("IMPLEMENTS", "requirement:BR-001") in nbs
    assert ("IN_CONTEXT", "bounded_context:ticket-lifecycle") in nbs
    assert ("REQUIRES_PERM", "permission:Ticket.Comment.Create") in nbs
    assert ("CROSS_SERVICE_DEP", "service:notification") in nbs


def test_adr_and_runbook_edges(tmp_path):
    g = _build(tmp_path, MANIFEST)
    assert any(
        e.type == "AFFECTS" and e.dst == "service:ticket"
        for e in g.edges
        if e.src == "adr:ADR-0001"
    )
    assert any(
        e.type == "FOR" and e.dst == "service:ticket" for e in g.edges if e.src == "runbook:RB-001"
    )


def test_manifest_grpc_client_resolves_to_exposer(tmp_path):
    """ticket declares a SendMail client; notification exposes it → heuristic CALLS."""
    g = _build(tmp_path, MANIFEST)
    calls = [e for e in g.edges if e.type == "CALLS" and e.src == "service:ticket"]
    assert len(calls) == 1
    assert calls[0].dst == "service:notification"
    assert calls[0].confidence == gmodel.CONF_HEURISTIC


# ── manifest ↔ scan merge ──
def test_endpoint_merges_manifest_and_scan(tmp_path):
    """The declared endpoint (feature EXPOSES) and the scanned one (service DEFINES,
    with file + SECURED_BY) collapse onto ONE node — the traceability bridge."""
    g = _build(tmp_path, MANIFEST, SCAN)
    eid = "endpoint:ticket:POST /tickets/{id}/comments"
    node = g.nodes[eid]
    assert node.file == "TicketController.cs"
    incoming = {(n.edge.type, n.node.id) for n in g.neighbors(eid, direction="in")}
    assert ("EXPOSES", "feature:ticket.comment") in incoming  # from manifest
    assert ("DEFINES", "service:ticket") in incoming  # from scan
    outgoing = {(n.edge.type, n.node.id) for n in g.neighbors(eid, direction="out")}
    assert ("SECURED_BY", "permission:Ticket.Comment.Create") in outgoing


def test_builds_from_manifest_only_when_scan_absent(tmp_path):
    g = _build(tmp_path, MANIFEST, scan=None)
    assert "feature:ticket.comment" in g.nodes
    # No scan → no DEFINES edges (those come only from scanned code).
    assert not any(e.type == "DEFINES" for e in g.edges)


def test_scan_auto_resolves_from_pipeline_snapshot(tmp_path):
    """`kb-graph build` with no explicit --scan auto-picks up the file the scan
    pipeline writes (_meta/snapshots/latest.json), so the code surface (DEFINES +
    endpoint file) is wired in without the caller naming the path."""
    (tmp_path / "_meta").mkdir(parents=True, exist_ok=True)
    (tmp_path / "_meta" / "manifest.yml").write_text(yaml.safe_dump(MANIFEST), encoding="utf-8")
    snap = tmp_path / "_meta" / "snapshots" / "latest.json"
    snap.parent.mkdir(parents=True, exist_ok=True)
    snap.write_text(json.dumps(SCAN), encoding="utf-8")

    # No scan_path passed → resolve_scan_path must find the snapshot.
    meta = gbuild.build_and_write(root=tmp_path)
    assert meta["scan_source"] == "_meta/snapshots/latest.json"

    g = Graph.load(root=tmp_path)
    assert any(e.type == "DEFINES" for e in g.edges)
    assert g.nodes["endpoint:ticket:POST /tickets/{id}/comments"].file == "TicketController.cs"


# ── queries ──
def test_trace_reaches_requirement_backwards(tmp_path):
    g = _build(tmp_path, MANIFEST)
    paths = g.trace("requirement:REQ-0001", direction="in", depth=2)
    assert ["requirement:REQ-0001", "feature:ticket.comment"] in paths


def test_trace_to_target(tmp_path):
    g = _build(tmp_path, MANIFEST)
    paths = g.trace("feature:ticket.comment", dst_id="service:ticket", depth=2)
    assert any(p[-1] == "service:ticket" for p in paths)


def test_impact_by_file(tmp_path):
    g = _build(tmp_path, MANIFEST, SCAN)
    res = g.impact(["TicketController.cs"])
    assert [n.id for n in res["matched"]] == ["endpoint:ticket:POST /tickets/{id}/comments"]
    neighbor_ids = {n.id for n in res["neighbors"]}
    assert "feature:ticket.comment" in neighbor_ids
    assert "service:ticket" in neighbor_ids


def test_orphans_flags_feature_without_requirement(tmp_path):
    g = _build(tmp_path, MANIFEST)
    orphans = g.orphans()
    ids = {n.id for n in orphans["features_without_requirement"]}
    assert ids == {"feature:ticket.orphan"}


def test_search_by_label_and_service(tmp_path):
    g = _build(tmp_path, MANIFEST, SCAN)
    eps = g.search(label="endpoint", service="ticket")
    assert [n.id for n in eps] == ["endpoint:ticket:POST /tickets/{id}/comments"]


# ── freshness + determinism ──
def test_staleness_detects_manifest_change(tmp_path):
    root, _ = _make_root(tmp_path, MANIFEST)
    gbuild.build_and_write(root=root)
    g = Graph.load(root=root)
    assert g.staleness(root=root) is None
    # Mutate the manifest after build → hash mismatch → stale.
    changed = dict(MANIFEST)
    changed["last_updated"] = "2099-01-01"
    (root / "_meta" / "manifest.yml").write_text(yaml.safe_dump(changed), encoding="utf-8")
    msg = g.staleness(root=root)
    assert msg is not None and "STALE" in msg


def test_build_is_deterministic(tmp_path):
    root, _ = _make_root(tmp_path, MANIFEST)
    gbuild.build_and_write(root=root)
    first = (root / "_meta" / "graph" / "nodes.jsonl").read_bytes()
    edges_first = (root / "_meta" / "graph" / "edges.jsonl").read_bytes()
    gbuild.build_and_write(root=root)
    assert (root / "_meta" / "graph" / "nodes.jsonl").read_bytes() == first
    assert (root / "_meta" / "graph" / "edges.jsonl").read_bytes() == edges_first


def test_load_missing_graph_raises(tmp_path):
    (tmp_path / "_meta").mkdir(parents=True)
    (tmp_path / "_meta" / "manifest.yml").write_text("{}", encoding="utf-8")
    with pytest.raises(FileNotFoundError):
        Graph.load(root=tmp_path)
