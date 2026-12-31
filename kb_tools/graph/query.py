"""In-memory query layer over the JSONL graph — no SQL, no daemon.

A :class:`Graph` loads ``nodes.jsonl`` / ``edges.jsonl`` into dicts and builds
forward/backward adjacency lists once per process. Everything a query needs
(search, neighbors, BFS trace, impact, orphans) is a dict lookup or a bounded
graph walk over that in-memory structure. The process is transient: load,
answer, exit.

Freshness: :func:`Graph.staleness` compares the current manifest hash against the
one recorded in ``graph.meta.yml`` at build time, so a caller can warn when the
graph no longer reflects the manifest.
"""

from __future__ import annotations

import hashlib
import json
from collections import defaultdict, deque
from dataclasses import dataclass
from pathlib import Path

try:
    import yaml
except ImportError:  # pragma: no cover
    import sys

    sys.stderr.write("PyYAML required: pip install pyyaml\n")
    raise

from ..roots import kb_root
from .model import Edge, Node


@dataclass
class Neighbor:
    edge: Edge
    node: Node
    direction: str  # "out" | "in"


class Graph:
    def __init__(self, nodes: dict[str, Node], edges: list[Edge], meta: dict) -> None:
        self.nodes = nodes
        self.edges = edges
        self.meta = meta
        self._out: dict[str, list[Edge]] = defaultdict(list)
        self._in: dict[str, list[Edge]] = defaultdict(list)
        for e in edges:
            self._out[e.src].append(e)
            self._in[e.dst].append(e)

    # ── loading ──
    @staticmethod
    def graph_dir(root: Path | None = None) -> Path:
        return (root or kb_root()) / "_meta" / "graph"

    @classmethod
    def load(cls, root: Path | None = None) -> "Graph":
        gdir = cls.graph_dir(root)
        nodes_file = gdir / "nodes.jsonl"
        edges_file = gdir / "edges.jsonl"
        if not nodes_file.exists():
            raise FileNotFoundError(
                f"graph not built: {nodes_file} missing — run `kb-graph build` first"
            )
        nodes: dict[str, Node] = {}
        for line in nodes_file.read_text(encoding="utf-8").splitlines():
            line = line.strip()
            if line:
                n = Node.from_dict(json.loads(line))
                nodes[n.id] = n
        edges: list[Edge] = []
        if edges_file.exists():
            for line in edges_file.read_text(encoding="utf-8").splitlines():
                line = line.strip()
                if line:
                    edges.append(Edge.from_dict(json.loads(line)))
        meta: dict = {}
        meta_file = gdir / "graph.meta.yml"
        if meta_file.exists():
            meta = yaml.safe_load(meta_file.read_text(encoding="utf-8")) or {}
        return cls(nodes, edges, meta)

    # ── freshness ──
    def staleness(self, root: Path | None = None) -> str | None:
        """Return a human message if the graph looks stale, else None."""
        root = root or kb_root()
        manifest = root / "_meta" / "manifest.yml"
        if not manifest.exists():
            return None
        current = hashlib.sha256(manifest.read_bytes()).hexdigest()
        recorded = self.meta.get("manifest_sha256")
        if recorded and current != recorded:
            return (
                "graph is STALE: _meta/manifest.yml changed since build "
                f"(built from {str(recorded)[:12]}…, now {current[:12]}…). "
                "Run `kb-graph build` to refresh."
            )
        return None

    # ── resolution ──
    def resolve(self, ref: str) -> list[Node]:
        """Resolve a node reference: exact id, else case-insensitive name match."""
        if ref in self.nodes:
            return [self.nodes[ref]]
        low = ref.lower()
        return sorted(
            (n for n in self.nodes.values() if n.name.lower() == low or n.id.lower() == low),
            key=lambda n: n.id,
        )

    # ── queries ──
    def search(
        self,
        *,
        label: str | None = None,
        name: str | None = None,
        file: str | None = None,
        service: str | None = None,
    ) -> list[Node]:
        name_l = name.lower() if name else None
        file_l = file.lower() if file else None
        out = []
        for n in self.nodes.values():
            if label and n.type != label:
                continue
            if name_l and name_l not in n.name.lower() and name_l not in n.id.lower():
                continue
            if file_l and (not n.file or file_l not in n.file.lower()):
                continue
            if service and n.service != service:
                continue
            out.append(n)
        return sorted(out, key=lambda n: n.id)

    def neighbors(
        self,
        node_id: str,
        *,
        direction: str = "both",
        edge_types: set[str] | None = None,
    ) -> list[Neighbor]:
        out: list[Neighbor] = []
        if direction in ("out", "both"):
            for e in self._out.get(node_id, []):
                if edge_types and e.type not in edge_types:
                    continue
                target = self.nodes.get(e.dst)
                if target:
                    out.append(Neighbor(e, target, "out"))
        if direction in ("in", "both"):
            for e in self._in.get(node_id, []):
                if edge_types and e.type not in edge_types:
                    continue
                source = self.nodes.get(e.src)
                if source:
                    out.append(Neighbor(e, source, "in"))
        return out

    def trace(
        self,
        src_id: str,
        *,
        dst_id: str | None = None,
        depth: int = 4,
        direction: str = "out",
        edge_types: set[str] | None = None,
        max_paths: int = 50,
    ) -> list[list[str]]:
        """BFS over the topology. Returns node-id paths from src.

        If ``dst_id`` is given, returns paths that reach it; otherwise returns the
        set of paths to every reachable node up to ``depth`` (one shortest path
        per node). Walks the *architecture* graph (ownership / traceability /
        cross-service), not function-level calls.
        """
        if src_id not in self.nodes:
            return []
        paths: list[list[str]] = []
        seen: set[str] = {src_id}
        queue: deque[list[str]] = deque([[src_id]])
        while queue and len(paths) < max_paths:
            path = queue.popleft()
            if len(path) - 1 >= depth:
                continue
            for nb in self.neighbors(path[-1], direction=direction, edge_types=edge_types):
                nid = nb.node.id
                if nid in path:  # no cycles within a single path
                    continue
                new_path = path + [nid]
                if dst_id is None:
                    if nid not in seen:
                        seen.add(nid)
                        paths.append(new_path)
                        queue.append(new_path)
                else:
                    if nid == dst_id:
                        paths.append(new_path)
                    else:
                        queue.append(new_path)
        return paths

    def impact(self, files: list[str]) -> dict[str, list[Node]]:
        """Given changed file paths, return matched nodes + their 1-hop neighbors.

        Matching is suffix/substring on the node ``file`` field (scanner-provided
        relative paths), so callers can pass repo-relative or bare filenames.
        """
        needles = [f.strip().lower() for f in files if f.strip()]
        matched = [
            n
            for n in self.nodes.values()
            if n.file and any(nd in n.file.lower() for nd in needles)
        ]
        matched.sort(key=lambda n: n.id)
        neighbor_ids: dict[str, Node] = {}
        for n in matched:
            for nb in self.neighbors(n.id, direction="both"):
                neighbor_ids.setdefault(nb.node.id, nb.node)
        neighbors = sorted(
            (n for nid, n in neighbor_ids.items() if nid not in {m.id for m in matched}),
            key=lambda n: n.id,
        )
        return {"matched": matched, "neighbors": neighbors}

    def orphans(self) -> dict[str, list[Node]]:
        """Traceability gaps useful for kb-auditor.

        - features_without_requirement: feature nodes with no IMPLEMENTS edge
        - requirements_without_feature: requirement nodes no feature IMPLEMENTS
        - endpoints_without_feature: endpoint nodes with no incoming EXPOSES
        - services_without_feature: service nodes owning no feature
        """
        from . import model as m

        feats = [n for n in self.nodes.values() if n.type == m.NODE_FEATURE]
        reqs = [n for n in self.nodes.values() if n.type == m.NODE_REQUIREMENT]
        eps = [n for n in self.nodes.values() if n.type == m.NODE_ENDPOINT]
        svcs = [n for n in self.nodes.values() if n.type == m.NODE_SERVICE]

        def has_out(nid: str, etype: str) -> bool:
            return any(e.type == etype for e in self._out.get(nid, []))

        def has_in(nid: str, etype: str) -> bool:
            return any(e.type == etype for e in self._in.get(nid, []))

        return {
            "features_without_requirement": sorted(
                (f for f in feats if not has_out(f.id, m.EDGE_IMPLEMENTS)), key=lambda n: n.id
            ),
            "requirements_without_feature": sorted(
                (r for r in reqs if not has_in(r.id, m.EDGE_IMPLEMENTS)), key=lambda n: n.id
            ),
            "endpoints_without_feature": sorted(
                (e for e in eps if not has_in(e.id, m.EDGE_EXPOSES)), key=lambda n: n.id
            ),
            "services_without_feature": sorted(
                (s for s in svcs if not has_in(s.id, m.EDGE_OWNED_BY)), key=lambda n: n.id
            ),
        }
