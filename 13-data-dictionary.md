---
type: data-dictionary
title: Data Dictionary
description: One row per table / collection / stream, with per-column detail and PII
  classification.
tags:
- data
- tables
- columns
- pii
audience: query authors, data engineers, security reviewers
updated: '2026-08-03'
---
# Data Dictionary — ContentWrite

> One row per table / collection / stream. Per-column detail goes inside the anchor block for each entity. Cross-references `04-business-domain.md` (conceptual model) and `07-security-permissions.md §6` (data classification).
>
> **Audience:** engineers writing queries, data engineers building pipelines, security reviewers checking PII handling.
>
> **Source of truth for this file:** `web/prisma/schema.prisma` @ git HEAD `e486c531e0ef1ade0091891ada594920de23fd1e` (single service `web`, single Postgres schema `public`, generated via Prisma 7). Cross-checked line-by-line against every hand-run SQL script under `web/prisma/migrations/manual_*.sql` and `web/prisma/sql/*.sql`. Every field/table claim below cites `schema.prisma:<line>` (and the matching `.sql:<line>` where one exists).

<!-- ─────────────────────────────────────────────────────────────────
     HOW TO FILL THIS FILE
     For each entity create:
       - A row in §2 Inventory.
       - A section §3.x with anchor `data-<bc>-<aggregate>` listing
         every column + type + PII flag + nullability + indexing notes.
     The manifest entry mirrors the high-level row;
     the markdown anchor holds the column detail.
     Never inline real sample data — use representative fakes.
     ───────────────────────────────────────────────────────────────── -->

## 1. Conventions

> The generic template conventions below (Guid PKs, `is_deleted` soft delete, `created_by`/`updated_by` audit columns) do **not** match this codebase. Replaced with what's actually evidenced in `web/prisma/schema.prisma`:

- **Identity column** is named `id` and is a Prisma `String` populated by `cuid()` (e.g. `schema.prisma:32,48,104,117,136,150,183`) — **not** a `Guid`/`uuid`. The one exception is the `AutoWriteConfig` singleton, whose `id` defaults to the literal string `"default"` (`schema.prisma:150`) rather than a generated id — there is exactly one row in that table by convention, enforced only by the app never inserting a second row (no DB-level singleton constraint).
- **Audit columns**: only `createdAt` (`@default(now())`) and, where the row is mutated after creation, `updatedAt` (`@updatedAt`) are present — evidenced on every model except `KnowledgeRecord`, which has `publishedAt` but no `updatedAt` at all (`schema.prisma:145`). There are **no** `created_by` / `updated_by` audit columns as a general convention — only `Article.createdById` (`schema.prisma:90`), `Digest.createdById` (`schema.prisma:127`), `AutoWriteConfig.ownerUserId` (`schema.prisma:170`) and `TfesDocument.updatedBy` (`schema.prisma:187`) exist, each ad hoc per-model rather than inherited from a base class.
- **No soft delete.** There is no `is_deleted` (or equivalent) column anywhere in `schema.prisma`. Deletes are **hard deletes** — e.g. `prisma.series.delete(...)` (`web/src/app/api/series/[id]/route.ts:80`) and `prisma.article.delete(...)` (`web/src/app/api/articles/[id]/route.ts:125`) physically remove the row. See §3 per-entity notes for the manual-cascade steps the app runs immediately before each hard delete.
- **No tracked Prisma Migrate history.** `web/prisma/migrations/` contains no timestamped `<ts>_<name>/migration.sql` folders or `migration_lock.toml` — only three hand-named `manual_*.sql` scripts, plus two more dated scripts under `web/prisma/sql/`. This means `schema.prisma` is the only complete, authoritative description of the table shapes; the `.sql` files are partial deltas someone ran by hand against Neon (see §6).

## 2. Inventory

| Entity id | Service | Schema | Table | Kind | Class | PII | Anchor |
|-----------|---------|--------|-------|------|-------|-----|--------|
| `identity.user` | `web` | `public` | `User` | table | confidential | yes | [`data-identity-user`](#31-identityuser) |
| `editorial-content.article` | `web` | `public` | `Article` | table | internal | no | [`data-editorial-content-article`](#32-editorial-contentarticle) |
| `editorial-content.knowledge-record` | `web` | `public` | `KnowledgeRecord` | table | internal | no | [`data-editorial-content-knowledge-record`](#33-editorial-contentknowledge-record) |
| `editorial-content.auto-write-config` | `web` | `public` | `AutoWriteConfig` | table | internal | no | [`data-editorial-content-auto-write-config`](#34-editorial-contentauto-write-config) |
| `distribution.series` | `web` | `public` | `Series` | table | internal | no | [`data-distribution-series`](#35-distributionseries) |
| `distribution.digest` | `web` | `public` | `Digest` | table | internal | no | [`data-distribution-digest`](#36-distributiondigest) |
| `administration.tfes-document` | `web` | `public` | `TfesDocument` | table | confidential | maybe | [`data-administration-tfes-document`](#37-administrationtfes-document) |

> Keep this table in sync with `_meta/manifest.yml#data_entities`. The validator script flags drift.
> Bounded-context ids (`editorial-content`, `distribution`, `identity`, `administration`) match `_meta/manifest.yml#bounded_contexts` as of this scan.

## 3. Entity details

### 3.1 `identity.user`

<!-- BEGIN: data-identity-user -->

**Service:** `web`
**Schema / table:** `public.User`
**Data class:** `confidential` (contains PII)
**Owning bounded context:** `identity` (also referenced by `administration` for CRUD — see `_meta/manifest.yml#bounded_contexts`)
**Model:** `schema.prisma:31-45`

| Column | Type | Null? | PII | Notes |
|--------|------|-------|-----|-------|
| `id` | `String` (cuid) | no | — | PK. `schema.prisma:32`. |
| `email` | `String` | no | **yes** | Unique login identifier (`schema.prisma:33`; unique index also created by hand at `manual_users_quota.sql:29` `User_email_key`). Lower-cased by the app before lookup/insert (`web/src/app/api/auth/login/route.ts:18`), not enforced by the DB. Also embedded in the signed JWT session cookie payload (`web/src/lib/auth.ts:44,82,109`) — treat the auth cookie itself as carrying this PII. |
| `name` | `String?` | yes | **yes** | Display name of the human editor/admin. `schema.prisma:34`. |
| `passwordHash` | `String` | no | — (restricted/secret, not a "PII" content type) | Bcrypt-style hash; never log or expose raw. `schema.prisma:35`. |
| `role` | `UserRole` enum (`ADMIN`\|`EDITOR`) | no | — | Default `EDITOR`. `schema.prisma:26-29,36`. |
| `active` | `Boolean` | no | — | Default `true`. Account-disable flag — login is rejected when `false` (`web/src/lib/auth.ts:103`, `web/src/app/api/auth/login/route.ts:26`). `schema.prisma:37`. |
| `dailyArticleLimit` | `Int` | no | — | Default `3`. "Số bài được tạo mỗi ngày (TZ VN). 0 = không tạo được" (`schema.prisma:38-39`). Editable 0–100, clamped by the app (`web/src/app/api/users/[id]/route.ts:70`). |
| `createdAt` | `DateTime` | no | — | Default `now()`. `schema.prisma:40`. |
| `updatedAt` | `DateTime` | no | — | `@updatedAt`. `schema.prisma:41`. |

**Relations (Prisma `relation()`, real FKs):**
- `articles: Article[]` (`schema.prisma:43`) — inverse of `Article.createdBy` (`schema.prisma:90-91`).
- `ownedAutoWrite: AutoWriteConfig[] @relation("AutoWriteOwner")` (`schema.prisma:44`) — inverse of `AutoWriteConfig.ownerUser` (`schema.prisma:170-171`).

**Migration cross-check:** `manual_users_quota.sql:15-26` creates the full `User` table (all 9 columns, matching types/defaults) plus the unique email index (`:29`). No drift found against `schema.prisma:31-45`.

**Notes:** No table-level FK constraint prevents deleting the last admin; there is no DB-level uniqueness/singleton guard on `role = ADMIN` count either — purely an app-level convention.

<!-- END: data-identity-user -->

### 3.2 `editorial-content.article`

<!-- BEGIN: data-editorial-content-article -->

**Service:** `web`
**Schema / table:** `public.Article`
**Owning bounded context:** `editorial-content`
**Model:** `schema.prisma:47-100`

| Column | Type | Null? | PII | Notes |
|--------|------|-------|-----|-------|
| `id` | `String` (cuid) | no | — | PK. `schema.prisma:48`. |
| `title` | `String?` | yes | no | Null until the workflow generates one. `schema.prisma:49`. |
| `domain` | `String` | no | no | Default `"engineering"`. Content-domain tag (`engineering`\|`soft-skills`\|`product`\|`ai-ml`\|`security`\|`rotate`, per the sibling comment on `AutoWriteConfig.domain`, `schema.prisma:157`). `schema.prisma:50`. |
| `topic` | `String?` | yes | no | Free-text topic seed for the article. `schema.prisma:51`. |
| `source` | `String` | no | no | Default `"manual"`. Comment: `manual \| auto` (`schema.prisma:52-53`) — whether a human created it via the editor UI or the auto-write scheduler did. |
| `publishFormat` | `String` | no | no | Default `"blog"`. Comment: `blog \| field-note \| postmortem \| adr \| internal-brief \| thread-qa` (`schema.prisma:54-55`). |
| `status` | `ArticleStatus` enum | no | no | Default `DRAFT`. Values `DRAFT\|RUNNING\|PUBLISH_READY\|APPROVED\|PUBLISHED\|FAILED` (`schema.prisma:10-17,56`). See `04-business-domain.md` for transitions. |
| `currentStep` | `WorkflowStep?` enum | yes | no | Values `RESEARCH\|INSIGHT\|WRITE\|FINALIZE` (`schema.prisma:19-24,57`). Pointer into the AI-TFES workflow while `status = RUNNING`; set back to `null` at points in the state machine (e.g. `web/src/lib/tfes/workflow.ts:1174,1224`), read at `web/src/lib/tfes/workflow.ts:450`. |
| `errorMessage` | `String?` | yes | no | Last workflow error text, populated when `status = FAILED`. `schema.prisma:58`. |
| `researchBrief` | `String?` `@db.Text` | yes | no | AI-TFES **Research** stage output. `schema.prisma:60`. |
| `insightGate` | `String?` `@db.Text` | yes | no | AI-TFES **Insight-gate** stage output. `schema.prisma:61`. |
| `draft12` | `String?` `@db.Text` | yes | no | AI-TFES **Write** stage draft content. `schema.prisma:62`. |
| `factCheck` | `String?` `@db.Text` | yes | no | Fact-check stage output; parsed as a claims ledger (`web/src/lib/tfes/fact-ledger.ts` `parseFactClaims`). `schema.prisma:63`. |
| `knowledgeRecord` | `String?` `@db.Text` | yes | no | Finalize-stage core-message text. Copied into `KnowledgeRecord.coreMessage` on approve (`web/src/lib/tfes/workflow.ts:1586,1592`). `schema.prisma:64`. |
| `cleanPublish` | `String?` `@db.Text` | yes | no | Final "clean" publish-ready body. `schema.prisma:65`. |
| `heroBrief` | `String?` `@db.Text` | yes | no | Hero-image brief/prompt spec text, parsed by `web/src/lib/tfes/parser.ts:123`. `schema.prisma:66`. |
| `heroImageUrl` | `String?` | yes | no | Path/URL to the generated hero image; files under `/generated/heroes/` are removed from disk when the article is deleted (`web/src/app/api/articles/[id]/route.ts:127-132`). `schema.prisma:67`. |
| `heroImageModel` | `String?` | yes | no | Label of the image-gen model used (FLUX/Qwen). `web/src/lib/image/gallery.ts:81`. `schema.prisma:68`. |
| `heroImageAlt` | `String?` | yes | no | Accessibility alt text for the hero image. `web/src/lib/image/gallery.ts:79`. `schema.prisma:69`. |
| `heroPromptUsed` | `String?` `@db.Text` | yes | no | Final image-gen prompt actually sent to the model. `web/src/lib/image/gallery.ts:80`, `web/src/lib/image/hero-prompt.ts:126-133`. `schema.prisma:70`. |
| `galleryJson` | `String?` `@db.Text` (JSON-encoded, not a Prisma `Json` column) | yes | no | Comment: "JSON gallery ảnh bài (hero + inline), tối đa 5" (`schema.prisma:71-72`). Added by hand via `web/prisma/sql/20260801_add_article_gallery_json.sql:4-5` — matches schema exactly. |
| `deskJson` | `String?` `@db.Text` (JSON-encoded) | yes | no | Comment: "JSON bàn biên tập: fact human verdicts, edit meta" (`schema.prisma:73-74`). Parsed via `web/src/lib/tfes/desk-state.ts` `parseDeskJson`. Added by hand via `web/prisma/sql/20260801_add_article_desk_json.sql:4-5` — matches schema exactly. |
| `reviewerNotes` | `String?` `@db.Text` | yes | no (free text; may incidentally contain a reviewer's own remarks, no structural PII) | Human reviewer notes, set on approve (`web/src/lib/tfes/workflow.ts` `mergedNotes`). `schema.prisma:76`. |
| `approvedAt` | `DateTime?` | yes | no | Set when moved to `APPROVED`. `schema.prisma:77`. |
| `publishedAt` | `DateTime?` | yes | no | Set when moved to `PUBLISHED`. `schema.prisma:78`. |
| `targetWordCount` | `Int?` | yes | no | Comment: "Gợi ý độ dài bản sạch (từ) — null = dùng default Settings" (`schema.prisma:80-81`). Added by hand via `manual_writing_prefs.sql:8-9`. |
| `avoidFormats` | `String?` | yes | no | CSV flags, e.g. `table,mermaid,numbered_outline` (`schema.prisma:82-83`). Added by hand via `manual_writing_prefs.sql:12-13`. |
| `seriesId` | `String?` | yes | no (FK to a `Series`, not itself a PII value) | `schema.prisma:85`. |
| `series` | relation → `Series.id`, `onDelete: SetNull` | — | — | `schema.prisma:86`. |
| `seriesOrder` | `Int?` | yes | no | Comment: "Thứ tự trong series (1, 2, 3…)" (`schema.prisma:87-88`). **Not** covered by the FK's `ON DELETE SET NULL` — see Notes below. |
| `createdById` | `String?` | yes | no (FK to a `User`, not itself a PII value — see reasoning in §5) | Added by hand via `manual_users_quota.sql:32-33`. `schema.prisma:90`. |
| `createdBy` | relation → `User.id`, `onDelete: SetNull` | — | — | FK constraint added by hand via `manual_users_quota.sql:39-47` (`ON DELETE SET NULL ON UPDATE CASCADE`, matching `schema.prisma:91`). |
| `createdAt` | `DateTime` | no | — | Default `now()`. `schema.prisma:93`. |
| `updatedAt` | `DateTime` | no | — | `@updatedAt`. `schema.prisma:94`. |

**Indexes** (`schema.prisma:96-99`):
- `@@index([createdById, createdAt])` — matches the hand-run `Article_createdById_createdAt_idx` (`manual_users_quota.sql:36-37`).
- `@@index([seriesId])`
- `@@index([publishFormat])`
- `@@index([status, publishFormat])`

> The latter three indexes have **no** corresponding hand-run `.sql` script — only the `createdById`+`createdAt` one does. They were presumably applied via `prisma db push` directly against the live DB, unlike the columns that specifically needed a hand-run script (per the Neon "run one statement at a time" constraint noted in `manual_users_quota.sql:4`). This is not a mismatch against `schema.prisma`, just an observation that the `.sql` files are not a complete migration history (see §1, §6).

**Notes:**
- Deleting a `Series` does not cascade-delete its `Article` rows: `web/src/app/api/series/[id]/route.ts:76-79` runs `article.updateMany({ where: { seriesId }, data: { seriesId: null, seriesOrder: null } })` immediately before `series.delete()`. The DB-level FK (`onDelete: SetNull`, `schema.prisma:86`) would already null `seriesId` on its own; the manual step exists mainly to **also** null `seriesOrder`, which the FK action cannot reach.
- No manual cascade is needed on the `User` side of `createdById` because `onDelete: SetNull` is a real DB constraint here too (confirmed by `manual_users_quota.sql:39-47`).

<!-- END: data-editorial-content-article -->

### 3.3 `editorial-content.knowledge-record`

<!-- BEGIN: data-editorial-content-knowledge-record -->

**Service:** `web`
**Schema / table:** `public.KnowledgeRecord`
**Owning bounded context:** `editorial-content`
**Model:** `schema.prisma:135-146`

| Column | Type | Null? | PII | Notes |
|--------|------|-------|-----|-------|
| `id` | `String` (cuid) | no | — | PK. `schema.prisma:136`. |
| `articleId` | `String` | no | no (conceptual pointer to a `Article`, not itself a PII value) | `@unique` — 1:1 with `Article`, but **not** declared as a Prisma `relation()`. There is no DB-level FK and no `ON DELETE` action for this column (`schema.prisma:137`). |
| `title` | `String` | no | no | Copied from `Article.title`. `schema.prisma:138`. |
| `domain` | `String` | no | no | Copied from `Article.domain`. `schema.prisma:139`. |
| `category` | `String?` | yes | no | `schema.prisma:140`. No write path found anywhere in `web/src` (grepped for `.category`) — appears reserved for future taxonomy, currently always `null` in practice. |
| `keywords` | `String?` | yes | no | Delimited (`,`/`;`/`\|`) free text, **read** at `web/src/lib/auto-write/runner.ts:191-192` for topic dedup, but no write path found — likely populated manually or reserved. `schema.prisma:141`. |
| `coreMessage` | `String?` `@db.Text` | yes | no | Set from `Article.knowledgeRecord` on approve. `web/src/lib/tfes/workflow.ts:1586,1592`. `schema.prisma:142`. |
| `editorialScore` | `Int?` | yes | no | Reviewer score, 1–5, validated at `web/src/lib/tfes/workflow.ts:1524-1529`, set on approve (`:1588,1593`). Used to rank candidates for the weekly `Digest` (`web/src/lib/tfes/digest.ts:37,41`) and editorial-memory recall (`web/src/lib/tfes/editorial-memory.ts:56,161,179`). `schema.prisma:143`. |
| `evergreen` | `Int?` | yes | no | `schema.prisma:144`. No write path found in `web/src` (only an unrelated Vietnamese-prose mention of the word "evergreen" inside a prompt template string, `web/src/lib/tfes/prompts.ts:290`) — appears unused/reserved. |
| `publishedAt` | `DateTime` | no | no | Default `now()`. The **only** non-nullable, non-`@updatedAt` timestamp on this model (no `updatedAt` column exists here at all). Used as the recency filter when sourcing a `Digest` (`web/src/lib/tfes/digest.ts` `since`). `schema.prisma:145`. |

**Migration cross-check:** No `CREATE TABLE`/`ALTER TABLE` script exists for `KnowledgeRecord` under `manual_*.sql`/`sql/*.sql` — the whole table appears to have been created via `prisma db push`, untracked. No content mismatch to flag since there is nothing to cross-check against; `schema.prisma:135-146` is the only record of its shape.

**Notes — hand-rolled cascade:** Deleting an `Article` also deletes its `KnowledgeRecord` row explicitly in application code: `prisma.knowledgeRecord.deleteMany({ where: { articleId: id } })` runs immediately before `prisma.article.delete(...)` (`web/src/app/api/articles/[id]/route.ts:124-125`). This is a manual substitute for a real `ON DELETE CASCADE` FK, which does not exist here since `articleId` is a bare scalar, not a `relation()`.

<!-- END: data-editorial-content-knowledge-record -->

### 3.4 `editorial-content.auto-write-config`

<!-- BEGIN: data-editorial-content-auto-write-config -->

**Service:** `web`
**Schema / table:** `public.AutoWriteConfig`
**Owning bounded context:** `editorial-content` (also referenced by `administration`)
**Model:** `schema.prisma:148-179` — comment: "Singleton cấu hình auto-write (id = "default")" (`:148`).

| Column | Type | Null? | PII | Notes |
|--------|------|-------|-----|-------|
| `id` | `String` | no | — | Default literal `"default"` (`schema.prisma:150`) — singleton row by convention, not a DB-enforced constraint. |
| `enabled` | `Boolean` | no | — | Default `false`. `schema.prisma:151`. |
| `scheduleMode` | `String` | no | — | Default `"daily"`. Comment: "interval = mỗi N giờ \| daily = mỗi ngày lúc preferredHour" (`schema.prisma:152-153`). |
| `intervalHours` | `Int` | no | — | Default `24`. `schema.prisma:154`. |
| `preferredHour` | `Int` | no | — | Default `9`. `schema.prisma:155`. |
| `timezone` | `String` | no | — | Default `"Asia/Ho_Chi_Minh"`. `schema.prisma:156`. |
| `domain` | `String` | no | no | Default `"engineering"`. Comment: `engineering \| soft-skills \| product \| ai-ml \| security \| rotate` (`schema.prisma:157-158`). |
| `useSeedTopics` | `Boolean` | no | — | Default `true`. `schema.prisma:159`. |
| `customTopics` | `String?` `@db.Text` | yes | no | `schema.prisma:160`. |
| `seedTopicsEngineering` | `String?` `@db.Text` | yes | no | Comment: "Seed bổ sung / ghi đè vận hành — không cần sửa file Domain Profile" (`schema.prisma:161-162`). |
| `seedTopicsSoftSkills` | `String?` `@db.Text` | yes | no | `schema.prisma:163`. |
| `maxPendingReview` | `Int` | no | — | Default `3`. `schema.prisma:164`. |
| `defaultTargetWordCount` | `Int` | no | — | Default `1200`. Added by hand via `manual_writing_prefs.sql:16-17` (`DEFAULT 1200`, matches). `schema.prisma:165-166`. |
| `defaultAvoidFormats` | `String?` | yes | — | Default `"table"`. Added by hand via `manual_writing_prefs.sql:20-21` (`DEFAULT 'table'`, matches). `schema.prisma:167-168`. |
| `ownerUserId` | `String?` | yes | no (FK to a `User`, not itself a PII value) | "User sở hữu bài auto-write (thường là admin)" (`schema.prisma:169-170`). Added by hand via `manual_users_quota.sql:50-51`. |
| `ownerUser` | relation `"AutoWriteOwner"` → `User.id`, `onDelete: SetNull` | — | — | FK added by hand via `manual_users_quota.sql:54-61` (`ON DELETE SET NULL ON UPDATE CASCADE`, matches `schema.prisma:171`). |
| `lastRunAt` | `DateTime?` | yes | — | `schema.prisma:172`. |
| `nextRunAt` | `DateTime?` | yes | — | Due-check via `isDue()` (`web/src/lib/auto-write/schedule.ts:140-142`). `schema.prisma:173`. |
| `lastError` | `String?` `@db.Text` | yes | — | `schema.prisma:174`. |
| `lastArticleId` | `String?` | yes | no (conceptual pointer to an `Article`, not itself a PII value) | Bare scalar — **no** `relation()`/FK to `Article`, same soft-reference pattern as `Digest.createdById` and `KnowledgeRecord.articleId`. `schema.prisma:175`. |
| `lastDomain` | `String?` | yes | — | `schema.prisma:176`. |
| `updatedAt` | `DateTime` | no | — | `@updatedAt`. `schema.prisma:177`. |
| `createdAt` | `DateTime` | no | — | Default `now()`. `schema.prisma:178`. |

**Migration cross-check:** No `CREATE TABLE` script for the base table exists (created via `prisma db push`, untracked) — only the later `ownerUserId` (+FK), `defaultTargetWordCount`, and `defaultAvoidFormats` columns were added via the hand-run scripts above, all matching `schema.prisma` exactly.

<!-- END: data-editorial-content-auto-write-config -->

### 3.5 `distribution.series`

<!-- BEGIN: data-distribution-series -->

**Service:** `web`
**Schema / table:** `public.Series`
**Owning bounded context:** `distribution`
**Model:** `schema.prisma:102-113` — comment: "Chuyên đề / series — nhóm bài cùng mạch" (`:102`).

| Column | Type | Null? | PII | Notes |
|--------|------|-------|-----|-------|
| `id` | `String` (cuid) | no | — | PK. `schema.prisma:104`. |
| `title` | `String` | no | no | `schema.prisma:105`. |
| `slug` | `String` | no | no | `@unique`. URL slug used under `web/src/app/series`. `schema.prisma:106`. |
| `description` | `String?` `@db.Text` | yes | no | `schema.prisma:107`. |
| `domain` | `String` | no | no | Default `"engineering"`. `schema.prisma:108`. |
| `createdAt` | `DateTime` | no | — | Default `now()`. `schema.prisma:109`. |
| `updatedAt` | `DateTime` | no | — | `@updatedAt`. `schema.prisma:110`. |

**Relations:**
- `articles: Article[]` (`schema.prisma:112`) — inverse of `Article.series` (`schema.prisma:85-86`).

**Migration cross-check:** No `CREATE TABLE` script exists for `Series` (created via `prisma db push`, untracked). Nothing to flag as a mismatch.

**Notes:** See §3.2 "Notes" for the manual `seriesId`/`seriesOrder` nulling the app does before a hard `series.delete()` — the DB-level FK on `Article.seriesId` already handles the `seriesId` half via `ON DELETE SET NULL`.

<!-- END: data-distribution-series -->

### 3.6 `distribution.digest`

<!-- BEGIN: data-distribution-digest -->

**Service:** `web`
**Schema / table:** `public.Digest`
**Owning bounded context:** `distribution`
**Model:** `schema.prisma:115-133` — comment: "Digest tuần — tổng hợp insight từ bài điểm cao đã publish" (`:115`).

| Column | Type | Null? | PII | Notes |
|--------|------|-------|-----|-------|
| `id` | `String` (cuid) | no | — | PK. `schema.prisma:117`. |
| `title` | `String` | no | no | `schema.prisma:118`. |
| `weekLabel` | `String` | no | no | Comment: "YYYY-WW hoặc ISO week label" (`schema.prisma:119-120`). Generated by `currentWeekLabel()` (`web/src/lib/tfes/digest.ts:14-20`). |
| `domain` | `String?` | yes | no | Inline comment "`// null = mixed`" (`schema.prisma:121`) — cross-domain digest when `null`. |
| `body` | `String` `@db.Text` | no | no | Rendered digest markdown, produced via `chatCompletion(...)` in `web/src/lib/tfes/digest.ts`. `schema.prisma:122`. |
| `sourceJson` | `String?` `@db.Text` (JSON-encoded — **not** a Prisma array/relation field) | yes | no | Comment: "JSON: [{ articleId, title, score }]" (`schema.prisma:123-124`). Produced by `JSON.stringify(sources)` (`web/src/lib/tfes/digest.ts:159`). **No referential integrity**: the embedded `articleId` values are a plain JSON payload with no FK — if a referenced `Article` is later deleted, its `articleId` entry inside this JSON becomes a dangling reference; no app-level cleanup of this field was found on article delete. |
| `status` | `String` | no | — | Default `"DRAFT"`. Inline comment "`// DRAFT \| PUBLISHED`" (`schema.prisma:125`) — a plain string, **not** a Prisma enum (unlike `Article.status`, which uses `ArticleStatus`). |
| `publishedAt` | `DateTime?` | yes | no | `schema.prisma:126`. |
| `createdById` | `String?` | yes | no (conceptual pointer to a `User`, not itself a PII value) | `schema.prisma:127`. **No** `relation()`/FK to `User` — unlike `Article.createdById` and `AutoWriteConfig.ownerUserId`, this field has zero referential-integrity guarantee and no `ON DELETE` behavior at all. |
| `createdAt` | `DateTime` | no | — | Default `now()`. `schema.prisma:128`. |
| `updatedAt` | `DateTime` | no | — | `@updatedAt`. `schema.prisma:129`. |

**Indexes** (`schema.prisma:131-132`): `@@index([weekLabel])`, `@@index([status])`.

**Migration cross-check:** No `CREATE TABLE` script exists for `Digest` (created via `prisma db push`, untracked). Nothing to flag as a mismatch.

<!-- END: data-distribution-digest -->

### 3.7 `administration.tfes-document`

<!-- BEGIN: data-administration-tfes-document -->

**Service:** `web`
**Schema / table:** `public.TfesDocument`
**Data class:** `confidential` (one column conditionally carries PII — see below)
**Owning bounded context:** `administration`
**Model:** `schema.prisma:181-190` — comment: "Override nội dung file AI-TFES (.md) — runtime ưu tiên DB hơn content/ai-tfes trên disk" (`:181`).

| Column | Type | Null? | PII | Notes |
|--------|------|-------|-----|-------|
| `id` | `String` (cuid) | no | — | PK. `schema.prisma:183`. |
| `path` | `String` | no | no | `@unique`. Comment: "Đường dẫn tương đối, vd. 04-Domain-Profiles/engineering.md" (`schema.prisma:184-185`). Matching unique index confirmed at `manual_tfes_documents.sql:14` (`TfesDocument_path_key`). |
| `content` | `String` `@db.Text` | no | no | Full markdown override content served instead of the on-disk file at runtime. `schema.prisma:186`. |
| `updatedBy` | `String?` | yes | **maybe** | `schema.prisma:187`. Stores the acting user's **email address** when a human edits via the settings UI — `updatedBy: user.email` (`web/src/app/api/settings/tfes-docs/route.ts:53`) — the same PII class as `identity.user.email`. When the write is system-triggered it instead holds a sentinel string like `"system-gold"` (`web/src/lib/tfes/editorial-memory.ts:324`) or `"publish-gold"` (`web/src/lib/tfes/workflow.ts:1631`). Flagged `maybe` because the column's PII-ness is conditional on which code path wrote it. |
| `createdAt` | `DateTime` | no | — | Default `now()`. `schema.prisma:188`. |
| `updatedAt` | `DateTime` | no | — | `@updatedAt`. `schema.prisma:189`. |

**Migration cross-check:** `manual_tfes_documents.sql:4-14` creates the full table (`id`, `path`, `content`, `updatedBy`, `createdAt`, `updatedAt`) plus the unique `path` index — matches `schema.prisma:181-190` exactly, no drift found.

<!-- END: data-administration-tfes-document -->

## 4. Cross-service joins (forbidden)

> **Does not currently apply.** `ContentWrite` is a single deployable service (`web`) with one Postgres schema (`public`) — every table in §2 lives in the same schema behind one Prisma client, so there is no cross-service boundary to violate today. The pattern below is kept as forward-looking guidance in case the monolith is later split into multiple services; it is aspirational, not evidenced in the current codebase.

| Pattern | What it should be |
|---------|-------------------|
| `SELECT … FROM {{AUTH_DB}}.Users JOIN {{ORDERS_DB}}.Orders` | Two separate calls; join in the app layer or via a denormalized read-model |
| Direct ETL into another service's schema | Publish an event; the consumer maintains its own copy |

## 5. PII inventory

> The authoritative list of columns containing PII. Every entry must match a column marked `PII: yes`/`maybe` in §3.
>
> **On judgment calls:** foreign-key-shaped columns that merely *reference* a person or article by id — `Article.createdById`, `Digest.createdById`, `AutoWriteConfig.ownerUserId`, `AutoWriteConfig.lastArticleId`, `KnowledgeRecord.articleId` — are **not** flagged as PII here. They hold an opaque `cuid()`, not a name/email/contact value; the underlying person's PII lives on `User` itself (`email`, `name`), not on the referencing column.

| Entity | Column | PII type | Encryption | Logging policy |
|--------|--------|----------|------------|----------------|
| `identity.user` | `email` | identifier (login email) | No column-level encryption evidenced (`schema.prisma:33`); also carried in the JWT session cookie payload (`web/src/lib/auth.ts:44`). | > TODO (cần Security): không tìm thấy quy tắc redact/hash khi log email trong code — cần Security xác nhận chính sách logging + có cần mã hoá cột hay không. |
| `identity.user` | `name` | identifier (display name) | No column-level encryption evidenced (`schema.prisma:34`). | > TODO (cần Security): tương tự — chưa có bằng chứng về chính sách logging cho `name`. |
| `identity.user` | `passwordHash` | credential/secret (not personal-attribute PII, but sensitive) | Bcrypt-style hash at rest (`schema.prisma:35`); never log or return the raw hash in any API response. | Never log raw value. |
| `administration.tfes-document` | `updatedBy` | identifier (email), conditional | No column-level encryption evidenced; value is the human editor's email when written by `web/src/app/api/settings/tfes-docs/route.ts:53`, or a non-PII system sentinel otherwise. | > TODO (cần Security/BA): chưa rõ có cần tách cột này thành `updatedByUserId` (FK) thay vì lưu email thô hay không — cần Security/BA xác nhận retention & logging policy. |

> Adding a PII column requires a parallel update to `07-security-permissions.md §6`.

## 6. Migration rules (recap)

> The generic 3-step template rules (nullable-then-backfill, `CREATE INDEX CONCURRENTLY`, two-step column drops) are **not evidenced** in this codebase and are replaced below with what the repo actually does, per `web/prisma/migrations/manual_*.sql` and `web/prisma/sql/*.sql`:

- Schema changes are authored directly in `web/prisma/schema.prisma`, then a hand-written, **idempotent** SQL script (`ADD COLUMN IF NOT EXISTS`, `CREATE INDEX IF NOT EXISTS`, `CREATE TABLE IF NOT EXISTS`) is run manually against the Neon Postgres console — see every file under `web/prisma/migrations/manual_*.sql` and `web/prisma/sql/*.sql`.
- Neon's SQL editor does not accept multiple statements in one prepared statement, so multi-step scripts are annotated "CHẠY TỪNG CÂU MỘT" (run one statement at a time) — e.g. `manual_users_quota.sql:4`, `manual_writing_prefs.sql:4`.
- `DO $$ ... EXCEPTION WHEN duplicate_object THEN NULL; END $$;` blocks are used to make `CREATE TYPE`/`ADD CONSTRAINT` statements safely re-runnable (`manual_users_quota.sql:8-12,40-47,54-61`).
- No `CREATE INDEX CONCURRENTLY` usage was found — all indexes in the `.sql` files use plain `CREATE INDEX IF NOT EXISTS` (e.g. `manual_users_quota.sql:36-37`), which takes a table lock; acceptable at current data volume but worth revisiting before this becomes a hot table.
- No evidence of a two-step (stop-writes-then-drop) column-drop process — no column drop appears anywhere in the `.sql` history to confirm or refute this practice either way.
- > TODO (cần Core/DevOps): xác nhận quy trình migration chính thức có nên chuyển sang Prisma Migrate có tracked history hay không, vì hiện tại `schema.prisma` và DB thật (Neon) chỉ được đồng bộ thủ công — rủi ro drift nếu ai đó chỉnh `schema.prisma` mà quên chạy SQL tương ứng (hoặc ngược lại).

## 7. Pointers

- `_meta/manifest.yml#data_entities` — machine-readable inventory.
- `_meta/manifest.schema.json#$defs/dataEntity` — schema for adding an entity.
- `04-business-domain.md` — conceptual aggregates (one-to-one with the *aggregate roots* here).
- `07-security-permissions.md §6` — data classification table.
- `services/web.md §4` — service-local view of its tables (subset of this file).
