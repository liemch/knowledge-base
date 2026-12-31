---
type: data-dictionary
title: Data Dictionary
description: One row per table / collection / stream, with per-column detail and PII
  classification.
tags:
- data
- tables
- columns
- pii
audience: query authors, data engineers, security reviewers
updated: '2026-06-21'
---
# Data Dictionary — {{PROJECT_NAME}}

> One row per table / collection / stream. Per-column detail goes inside the anchor block for each entity. Cross-references `04-business-domain.md` (conceptual model) and `07-security-permissions.md §6` (data classification).
>
> **Audience:** engineers writing queries, data engineers building pipelines, security reviewers checking PII handling.

<!-- ─────────────────────────────────────────────────────────────────
     HOW TO FILL THIS FILE
     For each entity create:
       - A row in §2 Inventory.
       - A section §3.x with anchor `data-<bc>-<aggregate>` listing
         every column + type + PII flag + nullability + indexing notes.
     The manifest entry mirrors the high-level row;
     the markdown anchor holds the column detail.
     Never inline real sample data — use representative fakes.
     ───────────────────────────────────────────────────────────────── -->

## 1. Conventions

- **Identity column** is named `Id` (or `id`) and is `Guid` unless the table is reference data (then `int`).
- **Audit columns** (`created_at`, `created_by`, `updated_at`, `updated_by`, `is_deleted`) come from the framework base class. They're not listed per-table — assume present unless `kind: stream`.
- **PII columns** are flagged in the column tables and listed again in §5 PII Inventory.
- **Soft delete** uses `is_deleted` flag, not physical removal. Queries must filter by default.

## 2. Inventory

| Entity id | Service | Schema | Table | Kind | Class | PII | Anchor |
|-----------|---------|--------|-------|------|-------|-----|--------|
| `{{BC_1_ID}}.{{AGGREGATE_1}}` | `{{SERVICE_1_ID}}` | `{{S1_DB}}` | `{{AGGREGATE_1}}` | table | internal | no | [`data-{{BC_1_ID}}-{{AGGREGATE_1}}`](#31-bc_1_idaggregate_1) |
| `identity.user` | `{{AUTH_SERVICE}}` | `{{AUTH_DB}}` | `Users` | table | confidential | yes | [`data-identity-user`](#32-identityuser) |
| `notification.notification` | `{{NOTIFICATION_SERVICE}}` | `{{NOTIF_DB}}` | `Notifications` | table | internal | no | [`data-notification-notification`](#33-notificationnotification) |

> Keep this table in sync with `_meta/manifest.yml#data_entities`. The validator script flags drift.

## 3. Entity details

### 3.1 `{{BC_1_ID}}.{{AGGREGATE_1}}`

<!-- BEGIN: data-{{BC_1_ID}}-{{AGGREGATE_1}} -->

**Service:** `{{SERVICE_1_ID}}`
**Schema / table:** `{{S1_DB}}.{{AGGREGATE_1}}`
**Conceptual model:** [`04-business-domain.md` §`{{BC_1_ID}}`](04-business-domain.md)
**Owning bounded context:** `{{BC_1_ID}}`

| Column | Type | Null? | PII | Notes |
|--------|------|-------|-----|-------|
| `Id` | `Guid` | no | — | Primary key |
| `{{FIELD_1}}` | `{{TYPE}}` | no | no | `{{NOTES}}` |
| `{{FIELD_2}}` | `{{TYPE}}` | yes | no | `{{NOTES}}` |
| `Status` | `{{StatusEnum}}` | no | no | See `04-business-domain.md` for transitions |

**Indexes:**
- `IX_{{AGGREGATE_1}}_{{FIELD_1}}` — `{{FIELD_1}}` (lookup by `{{FIELD_1}}`)
- `IX_{{AGGREGATE_1}}_{{FIELD_2}}_Status` — composite, filter by status + `{{FIELD_2}}`

**Foreign keys:**
- `{{FK_FIELD}} → {{OTHER_TABLE}}.Id`

**Notes:** `{{ANY_GOTCHAS}}`

<!-- END: data-{{BC_1_ID}}-{{AGGREGATE_1}} -->

### 3.2 `identity.user`

<!-- BEGIN: data-identity-user -->

**Service:** `{{AUTH_SERVICE}}`
**Schema / table:** `{{AUTH_DB}}.Users`
**Data class:** `confidential` (contains PII)
**Owning bounded context:** `identity`

| Column | Type | Null? | PII | Notes |
|--------|------|-------|-----|-------|
| `Id` | `Guid` | no | — | Primary key |
| `Email` | `string(256)` | no | **yes** | Unique; lower-cased on insert |
| `PhoneNumber` | `string(32)` | yes | **yes** | E.164 |
| `FullName` | `string(256)` | yes | **yes** | Display name |
| `PasswordHash` | `string(512)` | yes | — | Bcrypt; **never log** |
| `LastLoginAt` | `datetime` | yes | no | — |
| `IsDeleted` | `bool` | no | — | Soft delete (see §1) |

**PII columns:** `Email`, `PhoneNumber`, `FullName` (see §5).
**Indexes:** `UQ_Users_Email`, `UQ_Users_PhoneNumber`.
**Encryption at rest:** column-level for `PhoneNumber` (KMS).

<!-- END: data-identity-user -->

### 3.3 `notification.notification`

<!-- BEGIN: data-notification-notification -->

**Service:** `{{NOTIFICATION_SERVICE}}`
**Schema / table:** `{{NOTIF_DB}}.Notifications`

| Column | Type | Null? | PII | Notes |
|--------|------|-------|-----|-------|
| `Id` | `Guid` | no | — | |
| `RecipientUserId` | `Guid` | no | — | FK conceptual; cross-service so no DB FK |
| `Channel` | `enum` | no | — | `email` / `sms` / `push` |
| `Subject` | `string(256)` | yes | no | |
| `Body` | `text` | no | **maybe** | Rendered templates may contain user fields |
| `Status` | `enum` | no | — | `pending` / `sent` / `failed` |
| `RetryCount` | `int` | no | — | |

**Indexes:** `IX_Notifications_Status_CreatedAt` (worker query path).

<!-- END: data-notification-notification -->

## 4. Cross-service joins (forbidden)

Tables are **service-private**. A service may only read its own schema; cross-service data is fetched via gRPC / events.

| Pattern | What it should be |
|---------|-------------------|
| `SELECT … FROM {{AUTH_DB}}.Users JOIN {{ORDERS_DB}}.Orders` | Two separate calls; join in the app layer or via a denormalized read-model |
| Direct ETL into another service's schema | Publish an event; the consumer maintains its own copy |

## 5. PII inventory

> The authoritative list of columns containing PII. Every entry must match a column marked `PII: yes` in §3.

| Entity | Column | PII type | Encryption | Logging policy |
|--------|--------|----------|------------|----------------|
| `identity.user` | `Email` | identifier | DB-default at rest | hash for log correlation only |
| `identity.user` | `PhoneNumber` | identifier | column-level (KMS) | never log raw value |
| `identity.user` | `FullName` | identifier | DB-default | never log |
| `notification.notification` | `Body` | conditional (template-dependent) | DB-default | log subject only |

> Adding a PII column requires a parallel update to `07-security-permissions.md §6`.

## 6. Migration rules (recap)

- Add columns as nullable, backfill in a job, then `NOT NULL` in a follow-up migration. See `playbooks/add-migration.md`.
- Indexes are added concurrently in prod (`CREATE INDEX CONCURRENTLY` or equivalent).
- Dropping a column is a two-step deploy: first stop writes (deploy code), then drop in a follow-up migration.

## 7. Pointers

- `_meta/manifest.yml#data_entities` — machine-readable inventory.
- `_meta/manifest.schema.json#$defs/dataEntity` — schema for adding an entity.
- `04-business-domain.md` — conceptual aggregates (one-to-one with the *aggregate roots* here).
- `07-security-permissions.md §6` — data classification table.
- `services/<id>.md §4` — service-local view of its tables (subset of this file).
