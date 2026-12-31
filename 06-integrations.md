---
type: integration
title: External Integrations
description: Every system outside this codebase that we talk to, one section per integration.
tags:
- integrations
- external-systems
- credentials
audience: engineers integrating or rotating credentials
updated: '2026-06-21'
---
# External Integrations — {{PROJECT_NAME}}

> Every system *outside* this codebase that we talk to. One row per integration in §1; one section per integration below.
>
> **Audience:** Engineers integrating, debugging, or rotating credentials. Operators on-call when an external system breaks.

<!-- ─────────────────────────────────────────────────────────────────
     HOW TO FILL THIS FILE
     For each integration capture: PROTOCOL, AUTH, RETRY/TIMEOUT,
     OWNER, RUNBOOK. Skip anything that's already in the SDK docs —
     focus on what's specific to OUR usage.
     ───────────────────────────────────────────────────────────────── -->

## 1. Index

| # | System | Direction | Protocol | Used by | Owner / runbook |
|---|--------|-----------|----------|---------|-----------------|
| 1 | `{{EXTERNAL_1}}` | outbound | REST / OAuth2 | `{{SERVICE}}` | `{{TEAM}}` |
| 2 | `{{EXTERNAL_2}}` | inbound (webhook) | HTTP | `{{SERVICE}}` | `{{TEAM}}` |
| 3 | `{{EXTERNAL_3}}` | outbound | SMTP | notification | `{{TEAM}}` |
| 4 | `{{EXTERNAL_4}}` | outbound | gRPC | `{{SERVICE}}` | `{{TEAM}}` |

---

## 2. `{{EXTERNAL_1}}` — `{{ONE_LINE_PURPOSE}}`

<!-- BEGIN: integration-{{EXTERNAL_1_SLUG}} -->

**Used by:** `{{SERVICE}}` · `{{ANOTHER_SERVICE}}`
**Direction:** outbound
**Owner (external):** `{{TEAM_OR_VENDOR}}`
**Owner (internal):** `{{INTERNAL_OWNER}}`

### Endpoints we call

| Method | URL | Purpose |
|--------|-----|---------|
| GET | `{{BASE_URL}}/v1/{{path}}` | `{{PURPOSE}}` |
| POST | `{{BASE_URL}}/v1/{{path}}` | `{{PURPOSE}}` |

### Auth

- **Type:** OAuth2 client credentials
- **Token endpoint:** `{{TOKEN_ENDPOINT}}`
- **Stored in:** `{{SECRETS_STORE}}` path `{{VAULT_PATH}}` (never commit)
- **Rotation:** every `{{N}}` days; alert configured at `{{N-7}}` days

### Retry & timeout

| Setting | Value |
|---------|-------|
| Request timeout | `{{SECONDS}} s` |
| Retry policy | exponential backoff, `{{N}}` attempts |
| Circuit breaker | open after `{{N}}` consecutive failures for `{{T}}` |
| Idempotency key | `{{HEADER_OR_NONE}}` |

### Error handling

- `4xx` (non-401) → log + rethrow as `{{DomainException}}`, do not retry.
- `401` → refresh token once, retry once.
- `5xx` / timeout → handled by `{{RESILIENCE_LIB}}`; surfaces as `{{IntegrationUnavailableException}}` after retries.

### Test / sandbox

- Sandbox base URL: `{{SANDBOX_URL}}`
- Credentials: documented in `{{SECRETS_STORE}}` path `{{SANDBOX_VAULT_PATH}}`
- Known sandbox quirks: `{{QUIRK}}`

### Runbook

| Symptom | Likely cause | Fix |
|---------|--------------|-----|
| `{{EXTERNAL_1}}` returns 401 storm | token rotated externally | rotate from `{{SECRETS_STORE}}` |
| Sustained 5xx | external incident | check `{{STATUS_PAGE}}`, page `{{OWNER}}` |

<!-- END: integration-{{EXTERNAL_1_SLUG}} -->

---

## 3. `{{EXTERNAL_2}}` — `{{ONE_LINE_PURPOSE}}` (inbound webhook)

<!-- BEGIN: integration-{{EXTERNAL_2_SLUG}} -->

**Used by:** `{{SERVICE}}`
**Direction:** inbound (webhook)

### Endpoint we expose

- **URL:** `{{OUR_WEBHOOK_URL}}`
- **Authentication of caller:** `{{HMAC_SIGNATURE | mTLS | shared secret header}}`
- **Replay protection:** `{{timestamp + nonce store window}}`

### Events received

| Event | Action we take |
|-------|----------------|
| `{{event.type.1}}` | `{{action}}` |
| `{{event.type.2}}` | `{{action}}` |

### Verification

- Signature header: `{{X-Signature-256}}`
- Verification algorithm: `HMAC-SHA256({{secret}}, body)`
- Secret stored in: `{{SECRETS_STORE}}` path `{{VAULT_PATH}}`

### Idempotency

Webhook deliveries can arrive more than once. We dedupe on `{{eventId}}` for `{{N}}` hours in `{{DEDUPE_STORE}}`.

<!-- END: integration-{{EXTERNAL_2_SLUG}} -->

---

## 4. `{{EXTERNAL_3}}` — email (SMTP)

<!-- BEGIN: integration-smtp -->

**Used by:** notification service
**Direction:** outbound

| Setting | Value (per env) |
|---------|-----------------|
| Host | local: `mailhog:1025` · dev/staging: `{{SMTP_HOST}}` · prod: `{{SMTP_HOST_PROD}}` |
| Port | `{{SMTP_PORT}}` |
| TLS | required prod |
| From address | `{{FROM_ADDRESS}}` |

### Templates

Templates live in `{{TEMPLATE_LOCATION}}`. Variables use `{{##VAR_NAME##}}` syntax.

### Bounce / complaint handling

- Bounces handled by `{{BOUNCE_HANDLER}}` (inbound webhook or polling).
- Recipients with hard bounces are flagged `email_invalid=true`; the notification worker skips them.

<!-- END: integration-smtp -->

---

## 5. `{{EXTERNAL_4}}` — `{{ONE_LINE_PURPOSE}}`

<!-- BEGIN: integration-{{EXTERNAL_4_SLUG}} -->

…

<!-- END: integration-{{EXTERNAL_4_SLUG}} -->

---

## 6. Conventions

- **Don't share clients across integrations.** One typed client per system, lives in `Infrastructure/<system>/`.
- **No secrets in code.** Pull from `{{SECRETS_STORE}}`; in tests, use environment variables.
- **All outbound calls are wrapped** in `{{RESILIENCE_LIB}}` policies — never call `HttpClient.Send` directly from application code.
- **Network proxy:** Some environments require an outbound proxy. Honour `{{PROXY_OPTION}}` in config so the same code works behind and in front of the proxy.
