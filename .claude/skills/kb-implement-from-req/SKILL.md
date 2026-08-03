---
name: kb-implement-from-req
description: Drive the full implementation flow from a PM/BA requirement file (`09-requirements/backlog/REQ-NNNN-*.md`) — verify status, read AC + business rules, locate the owning service, implement code + tests, update manifest + traceability matrix + REQ status. Use when the user says "implement REQ-NNNN", "/kb-implement-from-req REQ-0042", "ship this requirement", or references a REQ id without specifying steps.
---

## Implement From Requirement — Flow 5

> Writes code AND knowledge. Always end with a human-reviewed PR — never auto-merge.

## When to use

Yes:
- "Implement REQ-0042" / "/kb-implement-from-req REQ-0042"
- "Ship the comment-on-ticket requirement"
- User pastes a REQ id without further instructions
- Right after `kb-pull-from-drive` lands a new approved REQ

No (skip this skill):
- REQ is still in `draft` / `reviewing` → use `kb-which-service` instead and tell the user
- The change has no REQ — use `playbooks/add-feature.md` directly
- The user only wants to estimate effort, not implement

## Procedure

### Step 1 — Locate and gate the REQ

```bash
ls 09-requirements/backlog/REQ-<NNNN>*.md
```

Read the file. Verify in this order:

1. **Frontmatter `status:`** is one of `approved` / `in-progress`. If `draft`, `reviewing`, `rejected`, `archived` → **STOP**. Tell the user and ask them to confirm a status advance.
2. **`target_service:`** is set and matches a service in `_meta/manifest.yml#services[]`. If missing → ask the user.
3. **Acceptance criteria** are present in Given/When/Then form. If only prose → ask the user to formalize before coding.
4. **`business_rules:`** list resolves to files under `09-requirements/business-rules/`. Read each.

### Step 2 — Implement via `Agent(kb-feature-task)` (dispatch the dev-flow core directly)

The REQ is gated and its owning service is known. The **explore → implement → doc-sync → PR-gate**
machinery is identical to a free-form task, so **dispatch `Agent(kb-feature-task)` directly**
(not the `/kb-feature-task` skill — that skill is now a 1-shot stub that just relays a `SUMMARY`,
so calling the agent straight avoids a redundant layer of indirection) rather than restating the
flow here — there is exactly one dev-flow implementation in this kit.

Hand `Agent(kb-feature-task)` everything it needs so it skips its own owner-routing:
- **Slug** = the REQ's feature slug (reuse an existing `docs/features/<slug>.md` if present).
- **Target service** = the `target_service:` you verified in Step 1 (so Phase 2 explores the right repo).
- **Acceptance criteria** = the REQ's Given/When/Then — each AC must map to ≥ 1 test (`Agent(kb-feature-task)`
  Phase 3 + the `test-guide.md` it writes).
- **Required context reads** (pass these so the layering/pitfalls aren't skipped): the REQ's
  `business_rules:` files, `services/<target_service>.md` (§3 layout, §4 domain, §10 pitfalls),
  `03-conventions.md` (layering/naming/route-prefix/permission key), `playbooks/add-feature.md`
  (the recipe), and any diagram the REQ references. Both `services/<target_service>.md` and
  `03-conventions.md` can be very large on a real project (700+ / 1000+ lines) — `grep -n` the
  named section headings first and `Read` with `offset`/`limit` around them, instead of reading
  either file whole just to pull out 2-3 named sections.

`Agent(kb-feature-task)` then runs its **Phase 2** (`Agent(kb-explore)` to locate `path:line`, fan
out ≤4 in parallel for a multi-area REQ; freshness gate on the source repo), **Phase 3** (implement
in the source repo, additive, no destructive ops without asking), **Phase 4** (sync feature doc +
manifest + service doc + CHANGELOG), and **Phase 5** (the `Skill(kb-review)` gate). Build + tests
must be green — **no "complete" without green tests.** It always ends the turn with a single
`STATUS: DONE` block (no approval-gate loop needed here — see `agents/kb-feature-task.md`); read
its `SUMMARY` before moving to Step 3.

> Conflict rule (REQ-specific): if existing code already partially satisfies an AC, propose a
> narrower implementation — **never** rewrite an AC to match code. A REQ↔code conflict is the
> user's to resolve (change-request supersede, or code change to match the REQ).

### Step 3 — Layer the REQ-specific knowledge on top

`/kb-feature-task` Phase 4 already updated the feature doc, manifest feature, service doc, and
CHANGELOG. A REQ adds **four things `/kb-feature-task` does not do** — apply them now:

1. **`_meta/manifest.yml#features[<id>]`** — `requirement_ids: [REQ-NNNN]` is **mandatory** here
   (a feature from a REQ that is untraceable to it fails `/kb-review` check 8). Set it with
   `./_meta/scripts/manifest-patch.py update --section features --id <id> --json '{"requirement_ids":["REQ-NNNN"]}'`
   — a targeted single-field patch, not a full `Read` + `Edit` of `manifest.yml`.
2. **`09-requirements/backlog/REQ-NNNN-*.md`** — flip frontmatter `status: done`; add a `delivered:`
   line with today's date + the PR url.
3. **`09-requirements/traceability-matrix.md`** — add a row mapping REQ → feature id → test files.
4. **CHANGELOG `[Unreleased]`** — **edit in place** the single line `/kb-feature-task` Phase 4 already
   added, reshaping it to REQ form (do **not** append a second line for the same REQ):
   ```
   ### Added — REQ-NNNN <title> (YYYY-MM-DD)
   - Service <id>: <one-line summary>. Tests: <count>. PR: #<n>.
   ```

### Step 4 — Validate + MR

```bash
./_meta/scripts/validate-manifest.sh
```

Open a GitLab MR (`glab mr create`, or push and create it in the UI). In the MR description, confirm each gate honestly — do not claim "validate-manifest passes" if it didn't.

## Hard rules

- **Never implement a REQ with `status` other than `approved` / `in-progress`** without explicit user override in the same turn.
- **Never mutate the REQ file's AC to match the code.** Conflicts go back to the PM/BA via a change-request, not a silent edit.
- **Every AC ≥ 1 mapped test.** If you cannot test an AC, surface it; do not pretend.
- **Locate before edit.** Pin `path:line` via `kb-explore` before any `Edit`; don't read whole files blindly.
- **`requirement_ids:`** is mandatory in the manifest feature when implementing from a REQ.
- **No auto-merge.** PR always goes to human review.
- **Never touch the source repo's tests for unrelated services** — keep scope to `target_service`.

## Output template

When done, report:

```
REQ-NNNN — <title>

Status        : approved → done
Service       : <target_service>
Feature id    : <new or updated id>
Endpoints     : <list>
Tests added   : <N> (each AC mapped)
Knowledge     :
  - manifest.yml#features[<id>]            (added requirement_ids)
  - services/<target_service>.md           (new anchor)
  - traceability-matrix.md                 (row added)
  - REQ-NNNN frontmatter                   (status → done)
  - CHANGELOG [Unreleased]                 (entry appended)
Validate      : ✓ validate-manifest.sh
PR            : <url> — awaiting human review

Reviewer notes:
  - <anything non-obvious — e.g. AC-3 needed clarification on …>
```
