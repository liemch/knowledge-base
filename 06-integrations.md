---
type: integration
title: External Integrations
description: Every system outside this codebase that we talk to, one section per integration.
tags:
- integrations
- external-systems
- credentials
audience: engineers integrating or rotating credentials
updated: '2026-08-03'
---
# External Integrations — ContentWrite

> Every system *outside* this codebase that we talk to. One row per integration in §1; one section per integration below.
>
> **Audience:** Engineers integrating, debugging, or rotating credentials. Operators on-call when an external system breaks.
>
> Filled 2026-08-03 from code (`liemch2/web`, HEAD `e486c531e0ef1ade0091891ada594920de23fd1e`) + `_meta/manifest.yml#external_dependencies` — all 3 integrations below are **outbound only**; this app has **no inbound webhook** and **no SMTP/email** integration (confirmed by grep — no matches for smtp/nodemailer/sendmail/resend/sendgrid anywhere in `web/src` or `package.json`).

## 1. Index

| # | System | Direction | Protocol | Used by | Owner / runbook |
|---|--------|-----------|----------|---------|-----------------|
| 1 | NVIDIA NIM | outbound | REST (OpenAI-compatible chat-completions) | `web` — editorial workflow (`content.articles-workflow`), auto-write | `docs/features/ops-health.md` (health-check); no dedicated runbook yet |
| 2 | Tavily | outbound | REST | `web` — research step of editorial workflow, auto-write seed suggestions | `docs/features/ops-health.md` (health-check); no dedicated runbook yet |
| 3 | NVIDIA FLUX (image) | outbound | REST | `web` — `content.articles-hero-image` | same NVIDIA NIM ownership |
| 4 | fal.ai (Qwen image) | outbound | REST | `web` — `content.articles-hero-image` (alternate provider) | no dedicated runbook yet |

---

## 2. NVIDIA NIM — LLM chat-completions (editorial writing pipeline)

<!-- BEGIN: integration-nvidia-nim -->

**Used by:** `web` — `src/lib/nvidia.ts` (chat completions for research/insight/write/finalize steps of the editorial workflow; also used by auto-write)
**Direction:** outbound
**Owner (external):** NVIDIA (integrate.api.nvidia.com)
**Owner (internal):** _(not yet assigned — single-maintainer project at this stage)_

### Endpoints we call

| Method | URL | Purpose |
|--------|-----|---------|
| POST | `{NVIDIA_BASE_URL}/chat/completions` (default `https://integrate.api.nvidia.com/v1/chat/completions`) | Chat-completions for the editorial workflow (research/insight/write/finalize prompts) — `src/lib/nvidia.ts:14-33` |

Client is the `openai` npm SDK pointed at NVIDIA's OpenAI-compatible endpoint (`src/lib/nvidia.ts:5,28-33`) — **not** OpenAI itself, despite the package name.

### Auth

- **Type:** Bearer API key (`Authorization` header, handled internally by the `openai` SDK client)
- **Stored in:** `NVIDIA_API_KEY` env var (Vercel env store) — `src/lib/nvidia.ts:25-27`; never committed (`.env.example` only holds a placeholder value)
- **Rotation:** not automated — manual, no documented cadence yet

### Retry & timeout

| Setting | Value |
|---------|-------|
| Request timeout | `NVIDIA_TIMEOUT_MS` env var, default `240000 ms` (`src/lib/nvidia.ts:20-21`) — sized to fit under Vercel Hobby's 300s function limit |
| Retry policy | Manual loop, up to `options.retries` (default 2) additional attempts on retriable errors (`src/lib/nvidia.ts:270-282`) |
| Retriable errors | HTTP 429/502/503/504, empty response, `ECONNRESET`/`fetch failed`/`socket hang up`/network errors (`src/lib/nvidia.ts:53-55`) |
| Circuit breaker | none — each call is independent, no shared breaker state |
| Idempotency key | none — the SDK's own `maxRetries: 0` is set explicitly so this file's manual retry loop is the only retry path (`src/lib/nvidia.ts:32`) |

### Error handling

- Timeout classified via `isLlmTimeoutError()` (`src/lib/nvidia.ts:49-51`) — surfaces as a message containing "Hobby chỉ cho…"/"Request timed out", which the workflow engine treats as a recoverable-retry case (see `docs/features/content-articles-workflow.md` Edge Cases).
- Retriable errors (429/5xx/empty/network) → retried in-process up to `retries` times, with a linear backoff sleep of `900ms * (attempt + 1)` between attempts (`src/lib/nvidia.ts:283`, inside the retry loop at `:275-284`).
- Non-retriable errors propagate to the caller (`workflow.ts`), which maps them to a `RUNNING → FAILED` transition (see workflow state diagram in `diagrams/editorial-workflow.md`).

### Test / sandbox

- No sandbox/staging NVIDIA endpoint is used — same `NVIDIA_BASE_URL` for all environments; local dev uses the same live API with a dev API key.
- `> TODO (cần Core/DEV):` confirm whether a lower-cost/rate-limited key is used for local dev vs prod, or if it's the same key.

### Runbook

| Symptom | Likely cause | Fix |
|---------|--------------|-----|
| `GET /health/integrations` reports NVIDIA down | API key revoked/expired, or NVIDIA outage | Check `NVIDIA_API_KEY` in Vercel env; check NVIDIA status if key is valid |
| Workflow steps stuck retrying / `FAILED` transitions spike | Sustained 429/5xx from NVIDIA, or `gpt-oss` model timing out at `reasoning_effort=medium+` under the 240s budget | Lower `NVIDIA_REASONING_EFFORT` to `low`; check `NVIDIA_TIMEOUT_MS` vs Vercel plan's function timeout |

<!-- END: integration-nvidia-nim -->

---

## 3. Tavily — web search (editorial research)

<!-- BEGIN: integration-tavily -->

**Used by:** `web` — `src/lib/search.ts` (`webSearch()`), called from the research step of the editorial workflow (`src/lib/tfes/workflow.ts`) and from auto-write seed suggestions (`src/lib/auto-write/suggest-seeds.ts`)
**Direction:** outbound
**Owner (external):** Tavily
**Owner (internal):** _(not yet assigned)_

### Endpoints we call

| Method | URL | Purpose |
|--------|-----|---------|
| POST | `https://api.tavily.com/search` | Web search for research briefs and trend-seed suggestions (`src/lib/search.ts:32-36`) |

### Auth

- **Type:** API key passed **in the JSON request body** (`api_key` field), not a header (`src/lib/search.ts:20-22`) — note this if wiring a secrets-scanning tool that only looks at headers.
- **Stored in:** `TAVILY_API_KEY` env var; never committed.
- **Rotation:** not automated.

### Retry & timeout

| Setting | Value |
|---------|-------|
| Request timeout | `45000 ms`, hardcoded (`src/lib/search.ts:34`) |
| Retry policy | **none found** — a single request, no retry loop around `webSearch()` in `search.ts` itself (callers may retry at a higher level as part of the workflow's own step-retry logic — see `docs/features/content-articles-workflow.md`) |
| Idempotency key | none — search is naturally idempotent (read-only query) |

### Error handling

- Non-2xx response → throws `Tavily search lỗi (<status>): <body excerpt>` (`src/lib/search.ts:38-40`); caller (workflow research step) treats this as a recoverable step failure.
- Missing `TAVILY_API_KEY` → throws immediately with a Vietnamese message stating web search is mandatory before writing (`src/lib/search.ts:14-16`) — i.e. this integration is a **hard dependency** of the editorial workflow's RESEARCH phase, not optional.

### Test / sandbox

- No separate sandbox — same live endpoint for all environments.

### Runbook

| Symptom | Likely cause | Fix |
|---------|--------------|-----|
| `GET /health/tavily` fails | API key invalid/revoked, or Tavily outage | Check `TAVILY_API_KEY`; check Tavily status |
| Research step of editorial workflow always fails | Same as above — this is a hard dependency, not gracefully degradable today | Same fix; consider adding a fallback/skip path if this becomes a recurring pain point (`> TODO (cần Core/BA)`) |

<!-- END: integration-tavily -->

---

## 4. NVIDIA FLUX + fal.ai Qwen — hero image generation

<!-- BEGIN: integration-hero-image-providers -->

**Used by:** `web` — `src/lib/image/hero.ts`, feature `content.articles-hero-image`
**Direction:** outbound

Two alternate providers for the same capability (article hero image generation):

| Provider | Model | Endpoint | Auth | Notes |
|---|---|---|---|---|
| NVIDIA (hosted FLUX) | `black-forest-labs/flux.1-dev` | `https://ai.api.nvidia.com/v1/genai/black-forest-labs/flux.1-dev` (`hero.ts:120`) | `NVIDIA_API_KEY` | Called via a raw `curl` subprocess (`postJsonCurl`, `hero.ts:54-108`), **not** the `openai` SDK client used for chat — a different, lower-level HTTP path with its own timeout (`120000 ms` default) |
| fal.ai | `fal-ai/qwen-image` | `https://fal.run/fal-ai/qwen-image` (`hero.ts:218`) | `Authorization: Key <FAL_KEY>` header (`hero.ts:210,219`) | Used when Qwen-Image is specifically requested — "NVIDIA cloud hiện không có qwen-image cho key này" (`hero.ts:213`) |

### Error handling

- FLUX: non-2xx → `FLUX lỗi (<status>): <body>`; malformed JSON → `FLUX trả JSON lỗi`; content-filtered/blocked → `FLUX_BLACK` sentinel, retried once with a shortened prompt before surfacing a user-facing message asking to shorten the brief (`hero.ts:141-199`).
- fal.ai: `FAL_KEY`/`FAL_API_KEY` missing → explicit error before any network call (`hero.ts:210-214`).

### Retry & timeout

| Setting | Value |
|---|---|
| FLUX timeout | `120000 ms` default (`hero.ts:54`) |
| FLUX retry | 1 retry on `FLUX_BLACK` (content-filter) with a shortened prompt (`hero.ts:192-199`) — not a generic network retry |
| fal.ai timeout/retry | `> TODO (cần Core/DEV):` not fully traced in this pass — verify in `hero.ts` around the `fal.run` call site if tuning this |

<!-- END: integration-hero-image-providers -->

---

## 5. Not present in this codebase

- **Inbound webhooks:** none. This app exposes no endpoint that receives callbacks from an external system.
- **SMTP / email:** none. No email-sending library or SMTP config exists anywhere in `web/`.
- **gRPC:** none — confirmed by the scan (0 rpc methods) and this is a single-service monolith.
- **Message queue / event bus:** none — see `14-events.md`.

## 6. Conventions (observed, not prescriptive — small codebase, no formal policy yet)

- Each external system has its own small client module under `src/lib/` (`nvidia.ts`, `search.ts`, `image/hero.ts`) rather than a shared HTTP client wrapper — `src/lib/http-client.ts` exists and is used by `search.ts`, but `nvidia.ts` (via the `openai` SDK) and the FLUX call in `hero.ts` (via raw `curl` subprocess) each take a different transport path. `> TODO (cần Core/DEV):` consider whether unifying these is worth it, or whether the divergence is intentional per-integration (e.g. `curl` was chosen for FLUX to work around a Node fetch/streaming issue — not confirmed in this pass).
- No shared resilience/circuit-breaker library — retry logic is hand-rolled per integration.
- API keys are read directly from `process.env` at call time in each client module — no central secrets-loading abstraction.
