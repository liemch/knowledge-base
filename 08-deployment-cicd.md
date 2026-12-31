---
type: operations
title: Deployment & CI/CD
description: 'How the system gets from a developer''s laptop to production: build,
  deploy, rollback.'
tags:
- deployment
- cicd
- rollback
- environments
audience: anyone shipping code, on-call engineers
updated: '2026-06-21'
---
# Deployment & CI/CD — {{PROJECT_NAME}}

> How the system gets from a developer's laptop to production: local boot, environments, build pipelines, deploy procedures, rollback.
>
> **Audience:** Anyone shipping code; on-call engineers needing to roll back.

<!-- ─────────────────────────────────────────────────────────────────
     HOW TO FILL THIS FILE
     Keep this file *operational*. If a step isn't actionable, cut it.
     Critical fields:
       - Exact commands (`{{CMD}}`) — not "run the build"
       - Environment-specific values in a table per env
       - Rollback procedure (must be runnable at 2am)
     ───────────────────────────────────────────────────────────────── -->

## 1. Environments

| Env | Hosts | Data | Purpose | Owner |
|-----|-------|------|---------|-------|
| `local` | developer laptop | seeded fixtures | day-to-day dev | self |
| `dev` | `{{DEV_HOSTS}}` | scrubbed copy of prod | integration tests | `{{TEAM}}` |
| `staging` | `{{STAGING_HOSTS}}` | snapshot of prod (refreshed `{{CADENCE}}`) | UAT, release rehearsal | `{{TEAM}}` |
| `prod` | `{{PROD_HOSTS}}` | live | live traffic | `{{TEAM}}` |

## 2. Local boot

```bash
# 1. Clone
git clone {{REPO_URL}}
cd {{REPO_DIR}}

# 2. Bring up dependencies (DB, cache, broker)
{{LOCAL_DEPS_CMD}}     # e.g. docker compose up -d

# 3. Apply migrations
{{MIGRATION_CMD}}      # e.g. dotnet ef database update

# 4. Run the stack
{{RUN_CMD}}            # e.g. dotnet run --project orchestrator
```

### Pre-requisites

| Tool | Min version | Notes |
|------|-------------|-------|
| `{{TOOL_1}}` | `{{V}}` | `{{NOTES}}` |
| `{{TOOL_2}}` | `{{V}}` | `{{NOTES}}` |
| `{{TOOL_3}}` | `{{V}}` | `{{NOTES}}` |

### Health-check

After boot, verify:

- `{{HEALTH_URL_1}}` → 200
- `{{HEALTH_URL_2}}` → 200
- `{{ORCHESTRATOR_DASHBOARD}}` accessible

## 3. Build artifacts

| Artifact | Produced by | Stored in |
|----------|-------------|-----------|
| `{{SERVICE_1}}` image | CI job `{{JOB_NAME}}` | `{{REGISTRY}}/{{REPO}}/{{SERVICE_1}}:{{TAG}}` |
| `{{SERVICE_2}}` image | CI job `{{JOB_NAME}}` | `{{REGISTRY}}/{{REPO}}/{{SERVICE_2}}:{{TAG}}` |
| `{{CLIENT}}` static bundle | CI job `{{JOB_NAME}}` | `{{BUCKET_OR_REGISTRY}}` |
| Migration SQL | CI job `{{JOB_NAME}}` | `{{ARTIFACT_LOCATION}}` |

Tag scheme: `{{TAG_SCHEME}}` (e.g. `{git-sha}` for prod, `latest` for local-only).

## 4. CI pipeline

> CI system: GitLab CI. Pipeline file: `{{PIPELINE_FILE}}` (e.g. `.gitlab-ci.yml`).

Stages:

1. **Lint / format** — `{{LINT_CMD}}`
2. **Build** — `{{BUILD_CMD}}`
3. **Unit tests** — `{{UNIT_TEST_CMD}}`
4. **Integration tests** — `{{INTEGRATION_TEST_CMD}}` (against ephemeral DB)
5. **Security scan** — `{{SCAN_CMD}}` (SAST + SCA)
6. **Package** — `{{PACKAGE_CMD}}` (Docker image / npm tarball / …)
7. **Push** — `{{PUSH_CMD}}` (registry / artifact store)
8. **Deploy dev** — automatic on `main`
9. **Deploy staging** — manual approval
10. **Deploy prod** — manual approval + change ticket

Failure policy:

- Build / test failures block the pipeline.
- Security scans surface critical findings but don't auto-block — owner reviews.

## 5. Deploy procedure

### 5.1 Dev / staging

Deploy is automatic on merge to `main`. The pipeline:

1. Tags the image with the commit SHA.
2. Updates the manifest in `{{DEPLOY_REPO_OR_TOOL}}`.
3. `{{ORCHESTRATOR}}` (e.g. Argo, Flux, Helm) reconciles.

### 5.2 Production

1. Cut release from `main` (tag `v{{X.Y.Z}}`).
2. CI builds release artifacts.
3. **Manual approval** in `{{CI_SYSTEM}}` from `{{ROLE}}`.
4. Pipeline applies migrations (in a separate, idempotent job).
5. Pipeline rolls services (one at a time, `{{STRATEGY}}` — rolling / blue-green / canary).
6. Smoke tests run automatically post-deploy.
7. On smoke-test failure → auto-rollback (see §6).

## 6. Rollback

### 6.1 Service rollback

```bash
# Identify previous good tag
{{LIST_RELEASES_CMD}}

# Pin to previous tag
{{ROLLBACK_CMD}} --service {{SERVICE}} --tag {{PREV_TAG}}
```

Time to roll back one service: target `{{N}}` min.

### 6.2 Database migration rollback

Migrations are **forward-only** unless explicitly designed to roll back.

- If a migration is purely additive (column added nullable, new table) → leave it; rollback the service.
- If a migration changed data semantics → rollback requires a forward "undo" migration (write before deploy, deploy with the rollback).

See `playbooks/add-migration.md`.

## 7. Configuration management

| Concern | Location |
|---------|----------|
| Service defaults (env-agnostic) | `appsettings.json` / `config/default.{json,yaml}` |
| Env-specific overrides | `appsettings.{env}.json` / `config/{env}.{json,yaml}` |
| Secrets | `{{SECRETS_STORE}}` — injected at deploy as env vars |
| Feature flags | `{{FLAG_PROVIDER}}` (e.g. GrowthBook, LaunchDarkly) — config, not deploy |

> Changing a feature flag is NOT a deploy. It does not require a release tag.

## 8. Observability hookup

After deploy, confirm:

- Logs flowing to `{{LOG_BACKEND}}` (`{{LOG_DASHBOARD_URL}}`)
- Metrics scraping by `{{METRICS_BACKEND}}` (`{{METRICS_DASHBOARD_URL}}`)
- Traces showing in `{{TRACE_BACKEND}}` (`{{TRACE_DASHBOARD_URL}}`)
- Alerts armed: `{{ALERT_LIST}}`

## 9. Pre-deploy checklist

- [ ] CHANGELOG `[Unreleased]` → tagged with version + date
- [ ] All migrations reviewed for backward compatibility
- [ ] gRPC / API consumers compatible with new contract
- [ ] On-call notified of change window
- [ ] Rollback path verified (image tag exists, DB script ready)

## 10. Runbooks

| Symptom | Runbook |
|---------|---------|
| Service won't start after deploy | `{{RUNBOOK_URL}}` |
| Migration blocked | `{{RUNBOOK_URL}}` |
| Gateway 502 | `{{RUNBOOK_URL}}` |
| Auth provider down | `{{RUNBOOK_URL}}` |
