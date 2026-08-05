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
updated: '2026-08-03'
---
# API Catalog — ContentWrite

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
- **Single service:** this codebase registers one deployable unit, `web` (Next.js 16 App Router monolith, `route_prefix: /api` — `_meta/manifest.yml` services[0], lines 33-42). Every row in §2 belongs to `web`; the `Service` column is kept for forward-compatibility if a second service is ever onboarded.
- **Feature / bounded-context view:** §2 is the raw scanner output (method + path + file only, no business grouping). §2.1 maps the same 36 endpoints onto the 11 features and 5 bounded contexts registered in `_meta/manifest.yml#features` / `#bounded_contexts` — use it when the question is "which feature owns this route" rather than "does this route exist".

## 2. HTTP endpoints

<!-- BEGIN: scan-catalog-http -->

| Service | Method | Path | Handler | Permission | File |
|---------|--------|------|---------|------------|------|
| `web` | `GET` | `/editorial-memory` | `GET` | `—` | `src/app/api/editorial-memory/route.ts` |
| `web` | `GET` | `/series` | `GET` | `—` | `src/app/api/series/route.ts` |
| `web` | `POST` | `/series` | `POST` | `—` | `src/app/api/series/route.ts` |
| `web` | `GET` | `/digests` | `GET` | `—` | `src/app/api/digests/route.ts` |
| `web` | `POST` | `/digests` | `POST` | `—` | `src/app/api/digests/route.ts` |
| `web` | `GET` | `/articles` | `GET` | `—` | `src/app/api/articles/route.ts` |
| `web` | `POST` | `/articles` | `POST` | `—` | `src/app/api/articles/route.ts` |
| `web` | `GET` | `/users` | `GET` | `—` | `src/app/api/users/route.ts` |
| `web` | `POST` | `/users` | `POST` | `—` | `src/app/api/users/route.ts` |
| `web` | `POST` | `/auth/logout` | `POST` | `—` | `src/app/api/auth/logout/route.ts` |
| `web` | `POST` | `/auth/login` | `POST` | `—` | `src/app/api/auth/login/route.ts` |
| `web` | `GET` | `/auth/me` | `GET` | `—` | `src/app/api/auth/me/route.ts` |
| `web` | `PATCH` | `/users/:id` | `PATCH` | `—` | `src/app/api/users/[id]/route.ts` |
| `web` | `DELETE` | `/users/:id` | `DELETE` | `—` | `src/app/api/users/[id]/route.ts` |
| `web` | `GET` | `/articles/:id` | `GET` | `—` | `src/app/api/articles/[id]/route.ts` |
| `web` | `PATCH` | `/articles/:id` | `PATCH` | `—` | `src/app/api/articles/[id]/route.ts` |
| `web` | `DELETE` | `/articles/:id` | `DELETE` | `—` | `src/app/api/articles/[id]/route.ts` |
| `web` | `GET` | `/articles/:id/workflow` | `GET` | `—` | `src/app/api/articles/[id]/workflow/route.ts` |
| `web` | `POST` | `/articles/:id/actions` | `POST` | `—` | `src/app/api/articles/[id]/actions/route.ts` |
| `web` | `POST` | `/articles/:id/hero` | `POST` | `—` | `src/app/api/articles/[id]/hero/route.ts` |
| `web` | `GET` | `/digests/:id` | `GET` | `—` | `src/app/api/digests/[id]/route.ts` |
| `web` | `PATCH` | `/digests/:id` | `PATCH` | `—` | `src/app/api/digests/[id]/route.ts` |
| `web` | `DELETE` | `/digests/:id` | `DELETE` | `—` | `src/app/api/digests/[id]/route.ts` |
| `web` | `GET` | `/health/tavily` | `GET` | `—` | `src/app/api/health/tavily/route.ts` |
| `web` | `GET` | `/health/integrations` | `GET` | `—` | `src/app/api/health/integrations/route.ts` |
| `web` | `GET` | `/cron/auto-write` | `GET` | `—` | `src/app/api/cron/auto-write/route.ts` |
| `web` | `POST` | `/cron/auto-write` | `POST` | `—` | `src/app/api/cron/auto-write/route.ts` |
| `web` | `GET` | `/series/:id` | `GET` | `—` | `src/app/api/series/[id]/route.ts` |
| `web` | `PATCH` | `/series/:id` | `PATCH` | `—` | `src/app/api/series/[id]/route.ts` |
| `web` | `DELETE` | `/series/:id` | `DELETE` | `—` | `src/app/api/series/[id]/route.ts` |
| `web` | `GET` | `/settings/auto-write` | `GET` | `—` | `src/app/api/settings/auto-write/route.ts` |
| `web` | `PUT` | `/settings/auto-write` | `PUT` | `—` | `src/app/api/settings/auto-write/route.ts` |
| `web` | `GET` | `/settings/article-shapes` | `GET` | `—` | `src/app/api/settings/article-shapes/route.ts` |
| `web` | `PUT` | `/settings/article-shapes` | `PUT` | `—` | `src/app/api/settings/article-shapes/route.ts` |
| `web` | `POST` | `/settings/suggest-seeds` | `POST` | `—` | `src/app/api/settings/suggest-seeds/route.ts` |
| `web` | `GET` | `/settings/tfes-docs` | `GET` | `—` | `src/app/api/settings/tfes-docs/route.ts` |
| `web` | `PUT` | `/settings/tfes-docs` | `PUT` | `—` | `src/app/api/settings/tfes-docs/route.ts` |
| `web` | `POST` | `/auto-write/run` | `POST` | `—` | `src/app/api/auto-write/run/route.ts` |
| `web` | `POST` | `/auto-write/tick` | `POST` | `—` | `src/app/api/auto-write/tick/route.ts` |

<!-- END: scan-catalog-http -->

### 2.1 Grouped by feature and bounded context

> Free-form index, not scanner output — complements the raw table above with the business grouping recorded in `_meta/manifest.yml` (11 `features`, 5 `bounded_contexts`, all `owner_service: web`). Endpoint counts cross-check against §2: 12 + 10 + 3 + 9 + 2 = 36.

**`editorial-content`** (owner `web`; aggregates `Article`, `AutoWriteConfig`, `KnowledgeRecord` — `_meta/manifest.yml:48-57`) — 12 endpoints across 5 features:

| Feature id | Endpoints | Role / access (per manifest) | Doc |
|---|---|---|---|
| `content.articles-crud` | `GET /articles`, `POST /articles`, `GET /articles/:id`, `PATCH /articles/:id`, `DELETE /articles/:id` | user (`requireUser`) — `_meta/manifest.yml:95` | `docs/features/content-articles-crud.md` |
| `content.articles-workflow` | `POST /articles/:id/actions` | user (`requireUser`) — `_meta/manifest.yml:112` | `docs/features/content-articles-workflow.md` |
| `content.articles-hero-image` | `POST /articles/:id/hero` | user (`requireUser`) — `_meta/manifest.yml:124` | `docs/features/content-articles-hero-image.md` |
| `content.auto-write` | `POST /auto-write/run`, `POST /auto-write/tick`, `GET /cron/auto-write`, `POST /cron/auto-write` | `run`/`tick`: admin (`requireAdmin`); `cron/auto-write`: `CRON_SECRET` bearer header (Vercel Cron trigger, not `requireUser`/`requireAdmin`) — `_meta/manifest.yml:149-152` | `docs/features/content-auto-write.md` |
| `content.editorial-memory` | `GET /editorial-memory` | user (`requireUser`); admin sees all users' metrics, user sees only their own — `_meta/manifest.yml:246-249` | `docs/features/content-editorial-memory.md` |

**`distribution`** (owner `web`; aggregates `Series`, `Digest` — `_meta/manifest.yml:59-65`) — 10 endpoints across 2 features:

| Feature id | Endpoints | Role / access (per manifest) | Doc |
|---|---|---|---|
| `content.series` | `GET /series`, `POST /series`, `GET /series/:id`, `PATCH /series/:id`, `DELETE /series/:id` | user (`requireUser`) — `_meta/manifest.yml:182` | `docs/features/content-series.md` |
| `content.digests` | `GET /digests`, `POST /digests`, `GET /digests/:id`, `PATCH /digests/:id`, `DELETE /digests/:id` | user (`requireUser`) — `_meta/manifest.yml:167` | `docs/features/content-digests.md` |

**`identity`** (owner `web`; aggregate `User` — `_meta/manifest.yml:66-71`) — 3 endpoints across 1 feature:

| Feature id | Endpoints | Role / access (per manifest) | Doc |
|---|---|---|---|
| `auth.session` | `POST /auth/login`, `POST /auth/logout`, `GET /auth/me` | self-service, no role required — `_meta/manifest.yml:135-136` | `docs/features/auth-session.md` |

**`administration`** (owner `web`; aggregates `User`, `AutoWriteConfig`, `TfesDocument` — `_meta/manifest.yml:72-80`) — 9 endpoints across 2 features:

| Feature id | Endpoints | Role / access (per manifest) | Doc |
|---|---|---|---|
| `admin.users` | `GET /users`, `POST /users`, `PATCH /users/:id`, `DELETE /users/:id` | admin (`requireAdmin`) for all — `_meta/manifest.yml:197` | `docs/features/admin-users.md` |
| `admin.settings` | `GET /settings/auto-write`, `PUT /settings/auto-write`, `GET /settings/tfes-docs`, `PUT /settings/tfes-docs`, `POST /settings/suggest-seeds` | admin (`requireAdmin`), except `GET /settings/auto-write` = user (`requireUser`) — `_meta/manifest.yml:213-218` | `docs/features/admin-settings.md` |

**`operations`** (owner `web`; no aggregates — `_meta/manifest.yml:81-85`) — 2 endpoints across 1 feature:

| Feature id | Endpoints | Role / access (per manifest) | Doc |
|---|---|---|---|
| `ops.health` | `GET /health/integrations`, `GET /health/tavily` | no role required — dashboard/monitoring surface — `_meta/manifest.yml:233-234` | `docs/features/ops-health.md` |

## 3. gRPC methods

<!-- BEGIN: scan-catalog-grpc -->

_no rpc methods scanned_

<!-- END: scan-catalog-grpc -->

> **Note (free-form):** `web` currently exposes no gRPC surface — `_meta/manifest.yml` services[0] records `grpc_role: none`, `grpc_methods_exposed: []`, `grpc_clients: []` (lines 40-42). Nothing to reconcile against §7 either.

## 4. Async events

<!-- BEGIN: scan-catalog-events -->

_no events declared in manifest_

<!-- END: scan-catalog-events -->

> **Note (free-form):** `web` currently declares no async event/topic surface — `_meta/manifest.yml` §10 `events: []` (line 319). No producer/consumer wiring to document in `14-events.md` yet.

## 5. Versioning

> Free-form section, rewritten for this codebase (not the generic multi-service template): all 36 routes in §2 are confirmed flat under `/api/*`, no `v1`/`v2` (or any other version) directory exists under `src/app/api/` in the `web` source tree as of git HEAD `e486c531e0ef1ade0091891ada594920de23fd1e`.

| Surface | Strategy | Notes |
|---------|----------|-------|
| HTTP API (`web`, all 36 endpoints in §2) | **No version segment** — flat `/api/*` | Next.js App Router convention: each `src/app/api/<path>/route.ts` maps directly to `/api/<path>` (e.g. `src/app/api/articles/route.ts` → `/api/articles`). There is no `/v1/`, `/v2/`, or header-based version scheme anywhere in the tree. Convention is additive-only (see §8) — a breaking change would need a net-new path segment (e.g. `/api/articles-v2`), which has not been needed to date. |
| gRPC | N/A | No proto surface exists — see note after §3 (`_meta/manifest.yml` `grpc_role: none`). |
| Async events | N/A | No event/topic surface exists — see note after §4 (`_meta/manifest.yml` `events: []`). |

## 6. Deprecation policy

> No endpoint in §2 is currently marked deprecated (as of HEAD `e486c531e0ef1ade0091891ada594920de23fd1e`). The steps below are the KB-template default process to follow **if/when** one of the 36 routes is deprecated — the numeric windows are proposed defaults pending explicit team sign-off, not something already exercised in this codebase.

1. Mark deprecated in the source (annotation / comment) **and** here.
2. Emit a deprecation warning header (`Sunset: <date>`) for ≥ 2 weeks before removal.
3. Notify consumers via the team channel — `06-integrations.md` currently lists no external consumers for `web` (see §7 below), so today this is internal-only.
4. Remove only after the last call has dropped to zero for ≥ 30 consecutive days. No metrics dashboard is wired up yet to verify this automatically — `11-observability.md` / `_meta/manifest.yml` §8 `observability.dashboards: []` — so this must be checked manually (e.g. deployment logs) until one exists.

Deprecated surfaces still appear in §2 / §3 / §4 with a `[DEPRECATED]` prefix until removed.

## 7. External-facing surfaces

> Anything callable from outside the platform (third parties, partner apps). Higher rigor: stable contracts, written SLA, public docs.

**None exist today.** All 36 endpoints in §2 are internal-only:

- `_meta/manifest.yml` §4 `external_dependencies: []` — no registered third-party consumer of `web`'s API.
- `grep -rn "requireAdmin\|requireUser" web/src/app/api` (source repo) shows session-based (`requireUser`/`requireAdmin`, JWT via `jose`) or self-service auth on every route group; the one exception, `POST /cron/auto-write` + `GET /cron/auto-write`, is gated by a `CRON_SECRET` bearer header checked against `process.env.CRON_SECRET` (`web/src/app/api/cron/auto-write/route.ts:5`) for the Vercel Cron scheduler — an internal platform trigger, not a third-party partner or webhook subscriber.
- No OpenAPI/Protobuf spec, webhook receiver, or partner-facing doc exists in the source tree.

If a partner-facing surface is added later, this section should gain a real row (audience, contract location, SLA) and the endpoint should be flagged in §2's owning feature doc under `docs/features/`.

External-facing surfaces also require:

- An OpenAPI / Protobuf spec checked into the source repo.
- A versioned changelog (separate from this KB's CHANGELOG.md).
- Auth method documented in `07-security-permissions.md §2`.

## 8. Conventions

- **Path style:** `03-conventions.md §3` (plural nouns, route prefixes).
- **Idempotency:** `POST` that may be retried must accept an `Idempotency-Key` header and dedupe for 24 hours (proposed default — `grep -rn "Idempotency" web/src` in the source repo returns no matches today, so no §2 `POST` route implements this yet; adopt when a retry-sensitive `POST` is added).
- **Pagination:** cursor-based (`?cursor=…&limit=…`), not offset. Cursors are opaque strings.
- **Error envelope:** `{ "code": "<machine>", "message": "<human>", "details": { ... } }`. Never invent ad-hoc shapes.

## 9. Pointers

- `_meta/manifest.yml#features` — the per-feature entries that source most rows.
- `_meta/manifest.yml#events` — the source for §4.
- `services/<id>.md` — service-local view (subset of this file's rows).
- `14-events.md` — event detail (schemas, retry, ordering).
- `07-security-permissions.md §7` — permission tree.
