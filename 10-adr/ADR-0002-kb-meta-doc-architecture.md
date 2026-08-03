---
id: ADR-0002
title: "KB meta-doc architecture: 2 front doors, single-source Hard Rules, Keep-a-Changelog versioning"
status: accepted
date: 2026-06-21
deciders:
  - "unknown — this ADR predates the ContentWrite KB instance (shipped with the KB-template engine scaffold); see kb-template engine history, not this project's git log"
consulted: []
informed: []
supersedes: []
superseded_by: ""
related_services: []
related_features: []
---

# ADR-0002 — KB meta-doc architecture: 2 front doors, single-source Hard Rules, Keep-a-Changelog versioning

<!-- BEGIN: adr-0002 -->

## Context and problem statement

The knowledge-base scaffold ships five top-level markdown files that all claim to be
an entrypoint: `CLAUDE.md`, `AGENTS.md`, `AUTOMATION.md`, `GUIDEBOOK.md`, `README.md`.
Each accumulated its own copy of the Hard Rules, its own service-map table, and its own
"read me first" instruction. The result: five maintenance surfaces for the same facts,
rule drift across copies, and confused agents that don't know which file has authority.

Separately, `CHANGELOG.md` grew into a design diary — all entries accumulated under
`[Unreleased]` with no version ever cut, and individual entries contained multi-paragraph
rationale that belongs in ADRs rather than a changelog.

## Decision drivers

- Agents need exactly one authoritative source per rule; any duplicated copy introduces
  drift and confusion about which version wins.
- Humans and agents have different starting points; two distinct front doors avoid forcing
  humans to read agent-machine prose and vice versa.
- Keep-a-Changelog requires a released version before `[Unreleased]` means anything; an
  infinite `[Unreleased]` provides no reference anchor for "what shipped".
- The `check-cross-file-sync.py` gate already enforces skill registration in two specific
  places (`CLAUDE.md §5` and `.claude/skills/README.md`); any structural changes must keep
  those two in sync.

## Considered options

1. **Two front doors + single-source rules (chosen)** — `CLAUDE.md` (agents) and `README.md`
   (humans) are the canonical entrypoints. Hard Rules live only in `CLAUDE.md §6`. All other
   files (AGENTS, AUTOMATION, GUIDEBOOK) carry a one-line pointer to that section. Long
   design rationale moves to `10-adr/`.
2. **Merge all meta-docs into one file** — eliminates duplication but produces a 1000+ line
   file that no agent can efficiently navigate; breaks existing cross-references.
3. **Keep all copies, add a linting script** — preserves the current structure but adds
   maintenance overhead and doesn't solve the fundamental confusion about authority.

## Decision outcome

**Chosen option: 1** — two front doors, single-source Hard Rules, trim changelog.

CLAUDE.md is the authoritative agent operating manual; README.md is the authoritative
human onboarding document. Every other meta-doc is a focused reference that links back
to these two rather than restating their content.

### Positive consequences

- One place to edit Hard Rules; zero drift between copies.
- New agents/contributors immediately understand the authority hierarchy.
- CHANGELOG entries are concise; design rationale lives in ADRs where it is searchable
  and versioned.
- `check-cross-file-sync.py` continues to enforce skill registration without modification.

### Negative consequences (costs we accept)

- Three files (AGENTS, AUTOMATION, GUIDEBOOK) now have a "see CLAUDE.md §6" indirection
  for Hard Rules — one extra hop when reading those files in isolation.
- GUIDEBOOK's previous "read me first" claim is removed; agents that cached that instruction
  need to update their mental model to "CLAUDE.md first".

### Triggers to revisit

- If a third distinct audience (e.g. security auditors, on-call engineers) emerges with
  materially different reading needs, consider a third front door rather than expanding either
  existing one.
- If the Hard Rules grow beyond 10 items, consider extracting them into a dedicated
  `HARD-RULES.md` with `CLAUDE.md §6` becoming a pointer — same single-source principle.

## Pros and cons per option

### Option 1 — Two front doors + single-source rules

- ✅ Zero rule drift — one edit point per rule.
- ✅ Routing is obvious: agent → CLAUDE.md, human → README.md.
- ✅ CHANGELOG stays concise; ADRs carry design history.
- ❌ Minor indirection in AGENTS/AUTOMATION/GUIDEBOOK for Hard Rules.

### Option 2 — Merge all meta-docs

- ✅ Absolute single file, no cross-file navigation needed.
- ❌ ~1000+ lines; agents waste context window on irrelevant sections.
- ❌ Breaks ~30 existing cross-references across skills, agents, CI.

### Option 3 — Keep copies, add linting

- ✅ No structural change required.
- ❌ Copies diverge the moment someone edits one; linting adds CI burden without solving root cause.

## Links

- Implements: refactor/consolidate-meta-docs (branch)
- Related: `CLAUDE.md §6` (canonical Hard Rules), `.claude/skills/kb-review/scripts/check-cross-file-sync.py`

<!-- END: adr-0002 -->
