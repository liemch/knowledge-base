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
updated: '2026-08-03'
---
# Coding Conventions — ContentWrite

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

> `ContentWrite` is a single Next.js 16 App Router monolith (service `web`) — no separate backend project, no DI container, no repository interfaces. "Layers" are directory conventions, not compiled boundaries.

### Backend (route handlers + `src/lib/`)

```
src/app/api/<resource>/route.ts          (Route Handlers — HTTP boundary: parse request, call auth guard, call lib fn, shape JSON response)
   ↓ imports
src/lib/access.ts, src/lib/auth.ts       (Cross-cutting guards — requireUser/requireAdmin/assertCanX; auth.ts:96-121, access.ts:20-27,70-82)
   ↓
src/lib/<domain>/ (tfes/, image/, auto-write/)   (Domain logic — pipeline/workflow/quota/image-gen business rules, one folder per capability)
   ↓
src/lib/db.ts                             (Prisma singleton — the only place `PrismaClient` is constructed)
   ↓
src/generated/prisma/                     (Prisma-generated client/types — build artifact, never hand-edited; `prisma/schema.prisma:2-3` sets custom `output = "../src/generated/prisma"`)
```

Rules (evidenced, not aspirational):

- **Route handlers hold both HTTP translation and business logic** — there is no separate application-service layer. E.g. `src/app/api/articles/route.ts:49-146` (POST) resolves domain/format, computes quota, and writes to Prisma directly inside the handler. This is accepted for this codebase size; don't try to retrofit a service layer.
- **`src/lib/db.ts:19` (`export const prisma = ...`) is the single Prisma entry point.** No file outside `src/lib/db.ts` calls `new PrismaClient()` (verified — only match in `src/lib/db.ts:13`; all consumers `import { prisma } from "@/lib/db"`, 19 files).
- **Domain modules (`src/lib/tfes/`, `src/lib/image/`, `src/lib/auto-write/`) may import Prisma directly** — there's no domain/infra split enforced; e.g. `src/lib/tfes/digest.ts` and `src/lib/access.ts:2` both import `prisma` straight from `@/lib/db`.
- **No DTO mapping layer.** Route handlers `NextResponse.json()` the Prisma row (or a lightly-shaped subset via `select`, e.g. `src/app/api/articles/route.ts:22-37`) directly to the client. `src/app/api/users/route.ts:6-24` (`publicUser()`) is the one deliberate exception — a hand-written serializer that strips `passwordHash` before returning a `User` row.

### Frontend (`src/app/**/page.tsx` + `src/components/`)

```
src/app/<route>/page.tsx     (Route-level pages — one per URL, e.g. src/app/articles/[id]/page.tsx, src/app/dashboard/page.tsx)
src/components/*.tsx          (Flat, kebab-case, cross-feature components — NOT grouped into per-feature folders; 19 files directly under src/components/, e.g. approve-gate.tsx, pipeline-queue.tsx, fact-ledger-panel.tsx)
src/components/ui/            (Presentational primitives only — button.tsx, input.tsx)
src/lib/brand.ts               (Shared singleton-style config, imported directly, e.g. src/app/layout.tsx:4)
```

- There is no feature-folder convention — components live flat in `src/components/`, named by what they render (`article-image-studio.tsx`, `human-review-gate.tsx`), not grouped by domain folder.
- **No client-side API-client/singleton wrapper layer.** Pages/components call `fetch("/api/...")` directly, e.g. `src/app/login/login-form.tsx:22`, `src/app/series/page.tsx:36,50`, `src/components/users-admin-panel.tsx:33,54` (9 files call `fetch("/api/...")` directly).

## 2. Naming

| Thing | Convention | Example |
|-------|-----------|---------|
| Service repo / project | n/a — single monolith service `web`, no multi-service naming scheme | `web` (`package.json:2`) |
| DB schema | n/a — one Postgres DB, one `prisma/schema.prisma`; no per-domain schema split (single service owns everything) | `prisma/schema.prisma` |
| Prisma model (entity) | PascalCase, singular | `User`, `Article`, `Series`, `Digest`, `KnowledgeRecord`, `AutoWriteConfig`, `TfesDocument` (`prisma/schema.prisma:31,47,103,116,135,149,182`) |
| Prisma field | camelCase | `dailyArticleLimit`, `createdById`, `heroImageUrl` (`prisma/schema.prisma:39,90,67`) |
| Repository | n/a — no repository pattern; route handlers/lib call `prisma.<model>.*` directly (e.g. `src/app/api/articles/route.ts:19-38`) | — |
| Application service / Controller | n/a — Next.js App Router Route Handlers replace controllers; no application-service class layer | `src/app/api/articles/route.ts` (exports `GET`/`POST`) |
| Route Handler file | `src/app/api/<resource>/route.ts`; nested dynamic segment `src/app/api/<resource>/[id]/route.ts`; sub-action segment `src/app/api/<resource>/[id]/<action>/route.ts` | `src/app/api/articles/route.ts`, `src/app/api/articles/[id]/route.ts`, `src/app/api/articles/[id]/hero/route.ts`, `src/app/api/articles/[id]/actions/route.ts` |
| Auth/permission guard fn | `require<Role>()` — throws `AuthError` if session missing/insufficient role | `requireUser`, `requireAdmin` (`src/lib/auth.ts:96,115`) |
| Authorization assertion fn | `assertCan<Action><Entity>()` — throws `AuthError` on denial | `assertCanAccessArticle`, `assertCanCreateArticle` (`src/lib/access.ts:20,70`) |
| Value-normalizer fn | `resolve<Concept>()` — takes a raw/optional input, returns a validated domain value | `resolveDomainId`, `resolvePublishFormat`, `resolveWritingPrefs`, `resolveGallery` (`src/lib/tfes/domains.ts:106`, `src/lib/tfes/publish-formats.ts:92`, `src/lib/tfes/writing-prefs.ts:54`, `src/lib/image/gallery.ts:68`) |
| Type-guard fn | `is<Concept>Id()` — narrows `string \| null \| undefined` to a literal union | `isDomainId`, `isPublishFormatId` (`src/lib/tfes/domains.ts:102`, `src/lib/tfes/publish-formats.ts:99`) |
| Domain error class | `<Concept>Error extends Error` with a `status` field consumed by the route handler | `AuthError` (`src/lib/auth.ts:123-129`) |
| DTO — input/output | n/a — no DTO classes; route handlers inline-type the request body (`const body = (await request.json()) as {...}`, e.g. `src/app/api/articles/route.ts:54-62`) and return Prisma rows/selects directly | — |
| Permission key | n/a — authorization is coarse-grained role check (`UserRole.ADMIN` / `UserRole.EDITOR`, `prisma/schema.prisma:26-29`) plus ownership check (`createdById === user.userId`, `src/lib/access.ts:12-18`), not a `<Group>.<Resource>.<Action>` permission-key table | — |
| gRPC service | n/a — HTTP-only app (Next.js Route Handlers), no gRPC | — |
| Frontend component file | kebab-case filename, flat under `src/components/` (no per-feature folder) | `human-review-gate.tsx`, `pipeline-queue.tsx`, `fact-ledger-panel.tsx` (`src/components/`) |
| Frontend route (page) | `src/app/<route>/page.tsx`, dynamic `src/app/<route>/[id]/page.tsx` | `src/app/articles/[id]/page.tsx`, `src/app/dashboard/page.tsx` |

## 3. HTTP route prefix

| Service | Route prefix | Example |
|---------|--------------|---------|
| `web` | `/api/*` — flat, **no `/v1` or other version prefix** | `/api/articles`, `/api/articles/[id]`, `/api/users/[id]`, `/api/settings/auto-write` |

Confirmed by the full route inventory (`find src/app/api -name route.ts`, 22 files) — every route sits directly under `src/app/api/`, one folder level per path segment, none nested under a version segment. Treat the flat `/api/*` layout as deliberate; do not add a `/v1/` prefix to new routes without raising it as an ADR first (single-service app, no consumer versioning need identified in code).

- Mostly plural nouns for collections (`/api/articles`, `/api/users`, `/api/series`, `/api/digests`), singular for the config-style ones (`/api/editorial-memory`, `/api/health/*`).
- Verbs appear as a path segment for action-style sub-resources rather than query params, e.g. `POST /api/articles/[id]/actions`, `POST /api/articles/[id]/hero` (`src/app/api/articles/[id]/actions/route.ts`, `src/app/api/articles/[id]/hero/route.ts`) — the action itself is then disambiguated by an `action` field in the JSON body (see `src/app/api/articles/[id]/hero/route.ts:26,50`: `action?: "suggest" | "generate" | "remove" | "apply"`).
- IDs in path (`[id]` dynamic segment); filters/body data in the JSON request body or query string.

## 4. Schemas & migrations

- n/a (single schema) — one service, one Postgres DB, one `prisma/schema.prisma`; "each service owns one schema" doesn't apply since there is only one service.
- **Schema changes are applied schema-first via `prisma db push`, not tracked Prisma migrations.** Both `build` and `vercel-build` npm scripts run `prisma generate && prisma db push && next build` (`package.json:8-9`); `db:migrate` (`prisma migrate dev`, `package.json:13`) exists for local dev only and its output is not what ships.
- **One-off schema/data changes are checked in as hand-named SQL, not Prisma's timestamped migration folders.** Two patterns exist side by side:
  - `prisma/migrations/manual_<description>.sql` — run by hand in the Neon SQL console (e.g. `prisma/migrations/manual_users_quota.sql`, `manual_tfes_documents.sql`, `manual_writing_prefs.sql`).
  - `prisma/sql/<YYYYMMDD>_<verb>_<noun>.sql` — dated one-off scripts, several paired with an `npm run db:*` script (e.g. `prisma/sql/20260801_add_article_gallery_json.sql` ↔ `db:add-gallery` → `scripts/add-gallery-json.mjs`, `package.json:16`).
- Add new columns as nullable / with a `@default(...)` first (e.g. `dailyArticleLimit Int @default(3)`, `prisma/schema.prisma:39`), backfill via a `db:*` script, then tighten in a follow-up `prisma db push` — same intent as the template's guidance, just via `db push` instead of a generated migration file.
- > TODO (cần Core/BA): confirm whether `prisma db push` directly against production (no migration history, no rollback file) is the intended long-term workflow or a stopgap to replace once the schema stabilizes.

## 5. Error handling

This is the single most consistent convention in the codebase — **confirmed across all 22 route files / 30 `catch` blocks** (`grep -c "authErrorResponse(error)" src/app/api/**/route.ts` → 30 matches).

- **Standard route-handler shape:**
  ```ts
  export async function GET(...) {
    try {
      const user = await requireUser();      // or requireAdmin()
      // ... business logic, may throw AuthError via assertCanX() ...
      return NextResponse.json({ ...payload });
    } catch (error) {
      const res = authErrorResponse(error);
      if (res) return res;
      return NextResponse.json({ error: "Unauthorized" }, { status: 401 });
      // or, in routes with post-auth validation:
      // const message = error instanceof Error ? error.message : "Lỗi";
      // return NextResponse.json({ error: message }, { status: 400 });
    }
  }
  ```
  Verified in `src/app/api/articles/route.ts:16-47,49-146`, `src/app/api/articles/[id]/route.ts:11-141`, `src/app/api/users/route.ts:26-96`, `src/app/api/digests/route.ts:7-47`, `src/app/api/series/[id]/route.ts:7-88`, `src/app/api/settings/auto-write/route.ts:10-34`.
- **`AuthError` (`src/lib/auth.ts:123-129`) is the one domain-typed exception**, carrying a `status` field. `requireUser`/`requireAdmin` (`src/lib/auth.ts:96-121`) and `assertCanAccessArticle`/`assertCanCreateArticle` (`src/lib/access.ts:20-27,70-82`) are the only functions that throw it. `authErrorResponse(error)` (`src/lib/auth.ts:131-136`) is the single translator from `AuthError` → `Response`; every route calls it first in `catch`.
- **Error response shape is always `{ error: string }`**, with the status code set to match the failure: `401` (no/expired session), `403` (`AuthError` from an `assertCanX` ownership/role check), `404` (`{ error: "Not found" }` after a Prisma lookup miss, e.g. `src/app/api/articles/[id]/route.ts:17-19`), `409` (conflict, e.g. `src/app/api/users/route.ts:61-63` duplicate email), `429` (quota exceeded — `src/lib/access.ts:76-80`, surfaced with an extra `quota` field alongside `error` in `src/app/api/articles/route.ts:133-141`), `400` (post-auth validation failures, generic `error instanceof Error ? error.message : "Lỗi"` fallback, e.g. `src/app/api/articles/[id]/route.ts:106-111`). There is no envelope/wrapper type (`{ code, message, details }`) — always the bare `{ error }` object.
- **Two documented exceptions to the `requireUser`/`authErrorResponse` pattern**, both machine/public endpoints, not user sessions:
  - `src/app/api/health/integrations/route.ts:1-21` — no auth at all (public health check).
  - `src/app/api/cron/auto-write/route.ts:4-16,19-31` — its own `authorizeCron()` bearer-token check against `CRON_SECRET`/`x-vercel-cron`, because Vercel Cron can't hold a session cookie.
- **Cross-service (external API) calls** (Tavily, NVIDIA/OpenAI-compatible, image gen): failures are caught locally and turned into a result object (`{ ok: false, error }`) rather than thrown, e.g. `src/app/api/health/integrations/route.ts:7-14` (`pingTavily`/`pingNvidia`). No retry/resilience library is used — n/a; nothing like Polly/`p-retry` appears in `package.json` dependencies.
- **Frontend:** no central error interceptor exists — components `await fetch(...)` and branch on `res.ok` / read `body.error` themselves (e.g. `src/app/series/page.tsx:50` area, `src/components/users-admin-panel.tsx:33-54` area). Don't invent a shared interceptor without confirming with the team; document any new one here when it lands.

## 6. Logging

- **No structured logging library is used.** `package.json` has no `pino`/`winston`/equivalent dependency. Console logging is minimal and ad hoc — exactly one `console.error` call exists in the entire `src/` tree: `src/lib/tfes/tfes-docs.ts:67` (`console.error("[tfes-docs] hydrate failed:", msg)`).
- Prisma's own query logging is configured in `src/lib/db.ts:15` — `log: process.env.NODE_ENV === "development" ? ["error", "warn"] : ["error"]` — i.e. errors/warnings only, and only warnings in dev.
- No `correlationId` / request-id propagation was found anywhere in `src/`.
- > TODO (cần Core/BA): decide whether a structured logger (with `correlationId`/`userId`) is required before this app scales past its current single-editor-team usage, or whether Vercel's platform logs are considered sufficient. Not evidenced in code either way.

## 7. Tests

- **No automated test suite exists.** `find . -name "*.test.ts*" -o -name "*.spec.ts*"` (excluding `node_modules`) returns zero files, and no test runner (`jest`, `vitest`, `playwright`, etc.) appears in `package.json` `devDependencies`.
- The closest thing to a safety net is `next build`'s TypeScript typecheck (`tsconfig.json:7` `"strict": true`) and `eslint` (`package.json:12` `"lint": "eslint"`, config in `eslint.config.mjs` — extends `eslint-config-next/core-web-vitals` + `eslint-config-next/typescript`). Two historical commits fixed Vercel typecheck breaks (`97a3f27`, `0f6634a` in `git log`), confirming the build's typecheck is the actual regression gate today.

| Layer | Tool | Lives in | Naming |
|-------|------|----------|--------|
| Unit / Integration / E2E | n/a — not present | n/a | n/a |

- > TODO (cần Core/BA): is a test suite (unit/integration/E2E) planned, or is manual QA + `next build` typecheck + `eslint` the accepted bar for this app's current stage? Don't add a test framework choice to this doc until that's confirmed — record it here once decided.

## 8. Commits & branches

Evidenced from `git log` (HEAD `e486c531e0ef1ade0091891ada594920de23fd1e`, `git branch -a` shows only `main` / `origin/main` — no local feature branches, no `.github/` PR-template folder found):

- **No Conventional Commits prefix.** Every commit title in history is a capitalized, imperative one-sentence summary ending in a period — e.g. `Add multi-format publish, series, and weekly digest.` (`e486c53`), `Fix unreachable role comparison that broke Vercel typecheck.` (`97a3f27`), `Allow free-form avoid-formats input and break dry-opener soft-retry loops.` (`0d6ba11`). Do not introduce a `feat:`/`fix:` prefix scheme without confirming with the team first — it would break with the existing log.
- **Commit body is 1-2 sentences of what/why**, not a checklist — e.g. `e486c53`'s body: `Same TFES pipeline can emit blog/ADR/brief/etc; series groups articles with memory; digests pull high-score library pieces.`
- **Commits carry a `Co-authored-by: Cursor <cursoragent@cursor.com>` trailer** on AI-assisted commits (present on the 3 most recent commits inspected) — this app was bootstrapped/iterated with an AI coding agent (Cursor); keep this trailer convention if committing via an agent, per whatever this KB's own `.claude/skills/kb-commit` `[AI]`-tag policy resolves to for this project.
- **Branch naming:** n/a — no feature-branch naming convention is evidenced; the visible history is linear on `main`. Don't assume a `feature/<ticket>-slug` pattern is in use; confirm with the team before naming a new branch.
- **PR title/body convention:** n/a — no `.github/PULL_REQUEST_TEMPLATE.md` or merge-commit history to infer a PR body convention from. Follow this KB's own `/kb-commit` skill guidance for the KB repo; for the `web` source repo, mirror the commit-message style above (imperative one-liner + short what/why body) until the team documents otherwise.
- One logical change per commit still applies generally (not contradicted by the log — commits in `git log` each read as one coherent change), but "refactor + behavior change → two commits" is not something the history lets us confirm either way — treat as a reasonable default, not a documented rule.

## 9. PR checklist

- [ ] Builds locally (`npm run build`, i.e. `prisma generate && prisma db push && next build` — `package.json:8`)
- [ ] Tests pass — n/a, no test suite exists (see §7); skip this item until one is introduced
- [ ] Linter clean (`npm run lint`, i.e. `eslint` — `package.json:12`)
- [ ] Schema change applied via `prisma db push` and, if a backfill is needed, a matching `prisma/sql/<date>_<verb>_<noun>.sql` + `db:*` script added (see §4) — not a generated migration file
- [ ] Permission key added — n/a for this app; instead confirm any new route correctly calls `requireUser()`/`requireAdmin()` and, for per-row ownership, `assertCanAccessArticle`-style check (see §5)
- [ ] Knowledge base updated (manifest, service doc, diagram if behavior changed)
- [ ] CHANGELOG entry under `[Unreleased]`

## 10. What NOT to do

- **Don't call `new PrismaClient()` outside `src/lib/db.ts`.** Always `import { prisma } from "@/lib/db"` — verified as the exclusive pattern today (`src/lib/db.ts:13` is the only constructor call in `src/`).
- **Don't bypass the `requireUser()`/`requireAdmin()` + `authErrorResponse()` pattern in a new route handler** without a documented reason (the only two exceptions in the codebase — `src/app/api/health/integrations/route.ts` and `src/app/api/cron/auto-write/route.ts` — are a public health check and a bearer-secret cron endpoint; both are intentional and explained in §5).
- Don't bump framework / runtime versions silently — drift across services is often intentional. (No multi-service drift concern here since `web` is the only service, but don't silently bump `next`/`react`/`prisma` majors without checking `02-tech-stack.md`.)
- Don't introduce a new dependency without checking it into `02-tech-stack.md`.
- Don't add caching to "fix" a slow query — fix the query.
- **Feature flags:** no feature-flag mechanism was found anywhere in `src/` (no `featureFlag`/`FEATURE_FLAG` hits) — don't introduce one without discussing it first; this codebase ships behavior directly.
- Don't write comments that restate the code; write comments that explain *why* (the existing Vietnamese inline comments in `src/lib/access.ts`, e.g. line 11, follow this — they explain the business rule, not the syntax).

## 11. Cross-references

- New backend feature? → `playbooks/add-feature.md` (rewritten for this project's real single-file route-handler architecture — no separate layers to adapt around)
- New DB migration? → `playbooks/add-migration.md` (rewritten for this project's real `prisma db push` + hand-named SQL workflow — no generated migration files)
- New cross-service RPC contract → n/a — `playbooks/add-rpc-method.md` describes a gRPC/multi-service pattern that doesn't apply to this single HTTP-only monolith; ignore it for `web`
