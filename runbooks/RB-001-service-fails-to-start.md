---
id: RB-001
title: "Service won't start after deploy"
severity: sev2
trigger: "Vercel deployment fails to build, or the deployed site returns 404/500/DEPLOYMENT_NOT_FOUND after a push"
owner_service: "web"
related_alerts: []
related_integrations: []
last_drilled: ""
---

# RB-001 — Service won't start after deploy

<!-- BEGIN: runbook-001 -->

> **Trigger:** A push to the connected GitHub branch either fails to build on Vercel, or builds successfully but the deployed site returns `404 NOT_FOUND`/`DEPLOYMENT_NOT_FOUND`/`500` instead of serving normally.
> **Severity:** sev2 — a bad deploy goes straight to production traffic (no staging, no canary, no manual approval gate — `08-deployment-cicd.md §5`).
> **Scope note:** `ContentWrite` (`web`) deploys to **Vercel serverless** — there is no Kubernetes/container orchestrator, no pods, no `kubectl`. Every step below uses the Vercel dashboard/CLI, not an orchestrator command.

## 1. First moves (≤ 5 minutes)

- [ ] Open the Vercel project's **Deployments** tab and check the latest deployment's status (Building / Ready / Error).
- [ ] If the previous deployment was healthy, note it — you'll roll back to it in §3.1 rather than debugging under production pressure.

## 2. Diagnose (5–15 minutes)

Check, in order:

1. **Build logs** (Vercel dashboard → the failing deployment → "Build Logs"). The `vercel-build` script runs, in order: `prisma generate` (`postinstall`) → `scripts/sync-tfes.mjs` (`prebuild`) → `prisma generate && prisma db push && next build` (`build`) — a failure at any of these stages shows up here, not as a runtime error.
2. **`Root Directory` setting.** `liemch2/README.md` explicitly calls out that a wrong Root Directory (must be `web`, not the repo root) produces `404 NOT_FOUND`/`DEPLOYMENT_NOT_FOUND` even when the build itself looks fine.
3. **Runtime function logs** (Vercel dashboard → Deployment → "Functions" / "Logs" tab) if the build succeeded but requests are failing (`500`).
4. **Environment variables.** Confirm every var in `web/.env.example` is set in the Vercel project's Environment Variables UI: `DATABASE_URL`, `ADMIN_PASSWORD`, `SESSION_SECRET`, `NVIDIA_API_KEY` (+ optional `NVIDIA_BASE_URL`/`NVIDIA_MODEL`/`NVIDIA_REASONING_EFFORT`), `TAVILY_API_KEY`, `CRON_SECRET`, optional `FAL_KEY` (`08-deployment-cicd.md §7`). A missing one most often surfaces as a `500` at first request (e.g. `getSecret()` throwing in `web/src/lib/auth.ts` if `SESSION_SECRET`/`ADMIN_PASSWORD` are both unset).

Common causes:

```
Build log: "prisma db push" fails         ──► §3.2 Database / schema issue
Build log: prisma generate / next build fails  ──► §3.3 Dependency or code error
404 NOT_FOUND / DEPLOYMENT_NOT_FOUND       ──► §3.4 Root Directory / build didn't complete
500 on every request, build succeeded     ──► §3.5 Missing/wrong environment variable
Deploy succeeded, one specific feature 500s ──► check the relevant docs/features/*.md Known Limitations first
```

## 3. Mitigate

### 3.1 Roll back to the previous deployment

Vercel keeps every previous successful deployment. From the Deployments list, use **"Promote to Production"** on the last known-good deployment (or `vercel rollback` via the Vercel CLI, if installed — not confirmed as part of this team's workflow; `08-deployment-cicd.md §6.1`). There is no in-repo script for this — it's a manual dashboard action.

**Database caveat (read before rolling back):** rolling back the *application* does **not** roll back the database schema. Schema changes ship via `prisma db push` as part of every build (schema-first, forward-only) — there is no tracked migration history and no "down" migration. If the bad deploy already ran `db push` against production, the previous application version may not be compatible with the new schema. See `08-deployment-cicd.md §6.2` before assuming a rollback fully undoes a bad deploy.

### 3.2 Database / schema issue

`prisma db push` failing in the build log usually means either a genuine schema conflict (check the error against `prisma/schema.prisma`) or a transient connection issue to the Neon Postgres instance (`DATABASE_URL`). For anything `db push` can't express safely, this repo uses hand-written one-off SQL under `prisma/migrations/manual_*.sql` / `prisma/sql/*.sql` (`13-data-dictionary.md §6`) — check whether the failing change needed one of those instead of a plain schema edit.

> **Do not** attempt to hand-patch production schema under pressure without checking `13-data-dictionary.md §6`'s migration conventions first — Neon's SQL editor only accepts one statement at a time, and several existing scripts use `DO $$ ... EXCEPTION WHEN duplicate_object THEN NULL; END $$;` specifically to stay safely re-runnable.

### 3.3 Dependency or code error

Read the specific build-log failure — `npm run build`/`next build` errors are usually a type error or a genuinely broken import, reproducible locally with the same command (`08-deployment-cicd.md §9` pre-deploy checklist calls out running this locally first).

### 3.4 Root Directory / build didn't complete

Confirm the Vercel project's **Root Directory** setting is `web` (not the repo root) — this is the single most-called-out failure mode in `liemch2/README.md`. If it's already correct, re-check the build logs; a `404`/`DEPLOYMENT_NOT_FOUND` after a Root-Directory-correct project almost always means the build itself didn't finish successfully.

### 3.5 Missing/wrong environment variable

Cross-check every var in `web/.env.example` against the Vercel project's Environment Variables UI (`08-deployment-cicd.md §7`). A newly-added var that was added to code but not yet added to Vercel will pass the build (Next.js doesn't validate env vars at build time here) and then fail at first runtime use.

## 4. Resolve

- [ ] File a follow-up ticket linking the root cause.
- [ ] If a missing pre-deploy check would have caught this, add it to `08-deployment-cicd.md §9 Pre-deploy checklist`.
- [ ] If this was a schema-related failure, consider whether `08-deployment-cicd.md §6.2`'s open recommendation (gate schema changes behind a manual step instead of the automatic `vercel-build` chain) should finally be acted on.

## 5. Post-incident

- [ ] Blameless review within 3 business days.
- [ ] Update this runbook if any of §2's "common causes" was wrong or missing.
- [ ] If the rollback in §3.1 revealed a real app/schema incompatibility, document it here as a new known cause.

## 6. Known false positives

| Symptom | Why it's not a real fire | What to do instead |
|---------|---------------------------|-----------------------|
| Brief `404` immediately after clicking "Promote to Production" | Vercel's edge network propagation lag | Wait ~1 minute; re-check |
| `GET /health/integrations`/`GET /health/tavily` report `503` | NVIDIA/Tavily themselves are down, not a `web` deploy issue | See `06-integrations.md` per-integration Runbook tables and `docs/features/ops-health.md` instead of this runbook |
| Cron trigger (`/cron/auto-write`) returns `401` | Expected if `CRON_SECRET` isn't set and `NODE_ENV=production` — this is the designed behavior, not a deploy failure (`docs/features/content-auto-write.md`) | Confirm `CRON_SECRET` is actually intended to be set for this environment |

<!-- END: runbook-001 -->
