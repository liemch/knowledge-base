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
updated: '2026-08-03'
---
# Deployment & CI/CD — ContentWrite

> How the system gets from a developer's laptop to production: local boot, environments, build pipelines, deploy procedures, rollback.
>
> **Audience:** Anyone shipping code; on-call engineers needing to roll back.
>
> Filled 2026-08-03 from code (`liemch2/vercel.json`, `liemch2/web/vercel.json`,
> `liemch2/web/package.json`, `liemch2/README.md`) — HEAD `e486c531e0ef1ade0091891ada594920de23fd1e`.
> **This project has no CI pipeline and no container/orchestrator deployment** — it deploys
> directly to Vercel from a GitHub push. Most of the original template below (GitLab CI stages,
> Docker images, Kubernetes rollout, staged environments) does not apply; sections are rewritten
> to reflect what's actually there, not forced into the generic shape.

## 1. Environments

| Env | Hosts | Data | Purpose | Owner |
|-----|-------|------|---------|-------|
| `local` | developer laptop (`npm run dev`) | same PostgreSQL DB as prod, unless the developer points `DATABASE_URL` elsewhere (no seed-data/fixture DB found) | day-to-day dev | self |
| `prod` | Vercel (region `sin1`, per `web/vercel.json`) | live PostgreSQL (Neon/Vercel Postgres, per `.env.example` comment) | live traffic | self |

There is **no `dev`/`staging` environment** — this is a small, single-maintainer project with
just local + prod. `> TODO (cần Core/BA):` confirm whether a preview-deployment workflow (Vercel
auto-creates a preview URL per PR/branch) is used as a de-facto staging step — not verified in
this pass; if so, add a row for it here.

## 2. Local boot

```bash
# 1. Clone (rootDirectory for the app is `web`, see liemch2/README.md)
git clone https://github.com/liemch/contentwrite.git
cd contentwrite/web

# 2. Install deps (also triggers `prisma generate` via postinstall)
npm install

# 3. Set env vars — copy .env.example to .env and fill real values
cp .env.example .env

# 4. Push schema to the DB pointed at by DATABASE_URL (no separate migrate step in dev — see §7)
npm run db:push

# 5. Run the dev server
npm run dev   # NODE_OPTIONS='--dns-result-order=ipv4first' next dev
```

No docker-compose / local dependency stack exists — `DATABASE_URL` in `.env` must point at a
real reachable PostgreSQL instance (there is no local-only fixture DB).

### Pre-requisites

| Tool | Min version | Notes |
|------|-------------|-------|
| Node.js | not pinned (no `engines` in `package.json`) — match whatever Vercel's build uses | `package.json` has no `engines` field; confirm current Vercel default before assuming a version |
| npm | ships with Node | package manager used (`package-lock.json` present, not yarn/pnpm) |
| PostgreSQL | any version Prisma 7 + `@prisma/adapter-pg` supports | reachable via `DATABASE_URL`; no local Docker Postgres provided in-repo |

### Health-check

After boot, verify:

- `http://localhost:3000/api/health/integrations` → 200 (checks NVIDIA + Tavily reachability, no auth required — see `docs/features/ops-health.md`)
- `http://localhost:3000/api/health/tavily` → 200 (requires being logged in)
- `http://localhost:3000/login` loads and admin login succeeds (bootstrap-admin runs on first login per `ADMIN_PASSWORD`/`ADMIN_EMAIL` env vars — see `docs/features/auth-session.md`)

## 3. Build artifacts

| Artifact | Produced by | Stored in |
|----------|-------------|-----------|
| Next.js server/edge bundle | Vercel build (`next build`, triggered by `vercel-build` script) | Vercel's own build/deploy infrastructure — no external registry |
| Prisma Client | `prisma generate` (in `postinstall` and again in `build`) | generated into `src/generated/prisma` at build time, not committed |
| `content/ai-tfes/` | `scripts/sync-tfes.mjs` (in `prebuild`) — copies `../AI-TFES/` into `web/content/ai-tfes` | bundled into the Vercel build output |

There is **no Docker image, no container registry, no npm package published** — the only build
artifact is the Vercel deployment itself. Tag scheme: Vercel deployments are identified by git
commit SHA automatically; no separate app-level tagging.

## 4. CI pipeline

**There is no CI pipeline for this app** — confirmed by the absence of `.github/workflows/`,
`.gitlab-ci.yml`, or any other CI config in `liemch2/` (checked at repo root and `web/`). The
root `.gitlab-ci.yml` that exists in *this knowledge-base repo* belongs to the KB engine's own
merge-gate, not to the `ContentWrite` application — don't conflate the two.

Instead, **Vercel's git integration is the entire pipeline**: a push to the connected branch
triggers Vercel to run `vercel-build` (`prisma generate && prisma db push && next build`) and,
on success, deploy automatically. There is no separate lint/test/security-scan stage gating a
deploy — `npm run lint` exists but is not wired as a deploy gate anywhere in this repo (it would
need to be run manually or added as a Vercel "Ignored Build Step"/GitHub Action, neither of which
exists today).

**Notable operational risk (flag for whoever owns this):** `vercel-build` runs `prisma db push`
directly against whatever `DATABASE_URL` the deploy environment resolves to — i.e. **every
successful deploy pushes the current `schema.prisma` straight to the production database**, with
no separate migration-review step and no dry-run. See `03-conventions.md` for the broader
"schema-first, no tracked Prisma Migrate history" convention this implies.

## 5. Deploy procedure

### 5.1 Only environment: prod (via Vercel)

Deploy is automatic on push to the connected branch (see `liemch2/README.md` for the "Import
`https://github.com/liemch/contentwrite.git`, Root Directory = `web`" setup steps):

1. Push to GitHub.
2. Vercel detects the push, runs `vercel-build` (installs deps → `postinstall` runs `prisma
   generate` → `prebuild` runs `scripts/sync-tfes.mjs` → `prisma generate && prisma db push &&
   next build`).
3. On build success, Vercel deploys immediately — no manual approval gate exists in this repo's
   config (`web/vercel.json` has no protection rules configured).
4. `liemch2/README.md` explicitly warns: if the deployment shows `404 NOT_FOUND` /
   `DEPLOYMENT_NOT_FOUND`, it usually means the build didn't succeed or Root Directory isn't set
   to `web` — check the Vercel dashboard's Deployments tab.
5. After a schema change, the README also calls out running `npx prisma db push` manually
   against the production `DATABASE_URL` as a separate step if the automatic `vercel-build` push
   wasn't sufficient (e.g. for changes not yet reflected because of build caching).

There is no staging deploy, no canary, no blue-green, no manual approval step, and no automatic
smoke test — a bad deploy goes straight to production traffic.

## 6. Rollback

### 6.1 Application rollback

Vercel keeps every previous successful deployment and supports **"Promote to Production"** /
redeploying a prior deployment from the dashboard's Deployments list — this repo has no
in-repo script or CLI alias for it; it's a manual action in the Vercel UI (or `vercel rollback`
via the Vercel CLI, if installed — not confirmed as part of this team's workflow).

`> TODO (cần Core/DEV):` document the exact click-path / CLI command actually used once this
happens for the first time — not yet observed in this codebase.

### 6.2 Database rollback

**No migration rollback mechanism exists.** As noted in §4, schema changes ship via `prisma db
push` (schema-first, forward-only) plus hand-written one-off SQL under
`prisma/migrations/manual_*.sql` / `prisma/sql/*.sql` for anything `db push` can't express
safely. There is no tracked `prisma migrate` history to roll back with, and no "down" migration
convention observed in this repo. Rolling back the *application* to a previous deployment does
**not** roll back the database schema — if a bad deploy already ran `db push` against
production, undoing it means hand-writing a corrective SQL statement, not a scripted rollback.

**Recommendation (not yet implemented):** `> TODO (cần Core/DEV):` given the risk noted in §4
(every deploy pushes schema straight to prod), consider gating schema changes behind a
manually-run migration step instead of the automatic `vercel-build` chain, before this becomes a
production incident.

## 7. Configuration management

| Concern | Location |
|---------|----------|
| Env vars (all environments) | Vercel project's Environment Variables UI; local dev copies `.env.example` → `.env` |
| Full list of required env vars | `web/.env.example` — `DATABASE_URL`, `ADMIN_PASSWORD`, `SESSION_SECRET`, `NVIDIA_API_KEY`/`NVIDIA_BASE_URL`/`NVIDIA_MODEL`/`NVIDIA_REASONING_EFFORT`, `TAVILY_API_KEY`, `FAL_KEY`, `CRON_SECRET` |
| Secrets | Same Vercel env var store as config — no separate secrets manager (Vault/AWS SM) in use |
| Feature flags | none found — no feature-flag library/service in `package.json` or `src/` |

> This app has no environment-agnostic `appsettings.json`-style config file — all configuration
> is environment variables, read directly via `process.env.*` at the point of use (see
> `06-integrations.md` for where each integration's env var is read).

## 8. Observability hookup

There is **no logging/metrics/tracing backend wired up** (no Sentry/Datadog/OpenTelemetry/etc.
dependency in `package.json`, confirmed by `03-conventions.md`'s tech-stack review). The only
post-deploy operational signal available today is:

- `GET /api/health/integrations` and `GET /api/health/tavily` — real network health-checks
  against NVIDIA + Tavily (see `docs/features/ops-health.md`)
- Vercel's own dashboard (build logs, function invocation logs, basic analytics if enabled)

`> TODO (cần Core/BA hoặc Ops):` decide whether a logging/error-tracking service should be added
— see `11-observability.md` for the same gap noted from the SLO/alerting angle.

## 9. Pre-deploy checklist

- [ ] `npm run lint` passes locally (not enforced by a CI gate today — see §4)
- [ ] `npm run build` succeeds locally, including the `prisma db push` step against a
      non-production `DATABASE_URL` if you want to verify a schema change first
- [ ] CHANGELOG `[Unreleased]` updated if this repo adopts one (not currently in use in `liemch2` — only this KB has a CHANGELOG)
- [ ] Any new/changed Prisma model reviewed for backward compatibility, since `db push` applies
      immediately with no review gate
- [ ] Any new env var added to Vercel's Environment Variables UI *before* the deploy that needs it

## 10. Runbooks

| Symptom | Runbook |
|---------|---------|
| Deployment shows `404 NOT_FOUND` / `DEPLOYMENT_NOT_FOUND` | `liemch2/README.md` (Root Directory must be `web`; check Vercel Deployments tab for build failure) |
| Service won't start after deploy | `runbooks/RB-001-service-fails-to-start.md` |
| NVIDIA/Tavily integration down | `docs/features/ops-health.md`, `06-integrations.md` §2/§3 Runbook tables |
| Auto-write cron not firing | check `CRON_SECRET` env var + `web/vercel.json` cron schedule (`0 2 * * *`) — see `docs/features/content-auto-write.md` |
