"""Build the file-based graph from the KB's structured sources.

Sources (in priority order):

1. ``_meta/manifest.yml`` — always. Gives services, bounded_contexts, features
   (ownership + traceability + declared endpoints/permissions/cross-service deps),
   adrs, runbooks. This is the backbone; the graph builds from it even with no
   scan JSON present.
2. scanner inventory JSON (``kb-scan --json -o _meta/snapshots/latest.json``,
   the file the scan pipeline writes) — optional. Adds the *code-found* surface:
   endpoints with ``file``/``handler``/``permission``, rpc methods
   (server/client → cross-service ``CALLS``), workers, web routes.

Everything is de-duplicated by id/key and written deterministically (sorted), so
rebuilding from unchanged sources produces byte-identical JSONL.

This module never touches source code and never edits the manifest — it only
reads and projects. See ``model.py`` for the node/edge vocabulary.
"""

from __future__ import annotations

import hashlib
import json
from collections import defaultdict
from datetime import datetime, timezone
from pathlib import Path

try:
    import yaml
except ImportError:  # pragma: no cover
    import sys

    sys.stderr.write("PyYAML required: pip install pyyaml\n")
    raise

from ..fsutil import git_head
from ..roots import kb_root
from . import model as m

BUILDER_VERSION = "0.1.0"

# Default locations a scanner snapshot may live, tried in order when the caller
# does not pass an explicit --scan path. The scan pipeline
# (``agents/scan-and-update.sh``) writes ``_meta/snapshots/latest.json`` — that
# is the primary candidate, so a bare ``kb-graph build`` after a scan run auto-
# picks up the code surface. The others are kept for callers that write
# elsewhere. A missing file is fine (the graph then builds from the manifest
# alone).
DEFAULT_SCAN_CANDIDATES = (
    "_meta/snapshots/latest.json",
    "_meta/state/scan.json",
    "_meta/snapshots/scan.json",
)


class GraphBuild:
    """Accumulator for nodes (by id) and edges (de-duped by key)."""

    def __init__(self) -> None:
        self.nodes: dict[str, m.Node] = {}
        self._edges: dict[tuple[str, str, str], m.Edge] = {}

    def add_node(self, node: m.Node) -> m.Node:
        existing = self.nodes.get(node.id)
        if existing is None:
            self.nodes[node.id] = node
            return node
        # Merge: keep first-seen identity, enrich empty fields from the newcomer.
        if existing.file is None and node.file is not None:
            existing.file = node.file
        if existing.service is None and node.service is not None:
            existing.service = node.service
        for k, v in node.attrs.items():
            existing.attrs.setdefault(k, v)
        return existing

    def add_edge(self, edge: m.Edge) -> None:
        key = edge.key()
        existing = self._edges.get(key)
        if existing is None:
            self._edges[key] = edge
            return
        # A declared (certain) edge wins over a heuristic duplicate.
        if existing.confidence == m.CONF_HEURISTIC and edge.confidence == m.CONF_CERTAIN:
            self._edges[key] = edge

    @property
    def edges(self) -> list[m.Edge]:
        return list(self._edges.values())


# ─────────────────────────────────────────────────────────────────────────────
# Source loading
# ─────────────────────────────────────────────────────────────────────────────
def load_manifest(root: Path) -> dict:
    path = root / "_meta" / "manifest.yml"
    data = yaml.safe_load(path.read_text(encoding="utf-8"))
    return data if isinstance(data, dict) else {}


def resolve_scan_path(root: Path, explicit: Path | None) -> Path | None:
    if explicit is not None:
        return explicit if explicit.exists() else None
    for cand in DEFAULT_SCAN_CANDIDATES:
        p = root / cand
        if p.exists():
            return p
    return None


def load_scan(path: Path | None) -> dict | None:
    if path is None:
        return None
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return None
    return data if isinstance(data, dict) else None


# ─────────────────────────────────────────────────────────────────────────────
# Manifest projection
# ─────────────────────────────────────────────────────────────────────────────
def _project_manifest(g: GraphBuild, manifest: dict) -> None:
    # Track which method names each service EXPOSES so client edges can be
    # resolved to a concrete downstream service (heuristic CALLS).
    exposers: dict[str, set[str]] = defaultdict(set)

    for svc in manifest.get("services", []) or []:
        sid = svc.get("id")
        if not sid:
            continue
        g.add_node(
            m.Node(
                id=m.node_id(m.NODE_SERVICE, sid),
                type=m.NODE_SERVICE,
                name=sid,
                service=sid,
                attrs=_str_attrs(
                    {
                        "runtime": svc.get("runtime"),
                        "db_schema": svc.get("db_schema"),
                        "grpc_role": svc.get("grpc_role"),
                    }
                ),
            )
        )
        for method in svc.get("grpc_methods_exposed", []) or []:
            mname = _grpc_method_name(method)
            if not mname:
                continue
            exposers[mname].add(sid)
            rpc = m.Node(
                id=m.node_id(m.NODE_RPC, f"{sid}:{mname}"),
                type=m.NODE_RPC,
                name=mname,
                service=sid,
                attrs={"direction": "server"},
            )
            g.add_node(rpc)
            g.add_edge(m.Edge(m.node_id(m.NODE_SERVICE, sid), rpc.id, m.EDGE_EXPOSES_GRPC))

    # Second pass: gRPC clients (need the exposers map complete).
    for svc in manifest.get("services", []) or []:
        sid = svc.get("id")
        if not sid:
            continue
        for client in svc.get("grpc_clients", []) or []:
            mname = _grpc_method_name(client)
            target = _grpc_client_target(client)
            if not mname:
                continue
            rpc = m.Node(
                id=m.node_id(m.NODE_RPC, f"{sid}:{mname}"),
                type=m.NODE_RPC,
                name=mname,
                service=sid,
                attrs={"direction": "client"},
            )
            g.add_node(rpc)
            g.add_edge(m.Edge(m.node_id(m.NODE_SERVICE, sid), rpc.id, m.EDGE_GRPC_CLIENT_OF))
            _resolve_grpc_calls(g, sid, mname, target, exposers)

    for bc in manifest.get("bounded_contexts", []) or []:
        bid = bc.get("id")
        if not bid:
            continue
        g.add_node(
            m.Node(id=m.node_id(m.NODE_BOUNDED_CONTEXT, bid), type=m.NODE_BOUNDED_CONTEXT, name=bid)
        )
        owner = bc.get("owner_service")
        if owner:
            g.add_edge(
                m.Edge(
                    m.node_id(m.NODE_BOUNDED_CONTEXT, bid),
                    m.node_id(m.NODE_SERVICE, owner),
                    m.EDGE_OWNED_BY,
                )
            )

    for feat in manifest.get("features", []) or []:
        _project_feature(g, feat)

    for adr in manifest.get("adrs", []) or []:
        aid = adr.get("id")
        if not aid:
            continue
        g.add_node(
            m.Node(
                id=m.node_id(m.NODE_ADR, aid),
                type=m.NODE_ADR,
                name=adr.get("title", aid),
                file=adr.get("file"),
                attrs=_str_attrs({"status": adr.get("status")}),
            )
        )
        for svc in adr.get("related_services", []) or []:
            g.add_edge(
                m.Edge(m.node_id(m.NODE_ADR, aid), m.node_id(m.NODE_SERVICE, svc), m.EDGE_AFFECTS)
            )
        for fid in adr.get("related_features", []) or []:
            g.add_edge(
                m.Edge(m.node_id(m.NODE_ADR, aid), m.node_id(m.NODE_FEATURE, fid), m.EDGE_AFFECTS)
            )

    for rb in manifest.get("runbooks", []) or []:
        rid = rb.get("id")
        if not rid:
            continue
        g.add_node(
            m.Node(
                id=m.node_id(m.NODE_RUNBOOK, rid),
                type=m.NODE_RUNBOOK,
                name=rb.get("title", rid),
                file=rb.get("file"),
                attrs=_str_attrs({"severity": rb.get("severity")}),
            )
        )
        owner = rb.get("owner_service")
        if owner:
            g.add_edge(
                m.Edge(m.node_id(m.NODE_RUNBOOK, rid), m.node_id(m.NODE_SERVICE, owner), m.EDGE_FOR)
            )

    for ev in manifest.get("events", []) or []:
        eid = ev.get("id") or ev.get("topic") or ev.get("name")
        if not eid:
            continue
        g.add_node(m.Node(id=m.node_id(m.NODE_EVENT, eid), type=m.NODE_EVENT, name=eid))


def _project_feature(g: GraphBuild, feat: dict) -> None:
    fid = feat.get("id")
    if not fid:
        return
    owner = feat.get("owner_service")
    fnode = m.Node(
        id=m.node_id(m.NODE_FEATURE, fid),
        type=m.NODE_FEATURE,
        name=fid,
        service=owner,
        attrs=_str_attrs({"type": feat.get("type"), "description": feat.get("description")}),
    )
    g.add_node(fnode)

    if owner:
        g.add_edge(m.Edge(fnode.id, m.node_id(m.NODE_SERVICE, owner), m.EDGE_OWNED_BY))
    bc = feat.get("bounded_context")
    if bc:
        g.add_edge(m.Edge(fnode.id, m.node_id(m.NODE_BOUNDED_CONTEXT, bc), m.EDGE_IN_CONTEXT))

    for req in feat.get("requirement_ids", []) or []:
        g.add_node(m.Node(id=m.node_id(m.NODE_REQUIREMENT, req), type=m.NODE_REQUIREMENT, name=req))
        g.add_edge(m.Edge(fnode.id, m.node_id(m.NODE_REQUIREMENT, req), m.EDGE_IMPLEMENTS))

    for ep in feat.get("endpoints", []) or []:
        norm = m.normalize_endpoint(ep)
        ident = f"{owner}:{norm}" if owner else norm
        enode = m.Node(
            id=m.node_id(m.NODE_ENDPOINT, ident), type=m.NODE_ENDPOINT, name=norm, service=owner
        )
        g.add_node(enode)
        g.add_edge(m.Edge(fnode.id, enode.id, m.EDGE_EXPOSES))

    for perm in feat.get("permissions", []) or []:
        g.add_node(m.Node(id=m.node_id(m.NODE_PERMISSION, perm), type=m.NODE_PERMISSION, name=perm))
        g.add_edge(m.Edge(fnode.id, m.node_id(m.NODE_PERMISSION, perm), m.EDGE_REQUIRES_PERM))

    for dep in feat.get("cross_service_dependencies", []) or []:
        g.add_edge(m.Edge(fnode.id, m.node_id(m.NODE_SERVICE, dep), m.EDGE_CROSS_SERVICE_DEP))


# ─────────────────────────────────────────────────────────────────────────────
# Scan projection (optional)
# ─────────────────────────────────────────────────────────────────────────────
def _project_scan(g: GraphBuild, scan: dict) -> None:
    services = scan.get("services", {}) or {}
    exposers: dict[str, set[str]] = defaultdict(set)

    # First pass: collect server-side rpc so client edges resolve to a service.
    for sid, svc in services.items():
        for rpc in svc.get("rpc_methods", []) or []:
            if rpc.get("direction") == "server" and rpc.get("method"):
                exposers[rpc["method"]].add(sid)

    for sid, svc in services.items():
        snode = m.Node(
            id=m.node_id(m.NODE_SERVICE, sid),
            type=m.NODE_SERVICE,
            name=sid,
            service=sid,
            attrs=_str_attrs({"language": svc.get("language")}),
        )
        g.add_node(snode)

        for ep in svc.get("endpoints", []) or []:
            method = (ep.get("method") or "").upper()
            path = ep.get("path") or ""
            norm = m.normalize_endpoint(f"{method} {path}".strip())
            enode = m.Node(
                id=m.node_id(m.NODE_ENDPOINT, f"{sid}:{norm}"),
                type=m.NODE_ENDPOINT,
                name=norm,
                service=sid,
                file=ep.get("file"),
                attrs=_str_attrs({"handler": ep.get("handler")}),
            )
            g.add_node(enode)
            g.add_edge(m.Edge(snode.id, enode.id, m.EDGE_DEFINES))
            perm = ep.get("permission")
            if perm:
                g.add_node(
                    m.Node(id=m.node_id(m.NODE_PERMISSION, perm), type=m.NODE_PERMISSION, name=perm)
                )
                g.add_edge(m.Edge(enode.id, m.node_id(m.NODE_PERMISSION, perm), m.EDGE_SECURED_BY))

        for rpc in svc.get("rpc_methods", []) or []:
            method = rpc.get("method")
            if not method:
                continue
            direction = rpc.get("direction", "server")
            rnode = m.Node(
                id=m.node_id(m.NODE_RPC, f"{sid}:{method}"),
                type=m.NODE_RPC,
                name=method,
                service=sid,
                file=rpc.get("file"),
                attrs={"direction": direction},
            )
            g.add_node(rnode)
            etype = m.EDGE_EXPOSES_GRPC if direction == "server" else m.EDGE_GRPC_CLIENT_OF
            g.add_edge(m.Edge(snode.id, rnode.id, etype))
            if direction == "client":
                _resolve_grpc_calls(g, sid, method, None, exposers)

        for w in svc.get("workers", []) or []:
            name = w.get("name")
            if not name:
                continue
            wnode = m.Node(
                id=m.node_id(m.NODE_WORKER, f"{sid}:{name}"),
                type=m.NODE_WORKER,
                name=name,
                service=sid,
                file=w.get("file"),
                attrs=_str_attrs({"schedule": w.get("schedule")}),
            )
            g.add_node(wnode)
            g.add_edge(m.Edge(snode.id, wnode.id, m.EDGE_RUNS))

        for wr in svc.get("web_routes", []) or []:
            path = wr.get("path")
            if not path:
                continue
            rnode = m.Node(
                id=m.node_id(m.NODE_WEBROUTE, f"{sid}:{path}"),
                type=m.NODE_WEBROUTE,
                name=path,
                service=sid,
                file=wr.get("file"),
                attrs=_str_attrs({"component": wr.get("component")}),
            )
            g.add_node(rnode)
            g.add_edge(m.Edge(snode.id, rnode.id, m.EDGE_SERVES))

        for perm in svc.get("permissions", []) or []:
            g.add_node(
                m.Node(id=m.node_id(m.NODE_PERMISSION, perm), type=m.NODE_PERMISSION, name=perm)
            )


# ─────────────────────────────────────────────────────────────────────────────
# Helpers
# ─────────────────────────────────────────────────────────────────────────────
def _resolve_grpc_calls(
    g: GraphBuild, client: str, method: str, target: str | None, exposers: dict[str, set[str]]
) -> None:
    """Add heuristic service->service CALLS edges for a client rpc.

    If the manifest named the target service explicitly, trust it (certain);
    otherwise match the method name against the set of services that EXPOSE it
    (heuristic — name collision is possible).
    """
    if target:
        g.add_edge(
            m.Edge(
                m.node_id(m.NODE_SERVICE, client),
                m.node_id(m.NODE_SERVICE, target),
                m.EDGE_CALLS,
                confidence=m.CONF_CERTAIN,
                evidence=f"grpc:{method}",
            )
        )
        return
    for srv in sorted(exposers.get(method, set())):
        if srv == client:
            continue
        g.add_edge(
            m.Edge(
                m.node_id(m.NODE_SERVICE, client),
                m.node_id(m.NODE_SERVICE, srv),
                m.EDGE_CALLS,
                confidence=m.CONF_HEURISTIC,
                evidence=f"grpc:{method}",
            )
        )


def _grpc_method_name(entry: object) -> str | None:
    if isinstance(entry, str):
        return entry.strip() or None
    if isinstance(entry, dict):
        val = entry.get("method") or entry.get("name")
        return str(val).strip() if val else None
    return None


def _grpc_client_target(entry: object) -> str | None:
    if isinstance(entry, dict):
        val = entry.get("service") or entry.get("target")
        return str(val).strip() if val else None
    return None


def _str_attrs(d: dict) -> dict[str, str]:
    """Keep only non-empty values, stringified — attrs is a flat str->str map."""
    return {k: str(v) for k, v in d.items() if v not in (None, "", [])}


# ─────────────────────────────────────────────────────────────────────────────
# Public API
# ─────────────────────────────────────────────────────────────────────────────
def build(manifest: dict, scan: dict | None) -> GraphBuild:
    g = GraphBuild()
    _project_manifest(g, manifest)
    if scan is not None:
        _project_scan(g, scan)
    return g


def _sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def write_graph(
    out_dir: Path,
    g: GraphBuild,
    *,
    root: Path,
    scan_path: Path | None,
    scan: dict | None,
) -> dict:
    """Write nodes.jsonl, edges.jsonl, graph.meta.yml. Returns the meta dict."""
    out_dir.mkdir(parents=True, exist_ok=True)

    nodes = sorted(g.nodes.values(), key=lambda n: n.id)
    edges = sorted(g.edges, key=lambda e: e.key())

    (out_dir / "nodes.jsonl").write_text(
        "".join(json.dumps(n.to_dict(), ensure_ascii=False, sort_keys=True) + "\n" for n in nodes),
        encoding="utf-8",
    )
    (out_dir / "edges.jsonl").write_text(
        "".join(json.dumps(e.to_dict(), ensure_ascii=False, sort_keys=True) + "\n" for e in edges),
        encoding="utf-8",
    )

    node_types: dict[str, int] = defaultdict(int)
    for n in nodes:
        node_types[n.type] += 1
    edge_types: dict[str, int] = defaultdict(int)
    for e in edges:
        edge_types[e.type] += 1

    manifest_path = root / "_meta" / "manifest.yml"
    meta = {
        "builder_version": BUILDER_VERSION,
        "built_at": datetime.now(timezone.utc).isoformat(),
        "kb_commit": git_head(root),
        "manifest_sha256": _sha256(manifest_path),
        "scan_source": _rel_or_abs(scan_path, root),
        "scan_code_commit": _scan_commit(scan),
        "node_count": len(nodes),
        "edge_count": len(edges),
        "node_types": dict(sorted(node_types.items())),
        "edge_types": dict(sorted(edge_types.items())),
    }
    (out_dir / "graph.meta.yml").write_text(
        yaml.safe_dump(meta, sort_keys=False, allow_unicode=True), encoding="utf-8"
    )
    return meta


def _rel_or_abs(path: Path | None, root: Path) -> str | None:
    """Path relative to the KB root when inside it, else the absolute string."""
    if path is None:
        return None
    try:
        return path.relative_to(root).as_posix()
    except ValueError:
        return str(path)


def _scan_commit(scan: dict | None) -> str | None:
    """Best-effort: the first service's source_commit, as a coarse scan freshness tag."""
    if not scan:
        return None
    for svc in (scan.get("services") or {}).values():
        commit = svc.get("source_commit")
        if commit and commit != "unknown":
            return str(commit)
    return None


def build_and_write(root: Path | None = None, scan_path: Path | None = None) -> dict:
    """Top-level entry: load sources, build, write to ``_meta/graph/``. Returns meta."""
    root = root or kb_root()
    manifest = load_manifest(root)
    resolved_scan = resolve_scan_path(root, scan_path)
    scan = load_scan(resolved_scan)
    g = build(manifest, scan)
    out_dir = root / "_meta" / "graph"
    return write_graph(out_dir, g, root=root, scan_path=resolved_scan, scan=scan)
