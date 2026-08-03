# 10 — Architecture Decision Records (ADRs)

> The **why** behind the system. `01-architecture.md` shows what is wired today; ADRs explain why we chose this wiring and what we rejected.
>
> **Audience:** anyone joining the project who asks "why didn't we just use X?", and reviewers evaluating a proposed change against past decisions.

## 1. What's an ADR?

Each ADR records one decision: the context, the options considered, the choice, and the consequences. Following [MADR 4.0](https://adr.github.io/madr/) — short enough that nobody dreads writing one.

## 2. ID convention

| Type | Pattern | Example |
|------|---------|---------|
| ADR | `ADR-NNNN` | `ADR-0042` |

- IDs increase monotonically. **Never reuse** a retired ID.
- File name = full ID + short kebab slug: `ADR-NNNN-<slug>.md` (e.g. `ADR-0042-prefer-grpc-internally.md`).
- Leave a gap (5–10) when batch-importing so you can insert later.

## 3. Status lifecycle

```
proposed → accepted → (eventually) deprecated | superseded
                    ↘ rejected
```

| Status | Meaning |
|--------|---------|
| `proposed` | Drafted but not agreed yet — discuss in PR |
| `accepted` | Decision is in force — code reflects it |
| `rejected` | Decision was *not* taken — kept for memory |
| `superseded` | Replaced by another ADR — link `superseded_by` |
| `deprecated` | No longer applicable; no replacement |

Status lives in the ADR's frontmatter **and** in `_meta/manifest.yml#adrs[]`. Keep them in sync.

## 4. Writing an ADR

1. Copy [`_template.md`](./_template.md) → `ADR-NNNN-<slug>.md`.
2. Fill the sections. Keep options and consequences honest — list the costs we're accepting, not just the wins.
3. Append an entry to `_meta/manifest.yml#adrs[]` in the same PR.
4. Append a CHANGELOG `[Unreleased]` line referencing the ADR id.
5. If this supersedes a prior ADR, set both `superseded_by` (in the old) and `supersedes` (in the new).

## 5. When NOT to write an ADR

- Reversible local choices (variable names, file layout in one service).
- Library upgrades within a stable major version.
- Anything covered by an existing convention in `03-conventions.md`.

Rule of thumb: if a future engineer would ask "why?", write an ADR.

## 6. Index

| ID | Status | Title | Date |
|----|--------|-------|------|
| [ADR-0001](./ADR-0001-adopt-madr-format.md) | accepted | Adopt MADR for Architecture Decision Records | `2026-06-11` |
| [ADR-0002](./ADR-0002-kb-meta-doc-architecture.md) | accepted | KB meta-doc architecture: 2 front doors, single-source Hard Rules, Keep-a-Changelog versioning | `2026-06-21` |

> Keep this index in sync with `_meta/manifest.yml#adrs[]`. The validator script flags drift.

## 7. References

- [MADR 4.0](https://adr.github.io/madr/) — the format this folder follows.
- [Joel Parker Henderson — ADR examples](https://github.com/joelparkerhenderson/architecture-decision-record).
- `_meta/manifest.schema.json` — `adr` definition.
