# Services — Per-service deep dives

> One file per deployable service. The file is the **canonical reference** for engineers onboarding to that service: file map, APIs, persistence, jobs, integrations, known pitfalls.
>
> When the cross-cutting docs (`00-` ... `08-`) and a service file disagree, the **service file wins** for service-specific details, and the cross-cutting doc is updated.

## Convention

- File name = the service `id` from `_meta/manifest.yml`. Example: `services/payments.md`.
- Each file follows [`_template.md`](./_template.md). Copy + fill in.
- Each section has an anchor (`<!-- BEGIN: ... -->` / `<!-- END: ... -->`) so `_meta/scripts/gen-knowledge.py` can update individual blocks without rewriting the whole file.

## Generating service files

Two paths:

1. **Manually:** copy `_template.md` → `services/<service-id>.md` → fill.
2. **From a code scan:** run `_meta/scripts/scan-code.py` (config-driven). For an end-to-end walkthrough, ask Claude to use the `kb-scan` skill (see [`../.claude/skills/kb-scan/SKILL.md`](../.claude/skills/kb-scan/SKILL.md)).

After creating or updating a file:

```bash
./_meta/scripts/validate-manifest.sh
```

…to ensure manifest anchors still resolve.

## Index

This index is filled per project. Add a row when you add a service file.

| Service id | File | Stack | Owns |
|------------|------|-------|------|
| `web` | [`web.md`](./web.md) | Next.js 16 (App Router) + Prisma 7 + PostgreSQL | `editorial-content`, `distribution`, `identity`, `administration`, `operations` |
