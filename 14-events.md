---
type: events
title: Events
description: 'Async event / topic catalog: producer, consumers, schema, retry / ordering
  semantics.'
tags:
- events
- topics
- async
- pubsub
audience: event publishers/subscribers, integrators
updated: '2026-06-21'
---
# Events — {{PROJECT_NAME}}

> Async event / topic catalog. One entry per published event with producer, consumers, schema, retry / ordering semantics.
>
> **Audience:** anyone publishing or subscribing to an event, anyone debugging a missed notification or a stuck consumer, integrators wiring an external system.

<!-- ─────────────────────────────────────────────────────────────────
     HOW TO FILL THIS FILE
     Every event in the system needs an entry here AND in
     _meta/manifest.yml#events. Mirror anchor ids on both sides.
     Per-event sections are anchored so an agent can update them
     deterministically (see _meta/scripts/gen-knowledge.py).
     ───────────────────────────────────────────────────────────────── -->

## 1. Conventions

- **Naming:** `<bounded-context>.<aggregate>.<past-tense-action>` — e.g. `orders.order.approved`. Past-tense because the event is a record of something that *already happened*.
- **Versioning:** payload schemas evolve additively. Add a new field with a default; never repurpose or remove a field. Breaking changes ship a new event id (e.g. `orders.order.approved.v2`).
- **Idempotency:** every consumer must tolerate duplicate delivery — events carry an `event_id` (uuid) and consumers dedupe by it for at least the broker's retention window.
- **Ordering:** by default, no ordering guarantees across partitions. If ordering matters, document the partition key.
- **Schema location:** every event has a schema file in the producer's repo (`schemas/events/<event-id>.json` or `.proto`). Path is recorded in the manifest `schema` field.
- **Domain vs integration:** `domain-event` is internal to one service; `integration-event` crosses service boundaries. Only integration events are listed here.

## 2. Catalog

| Event id | Kind | Producer | Consumers | Transport | Anchor |
|----------|------|----------|-----------|-----------|--------|
| `{{BC_1_ID}}.{{ACTION}}d` | integration-event | `{{SERVICE_1_ID}}` | `{{CONSUMER_LIST}}` | `{{EVENT_BUS_OR_NONE}}` | [`event-{{BC_1_ID}}-{{ACTION}}d`](#31-bc_1_idactiond) |
| `identity.user.created` | integration-event | `{{AUTH_SERVICE}}` | `{{NOTIFICATION_SERVICE}}`, `{{ANALYTICS_SERVICE}}` | `{{EVENT_BUS_OR_NONE}}` | [`event-identity-user-created`](#32-identityusercreated) |
| `notification.dispatched` | integration-event | `{{NOTIFICATION_SERVICE}}` | `{{ANALYTICS_SERVICE}}` | `{{EVENT_BUS_OR_NONE}}` | [`event-notification-dispatched`](#33-notificationdispatched) |

> Keep this table in sync with `_meta/manifest.yml#events`. The validator script flags drift.

## 3. Per-event detail

### 3.1 `{{BC_1_ID}}.{{ACTION}}d`

<!-- BEGIN: event-{{BC_1_ID}}-{{ACTION}}d -->

**Kind:** `integration-event`
**Producer:** `{{SERVICE_1_ID}}`
**Consumers:** `{{CONSUMER_LIST}}`
**Transport:** `{{EVENT_BUS_OR_NONE}}` topic `{{TOPIC_NAME}}`
**Partition key:** `{{KEY}}` (e.g. `aggregate_id` for per-aggregate ordering)
**Schema:** `{{schemas/events/{{BC_1_ID}}.{{ACTION}}d.json}}`
**Triggered by:** `{{AGG_1}}.{{Method}}()` after `{{state transition}}`.

**Payload (current version):**

```json
{
  "event_id": "uuid",
  "event_version": "1",
  "occurred_at": "iso-8601",
  "aggregate_id": "guid",
  "{{FIELD_1}}": "string",
  "{{FIELD_2}}": "int"
}
```

**Retry / delivery:**
- At-least-once delivery (broker default).
- Consumers must dedupe on `event_id` for ≥ `{{N}}` hours.
- Max retries before DLQ: `{{N}}`.
- DLQ topic: `{{TOPIC_NAME}}.dlq`.

**Backward-compatibility rules:**
- New optional fields allowed.
- Renames forbidden (ship as `vN+1`).
- Removed fields require all consumers to update first.

<!-- END: event-{{BC_1_ID}}-{{ACTION}}d -->

### 3.2 `identity.user.created`

<!-- BEGIN: event-identity-user-created -->

**Kind:** `integration-event`
**Producer:** `{{AUTH_SERVICE}}`
**Consumers:** `{{NOTIFICATION_SERVICE}}` (welcome email), `{{ANALYTICS_SERVICE}}` (cohort tracking)
**Transport:** `{{EVENT_BUS_OR_NONE}}` topic `identity.user.events`
**Partition key:** `user_id`
**Schema:** `schemas/events/identity.user.created.json`

```json
{
  "event_id": "uuid",
  "event_version": "1",
  "occurred_at": "iso-8601",
  "user_id": "guid",
  "email_hash": "sha256 of normalized email",
  "registration_source": "web | mobile | sso"
}
```

> **PII rule:** never publish raw `email` / `phone` in events — publish a hash and let consumers look up via the auth service if they need the raw value. See `07-security-permissions.md §6` and `13-data-dictionary.md §5`.

<!-- END: event-identity-user-created -->

### 3.3 `notification.dispatched`

<!-- BEGIN: event-notification-dispatched -->

**Kind:** `integration-event`
**Producer:** `{{NOTIFICATION_SERVICE}}`
**Consumers:** `{{ANALYTICS_SERVICE}}`
**Transport:** `{{EVENT_BUS_OR_NONE}}` topic `notification.events`
**Partition key:** `notification_id`

```json
{
  "event_id": "uuid",
  "event_version": "1",
  "occurred_at": "iso-8601",
  "notification_id": "guid",
  "channel": "email | sms | push",
  "outcome": "sent | failed",
  "attempt": 1,
  "lag_seconds": 12
}
```

<!-- END: event-notification-dispatched -->

## 4. DLQ handling

When an event lands in a `*.dlq` topic, on-call:

1. Inspect the message: `{{DLQ_INSPECT_CMD}}`.
2. Classify: poison message (bad payload) → fix in source service; transient → re-publish via `{{DLQ_REPLAY_CMD}}`.
3. Document recurring poison-message patterns in a runbook under `runbooks/`.

## 5. Anti-patterns

- ❌ Putting raw PII in an event payload — see `identity.user.created` for the hash pattern.
- ❌ Using events as RPC ("I'll publish a request, you publish a response"). Use gRPC for sync paths.
- ❌ Coupling consumers via event ordering across topics — they're not guaranteed.
- ❌ Renaming a field. Add a new one + deprecate the old, then remove only after all consumers updated.
- ❌ Producing an event from a non-transactional path — duplicate or missing events both happen.

## 6. Adding a new event

1. Define the payload schema in the producer's repo: `schemas/events/<event-id>.json`.
2. Append to `_meta/manifest.yml#events`.
3. Add a section in §3 above with the anchor `event-<bc>-<action>`.
4. Update consumers' service docs (`services/<id>.md §6`) with the subscription.
5. CHANGELOG `[Unreleased]` entry.

## 7. Pointers

- `_meta/manifest.yml#events` — machine-readable catalog.
- `_meta/manifest.schema.json#$defs/event` — schema for adding an event.
- `05-flows.md` — events embedded in end-to-end flows.
- `04-business-domain.md` — domain events that *might* (but don't have to) become integration events.
- `12-api-catalog.md §4` — the catalog view (subset of this file).
