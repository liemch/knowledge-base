---
type: api-catalog
title: API Catalog
description: 'Cross-service inventory of every callable surface: HTTP endpoints, gRPC
  methods, async events.'
tags:
- api
- endpoints
- grpc
- events
audience: integrators, API reviewers
updated: '2026-06-21'
---
# API Catalog — {{PROJECT_NAME}}

> Cross-service inventory of every callable surface: HTTP endpoints, gRPC methods, async events. One place an integrator can scan to see what the platform exposes.
>
> **Audience:** integrators (internal teams + external partners), API reviewers, agents resolving "does this endpoint already exist?".

<!-- ─────────────────────────────────────────────────────────────────
     HOW TO FILL THIS FILE
     §2 / §3 / §4 are partially auto-managed:
       - The "by service" tables are populated by gen-knowledge.py
         from _meta/snapshots/latest.json.
       - The "Versioning", "Deprecation", and "External-facing" sections
         are free-form and human-maintained.
     Don't hand-edit between <!-- BEGIN: scan-catalog-* --> markers.
     ───────────────────────────────────────────────────────────────── -->

## 1. How to use this catalog

- **"Does endpoint X already exist?"** — grep this file first. If yes, follow the link to the owning service.
- **"What's stable vs experimental?"** — see §5 Versioning.
- **"Who can call this?"** — every row links to a permission key. Cross-reference `07-security-permissions.md §7`.
- **Catalog rule:** a callable surface lands here when it's reachable from outside its owning service — internal helpers stay in the service doc only.

## 2. HTTP endpoints

<!-- BEGIN: scan-catalog-http -->

> Auto-populated by `_meta/scripts/gen-knowledge.py` from the latest scan snapshot. Do not edit between the BEGIN/END markers.

| Service | Method | Path | Handler | Permission | File |
|---------|--------|------|---------|------------|------|
| _no scan run yet — run `_meta/scripts/scan-code.py` then `gen-knowledge.py`_ |

<!-- END: scan-catalog-http -->

## 3. gRPC methods

<!-- BEGIN: scan-catalog-grpc -->

| Server service | Method | Direction | Clients | File |
|----------------|--------|-----------|---------|------|
| _no scan run yet_ |

<!-- END: scan-catalog-grpc -->

## 4. Async events

<!-- BEGIN: scan-catalog-events -->

> Subset of `14-events.md`. Populated by `gen-knowledge.py` from `_meta/manifest.yml#events`.

| Event id | Kind | Producer | Consumers | Transport |
|----------|------|----------|-----------|-----------|
| _no events declared in manifest_ |

<!-- END: scan-catalog-events -->

## 5. Versioning

| Surface | Strategy | Notes |
|---------|----------|-------|
| Public HTTP API | URL versioned (`/v1/`, `/v2/`) | `v(N+1)` runs in parallel with `vN` for ≥ `{{N}}` months. |
| Internal HTTP | Additive only — no version segment | Producer deploys after consumer when changes are non-additive. |
| gRPC | Proto package version (`v1`, `v2`) | Never reuse field numbers. Reserved on removal. |
| Async events | Schema registry + `event_version` field | Subscribers must tolerate unknown fields. |

## 6. Deprecation policy

1. Mark deprecated in the source (annotation / comment) **and** here.
2. Emit a deprecation warning header (`Sunset: <date>`) for ≥ `{{N}}` weeks.
3. Notify consumers via the channel in `06-integrations.md` (for external) and the team channel (for internal).
4. Remove only after the last call has dropped to zero for `{{N}}` consecutive days in the [latency dashboard]({{METRICS_DASHBOARD_URL}}).

Deprecated surfaces still appear in §2 / §3 / §4 with a `[DEPRECATED]` prefix until removed.

## 7. External-facing surfaces

> Anything callable from outside the platform (third parties, partner apps). Higher rigor: stable contracts, written SLA, public docs.

| Surface | Audience | Contract location | SLA |
|---------|----------|-------------------|-----|
| `{{PUBLIC_API_BASE}}/v1/*` | `{{PARTNER_CLASS}}` | `{{OPENAPI_LOCATION}}` | `{{SLA_DOC}}` |
| `{{WEBHOOK_BASE}}` | `{{WEBHOOK_SUBSCRIBERS}}` | `{{SCHEMA_DOC}}` | best-effort, retry policy in `06-integrations.md` |

External-facing surfaces also require:

- An OpenAPI / Protobuf spec checked into the source repo.
- A versioned changelog (separate from this KB's CHANGELOG.md).
- Auth method documented in `07-security-permissions.md §2`.

## 8. Conventions

- **Path style:** `03-conventions.md §3` (plural nouns, route prefixes).
- **Idempotency:** `POST` that may be retried must accept an `Idempotency-Key` header and dedupe for `{{N}}` hours.
- **Pagination:** cursor-based (`?cursor=…&limit=…`), not offset. Cursors are opaque strings.
- **Error envelope:** `{ "code": "<machine>", "message": "<human>", "details": { ... } }`. Never invent ad-hoc shapes.

## 9. Pointers

- `_meta/manifest.yml#features` — the per-feature entries that source most rows.
- `_meta/manifest.yml#events` — the source for §4.
- `services/<id>.md` — service-local view (subset of this file's rows).
- `14-events.md` — event detail (schemas, retry, ordering).
- `07-security-permissions.md §7` — permission tree.
