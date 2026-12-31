---
type: glossary
title: Glossary
description: Abbreviations, technical terms, and domain vocabulary used across the
  knowledge base.
tags:
- glossary
- terminology
- acronyms
- domain-vocabulary
audience: everyone
updated: '2026-06-21'
---
# Glossary — {{PROJECT_NAME}}

> Quick reference for abbreviations, technical terms, and domain vocabulary used throughout this knowledge base.
>
> **Usage:** Add a row whenever you introduce a new acronym or domain term anywhere in `00-` ... `08-` or `services/`. Aim for one canonical definition per term.

<!-- ─────────────────────────────────────────────────────────────────
     HOW TO FILL THIS FILE
     1. Replace `{{PROJECT_NAME}}` with the project name.
     2. Delete sections that don't apply (e.g. drop "ABP & DDD" if you
        aren't using ABP).
     3. Add new sections per domain area (one section per bounded context).
     4. Keep each entry to ONE sentence — link to deeper docs when needed.
     ───────────────────────────────────────────────────────────────── -->

## A. System acronyms

| Acronym | Meaning |
|---------|---------|
| `{{PROJECT_CODE}}` | Short code for the platform (e.g. `CRM`, `POS`, `BILL`) |
| `{{SCHEMA_PREFIX_1}}` | DB schema for `{{SERVICE_1}}` |
| `{{SCHEMA_PREFIX_2}}` | DB schema for `{{SERVICE_2}}` |
| `{{ROLE_PMO}}` | Project Management Office — example role |
| `{{ROLE_PM}}` | Project Manager — example role |
| `{{ROLE_DEV}}` | Developer |
| `{{ROLE_QA}}` | Quality Assurance |

## B. Frameworks & libraries

> List the *vocabulary* — not the version. Versions belong in `02-tech-stack.md`.

| Term | Meaning |
|------|---------|
| `{{FRAMEWORK_NAME}}` | One-line description (e.g. backend framework, ORM, gateway). |
| `{{ORCHESTRATOR}}` | How the stack is booted locally (e.g. Docker Compose, .NET Aspire, Tilt). |
| `{{GATEWAY}}` | The API gateway in use (e.g. Ocelot, Kong, Traefik, nginx). |
| `{{QUEUE}}` | Background job processor (e.g. Hangfire, Sidekiq, Celery). |
| `{{LOGGER}}` | Structured logging library (e.g. Serilog, Winston, Pino). |
| `{{EVENT_BUS}}` | Event-bus / message broker (e.g. Kafka, RabbitMQ, NATS). |
| `{{SECRETS_STORE}}` | Secret management (e.g. HashiCorp Vault, AWS Secrets Manager, Doppler). |
| `{{PUSH_NOTIF}}` | Push notification platform (e.g. Firebase FCM, APNs, OneSignal). |
| `{{IDP}}` | Identity provider for SSO (e.g. Keycloak, Auth0, Okta). |

## C. Architectural patterns

> Only list patterns that apply. Delete what you don't use.

| Term | Meaning |
|------|---------|
| **AggregateRoot** | The root entity of a DDD aggregate. |
| **Bounded Context** | A consistency boundary in the domain — one team typically owns one. |
| **Domain Event** | An event published from inside a transaction. |
| **Integration Event** | An event published across services (usually via the event bus). |
| **DTO** | Data Transfer Object — no business logic. |
| **CQRS** | Command/Query separation (only if you use it). |
| **Soft delete** | Logical delete via `IsDeleted` flag (vs. physical). |
| **Multi-tenancy** | Logical isolation by tenant — describe the strategy if used. |

## D. Domain terms — by bounded context

> Add one subsection per bounded context. Examples below.

### `{{BOUNDED_CONTEXT_1}}`

| Term | Meaning |
|------|---------|
| `{{ENTITY_1}}` | One-line description of the entity and its role. |
| `{{ENTITY_2}}` | … |

### `{{BOUNDED_CONTEXT_2}}`

| Term | Meaning |
|------|---------|

### `{{BOUNDED_CONTEXT_3}}`

| Term | Meaning |
|------|---------|

## E. External systems

> Anything outside the codebase that the system talks to.

| System | Role | Protocol |
|--------|------|----------|
| `{{EXTERNAL_SYSTEM_1}}` | What it does | REST / gRPC / SOAP / FTP / … |
| `{{EXTERNAL_SYSTEM_2}}` | … | … |

## F. Environments

| Code | Meaning |
|------|---------|
| `local` | Developer machine |
| `dev` | Shared development environment |
| `staging` | Pre-production |
| `prod` | Production |

---

**Maintenance:** Whenever an acronym shows up more than twice in the docs, add it here. If a term changes meaning, update the entry — don't fork a second definition.
