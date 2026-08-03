"""File-based knowledge graph over the KB's own structured sources.

This package projects the two structured sources the KB already maintains —
``_meta/manifest.yml`` (the machine-readable index) and, optionally, the scanner
inventory JSON (``kb-scan --json``) — into a **flat-file** graph:

    _meta/graph/nodes.jsonl     one node per line
    _meta/graph/edges.jsonl     one edge per line
    _meta/graph/graph.meta.yml  provenance + freshness (built-from commit + hash)

The graph is a **derived artifact** (like the OKF bundle from ``export-okf.py``):
the manifest + scan JSON stay the source of truth, the graph is rebuilt from them
and is gitignored. There is **no SQL and no daemon** — a query loads the JSONL
into memory for the duration of one CLI invocation, answers, and exits.

Scope (deliberate): this is a *topology* graph — service / feature / requirement /
endpoint / permission / rpc nodes and the edges the KB already knows about
(ownership, traceability, cross-service gRPC). It is **not** a function-level call
graph; the scanner does not extract call edges, so ``trace`` here walks the
architecture topology, not "who calls function X". See ``build.py`` for the exact
node/edge derivation.
"""

from __future__ import annotations

__all__ = ["model", "build", "query"]
