# Playbook — Add a database migration

> Add / apply / roll back a schema migration. Stack-agnostic — adapt the commands to your ORM (`dotnet ef`, `prisma migrate`, `alembic`, `sequelize-cli`, `golang-migrate`, …).

## 0. Before you start

- [ ] Identify the owning service. Each service has its own schema; never modify another service's tables.
- [ ] Read the existing migrations to mirror naming + style.
- [ ] Confirm the change is **backward-compatible**:
  - Add column → must be **nullable** (or have a sane default) so old code still inserts.
  - Drop column → not in this release. First stop writing it, then drop in a follow-up.
  - Rename column → expand-contract: add new, dual-write, migrate, retire old.
  - Change type → almost always: new column + backfill + retire old.

## 1. Generate the migration file

```bash
{{MIGRATION_CMD_GENERATE}}
# examples:
#   dotnet ef migrations add 20260520120000_AddOrderStatusIndex --project ./src/{{Service}}.EntityFrameworkCore
#   npx prisma migrate dev --name add_order_status_index
#   alembic revision -m "add order status index" --autogenerate
#   migrate create -ext sql -dir db/migrations add_order_status_index
```

Naming: `<TIMESTAMP>_<verb><Noun>` — e.g. `20260520120000_AddOrderStatusIndex.cs`.

## 2. Review the generated SQL

- [ ] No drops you didn't intend.
- [ ] No renames pretending to be add+drop.
- [ ] Indexes you didn't ask for were not added by auto-detection.
- [ ] Foreign keys reference tables in **this service's schema only**.

If the generator hallucinated something, edit the migration file by hand. Migrations are checked in source — they are not "regenerate from latest snapshot" artifacts.

## 3. Backfill (if needed)

Adding a NOT NULL column to a large table:

1. Migration #1: add column **nullable**.
2. Application code: write to it on every new row.
3. Backfill job (or one-off script) populates historical rows.
4. Migration #2: alter column to NOT NULL.

Do not collapse this into one migration even for "small" tables — once you do, you can't roll back without data loss.

## 4. Apply locally

```bash
{{MIGRATION_CMD_APPLY}}
# examples:
#   dotnet ef database update --project ./src/{{Service}}.EntityFrameworkCore --startup-project ./src/{{Service}}.DbMigrator
#   npx prisma migrate deploy
#   alembic upgrade head
#   migrate -path db/migrations -database "$DATABASE_URL" up
```

Verify:

- The table looks as expected (`\d <table>` in psql, `DESC <table>` in MySQL, `sp_help` in SQL Server).
- The app boots and CRUD round-trips.

## 5. Roll back locally (sanity check)

Even if you don't plan to roll back in prod, rolling back locally exercises the `Down` path and catches mistakes:

```bash
{{MIGRATION_CMD_ROLLBACK}}
```

If rollback fails, fix the `Down` method or document that the migration is **forward-only** in the migration file's top comment.

## 6. Knowledge base updates

- [ ] If the migration adds a new entity / aggregate, update `04-business-domain.md`.
- [ ] If the migration changes a field shape, update the entity row in `services/<service-id>.md` §4.
- [ ] CHANGELOG entry under `[Unreleased]`.

## 7. CI / CD considerations

- The deploy pipeline runs migrations in a separate job before the service is updated (see `08-deployment-cicd.md` §5.2).
- That job is **idempotent** — re-running on a failure must not duplicate-apply.
- Long-running migrations: split into a maintenance window job + a hot fix migration the runtime can apply.

## 8. PR checklist

- [ ] Migration is backward-compatible OR the PR description documents the multi-step rollout.
- [ ] `Down` works locally (or `forward-only` is documented).
- [ ] No schema drift between dev/staging/prod (same migration applies everywhere).
- [ ] Generated migration file is committed.
- [ ] Knowledge base updated.
