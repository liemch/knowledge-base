---
type: observability
title: Observability
description: Logs, metrics, traces, dashboards, alerts, and SLOs/SLIs for the platform.
tags:
- observability
- logs
- metrics
- traces
- slo
- alerts
audience: anyone instrumenting or debugging a service
updated: '2026-08-03'
---
# Observability — ContentWrite (ContentTechhub)

> Logs, metrics, traces, dashboards, alerts, SLOs/SLIs. Replaces the stub at `01-architecture.md §9` and the dashboard pointers in `08-deployment-cicd.md §8`.
>
> **Audience:** anyone instrumenting a service, debugging a slowdown, defining an alert, or evaluating an SLO breach.
>
> **Scope note (read first):** `ContentWrite` (`web`, Next.js 16 on Vercel) has **no logging/metrics/tracing/alerting stack instrumented** — confirmed by `package.json` (no Sentry/Datadog/OpenTelemetry/Prometheus-client/structured-logger dependency) and by `01-architecture.md §9`/`08-deployment-cicd.md §8`, which already document the same gap from the architecture/deploy angle. The sections below describe that reality (mirroring the honest n/a treatment `14-events.md` gives to the absent event bus) rather than a hypothetical stack. §1's SLO numeric *targets* are the one genuinely BA-gated piece — everything else here is code-derivable today.

<!-- ─────────────────────────────────────────────────────────────────
     HOW TO FILL THIS FILE
     §1 SLOs and §3/§4 alerts are also tracked in
     _meta/manifest.yml#observability so an agent can answer:
       - "what alerts watch service X?"
       - "what's the SLO on the login path?"
     Keep this file's tables in sync with the manifest.
     ───────────────────────────────────────────────────────────────── -->

## 1. SLOs / SLIs

> No SLO is formally defined or measured today — there is no metrics backend to compute one against. The table below is a proposal, not a live measurement; every objective is `TODO (cần BA/Ops)` until someone commits to a numeric target and a way to measure it.

| SLO id | Service | SLI (proposed) | Objective (target) | Error budget | Anchor |
|--------|---------|------------------|----------------------|----------------|--------|
| `SLO-001` | `web` | `GET /health/integrations` + `GET /health/tavily` uptime (polled externally, since nothing polls them today) | `> TODO (cần Ops)` | `> TODO (cần Ops)` | `slo-web-integrations-health` |
| `SLO-002` | `web` | `auth.session` login success rate | `> TODO (cần BA)` | `> TODO (cần BA)` | `slo-web-login-success` |

### 1.1 `SLO-001` — external-integration health

<!-- BEGIN: slo-web-integrations-health -->

**SLI (proposed, not measured):** uptime/latency of `GET /health/integrations` (NVIDIA + Tavily) and `GET /health/tavily` — see `docs/features/ops-health.md`. Nothing currently polls these endpoints on a schedule; they are pull-based, checked manually or from the Settings UI.
**Objective / error budget:** `> TODO (cần Ops)` — requires deciding whether to wire an external uptime monitor (e.g. a cron-based ping, or a third-party uptime service) against these endpoints before a target is meaningful.

<!-- END: slo-web-integrations-health -->

### 1.2 `SLO-002` — login success rate

<!-- BEGIN: slo-web-login-success -->

**SLI (proposed, not measured):** count(`/api/auth/login` 2xx) / count(`/api/auth/login` total) — see `05-flows.md §1` for the login flow. No metrics backend exists to compute this today; it would need to be derived from Vercel's platform request logs (if retained long enough) or a newly-added metrics dependency.
**Objective / error budget:** `> TODO (cần BA)` — no target has been set.

<!-- END: slo-web-login-success -->

## 2. Logs

| Property | Value |
|----------|-------|
| Stack | None — no logging library/backend is a dependency (`package.json` has no `pino`/`winston`/`bunyan`/Sentry/Datadog/etc.) |
| What actually happens | Whatever reaches `stdout`/`stderr` is captured as Vercel's platform function logs — nothing structured, no JSON events, no correlation id |
| Prisma query logging | `log: process.env.NODE_ENV === "development" ? ["error", "warn"] : ["error"]` (`web/src/lib/db.ts:15`) — errors/warnings only in dev, errors only in production; no query-level logging in prod |
| App-level `console.*` calls | Exactly **one** in the entire `web/src` tree: `console.error("[tfes-docs] hydrate failed:", msg)` (`web/src/lib/tfes/tfes-docs.ts:67`) — a swallowed-error path already flagged as a pitfall in `07-security-permissions.md §9` |
| Retention | Whatever Vercel's plan retains for function logs — not configured/extended by this codebase |
| Dashboard | Vercel's own project dashboard (Logs tab) — no custom logs explorer |

Never log: passwords, tokens, PII columns from `13-data-dictionary.md` flagged `pii: true` (`User.email`/`User.name`, `TfesDocument.updatedBy` conditionally) — there is no enforcement of this today beyond the fact that almost nothing is logged at all.

## 3. Metrics

No metrics stack exists — no Prometheus client, no Datadog, no custom counters/histograms/gauges anywhere in `web/src`. Vercel's project dashboard provides basic built-in request/function analytics (invocation count, duration, errors) with no code-level instrumentation required, but nothing beyond that default is wired up (no `@vercel/analytics`/`@vercel/speed-insights` dependency in `package.json`).

The closest thing to an application-level operational metric is stored as plain DB columns, not a metrics backend: `AutoWriteConfig.lastRunAt`/`lastError`/`lastDomain`/`lastArticleId` (`schema.prisma:172-176`) — a single-row operational-status snapshot for the auto-write scheduler, surfaced through the `admin.settings` UI, not through any dashboard/alerting tool.

> TODO (cần Ops): if a metrics backend is ever added, `http_requests_total`/`http_request_duration_seconds` per route and a `worker_runs_total`/`worker_lag_seconds` pair for the auto-write cron tick (Flow 3 in `05-flows.md`) would be the natural first two instrumentation targets — not implemented today, not invented here.

## 4. Traces

No tracing stack exists — no OpenTelemetry/Jaeger/Tempo dependency, no `traceparent` propagation, no span instrumentation anywhere in `web/src`. Cross-hop correlation for a single request is not possible today beyond whatever Vercel's own per-invocation log grouping provides.

## 5. Dashboards

| Dashboard id | Name | URL | Owner service | Purpose |
|--------------|------|-----|-----------------|---------|
| — | Vercel project dashboard | (Vercel console — no fixed URL recorded here) | `web` | Build logs, function invocation logs, basic request analytics — the only dashboard that exists today; not a custom-built one |

No custom dashboard exists (no Grafana/Datadog dashboard, no code defining one). `docs/features/ops-health.md`'s two health-check endpoints are pull-based application checks, not a dashboard.

## 6. Alerts

No alerting system exists — no PromQL/Datadog-monitor/etc. alert is defined anywhere, and nothing pages anyone automatically today. `runbooks/RB-001-service-fails-to-start.md` (Vercel deploy failure) is written to be manually triggered ("build failed / site down") rather than fired by an automated alert.

> TODO (cần Ops): if alerting is added, the two most obvious first candidates (given §1's proposed SLOs) are a login-failure-rate alert and an external-uptime check on `GET /health/integrations`/`GET /health/tavily` — routing to `runbooks/RB-001-service-fails-to-start.md` or a new runbook, whichever fits. Not implemented today.

## 7. Correlation IDs

No correlation-id mechanism exists — no request is assigned or propagates a `correlation_id`/`X-Correlation-Id`/`traceparent` anywhere in `web/src`. Debugging a single request end-to-end today means reading Vercel's per-invocation logs directly; there is nothing to grep across hops because there are no hops to correlate (single monolith, single process per request).

## 8. Anti-patterns

Generic anti-patterns worth keeping in mind if/when a stack is added here (none of these are evidenced as *already happening* — there's no stack yet to misuse):

- Dashboards built ad-hoc and never reviewed by whoever's on call → most don't pay rent during incidents.
- Alerts without a linked runbook → "paged and don't know what to do."
- High-cardinality labels in metrics (per-user, per-request) → blows the time-series DB, if one is ever added.
- Logging full request/response bodies → leaks PII (see `13-data-dictionary.md §5` PII inventory) and burns retention.

## 9. Pointers

- `_meta/manifest.yml#observability` — currently `{slos: [], dashboards: [], alerts: []}`, matching the "nothing is instrumented yet" reality above.
- `_meta/manifest.schema.json#$defs/slo` — schema for adding an SLO once one is actually measured.
- `runbooks/RB-001-service-fails-to-start.md` — the one runbook that exists, for a Vercel deploy/build failure.
- `01-architecture.md §9` / `08-deployment-cicd.md §8` — shorter versions of the same "nothing is wired up" observation, from the architecture and deploy angles respectively.
- `docs/features/ops-health.md` — the two health-check endpoints, the closest thing to a monitoring surface today.
