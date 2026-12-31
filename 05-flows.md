---
type: flow
title: End-to-End Flows
description: Sequence-level documentation of the major user / system flows, hop by
  hop.
tags:
- flows
- sequences
- end-to-end
audience: engineers debugging a scenario
updated: '2026-06-21'
---
# End-to-End Flows — {{PROJECT_NAME}}

> Sequence-level documentation of the major user / system flows. Each flow walks from the entry point (HTTP request, cron, event) through every service it touches.
>
> **Audience:** Engineers debugging a specific scenario. When something breaks, this file should let you find the failing hop in under five minutes.

<!-- ─────────────────────────────────────────────────────────────────
     HOW TO FILL THIS FILE
     Each flow is a section. For every flow:
       1. State the trigger (who/what starts it).
       2. List the steps as a numbered sequence.
       3. Show the Mermaid sequence diagram (or text equivalent).
       4. Call out the side effects (DB writes, events, notifications).
       5. Link to the entry-point file in code.

     Granularity tip: each flow should fit in one screen. If it doesn't,
     split it into sub-flows (Auth → "login", "refresh", "logout").
     ───────────────────────────────────────────────────────────────── -->

## Index of flows

| # | Flow | Trigger | Owning service(s) |
|---|------|---------|-------------------|
| 1 | [Authentication](#1-authentication) | User submits login | `{{AUTH_SERVICE}}` |
| 2 | [`{{FLOW_2}}`](#2-flow-2) | `{{TRIGGER}}` | `{{SERVICE}}` |
| 3 | [`{{FLOW_3}}`](#3-flow-3) | `{{TRIGGER}}` | `{{SERVICE}}` |
| 4 | [Notification dispatch](#4-notification-dispatch) | Event published | notification |
| 5 | [Background sync](#5-background-sync) | Cron | worker |

---

## 1. Authentication

<!-- BEGIN: flow-auth -->

**Trigger:** User posts credentials to `{{LOGIN_ENDPOINT}}`.
**Entry point:** `{{AUTH_SERVICE}}` → `AuthController.Login`

### Steps

1. Client POSTs `{{LOGIN_ENDPOINT}}` with `{username, password}`.
2. `{{AUTH_SERVICE}}` validates credentials against `{{IDENTITY_STORE}}`.
3. On success → issue access JWT + refresh token.
4. Client stores tokens in `{{CLIENT_STORAGE}}` (e.g. localStorage / HttpOnly cookie).
5. Subsequent requests carry `Authorization: Bearer <access>`.

### Sequence

```mermaid
sequenceDiagram
  participant C as {{CLIENT}}
  participant G as {{GATEWAY}}
  participant A as {{AUTH_SERVICE}}
  participant D as {{IDENTITY_STORE}}

  C->>G: POST {{LOGIN_ENDPOINT}}
  G->>A: forward
  A->>D: validate credentials
  D-->>A: ok / fail
  A-->>C: { access, refresh }
```

### Side effects

- Writes `LoginAudit` row in `{{SCHEMA}}.LoginAudits`.
- Increments `failed_attempts` counter on failure (locks account at `{{N}}` consecutive failures).

### Failure modes

| Symptom | Likely cause |
|---------|--------------|
| 401 immediately | Bad credentials or account locked |
| 503 from gateway | `{{AUTH_SERVICE}}` down — check `{{HEALTH_CHECK}}` |

<!-- END: flow-auth -->

---

## 2. `{{FLOW_2}}`

<!-- BEGIN: flow-{{FLOW_2_SLUG}} -->

**Trigger:** `{{TRIGGER}}`
**Entry point:** `{{ENTRY_FILE}}`

### Steps

1. …
2. …

### Sequence

```mermaid
sequenceDiagram
  …
```

### Side effects

…

<!-- END: flow-{{FLOW_2_SLUG}} -->

---

## 3. `{{FLOW_3}}`

<!-- BEGIN: flow-{{FLOW_3_SLUG}} -->

…

<!-- END: flow-{{FLOW_3_SLUG}} -->

---

## 4. Notification dispatch

<!-- BEGIN: flow-notification -->

**Trigger:** A domain event is published (e.g. `OrderApproved`).
**Entry point:** `{{NOTIFICATION_SERVICE}}` → event handler.

### Steps

1. Source service publishes `{{EVENT_NAME}}` to `{{EVENT_BUS}}`.
2. `{{NOTIFICATION_SERVICE}}` event handler enqueues a `Notification` row (`status=Pending`).
3. Worker picks up pending rows on `{{CRON}}`, resolves recipients, sends via `{{CHANNEL}}` (email / push / SMS).
4. Worker updates row to `Sent` or `Failed` with retry counter.

### Sequence

```mermaid
sequenceDiagram
  participant S as Source service
  participant B as {{EVENT_BUS}}
  participant N as {{NOTIFICATION_SERVICE}}
  participant W as Worker
  participant X as {{CHANNEL_PROVIDER}}

  S->>B: publish {{EVENT_NAME}}
  B->>N: deliver
  N->>N: persist Notification (Pending)
  W->>N: poll pending
  W->>X: send
  X-->>W: ok/fail
  W->>N: update status
```

<!-- END: flow-notification -->

---

## 5. Background sync

<!-- BEGIN: flow-sync -->

**Trigger:** Cron schedule (e.g. `0 */4 * * *`).
**Entry point:** `{{WORKER_FILE}}`

### Steps

1. Worker fetches the cursor (last successful sync timestamp) from `{{CURSOR_STORE}}`.
2. Calls `{{EXTERNAL_SYSTEM}}` API for records changed since the cursor.
3. Upserts into `{{LOCAL_TABLE}}`.
4. Advances cursor only after the batch commit succeeds.
5. Emits `{{SyncCompleted}}` event with batch size + duration.

<!-- END: flow-sync -->

---

## Conventions

- Every flow has an anchor `<!-- BEGIN/END: flow-<slug> -->` so it can be referenced from `_meta/manifest.yml`.
- Mermaid diagrams are preferred over ASCII because they render inline in GitLab.
- When a flow gets complicated enough to warrant its own page, move it to `diagrams/<flow>.md` and leave a short summary + link here.
