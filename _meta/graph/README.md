# `_meta/graph/` — File-based knowledge graph (gitignored, derived)

> **Responsibility:** landing zone for the machine-generated graph. Everything here except this README + `.gitignore` is reproducible output — regenerate with `kb-graph build`, never hand-edit.

A flat-file projection of the KB's structured sources into a queryable graph —
**no SQL, no daemon**. Queries load the JSONL into memory for one CLI invocation
and exit.

| File | Content |
|------|---------|
| `nodes.jsonl` | one node per line: `{id, type, name, service?, file?, attrs{}}` |
| `edges.jsonl` | one edge per line: `{src, dst, type, confidence, evidence?}` |
| `graph.meta.yml` | provenance + freshness: build time, `kb_commit`, `manifest_sha256`, counts |

## Sources (source of truth — NOT this folder)

1. `_meta/manifest.yml` — always. services / bounded_contexts / features
   (ownership + `requirement_ids` traceability + declared endpoints/permissions +
   cross-service deps) / adrs / runbooks / events.
2. Scanner inventory JSON (`kb-scan --json -o _meta/snapshots/latest.json`, the
   file the scan pipeline `agents/scan-and-update.sh` writes) — optional. Adds
   code-found endpoints (with `file`), rpc server/client (→ cross-service
   `CALLS`), workers, web routes. `kb-graph build` auto-resolves this path, and
   the scan pipeline rebuilds the graph as its last step.

## Scope & limits

- This is a **topology** graph (service / feature / requirement / endpoint / rpc /
  permission). It is **not** a function-level call graph — the scanner does not
  extract call edges, so `kb-graph trace` walks the architecture (ownership,
  traceability, gRPC), not "who calls function X".
- Cross-service `CALLS` resolved by matching a gRPC client method name to a
  server that exposes it are marked `confidence: heuristic`.

## Build & query

```bash
kb-graph build                          # rebuild from manifest (+ scan JSON if present)
kb-graph stats                          # counts by node/edge type
kb-graph search --label feature         # find nodes
kb-graph neighbors feature:ticket.comment
kb-graph trace requirement:REQ-0001 --direction in   # who implements this REQ
kb-graph impact --files TicketController.cs          # blast radius by file
kb-graph orphans                        # traceability gaps (for kb-auditor)
```

Query commands print a **freshness warning** to stderr when `_meta/manifest.yml`
changed since the last build (`manifest_sha256` mismatch).
