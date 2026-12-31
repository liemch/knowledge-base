---
type: convention
title: Coding Conventions
description: The conventions we follow when adding code; on conflict, the codebase
  wins.
tags:
- conventions
- coding-standards
- style
audience: anyone writing a PR
updated: '2026-06-21'
---
# Coding Conventions — {{PROJECT_NAME}}

> The rules we follow when adding code. If something here disagrees with what's in the codebase, the codebase wins — update the doc.
>
> **Audience:** Anyone writing a PR. Reviewers cite section numbers from here in review comments.

<!-- ─────────────────────────────────────────────────────────────────
     HOW TO FILL THIS FILE
     This file is OPINIONATED — it tells contributors how to make
     choices the team already agreed on. Don't list every possible
     style rule; capture only:
       (1) The naming/layering rules a newcomer can't infer from code
       (2) The conventions a linter doesn't enforce
       (3) The cross-cutting choices (HTTP routes, permission keys, …)
     Lint/format rules belong in tool config, not here.
     ───────────────────────────────────────────────────────────────── -->

## 1. Layering

> Describe the layers, what each layer owns, and the direction of dependency.

### Backend

```
{{LAYER_PRESENTATION}}  (e.g. Controllers, gRPC handlers)
   ↓ depends on
{{LAYER_APPLICATION}}   (Application services / use-cases — orchestration only)
   ↓
{{LAYER_DOMAIN}}        (Entities, domain services, aggregates — business rules live here)
   ↓
{{LAYER_INFRA}}         (Repositories, EF Core, integrations)
```

Rules:

- **Domain has zero infrastructure dependencies.** No ORM imports in the domain project.
- **Controllers contain no business logic.** They translate HTTP ↔ application-service call.
- **DTOs never leak entities.** Map at the application-service boundary.

### Frontend

```
{{UI_LAYER}}      (Pages / routes — thin, route-level orchestration)
{{FEATURE_LAYER}} (Feature modules — one folder per business capability)
{{SHARED_LAYER}}  (Reusable hooks, components, utilities)
{{CORE_LAYER}}    (API clients, auth, error handling — singletons)
```

## 2. Naming

| Thing | Convention | Example |
|-------|-----------|---------|
| Service repo / project | `{{PROJECT_CODE}}-<domain>-<api|web|worker>` | `{{PROJECT_CODE_EXAMPLE}}-resource-api` |
| DB schema | `{{SCHEMA_PATTERN}}` | `RSR`, `ADM` |
| Entity class | PascalCase, singular | `Project`, `TicketRequest` |
| Repository | `I<Entity>Repository` | `IProjectRepository` |
| Application service | `<Entity>AppService` (suffix per framework) | `ProjectAppService` |
| Controller | `<Entity>Controller` | `ProjectController` |
| DTO — input | `Create<Entity>Dto`, `Update<Entity>Dto` | `CreateProjectDto` |
| DTO — output | `<Entity>Dto`, `<Entity>DetailDto` | `ProjectDto` |
| Permission key | `<Group>.<Resource>.<Action>` | `Resource.Project.Create` |
| gRPC service | `{{GRPC_NAMING_RULE}}` | `Hrm<Domain>Service<Entity>` |
| Frontend feature folder | kebab-case | `project-management/` |

## 3. HTTP route prefix

| Service | Route prefix | Example |
|---------|--------------|---------|
| `{{SERVICE_1}}` | `/{{PROJECT_CODE_LOWER}}/{{SERVICE_1}}/api` | `/crm/orders-service/api/orders` |
| `{{SERVICE_2}}` | `/{{PROJECT_CODE_LOWER}}/{{SERVICE_2}}/api` | … |

- Plural nouns for collections (`/projects`, not `/project`).
- Verbs only when an action can't be expressed as CRUD (`POST /projects/{id}/submit-plan`).
- IDs in path; filters in query string.

## 4. Schemas & migrations

- Each service owns exactly one DB schema. Never write to another service's tables.
- Migration files are checked in; never edit a migration after it's been applied to a shared environment.
- Migration naming: `{{TIMESTAMP}}_<verb><Noun>.cs` e.g. `20260520120000_AddTicketStatusIndex.cs`.
- Add new columns as nullable, backfill in a job, then make NOT NULL in a follow-up migration.

## 5. Error handling

- **Backend:** Throw domain-typed exceptions (`{{DomainException}}`) from the domain layer; let the framework map to HTTP status. Don't `try/catch` to swallow.
- **Cross-service:** Treat any non-2xx as retriable unless explicitly documented otherwise. Use `{{RESILIENCE_LIB}}` (e.g. Polly) at the boundary.
- **Frontend:** Surface errors through the central interceptor; don't `try/catch` inside components.

## 6. Logging

- Use structured logs only (`{{LOGGER}}`).
- Required fields on every log: `correlationId`, `userId` (if present), `serviceName`.
- Never log: passwords, tokens, PII (see `07-security-permissions.md`).
- Log levels:
  - `Error` → operator action required
  - `Warning` → degraded behavior the user can ignore
  - `Information` → state transitions worth keeping in prod
  - `Debug` → dev-only, off in prod

## 7. Tests

| Layer | Tool | Lives in | Naming |
|-------|------|----------|--------|
| Unit (backend) | `{{UNIT_TEST_TOOL}}` | `tests/{{Service}}.Tests/` | `<Method>_should_<expected_behavior>` |
| Integration | `{{INTEGRATION_TOOL}}` | `tests/{{Service}}.IntegrationTests/` | … |
| Unit (frontend) | `{{FE_UNIT_TOOL}}` | colocated `*.test.ts(x)` | … |
| E2E | `{{E2E_TOOL}}` | `e2e/` | One file per user journey |

- Every public application-service method has at least one happy-path + one failure test.
- Don't mock the DB at integration level — use a real ephemeral DB.

## 8. Commits & branches

- Branch naming: `{{BRANCH_PATTERN}}` (e.g. `feature/<ticket>-short-description`).
- Commit message: follow `{{COMMIT_CONVENTION}}` (e.g. Conventional Commits).
- One logical change per commit. Refactor + behavior change → two commits.
- PR title summarizes the change in one sentence; PR body lists what / why / test plan.

## 9. PR checklist

- [ ] Builds locally (`{{BUILD_CMD}}`)
- [ ] Tests pass (`{{TEST_CMD}}`)
- [ ] Linter clean (`{{LINT_CMD}}`)
- [ ] Migration added (if schema changed)
- [ ] Permission key added (if new resource/action)
- [ ] Knowledge base updated (manifest, service doc, diagram if behavior changed)
- [ ] CHANGELOG entry under `[Unreleased]`

## 10. What NOT to do

- Don't bump framework / runtime versions silently — drift across services is often intentional.
- Don't introduce a new dependency without checking it into `02-tech-stack.md`.
- Don't add caching to "fix" a slow query — fix the query.
- Don't add a feature flag for code you intend to keep.
- Don't write comments that restate the code; write comments that explain *why*.

## 11. Cross-references

- New backend feature? → `playbooks/add-feature.md`
- New cross-service contract? → `playbooks/add-rpc-method.md`
- New DB migration? → `playbooks/add-migration.md`
