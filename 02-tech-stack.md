---
type: tech-stack
title: Tech Stack
description: Concrete dependency versions, why each was chosen, and known gotchas.
tags:
- tech-stack
- dependencies
- versions
audience: engineers
updated: '2026-08-03'
---
# Tech Stack — ContentWrite

> Concrete versions, why each piece was chosen, and known gotchas.
>
> **Update cadence:** Whenever a dependency is bumped that affects multiple services, update the version + "Why" cells in the same PR. Patch-version bumps don't need a doc change.

<!-- ─────────────────────────────────────────────────────────────────
     HOW TO FILL THIS FILE
     One table per tier (backend / frontend / data / infra / dev tools).
     For each row, capture:
       - the name + the EXACT pinned version (not a range)
       - one sentence on what it does
       - one sentence on why it was chosen (or "default of {{FRAMEWORK}}")
     If two services use different versions of the same dep, list both rows
     and note that the drift is intentional.
     ───────────────────────────────────────────────────────────────── -->

> **Single-service monolith.** `ContentWrite` is one Next.js App Router app (service `web`), not a microservices system. There is no separate backend service, no inter-service RPC, no message bus, and no per-service version drift — sections below that assume multiple services are marked `n/a` with a one-line reason instead of being filled with invented data.

## 1. Runtimes & languages

| Tier | Runtime | Version | Notes |
|------|---------|---------|-------|
| Backend (API routes / Server Components) | Node.js | Not pinned in repo — no `engines` field in `package.json`, no `.nvmrc`/`.node-version` file found. Vercel auto-selects a Next.js-16-compatible Node.js runtime for the project (`web/vercel.json:3` sets `framework: "nextjs"`). | Runs Next.js Route Handlers (`src/app/api/**/route.ts`) and Server Components — there is no separate backend runtime/process. |
| Frontend (browser bundle) | React (client + server components) | `19.2.4` exact (`package.json:28-29`) | Same Next.js process serves both; compiled output targets `ES2017` (`tsconfig.json:3`). |
| Tooling | TypeScript | `^5` (`package.json:44`) | `strict: true` (`tsconfig.json:7`); used for type-checking during `next build` and by one-off scripts in `scripts/` (run via plain `node`, not compiled). |

## 2. Backend frameworks

> "Backend" here means the server-side half of the same Next.js app (Route Handlers under `src/app/api/**`), not a separate service.

| Library | Version | Purpose | Why this choice |
|---------|---------|---------|-----------------|
| `next` | `16.2.12` exact (`package.json:25`) | Full-stack web framework — file-based App Router, Route Handlers, Server/Client Components, SSR/RSC | Not documented — inferred from usage; this is the single framework the whole app (routing, API, rendering) is built on. |
| `@prisma/client` / `prisma` (CLI) | `^7.9.1` (`package.json:20-21,42`) | ORM / persistence against PostgreSQL; client generated to a custom path `src/generated/prisma` (`prisma/schema.prisma:1-3`) | Not documented — inferred from usage: type-safe query layer for Postgres. |
| `@prisma/adapter-pg` + `pg` | `^7.9.1` + `^8.22.0` (`package.json:20,27`) | Prisma "driver adapter" wrapping `node-postgres` for the actual DB connection (`src/lib/db.ts:1,10-11`) | Prisma 7's driver-adapter architecture requires an explicit adapter instead of Prisma's bundled query engine binary — not documented further, inferred from `src/lib/db.ts`. |
| Dependency injection | n/a | — | No DI container/framework in `package.json`; modules export module-level singletons directly (e.g. `prisma` client singleton in `src/lib/db.ts:17-20`). |
| Validation | n/a | — | No `zod`/`yup`/`joi`/etc. in `package.json`; not documented whether/how request bodies are validated per-route — treat as unconfirmed rather than "no validation". |
| Mapper (DTO ↔ entity) | n/a | — | No dedicated mapping library found; Prisma models are used directly, no separate DTO layer detected in this pass. |
| Logger | n/a (no dedicated library) | — | No `pino`/`winston` in `package.json`. Prisma is configured with `log: ["error","warn"]` outside production (`src/lib/db.ts:14`); app code otherwise appears to rely on `console.*` — not verified exhaustively. |
| Background jobs | Vercel Cron (platform feature, not an npm dependency) | Scheduled auto-write trigger | `web/vercel.json:5-10` declares one cron: `POST /api/cron/auto-write` at `0 2 * * *`. No queue library (BullMQ/Sidekiq-equivalent) in `package.json`. |
| Outbound HTTP client | Custom (`src/lib/http-client.ts`) + `openai` SDK `^7.1.0` (`package.json:26`) | Outbound calls to 3rd-party AI/search APIs | `openai` SDK is used against an OpenAI-compatible NVIDIA NIM endpoint (`src/lib/nvidia.ts:5-6,30`); a separate hand-rolled client shells out to the `curl` binary for some POSTs (`src/lib/http-client.ts:31-66`) — see §9 gotcha on the `-4` (IPv4-only) flag. |

## 3. Frontend stack

| Library | Version | Purpose | Notes |
|---------|---------|---------|-------|
| Next.js App Router | `16.2.12` exact (`package.json:25`) | UI rendering + framework | Server Components + Client Components under `src/app/`; bundling/dev server is Next.js's own (no separate Vite/Webpack config file found). |
| React / React DOM | `19.2.4` exact (`package.json:28-29`) | UI library | Pinned to an exact version (not a caret range), unlike most other deps in this repo. |
| TypeScript | `^5` (`package.json:44`) | Language | `strict: true`, `jsx: "react-jsx"` (`tsconfig.json:7,14`). |
| State management | n/a | — | No `redux`/`zustand`/`pinia`/etc. in `package.json` — state is local component state plus server-side data fetching (Server Components / Route Handlers). |
| Component library | n/a | — | No `@mui`/`antd`/`@chakra-ui`/etc. in `package.json` — UI is custom components styled with Tailwind utility classes. |
| Styling | `tailwindcss` `^4` + `@tailwindcss/postcss` `^4` (`package.json:34,43`) | Styling | Utility-first CSS via the PostCSS plugin (`postcss.config.mjs:1-5`); no `tailwind.config.*` file found (Tailwind v4 config-less/CSS-first setup). |
| Router | Next.js App Router (file-based, `src/app/`) | Routing | Built into Next.js — not a separate library/dependency. |
| HTTP client | No dedicated client library (no `axios`) | API calls | Outbound 3rd-party calls go through `openai` SDK (`package.json:26`) or the custom curl-shelling wrapper `src/lib/http-client.ts` — see §2 and §9. |
| Markdown rendering | `react-markdown` `^10.1.0` + `remark-gfm` `^4.0.1` (`package.json:30-31`) | Render LLM-generated editorial content as HTML | Used in `src/components/markdown-view.tsx`; `remark-gfm` adds GitHub-flavored Markdown (tables, strikethrough) support. |
| Test runner | n/a | — | No `jest`/`vitest`/`@testing-library/*` in `package.json`, no `*.test.*`/`*.spec.*` files found under `src/` — no unit-test tooling configured. |
| E2E runner | n/a | — | No `playwright`/`cypress` in `package.json`. |

## 4. Data stores

| Store | Version | Used by | Purpose |
|-------|---------|---------|---------|
| PostgreSQL | Not pinned in repo — `datasource db { provider = "postgresql" }` (`prisma/schema.prisma:6-8`) has no version constraint; docs point at Neon / Vercel Postgres (`web/README.md:39`, `HUONG-DAN-CAU-HINH.md`) | `web` (single service) | Transactional store for all Prisma models (`User`, `Article`, `AutoWriteConfig`, etc.). |
| Document / NoSQL store | n/a | — | No MongoDB/doc-store client dependency found. |
| Cache / queue | n/a | — | No Redis (or similar) client dependency found; no in-process cache library either. |
| Search engine | n/a (as an internal data store) | — | No dedicated full-text search engine (Elasticsearch/Meilisearch/etc.). "Web search" capability is an outbound call to the external Tavily API (see §7), not a local search index. |

## 5. Inter-service & messaging

n/a — single monolith service (`web`); there are no other services to call over RPC and no message bus. All cross-boundary calls in this codebase are outbound HTTP calls to 3rd-party APIs (NVIDIA NIM, Tavily, fal.ai — see §7), not inter-service messaging.

| Component | Version | Purpose |
|-----------|---------|---------|
| RPC framework (gRPC etc.) | n/a | No other internal service exists to call. |
| Event bus (Kafka/RabbitMQ/SNS) | n/a | No event-bus dependency in `package.json`; async work is done via Vercel Cron (see §2) rather than a queue/broker. |
| API gateway | n/a | Next.js Route Handlers under `src/app/api/**` are called directly; no separate gateway/aggregation layer. |

## 6. Infrastructure & ops

| Component | Version | Purpose |
|-----------|---------|---------|
| Container runtime | n/a | No `Dockerfile`/`docker-compose*` found anywhere in the repo (checked repo root and `web/`) — the app is not containerized. |
| Orchestrator (Kubernetes/Nomad/ECS) | n/a | No k8s/ECS/Nomad manifests found — deploys directly to Vercel's managed platform, not a self-managed orchestrator. |
| IaC (Terraform/Pulumi/CDK) | n/a | No IaC tool config found — the only infra-as-config is `vercel.json` (repo root `vercel.json:1-4` sets `rootDirectory: "web"`; `web/vercel.json:1-11` sets `framework: "nextjs"`, `regions: ["sin1"]`, and one Cron Job: `POST /api/cron/auto-write` at `0 2 * * *`). |
| Deployment platform | Vercel (managed, no version to pin) | Actual deployment target — confirmed by both `vercel.json` files and both `README.md`s instructing "Root Directory = `web`" (`README.md:8,13`, `web/README.md:34`). Build runs `prisma generate && prisma db push && next build` via the `vercel-build` script (`web/package.json:9`). |
| CI pipeline | n/a | No `.gitlab-ci.yml` or `.github/workflows/*` found in the repo — deployment is push-to-deploy through Vercel's git integration, not a separate CI system. (Note: the `08-deployment-cicd.md` template assumes GitLab CI; that assumption does not hold for this project and is out of scope for this file to correct.) |
| Secrets store | n/a (plain env vars) | Secrets are plain environment variables — local `.env`/`.env.local`, and Vercel project env vars per environment (`web/README.md:35-45`, `web/.env.example:1-27`). No Vault/AWS Secrets Manager or similar found. |
| Observability stack | n/a | No Prometheus/Grafana/Loki/DataDog (or similar) dependency in `package.json`. The only operational visibility in-code is the custom `/api/health/integrations` and `/api/health/tavily` endpoints (see `docs/features/ops-health.md`) — no external APM/metrics pipeline configured. |

## 7. External integrations

| External | Protocol | Auth | Where it's used |
|----------|----------|------|-----------------|
| NVIDIA NIM (LLM inference, OpenAI-compatible endpoint) | REST, via `openai` SDK `^7.1.0` (`package.json:26`) pointed at `NVIDIA_BASE_URL` | API key (`NVIDIA_API_KEY` bearer, `.env.example:10-15`) | `src/lib/nvidia.ts` — used across the AI-TFES writing pipeline and health checks. |
| Tavily (web search) | REST | API key (`TAVILY_API_KEY`, `.env.example:17-18`) | `src/lib/search.ts` — required for AI-TFES research step. |
| fal.ai (Qwen-Image hero-image generation) | REST | API key (`FAL_KEY`, `.env.example:20-23`) | Hero-image generation feature (fallback when NVIDIA-hosted Flux model isn't used). |
| PostgreSQL (Neon / Vercel Postgres) | PostgreSQL wire protocol, via `pg` `^8.22.0` + `@prisma/adapter-pg` | Connection string (`DATABASE_URL`) | `src/lib/db.ts` — see §2/§4. |

Details about each integration (endpoints, retry policy, error handling) belong in `06-integrations.md`.

## 8. Version drift policy

n/a — single service (`web`), so there is only ever one version of each dependency in use; there is no second service to drift against.

| Dependency | Service A version | Service B version | Why the drift |
|------------|-------------------|-------------------|----------------|
| n/a | n/a | n/a | Not applicable to a single-service monolith. |

## 9. Known gotchas

> Things that bit the team once and shouldn't bite us again. Only real, code-evidenced gotchas are listed — see citations.

- **Everything is forced to IPv4-only outbound.** The dev script sets `NODE_OPTIONS='--dns-result-order=ipv4first' next dev` (`package.json:6`), and the hand-rolled HTTP client passes curl's `-4` flag on every POST (`src/lib/http-client.ts:42`). Both point at the same underlying issue: outbound calls to 3rd-party APIs (Tavily/NVIDIA) were unreliable over IPv6 in some environment. Fix/workaround already applied at both the Node runtime level and the curl-shell level — if a new outbound HTTP path is added elsewhere, it should probably follow the same IPv4-only pattern or the same failure could resurface.
- **Schema changes ship via `prisma db push`, not `prisma migrate`.** Both `build` and `vercel-build` run `prisma generate && prisma db push && next build` (`package.json:8-9`) rather than `prisma migrate deploy`. `prisma/migrations/` contains only 3 hand-written, idempotent SQL files meant to be pasted into the Neon SQL console one statement at a time (`prisma/migrations/manual_users_quota.sql:1-4`), not real Prisma migration folders; `prisma/sql/` holds 2 more manual idempotent `ALTER TABLE ... ADD COLUMN IF NOT EXISTS` scripts applied via one-off Node scripts (`npm run db:add-gallery`, `npm run db:add-desk`, wired in `package.json:16-17`). There is no `previewFeatures = ["typedSql"]` in `prisma/schema.prisma`, so `prisma/sql/` is not Prisma's TypedSQL feature — it's just ad hoc patch scripts. Net effect: no real migration history/rollback for schema changes; drift between environments has to be caught manually.
- **`maxDuration = 300` is declared on auto-write routes, but code comments say the real Vercel plan cap may be lower.** `src/app/api/auto-write/run/route.ts:22`, `src/app/api/auto-write/tick/route.ts:19`, and `src/app/api/cron/auto-write/route.ts:37` all declare `export const maxDuration = 300`, but a comment in the same file notes "Hobby timeout" (`src/app/api/auto-write/run/route.ts:6`) — i.e. Vercel's Hobby plan caps functions around 60s regardless of the declared value. Which Vercel plan production actually runs on is not confirmed in this pass; if it's Hobby, the declared 300s ceiling is misleading and long-running auto-write steps may be cut off silently.

## 10. Upgrade tracker

_(none tracked yet)_
