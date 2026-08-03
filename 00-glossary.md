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
updated: '2026-08-03'
---
# Glossary — ContentWrite (ContentTechhub)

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
| `AI-TFES` | **AI Tech Forum Editorial System** — an external prompt/quality-standard framework (Spec v2.2 · Quality Standard v1.0 · Operating Prompt v1.0; layered model: Standard → Operating Prompt → State/Templates → Domain Profiles) for AI-assisted technical-content editing (`liemch2/AI-TFES/00-README.md:1-22`). ContentWrite's `web/` app is the **code implementation** of this framework: the `RESEARCH → INSIGHT → WRITE → FINALIZE` state machine in `src/lib/tfes/workflow.ts` runs the pipeline the AI-TFES package describes; `content/ai-tfes/*.md` is synced from the sibling `AI-TFES/` repo at build/dev time (`scripts/sync-tfes.mjs`). |
| `CWR` | Project short code (`project.code`) for ContentWrite in the manifest. (`_meta/manifest.yml:26`) |
| `NIM` | NVIDIA Inference Microservice — the hosted LLM endpoint the app calls via the `openai` SDK (OpenAI-compatible API), default model `openai/gpt-oss-120b`. (`src/lib/nvidia.ts:13-36`) |
| `JWT` | JSON Web Token — the session token format (library `jose`), `HS256`, carried in cookie `cth_session`, 7-day expiry, no server-side session table. (`src/lib/auth.ts:17-61`) |
| `CRON_SECRET` | Bearer-token secret that authenticates Vercel Cron calls to `/api/cron/auto-write` — **not** a user role, bypasses `requireUser`/`requireAdmin` entirely. (`src/app/api/cron/auto-write/route.ts:4-16`) |
| `RBAC` / permission-key | **Not implemented.** No formal permission/RBAC table exists anywhere in this codebase — every feature doc confirms authorization is only `role` (`ADMIN`/`EDITOR`) + ownership match (`createdById`). See §C below. |

## B. Frameworks & libraries

> List the *vocabulary* — not the version. Versions belong in `02-tech-stack.md`.

| Term | Meaning |
|------|---------|
| **Next.js (App Router)** | The single fullstack framework for the `web` service — HTTP endpoints live under `src/app/api/**/route.ts`, auth runs in an Edge Middleware (`src/middleware.ts`). |
| **Prisma** | ORM/query builder for PostgreSQL; schema at `prisma/schema.prisma`, generated client at `src/generated/prisma` (`prisma/schema.prisma:1-8`). |
| **PostgreSQL** | The only database; there is deliberately **no** `Session` table — sessions are stateless JWTs (`src/lib/db.ts`). |
| **jose** | JWT sign/verify library (`SignJWT`/`jwtVerify`) backing session cookies (`src/lib/auth.ts:1-2,42-51`). |
| **bcryptjs** | Password hashing library, `BCRYPT_ROUNDS=10` (`src/lib/auth.ts:1,8,25-34`). |
| **NVIDIA NIM (`chatCompletion`)** | The one LLM client used by every AI phase of the editorial pipeline — research synthesis, Insight Gate, drafting, AI review, fact-check, polish, reader-sim, digest generation, hero-image briefs, seed suggestions (`src/lib/nvidia.ts:266-310`). |
| **NVIDIA FLUX.1-dev** | Default text-to-image model for hero/inline article images, called via raw `curl` subprocess (not an SDK) (`src/lib/image/hero.ts:116-207`). |
| **fal.ai Qwen-Image** | Alternate text-to-image model (`model: "qwen"`), same call pattern as FLUX but no retry-on-blank logic (`src/lib/image/hero.ts:209-238`). |
| **Tavily** | Web search API — powers Research Phase 1 (≥3 independent sources), the operations health checks, and Seed Suggestions trend search (`src/lib/search.ts`). |
| **Vercel** | Deployment platform; `vercel.json` declares the Cron schedule (`0 2 * * *` UTC) that triggers Auto-Write; several routes are tuned around the Vercel Hobby-plan ~60s function limit despite declaring `maxDuration=300`. |

## C. Architectural patterns

> Only list patterns that apply. Delete what you don't use.

| Term | Meaning |
|------|---------|
| **Bounded Context** | 5 business boundaries in this system — `editorial-content`, `distribution`, `identity`, `administration`, `operations` — all owned by the single `web` service (there is no service split). (`_meta/manifest.yml:47-85`) |
| **Aggregate** | The core entity of a bounded context as listed in `_meta/manifest.yml#bounded_contexts[].aggregates` (e.g. `Article`, `Series`, `Digest`, `User`) — a business grouping label, not an enforced ORM/DDD aggregate-root pattern. (`_meta/manifest.yml:54-85`) |
| **No formal permission-key / RBAC** | Confirmed absent in every feature doc: authorization is always just `role` (`ADMIN`/`EDITOR`) via `requireUser()`/`requireAdmin()`, plus ownership match (`createdById === user.userId`) for owned resources. There is no permission-attribute/scope concept anywhere. (`src/lib/auth.ts:96-121`, `src/lib/access.ts`) |
| **Soft delete** | Only applies to `User`: `DELETE /users/:id` sets `active=false` rather than removing the row (comment confirms this at the route). `Article`/`Series`/`Digest` are hard-deleted instead. (`prisma/schema.prisma:37`, `docs/features/admin-users.md`) |
| **State machine (marker-in-text)** | The `Article` editorial pipeline (`WorkflowStep` + `ArticleStatus`) is driven by hidden HTML-comment markers embedded inside long-text fields (`researchBrief`, `insightGate`, `draft12`, …) rather than a normalized per-step table — see `src/lib/tfes/parser.ts:4-27`. |

## D. Domain terms — by bounded context

> Add one subsection per bounded context. Examples below.

### `editorial-content`

Owns aggregates `Article`, `AutoWriteConfig`, `KnowledgeRecord`. (`_meta/manifest.yml:48-58`)

| Term | Meaning |
|------|---------|
| `Article` | The core content aggregate: a post with a lifecycle status, a current pipeline step, and one text field per pipeline artifact (`researchBrief`, `insightGate`, `draft12`, `factCheck`, `knowledgeRecord`, `cleanPublish`, `heroBrief`, `deskJson`, …). (`prisma/schema.prisma:47-100`) |
| `ArticleStatus` (enum) | `DRAFT` — not yet run, or holding after a recoverable error, ready for the next `run-step`. `RUNNING` — actively being processed by the AI pipeline, not viewable/editable as final. `PUBLISH_READY` — pipeline finished (reader-sim passed or soft-passed); awaiting human `approve` or a direct `publish`. `APPROVED` — a human has approved (hero image + editorial score + review/fact-check acks all satisfied) but not yet published. `PUBLISHED` — live; `run-step` is hard-blocked from here on. `FAILED` — the pipeline hit a non-recoverable error (e.g. Insight Gate below threshold after all retries); NOT a dead end — `run-step` is still allowed to retry from here, unlike `PUBLISHED`. (`prisma/schema.prisma:10-17`, `src/lib/tfes/workflow.ts:446-450,598-613`) |
| `WorkflowStep` (enum) | `RESEARCH` — gather ≥3 independent sources via Tavily, then LLM verify+synthesize into `researchBrief`. `INSIGHT` — score the brief on the Insight Gate (L0–L3), then Decision, then Planning. `WRITE` — draft the article in two halves (Phase A/B), merged into `draft12`. `FINALIZE` — the longest chain: AI review → await-human → fact-check → build `cleanPublish` → polish → reader simulation → `PUBLISH_READY`. (`prisma/schema.prisma:19-24`, `src/lib/tfes/workflow.ts:393-417`) |
| Editorial Workflow (AI-Assisted) | The core state machine (`runWorkflowStep`) taking an `Article` from empty topic through Research/Insight/Write/Finalize to human approval and publish — the AI-TFES pipeline realized in code. (`docs/features/content-articles-workflow.md`, `src/lib/tfes/workflow.ts:438`) |
| Insight Gate | The quality gate scoring the research brief L0–L3 after the RESEARCH phase; below `L2` sends the article back to RESEARCH up to `MAX_GATE_RESEARCH_RETRIES=2` times before the article is marked `FAILED`. (`src/lib/tfes/workflow.ts:139-158,419-436,616-637`) |
| Human Review (`await-human`) | A hard-locking phase inside `FINALIZE`: the pipeline will not proceed until a human calls action `confirm-human-review`, acknowledging (`fixed`/`accept`) **every** finding the AI Editorial Review raised. (`src/lib/tfes/human-review.ts:145-154`, `src/lib/tfes/workflow.ts:1458-1502`) |
| Fact Ledger (per-article) | The "Fact-Check Ledger" — a parsed table of factual claims for **one specific article** that a human must resolve (`fixed`/`accept`) via action `save-fact-verdicts` before `approve` is allowed. **Distinct from, and not called by,** the cross-article "Editorial Memory" module below despite the similar naming. (`src/lib/tfes/fact-ledger.ts`, `src/lib/tfes/desk-state.ts`) |
| Editorial Memory | A memory accumulated **across** published articles (`KnowledgeRecord` + `Article`), surfaced as Related Angles + Desk Metrics, and injected as LLM context at the RESEARCH phase. Verified independent of the per-article Fact Ledger module above. (`src/lib/tfes/editorial-memory.ts`, `docs/features/content-editorial-memory.md`) |
| Related Angles | Suggestions of angles already covered by prior articles (via `KnowledgeRecord`/published `Article`/same-series articles), surfaced to an editor starting a new article to avoid duplicating a core argument. (`getRelatedAngles`, `src/lib/tfes/editorial-memory.ts:46-136`) |
| Desk Metrics | Editorial-desk throughput numbers: queue, publish-ready, awaiting-human-review, published, average editorial score — admin sees system-wide, a regular `EDITOR` sees only their own articles' metrics. (`getDeskMetrics`, `src/lib/tfes/editorial-memory.ts:138-195`) |
| Gold Sample | An opening-paragraph excerpt auto-appended to a Domain Profile document when a published article scores editorial ≥4, used as a "what good looks like" exemplar for future LLM writing. Capped at 8 auto-samples per Domain Profile. (`appendGoldSampleFromArticle`, `src/lib/tfes/workflow.ts:1619-1636`, `src/lib/tfes/editorial-memory.ts:256-328`) |
| Domain Profile | An AI-TFES config file (`04-Domain-Profiles/<domain>.md`) defining domain-specific writing guidance (engineering / soft-skills / product / ai-ml / security); Gold Samples are appended here. (`src/lib/tfes/domains.ts:115-117`, `liemch2/AI-TFES/00-README.md:46-51`) |
| Clean Publish (`cleanPublish`) | The final polished markdown body of an article — the text that actually gets published; hero/inline images are spliced into it as HTML-comment-marked image references. (`prisma/schema.prisma:65`, `src/lib/image/gallery.ts:96-157`) |
| Hero Image / Gallery | The cover ("hero", exactly one) plus inline illustration images (up to 4) attached to an article, capped at `MAX_ARTICLE_IMAGES=5` total, stored as a JSON blob (`galleryJson`) rather than a normalized table. (`docs/features/content-articles-hero-image.md`, `src/lib/image/gallery.ts:3`) |
| Auto-Write | The unattended scheduler that drives `source: "auto"` articles through the same Editorial Workflow state machine on a timer (or an admin's "Run now"), throttled by `maxPendingReview`. (`tickAutoWrite`, `src/lib/auto-write/runner.ts:295-504`, `docs/features/content-auto-write.md`) |
| `dailyArticleLimit` (quota) | Per-user daily cap on manually-created articles, counted in `Asia/Ho_Chi_Minh` time. > TODO (cần Core/BA): rationale behind the quota (anti-abuse? LLM cost control?) is not stated anywhere in code — only the mechanism is visible. (`prisma/schema.prisma:39`, `src/lib/access.ts:29-82`) |
| `source` (`"manual"` \| `"auto"`) | Marks whether an `Article` was created by a human via the CRUD endpoint or by the Auto-Write scheduler. (`prisma/schema.prisma:53`) |
| `publishFormat` | The output shape for an article: `blog` \| `field-note` \| `postmortem` \| `adr` \| `internal-brief` \| `thread-qa`; defaults to `"blog"`. (`prisma/schema.prisma:55`) |

### `distribution`

Owns aggregates `Series`, `Digest`. (`_meta/manifest.yml:59-65`)

| Term | Meaning |
|------|---------|
| `Series` | A named grouping of `Article`s along a theme/thread; unlike `Article`, it has **no** `createdById` — any logged-in user (any role) may edit or delete any series. (`prisma/schema.prisma:103-113`, `docs/features/content-series.md`) |
| `seriesOrder` | The reading-order position of an `Article` within its `Series`; auto-incremented on create, manually nulled by `DELETE /series/:id` (Prisma's `onDelete: SetNull` only clears `seriesId`, not this field). (`prisma/schema.prisma:88`, `src/app/api/series/[id]/route.ts:76-80`) |
| `Digest` | A weekly editorial newsletter that summarizes the highest-scoring (`editorialScore >= 4`) published articles from the last ~21 days, drafted by the LLM as a standalone document with its own `DRAFT`/`PUBLISHED` status. (`prisma/schema.prisma:116-133`, `docs/features/content-digests.md`) |
| `weekLabel` | The ISO week label (e.g. `2026-W31`) attached to a `Digest`. (`prisma/schema.prisma:120`) |

> TODO (cần Core/BA): the precise business distinction between `Series` (author-curated grouping, no ownership) and `Digest` (LLM-drafted weekly rollup) — and whether `Digest` is meant to reach readers outside the app (email/Slack) — isn't documented anywhere; code only shows that "publish" for a Digest just flips a DB status with no outbound delivery channel found (`docs/features/content-digests.md` Business Intent TODO).

### `identity`

Owns aggregate `User`. (`_meta/manifest.yml:66-71`)

| Term | Meaning |
|------|---------|
| `User` | The account/identity record — email + password hash + role + active flag + daily article quota. (`prisma/schema.prisma:31-45`) |
| `UserRole` (enum) | `ADMIN` — unrestricted: manages users, Auto-Write/TFES-Docs settings, no ownership limit on articles. `EDITOR` — can only act on articles/resources they own (where ownership applies), and is subject to `dailyArticleLimit`. (`prisma/schema.prisma:26-29`) |
| Session (JWT) | A stateless login session — signed HS256 JWT in cookie `cth_session`, 7-day expiry, **no** server-side session table or revoke mechanism before expiry. (`docs/features/auth-session.md`, `src/lib/auth.ts:36-61`) |
| `requireUser` / `requireAdmin` | The two auth-guard functions every route calls: `requireUser()` re-queries the DB for the current role/active flag on every call (never trusts the JWT payload alone); `requireAdmin()` = `requireUser()` + `role === ADMIN` check (`403` otherwise). (`src/lib/auth.ts:96-121`) |
| Bootstrap Admin | The mechanism that seeds (or migrates) the system's first `ADMIN` account from env vars `ADMIN_EMAIL`/`ADMIN_PASSWORD` — re-run on **every** `POST /auth/login` call, not just once. (`ensureBootstrapAdmin`, `src/lib/auth.ts:139-185`) |

### `administration`

Owns aggregates `User`, `AutoWriteConfig`, `TfesDocument`. (`_meta/manifest.yml:72-80`)

| Term | Meaning |
|------|---------|
| `admin.users` | ADMIN-only CRUD over user accounts: create, edit role/quota/active, reset a temporary password, soft-delete (`active=false`) — no public self-signup exists. (`docs/features/admin-users.md`) |
| `admin.settings` | One Settings page/manifest feature bundling 3 distinct config areas by deliberate choice: Auto-Write Config, TFES-Docs Override, Seed Suggestions. (`docs/features/admin-settings.md`) |
| `AutoWriteConfig` | The singleton config row (`id="default"`) controlling the Auto-Write scheduler: enabled flag, schedule mode/hours, domain rotation, seed topics, `maxPendingReview`, default word count/avoid-formats. (`prisma/schema.prisma:149-179`) |
| `TfesDocument` | A DB override for the runtime content of one AI-TFES `.md` file (prompt/domain-profile/template), limited to a 13-file hardcoded whitelist (`TFES_EDITABLE_DOCS`: 3 Prompts + 5 Domain Profiles + 5 Templates); at read time, DB override always wins over the on-disk file. (`prisma/schema.prisma:182-190`, `src/lib/tfes/tfes-docs.ts:9-23,32-34,132`) |
| Seed Topics / Seed Suggestions | Candidate article topics for Auto-Write — either hand-entered per domain, or proposed by a Tavily-trend-search + LLM pipeline that returns a preview (never auto-saved). (`src/lib/auto-write/suggest-seeds.ts`) |
| `maxPendingReview` | The ceiling on simultaneous `PUBLISH_READY` + awaiting-human-review articles; once reached, Auto-Write skips creating/running new articles until the queue drains. > TODO (cần Core/BA): why the default is `3` isn't stated in code. (`prisma/schema.prisma:164`, `src/lib/auto-write/runner.ts:335-358`) |

### `operations`

No dedicated aggregate. (`_meta/manifest.yml:81-85`)

| Term | Meaning |
|------|---------|
| `ops.health` | Two health-check endpoints confirming the Tavily and NVIDIA NIM integrations are alive, for an operations dashboard — deliberately scoped to just these two 3rd-party AI dependencies, not a general infra health-check (no DB/session-secret check). (`docs/features/ops-health.md`) |

## E. External systems

> Anything outside the codebase that the system talks to.

| System | Role | Protocol |
|--------|------|----------|
| NVIDIA NIM (chat completions) | LLM backing the entire editorial pipeline — research synthesis, Insight Gate, drafting, AI review, fact-check, polish, reader-sim, digest text, hero-image briefs, seed suggestions | REST, OpenAI-compatible, via `openai` SDK (`src/lib/nvidia.ts`) |
| NVIDIA FLUX.1-dev | Default text-to-image render for hero/inline article images | REST, called via raw `curl` subprocess (`src/lib/image/hero.ts:116-207`) |
| fal.ai Qwen-Image | Alternate text-to-image render (`model: "qwen"`) | REST, `curl` subprocess (`src/lib/image/hero.ts:209-238`) |
| Tavily | Web search — Research Phase 1 sourcing, `ops.health` checks, Seed Suggestions trend search | REST (`src/lib/search.ts`) |
| Vercel Cron | Triggers the Auto-Write tick on a schedule (`0 2 * * *` UTC) | HTTP `GET`/`POST` with bearer `CRON_SECRET` (`vercel.json:5-9`) |

## F. Environments

| Code | Meaning |
|------|---------|
| `local` | Developer machine — `NODE_ENV !== "production"` relaxes the `CRON_SECRET` check on `/cron/auto-write` and disables the `secure` cookie flag. |
| `dev` | Shared development environment. |
| `staging` | Pre-production — must set `NODE_ENV=production` explicitly, otherwise it inherits the same relaxed cron-auth behavior as `local` (flagged as a risk in `docs/features/content-auto-write.md` Known Limitations). |
| `prod` | Production on Vercel — `NODE_ENV==="production"` gates the cookie `secure` flag and enforces `CRON_SECRET` on the cron endpoint. |

---

**Maintenance:** Whenever an acronym shows up more than twice in the docs, add it here. If a term changes meaning, update the entry — don't fork a second definition.
