---
type: tech-stack
title: Tech Stack
description: Concrete dependency versions, why each was chosen, and known gotchas.
tags:
- tech-stack
- dependencies
- versions
audience: engineers
updated: '2026-06-21'
---
# Tech Stack — {{PROJECT_NAME}}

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

## 1. Runtimes & languages

| Tier | Runtime | Version | Notes |
|------|---------|---------|-------|
| Backend | `{{BACKEND_RUNTIME}}` | `{{BACKEND_VERSION}}` | `{{NOTES}}` |
| Frontend | `{{FRONTEND_RUNTIME}}` | `{{FRONTEND_VERSION}}` | `{{NOTES}}` |
| Tooling | `{{NODE_OR_PYTHON_OR_GO}}` | `{{TOOLING_VERSION}}` | Used by build scripts / codegen |

## 2. Backend frameworks

| Library | Version | Purpose | Why this choice |
|---------|---------|---------|-----------------|
| `{{FRAMEWORK_1}}` | `{{V1}}` | Web framework | `{{REASON}}` |
| `{{ORM}}` | `{{V}}` | Persistence | `{{REASON}}` |
| `{{DI}}` | `{{V}}` | Dependency injection | Default of `{{FRAMEWORK_1}}` |
| `{{VALIDATION}}` | `{{V}}` | Input validation | `{{REASON}}` |
| `{{MAPPER}}` | `{{V}}` | DTO ↔ entity mapping | `{{REASON}}` |
| `{{LOGGER}}` | `{{V}}` | Structured logging | `{{REASON}}` |
| `{{BACKGROUND_JOBS}}` | `{{V}}` | Background processing | `{{REASON}}` |
| `{{HTTP_CLIENT}}` | `{{V}}` | Outbound HTTP | `{{REASON}}` |

## 3. Frontend stack

| Library | Version | Purpose | Notes |
|---------|---------|---------|-------|
| `{{UI_FRAMEWORK}}` | `{{V}}` | UI rendering | e.g. React, Vue, Svelte |
| `{{BUILD_TOOL}}` | `{{V}}` | Build / dev server | e.g. Vite, Webpack, Turbopack |
| `{{LANG}}` | `{{V}}` | Language | TypeScript / JS / Flow |
| `{{STATE}}` | `{{V}}` | State management | Redux / Zustand / Pinia |
| `{{COMPONENT_LIB}}` | `{{V}}` | Component library | AntD / MUI / Chakra |
| `{{STYLING}}` | `{{V}}` | Styling | Tailwind / styled-components |
| `{{ROUTER}}` | `{{V}}` | Routing | |
| `{{HTTP_CLIENT}}` | `{{V}}` | API client | axios / fetch wrapper |
| `{{TEST_RUNNER}}` | `{{V}}` | Unit tests | Vitest / Jest |
| `{{E2E_RUNNER}}` | `{{V}}` | E2E tests | Playwright / Cypress |

## 4. Data stores

| Store | Version | Used by | Purpose |
|-------|---------|---------|---------|
| `{{PRIMARY_DB}}` | `{{V}}` | `{{SERVICES}}` | Transactional store |
| `{{DOC_DB}}` | `{{V}}` | `{{SERVICES}}` | Document / NoSQL |
| `{{CACHE}}` | `{{V}}` | `{{SERVICES}}` | Cache + queue |
| `{{SEARCH}}` | `{{V}}` | `{{SERVICES}}` | Full-text |

## 5. Inter-service & messaging

| Component | Version | Purpose |
|-----------|---------|---------|
| `{{RPC_FRAMEWORK}}` | `{{V}}` | Sync calls between services (e.g. gRPC) |
| `{{EVENT_BUS}}` | `{{V}}` | Async events (Kafka / RabbitMQ / SNS) |
| `{{GATEWAY}}` | `{{V}}` | Routing / aggregation |

## 6. Infrastructure & ops

| Component | Version | Purpose |
|-----------|---------|---------|
| `{{CONTAINER_RUNTIME}}` | `{{V}}` | Docker / containerd |
| `{{ORCHESTRATOR}}` | `{{V}}` | Kubernetes / Nomad / ECS |
| `{{IAC}}` | `{{V}}` | Terraform / Pulumi / CDK |
| `{{CI}}` | n/a | GitLab CI |
| `{{SECRETS_STORE}}` | `{{V}}` | Vault / AWS SM |
| `{{OBSERVABILITY_STACK}}` | `{{V}}` | Prometheus + Grafana + Loki / DataDog / … |

## 7. External integrations

| External | Protocol | Auth | Where it's used |
|----------|----------|------|-----------------|
| `{{EXTERNAL_1}}` | REST | OAuth2 | `{{SERVICE}}` |
| `{{EXTERNAL_2}}` | gRPC | API key | `{{SERVICE}}` |
| `{{EXTERNAL_3}}` | SMTP | basic auth | notification |

Details about each integration (endpoints, retry policy, error handling) belong in `06-integrations.md`.

## 8. Version drift policy

> When services intentionally run different versions of the same dependency, document the reason here so no one tries to unify them.

| Dependency | Service A version | Service B version | Why the drift |
|------------|-------------------|-------------------|----------------|
| `{{DEP}}` | `{{vA}}` | `{{vB}}` | `{{INTENTIONAL_REASON}}` |

## 9. Known gotchas

> Things that bit the team once and shouldn't bite us again.

- **`{{GOTCHA_1}}`** — `{{ONE_SENTENCE_DESCRIPTION}}`. Fix: `{{FIX}}`.
- **`{{GOTCHA_2}}`** — …

## 10. Upgrade tracker

| Dependency | Current | Target | Blocking | Owner |
|------------|---------|--------|----------|-------|
| `{{DEP}}` | `{{vC}}` | `{{vT}}` | `{{REASON}}` | `{{PERSON}}` |
