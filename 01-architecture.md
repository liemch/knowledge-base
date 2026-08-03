---
type: architecture
title: Architecture
description: 'System view of the platform: services, their boundaries, how they talk,
  where data lives.'
tags:
- architecture
- services
- boundaries
- data-flow
audience: engineers, integrators
updated: '2026-08-03'
---
# Architecture — ContentWrite (ContentTechhub)

> System view of the platform: services, their boundaries, how they talk, where data lives.
>
> **Audience:** New engineers, integrators, anyone trying to understand the shape of the system before reading code.

<!-- ─────────────────────────────────────────────────────────────────
     HOW TO FILL THIS FILE
     This file should answer four questions:
       (1) What are the services / modules?
       (2) How do they talk (HTTP / gRPC / queues / shared DB)?
       (3) Where does state live (DB / cache / object store)?
       (4) Where do external systems plug in?
     Keep the ASCII diagram in §2 in sync with the table in §3.
     ───────────────────────────────────────────────────────────────── -->

## 1. One-paragraph elevator pitch

`ContentWrite` is an AI-assisted editorial platform: it runs technical/soft-skill articles through a research → insight-gate → write → finalize pipeline (the **AI-TFES** methodology) with mandatory human review gates before publish. It is composed of **1 deployable service** (`web`), a **Next.js 16 App Router** monolith running on **Vercel** (Node.js runtime), fronted directly by the browser — there is no separate SPA/mobile client or API gateway, the App Router serves both the UI (React 19 pages under `web/src/app/**`) and the JSON API (route handlers under `web/src/app/api/**/route.ts`). It integrates with three external AI/search vendors: **NVIDIA NIM** (`web/src/lib/nvidia.ts`) for LLM chat completion (writing/insight-gate/fact-check steps, model `openai/gpt-oss-120b` per `web/README.md`) and for FLUX.1-dev hero-image generation, **fal.ai** (`web/src/lib/image/hero.ts:209-238`) as an optional alternate hero-image model (Qwen-Image), and **Tavily** (`web/src/lib/search.ts`) for the web-search step the AI-TFES research phase requires. Primary (and only) persistence is **PostgreSQL** via **Prisma 7** (`@prisma/adapter-pg`, `web/src/lib/db.ts:1-19`). There is no message bus / event queue; the one scheduled job (`auto-write`) is driven by **Vercel Cron** (`web/vercel.json:5-10`) hitting an HTTP route, not a queue consumer.

## 2. System diagram

```mermaid
flowchart LR
    Browser["Browser<br/>React 19 UI (Next.js pages)"]

    subgraph Vercel["Vercel deployment — service `web` (single deployable unit)"]
        MW["Edge Middleware<br/>web/src/middleware.ts<br/>(JWT cookie session gate)"]
        AppRouter["Next.js 16 App Router<br/>pages: web/src/app/**<br/>API: web/src/app/api/**/route.ts"]
        CronTrigger["Vercel Cron<br/>schedule 0 2 * * * UTC<br/>web/vercel.json:5-10"]
    end

    Prisma["Prisma Client (adapter-pg)<br/>web/src/lib/db.ts"]
    PG[("PostgreSQL<br/>schema: public<br/>Neon / Vercel Postgres")]
    NVIDIA["NVIDIA NIM API<br/>integrate.api.nvidia.com<br/>chat completion + FLUX.1-dev image<br/>web/src/lib/nvidia.ts"]
    Tavily["Tavily Search API<br/>api.tavily.com/search<br/>web/src/lib/search.ts"]
    Fal["fal.ai<br/>fal.run/fal-ai/qwen-image<br/>(optional hero-image model)<br/>web/src/lib/image/hero.ts:209-238"]
    TFESSrc["../AI-TFES/<br/>prompt / quality-standard / domain-profile<br/>asset tree (not a runtime service)"]
    TFESContent["web/content/ai-tfes<br/>(build-time copy, read at runtime)"]

    Browser -- "HTTPS + cth_session cookie (JWT)" --> MW
    MW --> AppRouter
    CronTrigger -- "GET/POST /api/cron/auto-write<br/>Bearer CRON_SECRET" --> AppRouter
    AppRouter --> Prisma --> PG
    AppRouter -- "chat completion (research/insight/write/finalize)" --> NVIDIA
    AppRouter -- "hero image: flux" --> NVIDIA
    AppRouter -- "hero image: qwen (optional, needs FAL_KEY)" --> Fal
    AppRouter -- "web search (AI-TFES research phase)" --> Tavily
    TFESSrc -. "build-time only: npm run build →<br/>prebuild hook runs scripts/sync-tfes.mjs (cpSync)<br/>web/scripts/sync-tfes.mjs:1-16, web/package.json:7" .-> TFESContent
    TFESContent -. "read at runtime<br/>(prompt/template source for the pipeline)" .-> AppRouter
```

> **Reading this diagram:**
> - There is exactly one deployable/runtime box (`web`). Everything inside the `Vercel` subgraph is the same process/deployment — App Router pages and API routes are not separate services, they share one Node.js runtime and one codebase.
> - The dotted arrows are the **only** place `AI-TFES/` appears. It is a source asset tree copied into `web/content/ai-tfes` by the `prebuild` npm script (`web/package.json:7` → `node scripts/sync-tfes.mjs`) before every `next build` (`web/package.json:8-9`); it is never called over the network and has no runtime process of its own — see §10 for what that means for scope.
> - NVIDIA NIM is used for **two** different things (LLM chat completion for the editorial pipeline, and FLUX.1-dev image generation) via the same API key/client (`web/src/lib/nvidia.ts`); fal.ai is a second, optional image-generation provider (`FAL_KEY`, `web/.env.example`).

> **Inter-service contract rules:** n/a — single monolith service. There is only one deployable unit (`web`), so there are no cross-service calls, no gateway/BFF boundary, and no producer/consumer rollout ordering to reason about. All the concerns this box would normally cover (auth, routing, business logic) live inside the one Next.js app, gated per-route by `web/src/middleware.ts` (edge JWT check) and per-handler `requireUser()`/`requireAdmin()` (`web/src/lib/auth.ts`).

## 3. Service map

> Authoritative source: `_meta/manifest.yml#services` (1 entry) and `_meta/config/scan-config.yml`. This is a single-service monolith — the table below has one row on purpose.

| Service | Stack | DB schema | HTTP port | gRPC port | Owns |
|---------|-------|-----------|-----------|-----------|------|
| `web` | Next.js 16 (App Router), Node.js, Prisma 7 + PostgreSQL (`@prisma/adapter-pg`) | `public` | n/a — Vercel serverless (no fixed port in prod; local dev defaults to `3000` via `next dev`, `web/package.json:5`) | n/a — no gRPC anywhere in the codebase (`_meta/manifest.yml` `grpc_role: none`) | All 5 bounded contexts: `editorial-content`, `distribution`, `identity`, `administration`, `operations` (see §5) |

There is no separate gateway row and no separate client-app row: the Next.js App Router serves both the browser-facing pages (`web/src/app/**/page.tsx`) and the JSON API (`web/src/app/api/**/route.ts`) from the same deployment — there is nothing in front of it to route or terminate auth other than its own Edge Middleware (`web/src/middleware.ts`). Do not add a gateway/BFF row here unless one is actually introduced (e.g. a CDN/WAF in front of Vercel) — none exists today.

> Runtime divergence: none — this is a single service, so there is nothing to intentionally pin apart. `../liemch2/AI-TFES/` (the prompt/quality-standard asset tree) is **not** a service and deliberately has no row here or in `_meta/config/scan-config.yml#services` — see §2 diagram note and §10.

## 4. Data flow — primary scenarios

### 4.1 Login (`auth.session`, bounded context `identity`)

1. Browser `POST /api/auth/login` `{email, password}` — this path is whitelisted in Edge Middleware, so it runs without a valid session cookie (`web/src/middleware.ts:5-10`).
2. Handler first runs `ensureBootstrapAdmin()`, which seeds the first `ADMIN` user from `ADMIN_EMAIL`/`ADMIN_PASSWORD` env vars if the `User` table is empty — this re-runs on **every** login call, not just once (`web/src/lib/auth.ts:139-185`).
3. Looks up `User` by email (Prisma → PostgreSQL), verifies the bcrypt password hash; on success issues a `jose` HS256 JWT (`sub`, `email`, `role`, `name`; 7-day expiry) and sets it as an httpOnly, `SameSite=lax` cookie (`cth_session`).
4. Nothing is published/emitted — session state lives entirely in the signed cookie; there is no server-side session table.
5. Response: `200 {user}` on success, `401` on bad credentials or `user.active=false`.

### 4.2 Article AI-assisted editorial run-step (`content.articles-workflow`, bounded context `editorial-content`)

1. Browser `POST /api/articles/:id/actions` `{action:"run-step"}` with the session cookie.
2. Edge Middleware verifies the JWT (`web/src/middleware.ts:29-45`); the route handler additionally calls `requireUser()` and `assertCanAccessArticle()` (owner match, or any role if `ADMIN`) (`web/src/lib/access.ts:20-27`, `web/src/lib/auth.ts:96-113`).
3. `runWorkflowStep()` (`web/src/lib/tfes/workflow.ts`) advances the article's state machine exactly one phase: **RESEARCH** (calls Tavily via `webSearch()`, `web/src/lib/search.ts:9-51`) → **INSIGHT** (gate scoring via NVIDIA NIM chat completion) → **WRITE** (NVIDIA NIM) → **FINALIZE** (AI review / human-ack / fact-check / polish / reader-sim sub-phases, NVIDIA NIM). Each call persists the updated `Article` row (status, currentStep, brief/draft text) to PostgreSQL via Prisma.
4. No message-bus event is emitted — the persisted `Article.status`/`currentStep` columns **are** the state machine; the next `run-step` call reads them back to know where to resume.
5. Response: `{article, timings}` (`web/src/app/api/articles/[id]/actions/route.ts`); route declares `maxDuration = 300`s since a phase can call the LLM for a while.

### 4.3 Scheduled auto-write tick (`content.auto-write`, bounded context `editorial-content`)

1. Trigger: Vercel Cron, schedule `0 2 * * *` UTC = 9:00 `Asia/Ho_Chi_Minh` (`web/vercel.json:5-10`), `GET`/`POST /api/cron/auto-write`. Authenticated by a `CRON_SECRET` bearer header (`authorizeCron()`, `web/src/app/api/cron/auto-write/route.ts:4-16`) — **not** the session/JWT mechanism from §4.1; this path is also whitelisted in Edge Middleware (`web/src/middleware.ts:9`).
2. `tickAutoWrite({force:false})` (`web/src/lib/auto-write/runner.ts:295-504`) resumes an existing auto-sourced `Article` in `DRAFT`/`RUNNING`, or picks a fresh topic/domain and creates a new one (`source:"auto"`), then calls the **same** `runWorkflowStep()` used by §4.2 — one shared state machine for manual and automated articles.
3. Persists `Article` and `AutoWriteConfig` (`lastRunAt`/`nextRunAt`/`lastArticleId`/`lastError`) via Prisma to PostgreSQL.
4. No event bus — `AutoWriteConfig.nextRunAt` (a plain DB column) is the only "when to run next" signal; the next cron invocation polls it via `isDue()` (`web/src/lib/auto-write/schedule.ts:140-143`). An admin-triggered `POST /auto-write/run` (`force:true`, `requireAdmin()`) exists as a manual equivalent, looped client-side up to 24 times (`web/src/lib/tfes/pipeline-config.ts:26`).

## 5. Bounded contexts

> Source of truth: `_meta/manifest.yml#bounded_contexts`. One owning service (`web`) for all five — this is a modular monolith, not a distributed system, so "linked services" below is never a network call.

| Bounded context | Owning service | Aggregates | Linked services (gRPC / events) |
|-----------------|----------------|------------|---------------------------------|
| `editorial-content` | `web` | `Article`, `AutoWriteConfig`, `KnowledgeRecord` | — (in-process only; shares `runWorkflowStep()` between manual and auto-write call paths) |
| `distribution` | `web` | `Series`, `Digest` | — |
| `identity` | `web` | `User` | — (all other contexts depend on it in-process for `requireUser()`/`requireAdmin()`, `web/src/lib/auth.ts`, not via a network call) |
| `administration` | `web` | `User`, `AutoWriteConfig`, `TfesDocument` | — |
| `operations` | `web` | none (health-check only, no aggregate) | — |

## 6. Inter-service contracts

n/a — single monolith service. There is nothing to list: with one deployable unit there are no cross-service calls, no `.proto` files, and no producer/consumer deploy ordering (`_meta/manifest.yml#services[0].grpc_role: none`, `grpc_methods_exposed: []`, `grpc_clients: []`). Cross-bounded-context calls (e.g. `content.auto-write` invoking `content.articles-workflow`'s `runWorkflowStep()`) are plain in-process TypeScript function calls, not contracts requiring versioning — see §5.

## 7. Persistence

| Store | Used by | Why this store |
|-------|---------|----------------|
| PostgreSQL (`public` schema) | `web` (the only service) — accessed exclusively through `@prisma/client`/`@prisma/adapter-pg` (`web/src/lib/db.ts:1-19`) | Transactional, relational; models `User`, `Article`, `Series`, `Digest`, `KnowledgeRecord`, `AutoWriteConfig`, `TfesDocument` (`web/prisma/schema.prisma`) |
| Secondary store (document/search/object) | n/a | No document DB, search index, or object store found in `web/package.json` dependencies or `src/lib` — hero images are stored either as a `data:` URL inline in the DB row or as a file under `public/generated/heroes` on non-Vercel filesystems (`web/src/lib/image/hero.ts:262-278`), not in a dedicated blob store |
| Cache | n/a | No Redis/cache dependency in `web/package.json`. Session state is not cached server-side either — it lives entirely in the signed JWT cookie (`web/src/lib/auth.ts`, `web/src/lib/auth-cookie.ts`); each request re-verifies the JWT rather than reading a session cache |

Rules:

- Single writer/reader: `web` is the only process touching PostgreSQL — there is no second service to accidentally reach into its schema, so the usual "read only via the owning service's API" rule collapses to "read only via Prisma inside `web`."
- Schema isolation is n/a for the same reason: one service, one schema (`public`). If a second deployable service is ever introduced, revisit this section and add real isolation rules.

## 8. Configuration & secrets

- **Local:** `web/.env` / `web/.env.local` / `web/.env.example` (committed template with placeholder values, not real secrets — `web/.env.example:1-24`).
- **Vercel (Production/Preview):** the same variable names as `.env.example` are set as Vercel Environment Variables (per `web/README.md`'s deploy steps): `DATABASE_URL`, `ADMIN_PASSWORD`, `SESSION_SECRET`, `NVIDIA_API_KEY` (+ optional `NVIDIA_BASE_URL`/`NVIDIA_MODEL`/`NVIDIA_REASONING_EFFORT`), `TAVILY_API_KEY`, `CRON_SECRET`, and optional `FAL_KEY`. There is no dedicated secrets-manager dependency (e.g. Vault/AWS Secrets Manager) in the codebase — Vercel's own env-var store is the secrets store. See `08-deployment-cicd.md` for the deploy procedure itself (out of scope here).
- Never commit real values for the above — `web/.gitignore` excludes `.env*` from version control (verify against the actual `.gitignore` if editing deploy tooling).

## 9. Observability

- **Logs:** No structured/correlation-id logging framework is a dependency of `web/package.json` — logging is Prisma's own `log: ["error","warn"]` config (`web/src/lib/db.ts:15`) plus whatever reaches stdout/stderr, captured as Vercel's platform logs. There is no bespoke request-correlation-id mechanism in the code reviewed.
- **Metrics:** No metrics/APM dependency (e.g. Prometheus client, DataDog, Sentry) found in `web/package.json`.
- **Traces:** No tracing dependency (e.g. OpenTelemetry) found in `web/package.json`.
- **Dashboards:** The closest thing in-repo is the `ops.health` feature (`GET /api/health/integrations`, `GET /api/health/tavily`) — application-level checks of the Tavily and NVIDIA NIM dependencies for an operator to poll, documented in `docs/features/ops-health.md`; not a metrics dashboard.
- Full SLO/alert/dashboard inventory (if any exists outside the codebase, e.g. Vercel's built-in analytics) belongs in `11-observability.md`, not here — this section only states what the architecture itself evidences.

## 10. Out of scope

> Explicitly call out what this knowledge base does NOT cover here. Helps reviewers route questions.

- Full endpoint-by-endpoint API contract (methods, payloads, status codes) — see `12-api-catalog.md` and the per-feature docs in `docs/features/*.md`.
- Table/column-level schema detail and PII classification — see `13-data-dictionary.md`.
- Deploy/rollback procedure for the `web` service on Vercel (Root Directory = `web`, build command `prisma generate && prisma db push && next build`) — see `08-deployment-cicd.md`.
- The **content** of `../liemch2/AI-TFES/` itself (the editorial standard, prompt templates, domain profiles, quality bar) — this file only documents the *mechanical* build-time coupling (`sync-tfes.mjs` copy) between that asset tree and the `web` service. What the prompts/templates actually say is a content-authoring concern, not an architecture one; see `AI-TFES/00-README.md` in the monorepo if that content needs to be understood.
- Business rationale for specific pipeline thresholds (Insight Gate minimum level, retry counts, `maxPendingReview`, cron schedule time) — flagged as `TODO (cần Core/BA)` in the relevant `docs/features/*.md` files (e.g. `content-articles-workflow.md`, `content-auto-write.md`), not repeated here since this file is about system shape, not business logic.
