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
updated: '2026-06-21'
---
# Observability — {{PROJECT_NAME}}

> Logs, metrics, traces, dashboards, alerts, SLOs/SLIs. Replaces the stub at `01-architecture.md §9` and the dashboard pointers in `08-deployment-cicd.md §8`.
>
> **Audience:** anyone instrumenting a service, debugging a slowdown, defining an alert, or evaluating an SLO breach.

<!-- ─────────────────────────────────────────────────────────────────
     HOW TO FILL THIS FILE
     §1 SLOs and §3/§4 alerts are also tracked in
     _meta/manifest.yml#observability so an agent can answer:
       - "what alerts watch service X?"
       - "what's the SLO on the login path?"
     Keep this file's tables in sync with the manifest.
     ───────────────────────────────────────────────────────────────── -->

## 1. SLOs / SLIs

> One row per Service Level Objective. SLIs feed SLOs; alerts fire when the error budget burns too fast.

| SLO id | Service | SLI (measured) | Objective (target) | Error budget | Anchor |
|--------|---------|----------------|---------------------|--------------|--------|
| `SLO-001` | `{{SERVICE_1_ID}}` | `http_request_latency_p95` | `p95 < 300 ms over 30 days` | `0.1% of requests / 30 days` | `slo-{{SERVICE_1_ID}}-latency` |
| `SLO-002` | `{{AUTH_SERVICE}}` | `login_success_rate` | `≥ 99.9% over 30 days` | `0.1% of requests / 30 days` | `slo-auth-login-success` |
| `SLO-003` | `{{NOTIFICATION_SERVICE}}` | `notification_dispatch_lag_p99` | `p99 < 60 s over 7 days` | `1% of notifications / 7 days` | `slo-notification-dispatch` |

### 1.1 `SLO-001` — `{{SERVICE_1_ID}}` request latency

<!-- BEGIN: slo-{{SERVICE_1_ID}}-latency -->

**SLI:** `http_request_latency_p95` measured at the gateway, scoped to `service={{SERVICE_1_ID}}` and excluding `path=/health`.
**Objective:** `p95 < 300 ms` over a rolling 30-day window.
**Error budget:** 0.1% of requests / 30 days. Burn rate alerts (§3) page when budget is exhausting > 2× faster than allowed.
**What "good" looks like:** the `{{SERVICE_1_ID}}` row in the [latency dashboard]({{DASHBOARD_LATENCY_URL}}) stays below the dotted target line.

<!-- END: slo-{{SERVICE_1_ID}}-latency -->

### 1.2 `SLO-002` — login success rate

<!-- BEGIN: slo-auth-login-success -->

**SLI:** count(`/auth/login` 2xx) / count(`/auth/login` total).
**Objective:** ≥ 99.9% over a rolling 30-day window. 401s caused by bad credentials count as *good* (the API worked); only 5xx/timeouts count against the SLO.
**Error budget:** 0.1% / 30 days.

<!-- END: slo-auth-login-success -->

### 1.3 `SLO-003` — notification dispatch lag

<!-- BEGIN: slo-notification-dispatch -->

**SLI:** time between `notification.created` and `notification.sent` events.
**Objective:** p99 < 60 s over 7 days. Push channels (FCM/APNs) report back through the webhook on `06-integrations.md`.
**Error budget:** 1% of notifications / 7 days — generous because retries are baked in.

<!-- END: slo-notification-dispatch -->

## 2. Logs

| Property | Value |
|----------|-------|
| Stack | `{{LOG_STACK}}` (e.g. Loki, ELK, CloudWatch Logs) |
| Library | `{{LOGGER}}` (e.g. Serilog, Winston, structlog) |
| Format | JSON, one event per line |
| Required fields | `timestamp`, `level`, `service`, `correlationId`, `userId` (when present), `traceId` |
| Retention | `{{HOT_DAYS}}` hot, `{{COLD_YEARS}}` cold |
| Dashboard | [Logs explorer]({{LOG_DASHBOARD_URL}}) |

Log levels: see `03-conventions.md §6`. Never log: passwords, tokens, PII columns from `13-data-dictionary.md` flagged `pii: true`.

## 3. Metrics

| Property | Value |
|----------|-------|
| Stack | `{{METRICS_STACK}}` (e.g. Prometheus + Grafana, Datadog) |
| Scrape interval | `{{INTERVAL}}` (e.g. 15 s) |
| Naming convention | `<service>_<subsystem>_<metric>_<unit>` (Prometheus style) |
| Cardinality budget | ≤ `{{N}}` series per metric — high-cardinality labels (`userId`, `requestId`) go to traces, not metrics. |

### 3.1 Required metrics (every HTTP service)

| Metric | Type | Purpose |
|--------|------|---------|
| `http_requests_total{service,path,method,status}` | counter | Request rate + error rate |
| `http_request_duration_seconds{service,path,method}` | histogram | Latency (SLI source) |
| `process_resident_memory_bytes` | gauge | Memory ceiling |
| `process_cpu_seconds_total` | counter | CPU saturation |

### 3.2 Required metrics (every background worker)

| Metric | Purpose |
|--------|---------|
| `worker_runs_total{worker,status}` | Success/failure counter |
| `worker_lag_seconds{worker}` | Time between scheduled and actual run |
| `worker_run_duration_seconds{worker}` | Run latency |

## 4. Traces

| Property | Value |
|----------|-------|
| Stack | `{{TRACING_STACK}}` (e.g. Tempo, Jaeger, OpenTelemetry Collector) |
| Propagation | W3C `traceparent` header across every HTTP / gRPC boundary |
| Sampling | `{{SAMPLE_RATE}}` (e.g. 5% baseline, 100% for `/auth/*`) |
| Retention | `{{TRACE_DAYS}}` days |

Rules:

- Every cross-service hop must propagate `traceparent`; missing propagation breaks correlation. (A future `scan-code.py` rule could flag handlers that don't forward it — not yet implemented.)
- Span names follow `<resource>.<action>` (e.g. `order.create`). Don't include IDs in span names — put them in tags.

## 5. Dashboards

| Dashboard id | Name | URL | Owner service | Purpose |
|--------------|------|-----|---------------|---------|
| `DASH-001` | `{{SERVICE_1_ID}}` — request latency & errors | `{{METRICS_DASHBOARD_URL}}` | `{{SERVICE_1_ID}}` | Primary on-call dashboard for `{{SERVICE_1_ID}}`. |
| `DASH-002` | Auth — login funnel | `{{AUTH_DASHBOARD_URL}}` | `{{AUTH_SERVICE}}` | Login success rate + lockouts. |
| `DASH-003` | Notification — pending queue | `{{NOTIF_DASHBOARD_URL}}` | `{{NOTIFICATION_SERVICE}}` | Queue depth and dispatch lag. |

> Don't add a dashboard "because it exists." A dashboard belongs here only if it's part of the on-call workflow.

## 6. Alerts

> Every alert routes to a runbook (`runbooks/RB-NNN`). If you can't link a runbook, the alert isn't ready.

| Alert id | Name | Severity | Expression (PromQL or equiv.) | Routes to runbook |
|----------|------|----------|-------------------------------|---------------------|
| `ALERT-001` | `{{SERVICE_1_ID}}` 5xx rate > 1% | sev2 | `rate(http_requests_total{service="{{SERVICE_1_ID}}",status=~"5.."}[5m]) > 0.01` | [`RB-001`](./runbooks/RB-001-service-fails-to-start.md) |
| `ALERT-002` | Auth login success < 99.5% (1h) | sev2 | `sum(rate(login_total{status="2xx"}[1h])) / sum(rate(login_total[1h])) < 0.995` | `RB-NNN` |
| `ALERT-003` | Notification queue depth > `{{N}}` for `{{T}}` min | sev3 | `notification_queue_depth > {{N}}` | `RB-NNN` |

### 6.1 Burn-rate alerts (recommended for every SLO)

For each SLO, ship two alerts:

- **Fast burn (sev2):** 2% of monthly budget consumed in the last hour.
- **Slow burn (sev3):** 5% of monthly budget consumed in the last 6 hours.

This pattern catches both sudden regressions and slow leaks. Reference: [Google SRE — Alerting on SLOs](https://sre.google/workbook/alerting-on-slos/).

## 7. Correlation IDs

- Every inbound request must carry or be assigned a `correlation_id`. The gateway generates one if absent.
- Propagate through HTTP headers (`X-Correlation-Id`), gRPC metadata, and event payloads.
- Log on every line. The single rule: **if you can't grep a request end-to-end, observability is broken — fix that before adding more dashboards.**

## 8. Anti-patterns

- ❌ Dashboards built ad-hoc by engineers and never reviewed by on-call → most don't pay rent during incidents.
- ❌ Alerts without runbooks → "paged at 3 am and don't know what to do."
- ❌ High-cardinality labels in metrics (per-user, per-request) → blows the time-series DB.
- ❌ Logging full request/response bodies → leaks PII and burns retention.
- ❌ Sampling traces uniformly low → the slow path that matters is never captured. Tail-sample on latency or error.

## 9. Pointers

- `_meta/manifest.yml#observability` — machine-readable SLO/dashboard/alert index.
- `_meta/manifest.schema.json#$defs/slo` — schema for adding an SLO.
- `runbooks/` — where alerts route to.
- `01-architecture.md §9` — short summary (this file is the deep dive).
