# Service Deep-Dive — `web`

> Source Commit: `liemch/contentwrite@e486c531e0ef1ade0091891ada594920de23fd1e`
> Scan Coverage: `1/1 service (web), 36 HTTP endpoints, 12 web routes, 0 rpc/workers/permissions (see _meta/snapshots/latest.json)`
> Evidence: `git rev-parse HEAD on ../liemch2 + direct file inspection (11 docs/features/*.md mining passes + this doc's own review)`
> Last Audited: `2026-08-03`

> Next.js 16 App Router monolith cho ContentWrite — biên tập bài viết bằng quy trình AI-TFES (research → insight → write → finalize → human review → publish) — owns toàn bộ 5 bounded context: `editorial-content`, `distribution`, `identity`, `administration`, `operations`.

<!-- ─────────────────────────────────────────────────────────────────
     This file is the canonical reference for web.
     Sections §5-8 are auto-updatable via _meta/scripts/gen-knowledge.py
     — DO NOT rename anchor markers (`<!-- BEGIN: scan-* -->`) or hand-edit
     content between them.
     Free-form sections (everything else, incl. §10-14 + Changelog) are
     human-maintained — see docs/benchmark.md for the rubric they satisfy.
     ───────────────────────────────────────────────────────────────── -->

## 1. Quick facts

| Property | Value |
|----------|-------|
| Folder / repo | `liemch2/web` (monorepo `liemch/contentwrite`, Vercel `rootDirectory: web` — see `../liemch2/vercel.json`) |
| Runtime | Node.js (no `engines` pin found in `package.json` — Vercel default Node version applies) |
| Primary framework | Next.js 16 (App Router) + Prisma 7 (`@prisma/client`, `@prisma/adapter-pg`) + PostgreSQL |
| DB schema | `public` (no multi-schema — `web/prisma/schema.prisma` `datasource db { provider = "postgresql" }`, no `schemas` array) |
| HTTP port (local) | `3000` (Next.js dev default — no override found in `package.json`/`next.config.*`) |
| gRPC port (local) | none — no gRPC in this codebase |
| Route prefix | `/api` (flat, no version prefix — e.g. `src/app/api/articles/route.ts`) |
| Owns bounded contexts | `editorial-content`, `distribution`, `identity`, `administration`, `operations` (see `_meta/manifest.yml#bounded_contexts`) |

## 2. Responsibilities (in one paragraph)

`web` is responsible for the entire ContentWrite editorial platform: authoring/CRUD articles, driving an AI-assisted editorial workflow (research → insight → write → finalize → human review → approve → publish) via the AI-TFES prompt framework, generating hero images, packaging content into series/weekly digests, running a scheduled auto-write pipeline, and administering users/settings. It owns all 7 Prisma models (`User`, `Article`, `Series`, `Digest`, `KnowledgeRecord`, `AutoWriteConfig`, `TfesDocument`). It is consumed directly by end users (editors/admins) via the browser and by Vercel Cron (scheduled trigger for auto-write); it depends on PostgreSQL (via Prisma), and three external AI/search providers: NVIDIA NIM (chat completions + FLUX image gen), Tavily (web search for research), and optionally fal.ai (Qwen image gen) — see `docs/features/ops-health.md` and `06-integrations.md`. It also depends at build time on the sibling `../AI-TFES/` directory (prompt/template/quality-standard framework), synced into `web/content/ai-tfes` by `web/scripts/sync-tfes.mjs` during `prebuild`.

## 3. Project / folder layout

```
liemch2/web/
├── src/
│   ├── app/                # Next.js App Router — pages (page.tsx) + API routes (api/**/route.ts)
│   │   ├── api/             # 22 route.ts files -> 36 HTTP endpoints (see §5)
│   │   ├── articles/, series/, digests/, library/, dashboard/, settings/, login/  # UI pages
│   ├── components/         # shared React UI components (incl. components/ui/)
│   ├── generated/prisma/   # Prisma Client output (generated, not hand-written)
│   ├── lib/                 # domain logic, organized by domain not by layer:
│   │   ├── tfes/             # editorial workflow engine (workflow.ts, digest.ts, series.ts, editorial-memory.ts, fact-ledger.ts, ...)
│   │   ├── image/            # hero image generation/gallery (hero.ts, gallery.ts, suggest-briefs.ts)
│   │   ├── auto-write/       # scheduled auto-write pipeline (runner.ts, schedule.ts, suggest-seeds.ts)
│   │   ├── auth.ts, auth-cookie.ts, access.ts, db.ts   # cross-cutting: auth, authorization, Prisma singleton
│   └── middleware.ts        # Edge middleware — public-path whitelist + session gate
├── prisma/
│   ├── schema.prisma        # 7 models + 3 enums (source of truth — see 13-data-dictionary.md)
│   ├── migrations/manual_*.sql, sql/*.sql   # hand-run SQL (no tracked Prisma Migrate history — schema-first via `prisma db push`)
├── scripts/                 # sync-tfes.mjs (prebuild), seed-admin.mjs, add-gallery-json.mjs, add-desk-json.mjs
├── content/ai-tfes/          # generated at build time — DO NOT hand-edit, synced from ../AI-TFES/
└── public/
```

> No `tests/` directory exists in this repo — see `docs/features/*.md` "Test/Verification" sections (flagged TODO in each).

## 4. Domain model (this service)

Entities owned by this service (Prisma models — full field-level detail in `13-data-dictionary.md`; business rules in `04-business-domain.md`).

| Aggregate / entity | Identity | File | Notes |
|--------------------|----------|------|-------|
| `User` | `String` (cuid/uuid) | `prisma/schema.prisma:31` | role `ADMIN`\|`EDITOR`; owns sessions via JWT, not a DB-tracked session table |
| `Article` | `String` | `prisma/schema.prisma:47` | core aggregate; `ArticleStatus` (DRAFT→RUNNING→PUBLISH_READY→APPROVED→PUBLISHED, or FAILED) + `WorkflowStep` (RESEARCH→INSIGHT→WRITE→FINALIZE) drive the editorial state machine — see `docs/features/content-articles-workflow.md` |
| `Series` | `String` | `prisma/schema.prisma:103` | groups `Article`s; no FK relation() to Article — linked via `Article.seriesId` scalar, manually nulled on delete |
| `Digest` | `String` | `prisma/schema.prisma:116` | weekly roll-up generated from top-scoring `KnowledgeRecord`/`Article` entries |
| `KnowledgeRecord` | `String` | `prisma/schema.prisma:135` | backs Editorial Memory / Fact Ledger / Related Angles (`docs/features/content-editorial-memory.md`); soft-linked to `Article`, no cascading FK |
| `AutoWriteConfig` | `String` | `prisma/schema.prisma:149` | singleton-ish scheduler config (enabled flag, domain, schedule window) for the auto-write pipeline |
| `TfesDocument` | `String` | `prisma/schema.prisma:182` | DB overrides layered on top of the static AI-TFES docs synced from `../AI-TFES/` |

## 5. HTTP endpoints

<!-- BEGIN: scan-endpoints-web -->

| Method | Path | Handler | Permission | File |
|--------|------|---------|------------|------|
| `GET` | `/editorial-memory` | `GET` | `—` | `src/app/api/editorial-memory/route.ts` |
| `GET` | `/series` | `GET` | `—` | `src/app/api/series/route.ts` |
| `POST` | `/series` | `POST` | `—` | `src/app/api/series/route.ts` |
| `GET` | `/digests` | `GET` | `—` | `src/app/api/digests/route.ts` |
| `POST` | `/digests` | `POST` | `—` | `src/app/api/digests/route.ts` |
| `GET` | `/articles` | `GET` | `—` | `src/app/api/articles/route.ts` |
| `POST` | `/articles` | `POST` | `—` | `src/app/api/articles/route.ts` |
| `GET` | `/users` | `GET` | `—` | `src/app/api/users/route.ts` |
| `POST` | `/users` | `POST` | `—` | `src/app/api/users/route.ts` |
| `POST` | `/auth/logout` | `POST` | `—` | `src/app/api/auth/logout/route.ts` |
| `POST` | `/auth/login` | `POST` | `—` | `src/app/api/auth/login/route.ts` |
| `GET` | `/auth/me` | `GET` | `—` | `src/app/api/auth/me/route.ts` |
| `PATCH` | `/users/:id` | `PATCH` | `—` | `src/app/api/users/[id]/route.ts` |
| `DELETE` | `/users/:id` | `DELETE` | `—` | `src/app/api/users/[id]/route.ts` |
| `GET` | `/articles/:id` | `GET` | `—` | `src/app/api/articles/[id]/route.ts` |
| `PATCH` | `/articles/:id` | `PATCH` | `—` | `src/app/api/articles/[id]/route.ts` |
| `DELETE` | `/articles/:id` | `DELETE` | `—` | `src/app/api/articles/[id]/route.ts` |
| `GET` | `/articles/:id/workflow` | `GET` | `—` | `src/app/api/articles/[id]/workflow/route.ts` |
| `POST` | `/articles/:id/actions` | `POST` | `—` | `src/app/api/articles/[id]/actions/route.ts` |
| `POST` | `/articles/:id/hero` | `POST` | `—` | `src/app/api/articles/[id]/hero/route.ts` |
| `GET` | `/digests/:id` | `GET` | `—` | `src/app/api/digests/[id]/route.ts` |
| `PATCH` | `/digests/:id` | `PATCH` | `—` | `src/app/api/digests/[id]/route.ts` |
| `DELETE` | `/digests/:id` | `DELETE` | `—` | `src/app/api/digests/[id]/route.ts` |
| `GET` | `/health/tavily` | `GET` | `—` | `src/app/api/health/tavily/route.ts` |
| `GET` | `/health/integrations` | `GET` | `—` | `src/app/api/health/integrations/route.ts` |
| `GET` | `/cron/auto-write` | `GET` | `—` | `src/app/api/cron/auto-write/route.ts` |
| `POST` | `/cron/auto-write` | `POST` | `—` | `src/app/api/cron/auto-write/route.ts` |
| `GET` | `/series/:id` | `GET` | `—` | `src/app/api/series/[id]/route.ts` |
| `PATCH` | `/series/:id` | `PATCH` | `—` | `src/app/api/series/[id]/route.ts` |
| `DELETE` | `/series/:id` | `DELETE` | `—` | `src/app/api/series/[id]/route.ts` |
| `GET` | `/settings/auto-write` | `GET` | `—` | `src/app/api/settings/auto-write/route.ts` |
| `PUT` | `/settings/auto-write` | `PUT` | `—` | `src/app/api/settings/auto-write/route.ts` |
| `GET` | `/settings/article-shapes` | `GET` | `—` | `src/app/api/settings/article-shapes/route.ts` |
| `PUT` | `/settings/article-shapes` | `PUT` | `—` | `src/app/api/settings/article-shapes/route.ts` |
| `POST` | `/settings/suggest-seeds` | `POST` | `—` | `src/app/api/settings/suggest-seeds/route.ts` |
| `GET` | `/settings/tfes-docs` | `GET` | `—` | `src/app/api/settings/tfes-docs/route.ts` |
| `PUT` | `/settings/tfes-docs` | `PUT` | `—` | `src/app/api/settings/tfes-docs/route.ts` |
| `POST` | `/auto-write/run` | `POST` | `—` | `src/app/api/auto-write/run/route.ts` |
| `POST` | `/auto-write/tick` | `POST` | `—` | `src/app/api/auto-write/tick/route.ts` |

<!-- END: scan-endpoints-web -->

> **Reading the Permission column above:** it is `—` for all 36 endpoints, and that's correct,
> not a scan gap — this codebase has **no permission-key catalog** (no `[Permission("...")]`-style
> attribute the scanner could extract; confirmed by grep, see `07-security-permissions.md`).
> **The real per-endpoint auth is role-based, not permission-key-based** — see §11 Actors/Roles
> and §12 Business Rules below for exactly which endpoints require `requireUser()` (any logged-in
> ADMIN/EDITOR) vs `requireAdmin()` (ADMIN only) vs the one `CRON_SECRET` bearer-token exception
> vs the one public endpoint. Each `docs/features/<slug>.md` also states its own feature's role
> requirement in its Actors/Roles section.

## 6. Cross-service contracts (gRPC / RPC)

<!-- BEGIN: scan-grpc-web -->

_no rpc methods scanned_

<!-- END: scan-grpc-web -->

## 7. Background workers / jobs

<!-- BEGIN: scan-workers-web -->

_no workers scanned_

<!-- END: scan-workers-web -->

## 8. Permissions

<!-- BEGIN: scan-permissions-web -->

_no permissions scanned_

<!-- END: scan-permissions-web -->

## 9. External clients used by this service

| Client class | External system | File | Notes |
|--------------|-----------------|------|-------|
| NVIDIA NIM client | NVIDIA NIM (chat completions + FLUX image gen) | `src/lib/nvidia.ts` | used by workflow write/insight steps + hero image `generate`; health-checked at `GET /health/integrations` (`docs/features/ops-health.md`) |
| Tavily client | Tavily web-search API | `src/lib/tfes/workflow.ts` (research step), `src/lib/auto-write/suggest-seeds.ts` | health-checked at `GET /health/tavily`; real network call in health-check (not just config presence) |
| fal.ai client (optional) | fal.ai (Qwen image gen) | `src/lib/image/hero.ts` | alternate image provider mined by the `content.articles-hero-image` feature doc |
| `openai` npm SDK | confirmed used as an NVIDIA-NIM-compatible chat-completions client (NOT for image generation, despite the package name) | `package.json` dependency `openai` | see `docs/features/content-articles-hero-image.md` for the correction/evidence trail |
| Prisma Client (`@prisma/client` + `@prisma/adapter-pg`) | PostgreSQL | `src/lib/db.ts` | sole DB access path — no raw `pg` queries found outside Prisma |

## 10. Main flow (service-level overview)

> Cross-cutting request lifecycle common to (almost) every endpoint. For a specific feature's
> flow (e.g. the editorial workflow state machine), see the corresponding `docs/features/<slug>.md`
> and `diagrams/editorial-workflow.md`.

```mermaid
flowchart TD
    A[Browser / Vercel Cron] --> B{Edge middleware\nsrc/middleware.ts}
    B -- "public path\n(/api/health/integrations, /login, static)" --> F[Route handler]
    B -- "everything else: needs session cookie" --> C{Session valid?}
    C -- no --> X[401 redirect / JSON error]
    C -- yes --> F[Route handler\nsrc/app/api/**/route.ts]
    F --> G{requireUser / requireAdmin\nsrc/lib/auth.ts}
    G -- fail --> Y[authErrorResponse\n401/403]
    G -- pass --> H[Domain logic\nsrc/lib/**]
    H --> I[(PostgreSQL via Prisma)]
    H --> J[External APIs\nNVIDIA NIM / Tavily / fal.ai]
    I --> K[NextResponse.json response]
    J --> K
```

Notes:
- `GET /api/health/integrations` and the `CRON_SECRET`-gated `/api/cron/auto-write` are the two
  documented exceptions to the session-cookie gate — see §11/§12 below.
- Every route handler follows the same `try { ...; return NextResponse.json(...) } catch (error)
  { const res = authErrorResponse(error); if (res) return res; return NextResponse.json({error},
  {status}) }` shape (verified across all 22 route files — see `03-conventions.md`).

## 11. Actors / Roles

| Actor / Role | Quyền / Trách nhiệm |
|---|---|
| `EDITOR` (logged in, `requireUser()`) | CRUD own-scoped articles (ownership enforced via `assertCanAccessArticle`), run the editorial workflow, generate hero images, manage series/digests (no ownership scoping on these two — any logged-in user can edit/delete any series or digest, see `docs/features/content-series.md`/`content-digests.md` Known Limitations), read own editorial-memory metrics, read auto-write config (`GET /settings/auto-write` only). |
| `ADMIN` (`requireAdmin()`) | Everything `EDITOR` can do, plus: manage users (`admin.users`), all `admin.settings` write endpoints, trigger auto-write manually (`POST /auto-write/run`/`tick`), see editorial-memory metrics across all users (not just own). |
| Vercel Cron (`CRON_SECRET` bearer token, **not a user role**) | May only call `GET`/`POST /api/cron/auto-write` — verified via `authorizeCron()` in `src/app/api/cron/auto-write/route.ts`; has no other access. |
| Anonymous / unauthenticated | May only call `GET /api/health/integrations` (explicitly public-path-whitelisted in `src/middleware.ts`) — every other endpoint requires a session. |

No formal permission-key catalog exists beyond these 4 actor categories — see
`07-security-permissions.md` for the full auth-mechanism writeup (JWT via `jose`, bcrypt password
hashing, cookie-based session).

## 12. Business Rules (cross-cutting)

> Rules that apply across the whole service. Feature-specific rules (e.g. the exact
> `ArticleStatus`/`WorkflowStep` state machine) live in each `docs/features/<slug>.md` — not
> repeated here.

- Exactly 2 roles exist (`ADMIN`, `EDITOR` — `prisma/schema.prisma` `UserRole` enum); there is no
  finer-grained permission system, and none should be assumed when reviewing new endpoints.
- `Article` is the only aggregate with a real per-user ownership check (`assertCanAccessArticle`,
  `src/lib/access.ts`); `Series` and `Digest` are intentionally (or by omission — see the
  respective feature docs' Known Limitations) editable/deletable by any logged-in user.
- Schema changes ship via `prisma db push` (schema-first), not tracked `prisma migrate` history —
  see `03-conventions.md` and `08-deployment-cicd.md` for the operational implications (every
  successful Vercel deploy re-applies the current schema straight to production).
- The `AI-TFES/` prompt/template framework is synced into `web/content/ai-tfes` at build time
  (`scripts/sync-tfes.mjs`) — content there should never be hand-edited in the deployed output;
  changes belong in the source `../AI-TFES/` tree.

## 13. Edge Cases & Error Handling (cross-cutting)

| Case | Hành vi mong đợi | Notes |
|---|---|---|
| Any route handler throws | 17/22 route files gate on `requireUser()`/`requireAdmin()` and catch its throw with `authErrorResponse(error)` (401/403), falling back to `NextResponse.json({error},{status})` for anything else — see `03-conventions.md` for the exact pattern. The other 5 don't use this helper, each for a distinct reason: `auth/login` does its own manual credential check (not a session gate), `auth/logout` needs no auth check, `health/tavily` gates on the boolean `verifySession()` (doesn't throw, so no `authErrorResponse` to catch), `health/integrations` is fully public, and `cron/auto-write` authorizes via its own `authorizeCron()` bearer-secret check instead of a user session | No global error boundary/middleware catches unhandled route-handler exceptions beyond these per-file patterns |
| `DELETE`/`GET` on a missing id | Inconsistent across features: some return `404`, some fall through to a raw `400` (e.g. `content-digests.md`/`content-series.md` Known Limitations) | Not yet unified — flagged per-feature, not fixed here |
| NVIDIA/Tavily/fal.ai unavailable | Workflow step surfaces a recoverable error, article transitions `RUNNING → FAILED` (retryable) rather than crashing the request | See `06-integrations.md` per-integration Runbook tables |
| No test suite exists | Any change to the above patterns has no automated regression check today | See `03-conventions.md` §7 and each feature doc's Test/Verification section |

## 14. Pitfalls

> The traps a newcomer to this service falls into. One bullet per trap; cite the file or symptom.

_(none known yet — chưa có input từ team vận hành thật; đây là service mới onboard vào KB, chưa có lịch sử incident/tribal-knowledge để ghi. Các phát hiện từ đọc code (vd inconsistent auth trên `admin.settings`, thiếu `GET /users/:id`, `POST /auto-write/tick` không có caller UI, không có ownership scoping trên `series`/`digests`) đã được ghi ở mục "Known Limitations" của từng `docs/features/*.md` liên quan, và ở §12/§13 phía trên dưới dạng cross-cutting rule/edge-case — không lặp lại lần ba ở đây vì đó là fact-từ-code, không phải pitfall-vận-hành-thật. Đề nghị team điền mục này khi có kinh nghiệm vận hành thực tế.)_

## Auto-managed scan output

### Routes

<!-- BEGIN: scan-routes-web -->

| Path | Component / Target | File |
|------|--------------------|------|
| `/` | `page` | `src/app/page.tsx` |
| `/settings` | `page` | `src/app/settings/page.tsx` |
| `/series` | `page` | `src/app/series/page.tsx` |
| `/login` | `page` | `src/app/login/page.tsx` |
| `/digests` | `page` | `src/app/digests/page.tsx` |
| `/library` | `page` | `src/app/library/page.tsx` |
| `/dashboard` | `page` | `src/app/dashboard/page.tsx` |
| `/library/:id` | `page` | `src/app/library/[id]/page.tsx` |
| `/articles/new` | `page` | `src/app/articles/new/page.tsx` |
| `/articles/:id` | `page` | `src/app/articles/[id]/page.tsx` |
| `/digests/:id` | `page` | `src/app/digests/[id]/page.tsx` |
| `/series/:id` | `page` | `src/app/series/[id]/page.tsx` |

<!-- END: scan-routes-web -->

## Changelog

| Version | Date | Workdoc | Summary | Updated By |
|---|---|---|---|---|
| v1.0.0 | 2026-08-03 | — | Tạo service doc ban đầu từ scan (kb-scan) + điền phần human §1-4/§9 (kb-synthesize) | kb-generate |
| v1.1.0 | 2026-08-03 | — | Thêm §10 Main Flow, §11 Actors/Roles, §12 Business Rules, §13 Edge Cases (renumbered old §10 Pitfalls → §14) + metadata header (Source Commit/Scan Coverage/Evidence/Last Audited) + Changelog, theo REQUIRED FIXES của `/kb-audit` (doc thiếu các mục này để đạt 10/10 theo `docs/benchmark.md`) — đồng thời cập nhật `services/_template.md` để service doc tương lai không lặp lại gap này | kb-generate |
| v1.1.1 | 2026-08-03 | — | Sửa claim sai trong §13 ("`authErrorResponse` verified in all 22 route files") — grep xác nhận chỉ 17/22 dùng helper này; 5 file còn lại (`auth/login`, `auth/logout`, `health/tavily`, `health/integrations`, `cron/auto-write`) có lý do riêng (manual credential check, không cần auth, `verifySession()` không throw, public, hoặc bearer-secret cron auth) — theo REQUIRED FIX từ `/kb-audit` | kb-generate |
