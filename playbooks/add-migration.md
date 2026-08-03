# Playbook — Add a database migration

> Add / apply / roll back a schema change for the `web` service (Prisma + PostgreSQL/Neon).
>
> **This project does NOT use `prisma migrate`.** `web/prisma/migrations/` has no tracked
> `<timestamp>_<name>/migration.sql` history — schema changes are authored directly in
> `web/prisma/schema.prisma`, then applied via `prisma db push` (schema-first, forward-only), plus
> hand-written idempotent SQL under `web/prisma/migrations/manual_*.sql` / `web/prisma/sql/*.sql`
> for anything `db push` can't express safely (e.g. backfills, one-off data fixes). See
> `13-data-dictionary.md §6` for the full rationale and the exact conventions those hand-written
> scripts follow. Do not run `npx prisma migrate dev`/`deploy` against this project — there is no
> migration history for it to reconcile against.

## 0. Before you start

- [ ] Read `13-data-dictionary.md §6` (Migration rules) if you haven't recently — it documents the
      real constraints this section assumes (Neon's SQL editor only runs one statement at a time,
      `DO $$ ... EXCEPTION WHEN duplicate_object THEN NULL; END $$;` for idempotent
      `CREATE TYPE`/`ADD CONSTRAINT`, etc.).
- [ ] Confirm the change is **backward-compatible** — every deploy runs `prisma db push`
      automatically as part of the Vercel build (`08-deployment-cicd.md §5`), with **no manual
      approval gate**, so a breaking schema change goes straight to production the moment it merges:
  - Add column → make it **nullable** (or give it a default) so the still-deploying old code
    doesn't break on write.
  - Drop column → not in this release. Stop writing/reading it first, drop in a follow-up deploy.
  - Rename column → expand-contract: add the new column, dual-write, backfill, retire the old one
    in a later deploy.
  - Change type → new column + backfill + retire old, same as a rename.

## 1. Edit the schema

Edit `web/prisma/schema.prisma` directly — there is no `prisma migrate add` generator step for
this project. Naming/style: mirror the existing models (see `13-data-dictionary.md §1`
Conventions — `cuid()` string PKs, `createdAt`/`updatedAt` only where evidenced, no soft-delete
column, no generic `created_by`/`updated_by` base).

## 2. If the change needs a hand-written SQL script (backfill, index, anything `db push` can't do safely)

Add a new file under `web/prisma/migrations/manual_<name>.sql` or `web/prisma/sql/<date>_<name>.sql`
(both patterns exist in this repo — match whichever the most recent similar change used). Requirements,
evidenced from every existing script in this repo (`13-data-dictionary.md §6`):

- [ ] Every statement is idempotent: `ADD COLUMN IF NOT EXISTS`, `CREATE INDEX IF NOT EXISTS`,
      `CREATE TABLE IF NOT EXISTS`.
- [ ] If the script has more than one statement, add a top comment "CHẠY TỪNG CÂU MỘT" (run one
      statement at a time) — Neon's SQL editor rejects multi-statement submissions.
- [ ] `CREATE TYPE`/`ADD CONSTRAINT` wrapped in `DO $$ ... EXCEPTION WHEN duplicate_object THEN
      NULL; END $$;` so re-running the script after a partial failure doesn't error.
- [ ] No `CREATE INDEX CONCURRENTLY` — this repo doesn't use it (acceptable at current data
      volume; revisit before a table gets hot, per `13-data-dictionary.md §6`).

## 3. Backfill (if the column must eventually be NOT NULL)

1. Ship the column **nullable** first (either via `db push` alone, or a manual script if it needs
   a default backfilled onto existing rows).
2. Update application code to write it on every new row.
3. Run a backfill (a one-off script, or reuse the manual-SQL pattern above) for historical rows.
4. Only then alter the column to `NOT NULL` — as its own follow-up change, not bundled with step 1.

Do not collapse this into one change even for a small table — this project has no rollback
mechanism (§5), so a bad NOT NULL push has no scripted way back.

## 4. Apply

- **Local dev:** `npx prisma db push` against your local/dev `DATABASE_URL`, then run any new
  manual SQL script by hand against the same DB.
- **Production:** happens automatically as part of every Vercel deploy's build step
  (`prisma generate && prisma db push && next build`, `08-deployment-cicd.md §5.1`) — there is
  no separate "apply migrations" job to trigger. Any hand-written `manual_*.sql`/`sql/*.sql`
  script must be run **manually** against the production `DATABASE_URL` via the Neon SQL console
  — `db push` does not run it for you.

Verify: `\d "TableName"` in `psql` (or Neon's table browser) shows the expected shape; the app
boots and the affected feature's CRUD round-trips.

## 5. Rollback

**There is no rollback mechanism.** No tracked migration history exists to revert, and no "down"
script convention is used anywhere in this repo (`08-deployment-cicd.md §6.2`). If a bad schema
change reaches production:

- Rolling back the **application** (Vercel "Promote to Production" on a prior deployment,
  `runbooks/RB-001-service-fails-to-start.md §3.1`) does **not** undo the schema change — the
  previous app version may not be compatible with the new schema.
- Undoing the schema itself means hand-writing a corrective SQL statement and running it against
  production, the same way every other manual script here is run — there is no scripted undo.

Plan schema changes assuming this; the backward-compatibility rules in §0 exist specifically
because there's no safety net here.

## 6. Knowledge base updates

- [ ] New entity/aggregate → add it to `13-data-dictionary.md §2` Inventory + a new `§3.x` anchor
      section, and to `_meta/manifest.yml#data_entities` (keep both in sync — `13-data-dictionary.md`
      §2 says so explicitly).
- [ ] Field shape change on an existing entity → update its `§3.x` column table in
      `13-data-dictionary.md`.
- [ ] New PII column → also update `13-data-dictionary.md §5` PII inventory and
      `07-security-permissions.md §6`.
- [ ] If the change affects a bounded context's aggregate list → update `04-business-domain.md`.
- [ ] CHANGELOG entry under `[Unreleased]`.

## 7. PR checklist

- [ ] Change is backward-compatible per §0, OR the PR description documents the multi-step
      rollout (§3).
- [ ] Any new manual SQL script is idempotent and documented per §2.
- [ ] Ran locally against a non-production `DATABASE_URL` first (`08-deployment-cicd.md §9`
      pre-deploy checklist).
- [ ] Manual SQL script (if any) is committed AND a note is left for whoever deploys next that it
      must be run by hand against production — `db push` alone will not apply it.
- [ ] Knowledge base updated (§6).
