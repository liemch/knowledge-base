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
updated: '2026-06-21'
---
# Architecture — {{PROJECT_NAME}}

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

`{{PROJECT_NAME}}` is `{{ONE_SENTENCE_PURPOSE}}`. It is composed of `{{N}}` services running on `{{RUNTIME}}`, fronted by `{{CLIENT_TYPE}}` (web / mobile / CLI), and integrates with `{{KEY_EXTERNAL_SYSTEMS}}`. Primary persistence is `{{PRIMARY_DB}}`; events flow through `{{EVENT_BUS_OR_NONE}}`.

## 2. System diagram (text)

```
            ┌──────────────────────────────┐
            │   {{CLIENT_NAME}}            │  {{CLIENT_STACK}}
            └──────────────┬───────────────┘
                           │ {{TRANSPORT}}  (e.g. HTTPS + Bearer JWT)
                           ▼
            ┌──────────────────────────────┐
            │   {{GATEWAY_OR_BFF}}         │  routing · auth passthrough · CORS
            └──────┬──────────┬────────────┘
                   │          │
       ┌───────────┘          └────────────┐
       ▼                                   ▼
┌──────────────────┐               ┌──────────────────┐
│ {{SERVICE_1}}    │  ◄── gRPC ──► │ {{SERVICE_2}}    │
│ {{S1_RUNTIME}}   │               │ {{S2_RUNTIME}}   │
│ Schema: {{S1_DB}}│               │ Schema: {{S2_DB}}│
└─────────┬────────┘               └─────────┬────────┘
          │                                  │
          ▼                                  ▼
┌──────────────────┐               ┌──────────────────┐
│ {{PRIMARY_DB}}   │               │ {{CACHE_OR_BUS}} │
└──────────────────┘               └──────────────────┘

External: {{EXTERNAL_1}} · {{EXTERNAL_2}} · {{EXTERNAL_3}}
Event bus:  {{EVENT_BUS_OR_NONE}}
Orchestration (local): {{LOCAL_ORCHESTRATOR}}
Secrets (prod):        {{SECRETS_STORE}}
```

> **Inter-service contract rules:**
> - Services talk over `{{INTERNAL_TRANSPORT}}` only (not HTTP) — unless documented otherwise.
> - The gateway / BFF is for the client tier only — never call it from another service.
> - Cross-service writes are not atomic; design contracts to be **backward-compatible during rollout**.

## 3. Service map

| Service | Stack | DB schema | HTTP port | gRPC port | Owns |
|---------|-------|-----------|-----------|-----------|------|
| `{{SERVICE_1}}` | `{{S1_STACK}}` | `{{S1_DB}}` | `{{S1_HTTP_PORT}}` | `{{S1_GRPC_PORT}}` | `{{S1_DOMAIN}}` |
| `{{SERVICE_2}}` | `{{S2_STACK}}` | `{{S2_DB}}` | `{{S2_HTTP_PORT}}` | `{{S2_GRPC_PORT}}` | `{{S2_DOMAIN}}` |
| `{{GATEWAY}}`   | `{{GW_STACK}}` | —          | `{{GW_HTTP_PORT}}` | —          | Routing, auth passthrough |
| `{{CLIENT}}`    | `{{CL_STACK}}` | —          | `{{CL_HTTP_PORT}}` | —          | UI |

> If service runtimes intentionally diverge (e.g. one service pinned to an older framework), state that explicitly here so no one "fixes" it.

## 4. Data flow — primary scenarios

For each main scenario, capture: trigger → which services touch it → what gets persisted → what gets emitted.

### 4.1 `{{SCENARIO_1_NAME}}` (e.g. user login)

1. `{{CLIENT}}` POSTs `{{ENDPOINT}}` with `{{PAYLOAD}}`.
2. `{{GATEWAY}}` validates JWT (or forwards anonymously) → routes to `{{SERVICE_1}}`.
3. `{{SERVICE_1}}` `{{WHAT_IT_DOES}}` → persists `{{ENTITY}}` to `{{SCHEMA}}`.
4. `{{SERVICE_1}}` publishes `{{EVENT_NAME}}` to `{{EVENT_BUS}}` (if applicable).
5. Response: `{{RESPONSE_SHAPE}}`.

### 4.2 `{{SCENARIO_2_NAME}}`

…

## 5. Bounded contexts

> One context = one team's scope, one schema, one deploy unit (usually).

| Bounded context | Owning service | Aggregates | Linked services (gRPC / events) |
|-----------------|----------------|------------|---------------------------------|
| `{{BC_1}}` | `{{SERVICE_1}}` | `{{AGG_1}}`, `{{AGG_2}}` | — |
| `{{BC_2}}` | `{{SERVICE_2}}` | `{{AGG_3}}` | calls `{{SERVICE_1}}.{{METHOD}}` |

## 6. Inter-service contracts

> Every cross-service call must be listed here. When you add a new `.proto` method (or REST equivalent), update this table in the same PR.

| Caller | Callee | Method / event | Purpose |
|--------|--------|----------------|---------|
| `{{SERVICE_A}}` | `{{SERVICE_B}}` | `{{Service.Method}}` | One-sentence purpose |

Conventions:

- gRPC service names follow `{{NAMING_CONVENTION}}` (e.g. `Hrm<Domain>ServiceX`).
- Breaking changes require: (1) additive field on proto, (2) consumer deploy first, (3) producer deploy. Never break a contract in a single PR.

## 7. Persistence

| Store | Used by | Why this store |
|-------|---------|----------------|
| `{{PRIMARY_DB}}` | `{{SERVICES_USING_IT}}` | Transactional, relational |
| `{{SECONDARY_STORE}}` | `{{SERVICES_USING_IT}}` | e.g. document, cache, search |
| `{{CACHE}}` | `{{SERVICES_USING_IT}}` | Session / read-through |

Rules:

- One service writes; others read **only via the owning service's API**.
- Schemas (`{{S1_DB}}`, `{{S2_DB}}`, …) are isolated; never put a service's tables in another service's schema.

## 8. Configuration & secrets

- **Local:** `appsettings.json` / `.env.local` (committed defaults).
- **Dev / staging / prod:** values injected from `{{SECRETS_STORE}}` at deploy time. Never commit secrets — see `08-deployment-cicd.md`.

## 9. Observability

- **Logs:** `{{LOG_STACK}}` (structured, correlation-id required).
- **Metrics:** `{{METRICS_STACK}}` (Prometheus / DataDog / …).
- **Traces:** `{{TRACING_STACK}}` (OpenTelemetry / Jaeger / …).
- **Dashboards:** `{{DASHBOARD_LINKS}}`.

## 10. Out of scope

> Explicitly call out what this knowledge base does NOT cover. Helps reviewers route questions.

- `{{OUT_OF_SCOPE_1}}` — handled by `{{OTHER_TEAM_OR_DOC}}`.
- `{{OUT_OF_SCOPE_2}}` — …
