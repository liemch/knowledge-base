---
id: ADR-0001
title: "Adopt MADR for Architecture Decision Records"
status: accepted
date: "2026-06-11"
deciders:
  - "unknown — this ADR predates the ContentWrite KB instance (shipped with the KB-template engine scaffold); see kb-template engine history, not this project's git log"
consulted: []
informed: []
supersedes: []
superseded_by: ""
related_services: []
related_features: []
---

# ADR-0001 — Adopt MADR for Architecture Decision Records

<!-- BEGIN: adr-0001 -->

## Context and problem statement

The knowledge base has cross-cutting docs (`01-architecture.md`, `03-conventions.md`, …) and per-service docs, but no place to record **why** a structural choice was made. Decisions get lost in chat, slide decks, and meeting notes; six months later someone proposes the rejected option again because nobody remembers it was considered.

We need a lightweight, agent-readable place to capture each non-trivial architectural decision once and link it to the code and manifest entries it affects.

## Decision drivers

- **Lightweight enough that engineers actually write them** — multi-page templates die unloved.
- **Discoverable by agents** — must follow the same `<!-- BEGIN: id -->` / `<!-- END: id -->` anchor pattern as the rest of the KB so `_meta/manifest.yml` can reference individual ADRs.
- **Stable IDs** — references from manifest, code comments, and PRs must survive rewrites.

## Considered options

1. **MADR 4.0** — one file per decision, fixed YAML frontmatter + free-form sections.
2. **Michael Nygard original ADR template** — older, simpler (Context / Decision / Status / Consequences). No frontmatter.
3. **One central `decisions.md` file** — append-only changelog of decisions.

## Decision outcome

**Chosen option:** **MADR 4.0** — its YAML frontmatter is machine-readable (id, status, supersession), the anchor markers fit our existing manifest conventions, and the per-file layout matches how we already store REQs and runbooks.

### Positive consequences

- Each ADR can be referenced by `_meta/manifest.yml#adrs[].file` exactly like a REQ or runbook.
- Status changes (proposed → accepted → superseded) survive file moves because the id is in the frontmatter.
- The template's "considered options" + "decision drivers" sections force authors to write down the trade-off, not just the winner.

### Negative consequences (costs we accept)

- Slightly heavier than the Nygard format — five extra sections to fill.
- Two sources of truth for status (frontmatter + manifest); the validator script keeps them in sync.

### Triggers to revisit

- We try to write our first 5 ADRs and engineers consistently skip the "considered options" section → switch to Nygard.
- The manifest validator can't keep status in sync → consider moving status to manifest only.

## Pros and cons per option

### MADR 4.0

- ✅ Frontmatter is machine-readable.
- ✅ Sections (drivers, options, consequences) match how we evaluate trade-offs in PR reviews.
- ❌ Slightly verbose; risk of "template theatre".

### Nygard original

- ✅ Maximally short.
- ❌ No machine-readable header — agents must parse prose to know status.

### Central `decisions.md`

- ✅ One file to grep.
- ❌ Doesn't survive scale; can't anchor per-decision; merge conflicts on every PR.

## Links

- [MADR 4.0 specification](https://adr.github.io/madr/)
- Related schema: `_meta/manifest.schema.json#$defs/adr`
- Related folder: [`10-adr/`](.)

<!-- END: adr-0001 -->
