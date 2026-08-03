---
type: domain
title: Business Domain
description: DDD bounded contexts, aggregates, entities, value objects, and the rules
  that constrain them.
tags:
- ddd
- bounded-context
- aggregates
- business-rules
audience: anyone writing business logic
updated: '2026-08-03'
---
# Business Domain — ContentWrite (ContentTechhub)

> DDD bounded contexts, aggregates, entities, value objects, and the **rules** that constrain them. This is the "what does the system actually mean" file.
>
> **Audience:** Anyone writing business logic. The code in the `Domain` layer should be reachable from this file, and vice versa.
>
> **Scope note (read first):** `ContentWrite` is a single-service monolith (`web`, Next.js 16 App Router, Prisma + PostgreSQL) — all 5 bounded contexts below live in one codebase, one process, one Postgres schema (`public`). There is no cross-*service* boundary (no gRPC, no separate deploys); "cross-context" below means cross-module within `web/src`, not cross-network. Aggregates are a **labeling convention** applied to existing Prisma models (`_meta/manifest.yml#bounded_contexts[].aggregates`) — there is no enforced ORM aggregate-root pattern (no repository interfaces, no domain events raised in-process); code accesses any model's Prisma client directly. Business rules below are populated where genuinely evidenced in code (validation, guard clauses, quota checks) with `file:line` citations; rows needing product/business rationale that isn't evidenced in code are marked `> TODO (cần BA)` rather than invented.

<!-- ─────────────────────────────────────────────────────────────────
     HOW TO FILL THIS FILE
     For each bounded context:
       1. State the context's purpose in one sentence.
       2. List its aggregates + their roots.
       3. List the ubiquitous language (terms that mean something
          specific in this context).
       4. List the business rules — each rule with an ID (BR-NNN)
          so requirements and tests can reference it.

     Tip: A "business rule" is something the system enforces (you'd
     write a test for it). "Display the date in EU format" is not a
     business rule; "an unapproved leave request cannot be evaluated"
     is.
     ───────────────────────────────────────────────────────────────── -->

## 1. Bounded-context map

```
┌──────────────────────────────┐     ┌──────────────────────────────┐
│      editorial-content        │     │        distribution          │
│  Owner: web                   │────►│  Owner: web                  │
│  Aggregates: Article,          │     │  Aggregates: Series, Digest   │
│  AutoWriteConfig,               │     └──────────────────────────────┘
│  KnowledgeRecord               │
└──────────────────────────────┘
        ▲               ▲
        │ owns articles │ configures via
        │               │
┌──────────────────────────────┐     ┌──────────────────────────────┐
│         identity              │     │       administration         │
│  Owner: web                   │◄────│  Owner: web                  │
│  Aggregates: User              │     │  Aggregates: User,            │
└──────────────────────────────┘     │  AutoWriteConfig, TfesDocument│
                                       └──────────────────────────────┘

┌──────────────────────────────┐
│         operations            │   (no aggregate — health-check only,
│  Owner: web                   │    reads config/status from the above)
└──────────────────────────────┘
```

Cross-context relationships (all in-process, same Prisma client — see `13-data-dictionary.md §4` for why cross-schema-join guidance doesn't apply here):

- `distribution → editorial-content`: **Series/Digest are built from published Article rows.** `Series.articles` is a real Prisma relation (`Article.seriesId`, `onDelete: SetNull`); `Digest.sourceJson` is a denormalized JSON snapshot of source articles with **no FK** — see §7 cross-context rule below.
- `administration → editorial-content`: **AutoWriteConfig (administration's config surface) drives editorial-content's auto-write scheduler.** `admin.settings` (administration feature) writes the config; `content.auto-write`'s `tickAutoWrite()` (editorial-content) reads it.
- `identity → *`: every other context depends on `User`/`UserRole` for `requireUser()`/`requireAdmin()` — see `07-security-permissions.md` for the auth mechanism itself (not repeated here).
- `operations → editorial-content, administration`: health-checks the external dependencies (NVIDIA, Tavily) that editorial-content's workflow and administration's seed-suggestions consume — read-only, no writes back.

---

## 2. `editorial-content` — AI-assisted article authoring, hero images, auto-write, and editorial memory

<!-- BEGIN: bc-editorial-content -->

**Owner service:** `web`
**Schema:** `public`
**Knowledge files:** `services/web.md`, `docs/features/content-articles-crud.md`, `docs/features/content-articles-workflow.md`, `docs/features/content-articles-hero-image.md`, `docs/features/content-auto-write.md`, `docs/features/content-editorial-memory.md`, `diagrams/editorial-workflow.md`

### Ubiquitous language

| Term | Meaning in this context |
|------|--------------------------|
| Article | The core content unit — see `00-glossary.md#article` for the full field-level definition. |
| AI-TFES | The prompt/quality-standard framework (`Article.researchBrief`/`insightGate`/`draft12`/`factCheck`/`knowledgeRecord`/`cleanPublish` fields correspond to its stages) — see `00-glossary.md#ai-tfes`. |
| Workflow step | `Article.currentStep` (`WorkflowStep` enum) — which AI-TFES stage a `RUNNING` article is currently in. |
| Quota | The per-user daily cap (`User.dailyArticleLimit`) on **manually created** articles — auto-write articles do not count against it (§ Business rules below). |
| Auto-write | The scheduled job (`AutoWriteConfig`) that creates `Article` rows with `source: "auto"` without a human initiating each one. |
| Editorial memory | The `KnowledgeRecord` table plus "related angles" query — a recall mechanism over past published articles, not a separate write path (see `docs/features/content-editorial-memory.md`). |

### Aggregates

| Aggregate root | Children / related | Identity | Notes |
|----------------|---------------------|----------|-------|
| `Article` | none (children were considered — `KnowledgeRecord`, `Digest.sourceJson` — but both reference `Article` by a bare id string, not a Prisma child relation) | `String` (`cuid()`) | The one aggregate with a real lifecycle/state machine — see below. `schema.prisma:47-100`. |
| `AutoWriteConfig` | — | `String`, literal `"default"` | Singleton by convention (id defaults to `"default"`) — **not** a DB-enforced singleton (no unique constraint blocks a second row; the app simply never inserts one). `schema.prisma:148-179`. |
| `KnowledgeRecord` | — | `String` (`cuid()`) | 1:1 with an `Article` via a bare `articleId` scalar — **no** Prisma `relation()`/FK, so referential integrity is app-enforced only (see 13-data-dictionary.md §3.3 Notes). `schema.prisma:135-146`. |

### Entities & value objects

```
Article                              (aggregate root)
├── id: String (cuid)
├── status: ArticleStatus            (value object — see lifecycle below)
├── currentStep: WorkflowStep?        (value object — only meaningful while status = RUNNING)
├── domain: String                    (free-text convention: engineering|soft-skills|product|ai-ml|security|rotate)
├── source: String                    (manual | auto — NOT an enum, plain string default "manual")
├── publishFormat: String              (blog|field-note|postmortem|adr|internal-brief|thread-qa — plain string)
├── researchBrief/insightGate/draft12/factCheck/knowledgeRecord/cleanPublish: String? (@db.Text)
│                                      — one field per AI-TFES pipeline stage output
├── heroImageUrl/heroImageModel/heroImageAlt/heroPromptUsed: String?
├── seriesId: String?  →  Series      (real FK, onDelete: SetNull)
└── createdById: String?  →  User      (real FK, onDelete: SetNull)
```

Full column-level detail (all 27 fields, PII flags, indexes): `13-data-dictionary.md §3.2`.

### Lifecycle / state machine

`Article.status` (`ArticleStatus` enum, `schema.prisma:10-17`) — real transitions, evidenced in `src/lib/tfes/workflow.ts`, fully diagrammed in `diagrams/editorial-workflow.md` §2 (Mermaid state diagram). Condensed:

```
DRAFT ──run-step──► RUNNING ──(RESEARCH→INSIGHT→WRITE→FINALIZE loop)──► PUBLISH_READY
  ▲                    │                                                      │
  │                    ├──recoverable error/needs another phase──► DRAFT      ├──approve──► APPROVED ──publish──► PUBLISHED
  │                    └──unrecoverable / Insight-Gate retries exhausted──► FAILED         │
  │                                                        │                              publish (skips approve) ──► PUBLISHED
  └────────────────────────── reset (any status, no guard) ┴──────────────────────────────────────────────────────────┘
```

- `currentStep` (`WorkflowStep`: `RESEARCH → INSIGHT → WRITE → FINALIZE`, `schema.prisma:19-24`) only has meaning while `status = RUNNING`; `INSIGHT → RESEARCH` is a real backward edge (Insight-Gate retry, `workflow.ts` L616-637), not a linear pipeline.
- `run-step` is blocked outright on `PUBLISHED` articles but explicitly **allowed** on `FAILED` ones (retryable) — `workflow.ts:446-450`.
- Two asymmetries worth knowing before changing this state machine (already flagged in `docs/features/content-articles-workflow.md` Known Limitations): `publish` can jump `PUBLISH_READY → PUBLISHED` directly, bypassing every `approve` validation (hero image present / editorial score 1-5 / review ack / fact-check ack); `reset` has **no status guard at all** — it can wipe a `PUBLISHED` article back to `DRAFT`.
- Allowed transitions are enforced procedurally inside `runWorkflowStep()`/`approveArticle()`/`publishArticle()`/`resetWorkflow()` (`src/lib/tfes/workflow.ts`) — there is no `Article.<method>()` domain method on a domain object; this is a plain data model with application-service-level enforcement, not a rich domain model.

### Business rules

| ID | Rule | Enforced where |
|----|------|-----------------|
| `BR-001` | A user may only view/edit/delete an `Article` they created, unless they are `ADMIN` (who see/manage every article) | `canAccessArticle()`/`assertCanAccessArticle()`, `web/src/lib/access.ts:12-27` |
| `BR-002` | A user cannot create more **manually-authored** (`source: "manual"`) articles than their `User.dailyArticleLimit`, counted per calendar day in `Asia/Ho_Chi_Minh` — `source: "auto"` articles never count against this quota | `countArticlesCreatedToday()` (`web/src/lib/access.ts:45-54`) + `assertCanCreateArticle()` (`:70-82`); called from `POST /articles`, `web/src/app/api/articles/route.ts:52` |
| `BR-003` | A user whose `dailyArticleLimit` is `0` cannot create any article at all (`403`, distinct from "quota used up" which is `429`) | `web/src/lib/access.ts:72-74` |
| `BR-004` | `dailyArticleLimit` is clamped to the range `[0, 100]` whenever an admin sets it — no rejection, silently clamped | `web/src/app/api/users/route.ts:68`, `web/src/app/api/users/[id]/route.ts:70` |
| `BR-005` | Auto-write skips creating a new article once the count of "pending review" articles (`PUBLISH_READY` + awaiting human review) reaches `AutoWriteConfig.maxPendingReview` — logs a skip reason instead of erroring | `web/src/lib/auto-write/runner.ts:340-356` |
| `BR-006` | `AutoWriteConfig.maxPendingReview` is clamped to `[1, 20]` on write | `web/src/lib/auto-write/runner.ts:143` |
| `BR-007` | Deleting an `Article` also deletes its `KnowledgeRecord` (application-level cascade — there is no DB `ON DELETE CASCADE` here since `KnowledgeRecord.articleId` is a bare scalar) | `web/src/app/api/articles/[id]/route.ts:124-125` |
| `BR-008` | No soft delete anywhere in this bounded context — `Article`/`KnowledgeRecord`/`AutoWriteConfig` deletes are physical DB deletes | `13-data-dictionary.md §1` |

> TODO (cần BA): the *business rationale* behind the specific numeric defaults above (`dailyArticleLimit` default `3`, `maxPendingReview` default `3`, clamp bounds `0-100`/`1-20`) is not evidenced in code — these are implementation-chosen defaults, not something derivable from source alone. Confirm with product before treating them as intentional business policy vs. arbitrary starting values.

<!-- END: bc-editorial-content -->

---

## 3. `distribution` — packaging and distributing already-edited content

<!-- BEGIN: bc-distribution -->

**Owner service:** `web`
**Schema:** `public`
**Knowledge files:** `services/web.md`, `docs/features/content-series.md`, `docs/features/content-digests.md`

### Ubiquitous language

| Term | Meaning in this context |
|------|--------------------------|
| Series | A named grouping of articles by topic/theme (`slug`-addressed). |
| Digest | A weekly roundup composed from high-scoring published articles, rendered as markdown by an LLM call. |
| Week label | `Digest.weekLabel` — an ISO-week-ish label (`YYYY-WW`) generated by `currentWeekLabel()`, not a Prisma-native type. |

### Aggregates

| Aggregate root | Children / related | Identity | Notes |
|----------------|---------------------|----------|-------|
| `Series` | `Article[]` (real Prisma relation) | `String` (`cuid()`) | `schema.prisma:102-113`. |
| `Digest` | none (`sourceJson` is a denormalized JSON array of `{articleId, title, score}`, **no FK** to `Article`) | `String` (`cuid()`) | `schema.prisma:115-133`. |

### Entities & value objects

```
Series                               (aggregate root)
├── id, title, slug (unique), description, domain
└── articles: Article[]              (real relation — inverse of Article.series)

Digest                                (aggregate root)
├── id, title, weekLabel, domain?, body (rendered markdown)
├── sourceJson: String?               (JSON-encoded [{articleId, title, score}] — no FK, no referential integrity)
└── status: String                    ("DRAFT"|"PUBLISHED" — plain string, NOT a Prisma enum, unlike Article.status)
```

### Business rules

| ID | Rule | Enforced where |
|----|------|-----------------|
| `BR-101` | Deleting a `Series` nulls `seriesId`/`seriesOrder` on its member articles rather than deleting them (real FK does the `seriesId` half; the app additionally nulls `seriesOrder`, which the FK action can't reach) | `web/src/app/api/series/[id]/route.ts:76-79` |
| `BR-102` | Neither `Series` nor `Digest` scope reads/writes by `createdById`/owner — **any** authenticated user (`requireUser()`) can read/write any Series or Digest; there is no per-user ownership model here, unlike `Article` (BR-001) | `docs/features/content-series.md`, `docs/features/content-digests.md` Known Limitations |
| `BR-103` | `Digest.sourceJson` referencing a since-deleted `Article` becomes a dangling JSON reference — no cleanup runs on article delete | `web/src/lib/tfes/digest.ts:159`, `13-data-dictionary.md §3.6` |

> TODO (cần BA): whether `distribution` *should* have ownership scoping (BR-102) is a product decision, not something the code answers — flagged here as an intentional-or-not gap for BA to rule on.

<!-- END: bc-distribution -->

---

## 4. `identity` — session authentication

<!-- BEGIN: bc-identity -->

**Owner service:** `web`
**Schema:** `public`
**Knowledge files:** `services/web.md`, `docs/features/auth-session.md`, `07-security-permissions.md`

### Ubiquitous language

| Term | Meaning in this context |
|------|--------------------------|
| Session | A signed JWT (via `jose`) stored in an httpOnly cookie — see `07-security-permissions.md §2` for the mechanism; not repeated here. |
| Role | `UserRole` enum, exactly 2 values — see §8 Glossary below. |

### Aggregates

| Aggregate root | Children / related | Identity | Notes |
|----------------|---------------------|----------|-------|
| `User` | `Article[]`, `AutoWriteConfig[]` (as owner) — both inverse relations, not owned/cascaded children | `String` (`cuid()`) | `schema.prisma:31-45`. |

### Business rules

| ID | Rule | Enforced where |
|----|------|-----------------|
| `BR-201` | A disabled account (`active: false`) cannot log in, even with the correct password | `web/src/lib/auth.ts:103`, `web/src/app/api/auth/login/route.ts:26` |
| `BR-202` | No self-service signup exists — every `User` row is created by an `ADMIN` via `admin.users` | `docs/features/admin-users.md` Business Intent |
| `BR-203` | No DB-level or app-level guard prevents deleting/demoting the last remaining `ADMIN` | `13-data-dictionary.md §3.1` Notes |

This context is deliberately thin — full authentication/authorization mechanics (JWT claims, cookie config, `requireUser()`/`requireAdmin()`) live in `07-security-permissions.md` to avoid duplicating the same content in two places.

<!-- END: bc-identity -->

---

## 5. `administration` — system configuration and user management

<!-- BEGIN: bc-administration -->

**Owner service:** `web`
**Schema:** `public`
**Knowledge files:** `services/web.md`, `docs/features/admin-users.md`, `docs/features/admin-settings.md`

### Ubiquitous language

| Term | Meaning in this context |
|------|--------------------------|
| TFES-docs override | A DB row (`TfesDocument`) that overrides an on-disk AI-TFES prompt/template file at runtime, edited via the admin UI instead of a deploy. |
| Seed suggestions | LLM+search-generated topic suggestions for the auto-write seed list — a write-assist tool, not a persisted aggregate of its own. |

### Aggregates

| Aggregate root | Children / related | Identity | Notes |
|----------------|---------------------|----------|-------|
| `User` | — | `String` (`cuid()`) | Shared with `identity` — CRUD lives here, authentication lives there. `schema.prisma:31-45`. |
| `AutoWriteConfig` | — | `String`, literal `"default"` | Shared with `editorial-content` — configuration surface lives here, the scheduler that reads it lives there. `schema.prisma:148-179`. |
| `TfesDocument` | — | `String` (`cuid()`) | `schema.prisma:181-190`. |

### Business rules

| ID | Rule | Enforced where |
|----|------|-----------------|
| `BR-301` | `GET /settings/auto-write` is the one endpoint in this context NOT restricted to `ADMIN` — any authenticated user may read (not write) the auto-write config defaults, so Editors can see the writing-prefs defaults applied to their own articles | `web/src/app/api/settings/auto-write/route.ts:12-13`, `_meta/manifest.yml:213-218` |
| `BR-302` | Only files in a hardcoded whitelist (`TFES_EDITABLE_DOCS`, 13 files: 3 Prompts + 5 Domain Profiles + 5 Templates) can be overridden via `TfesDocument` — adding/removing an editable file requires a code change + deploy, not just a DB write | `docs/features/admin-settings.md` Known Limitations |
| `BR-303` | `PUT /settings/tfes-docs` rejects content shorter than 20 characters after trim (`400`) | `web/src/lib/tfes/tfes-docs.ts:149-152` |
| `BR-304` | `POST /settings/suggest-seeds` short-circuits to `400` before calling the LLM if the search step returns fewer than 3 results — avoids a wasted paid LLM call | `web/src/lib/auto-write/suggest-seeds.ts:59-63` |

<!-- END: bc-administration -->

---

## 6. `operations` — external-integration health checks

<!-- BEGIN: bc-operations -->

**Owner service:** `web`
**Schema:** n/a — no persisted aggregate
**Knowledge files:** `services/web.md`, `docs/features/ops-health.md`

No aggregate root — this context is two read-only HTTP endpoints (`GET /health/integrations`, `GET /health/tavily`) that ping NVIDIA NIM and Tavily and report up/down, used by the Settings UI and operational dashboards. See `docs/features/ops-health.md` for the full behavior; there is nothing domain-model-shaped to document here beyond that.

<!-- END: bc-operations -->

---

## 7. Cross-context business rules

> Rules that span more than one context. Listed once here; referenced from each context section above.

| ID | Rule | Contexts touched |
|----|------|--------------------|
| `BR-401` | `AutoWriteConfig` is a single row (`administration` writes it via `admin.settings`; `editorial-content`'s scheduler reads it via `tickAutoWrite()`) — there is no per-user or per-domain auto-write config, only one global one | `administration`, `editorial-content` |
| `BR-402` | `Digest.sourceJson` embeds `Article` ids/titles/scores as a JSON snapshot at digest-creation time, with **no** FK — if the source `Article` is later edited or deleted, the `Digest` does not reflect the change (point-in-time snapshot, not a live view) | `distribution`, `editorial-content` |
| `BR-403` | `Article.seriesId` is the only real cross-context FK with an `ON DELETE` action (`SetNull`) in the entire schema; every other cross-context reference (`Digest.createdById`, `AutoWriteConfig.lastArticleId`, `KnowledgeRecord.articleId`) is a bare scalar with no referential integrity at the DB level | `distribution`, `editorial-content`, `identity` |

---

## 8. Glossary of statuses & enums

> One source of truth for every status / enum value used in the domain. All three enums below are real Prisma enums (`schema.prisma:10-29`) — there is no 4th enum in the schema.

### `ArticleStatus` (used by `Article.status`)

| Value | Meaning | Transitions to |
|-------|---------|-----------------|
| `DRAFT` | Created, no workflow run yet (or reset back to this state) | `RUNNING` (`run-step`) |
| `RUNNING` | Mid-pipeline; `currentStep` (see below) tracks which AI-TFES stage | `DRAFT` (phase done, more to go, or recoverable error), `FAILED` (unrecoverable / Insight-Gate retries exhausted), `PUBLISH_READY` (Finalize reader-sim passes) |
| `PUBLISH_READY` | Pipeline finished, awaiting human decision | `APPROVED` (`approve`), `PUBLISHED` (`publish` — can skip `APPROVED` entirely) |
| `APPROVED` | Human-approved, not yet published | `PUBLISHED` (`publish`) |
| `PUBLISHED` | Live. `run-step` is hard-blocked from this state | (terminal via `run-step`; `reset` can still force it back to `DRAFT` — see BR/Known Limitations above) |
| `FAILED` | Unrecoverable pipeline error | `RUNNING` (`run-step` retry — NOT blocked, unlike `PUBLISHED`) |

Every status can also go to `DRAFT` via `reset` — `reset` carries no status guard at all (see §2 Lifecycle notes).

### `WorkflowStep` (used by `Article.currentStep`, only meaningful while `status = RUNNING`)

| Value | Meaning | Transitions to |
|-------|---------|-----------------|
| `RESEARCH` | Gathering source material (Tavily search) | `INSIGHT` |
| `INSIGHT` | Synthesizing a research brief into an insight gate | `RESEARCH` (Insight-Gate score below threshold, retry budget remains), `WRITE` (planning complete) |
| `WRITE` | Drafting the article body | `FINALIZE` |
| `FINALIZE` | Review / await-human / fact-check / polish loop (internally can loop on itself before completing) | pipeline completes → `Article.status` becomes `PUBLISH_READY` |

### `UserRole` (used by `User.role`)

| Value | Meaning | Notes |
|-------|---------|-------|
| `ADMIN` | Full access: all articles, all users, all settings | Default role for the bootstrap admin only |
| `EDITOR` | Own articles only (BR-001), read-only on most `administration` settings | Default role for every new `User` (`schema.prisma:36`) |

### Non-enum status-like strings (documented here for completeness — these are plain `String` columns, NOT Prisma enums, so nothing prevents an invalid value at the DB level)

| Field | Observed values | Notes |
|-------|------------------|-------|
| `Article.source` | `manual` \| `auto` | Determines quota counting (BR-002) |
| `Article.publishFormat` | `blog` \| `field-note` \| `postmortem` \| `adr` \| `internal-brief` \| `thread-qa` | Convention only — from a code comment, not an enum |
| `Article.domain` / `AutoWriteConfig.domain` | `engineering` \| `soft-skills` \| `product` \| `ai-ml` \| `security` \| `rotate` | Convention only |
| `Digest.status` | `DRAFT` \| `PUBLISHED` | Unlike `Article.status`, this is a plain string — a real Prisma enum was not used here |

## 9. What's NOT in the domain

> Things sometimes mistaken for domain concepts in this codebase specifically:

- **Audit trails** — do not exist. There is no `AuditedEntity` base, no `created_by`/`updated_by` convention beyond a handful of ad hoc fields (`Article.createdById`, `Digest.createdById`, `AutoWriteConfig.ownerUserId`, `TfesDocument.updatedBy`) — see `13-data-dictionary.md §1` and `07-security-permissions.md §8`. Don't assume a generic audit mechanism exists to hang new features off of.
- **Permission keys** — do not exist. Authorization is exactly 2 roles + one bearer-secret mechanism for the cron trigger, not a `Resource.Action` permission catalog. See `07-security-permissions.md`.
- **A rich domain model** — do not assume one. Every aggregate above is a plain Prisma model; business rules are enforced procedurally in route handlers / `src/lib/*` functions, not via domain methods on the model itself (see §2 Lifecycle note). Don't introduce a `Article.transitionTo()`-style domain method expecting it to compose with existing code — nothing currently calls through such a layer.
- **Notifications** — no notification system of any kind exists (no email/SMTP, no push, no in-app notification model) — confirmed absent in `06-integrations.md`.
