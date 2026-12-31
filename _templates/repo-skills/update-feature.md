---
name: update-feature
description: Modify an EXISTING feature/endpoint in this repo following its stack conventions, then update the knowledge base (service doc, feature doc Source Commit + Changelog row, manifest if the contract changed). Repo-native entry to the KB /kb-feature-task flow.
triggers: ["/update-feature", "update feature:", "change endpoint:", "fix bug:", "sửa feature:", "sửa API:", "đổi behavior:"]
flow: repo-skill
---

# update-feature — modify an existing feature (stack-aware, KB-synced)

> Canonical flow for the repo-local `/update-feature` skill. The generated repo wrapper points here and
> supplies the stack via `./.claude/stack-profile.md`. Repo-native entry to the KB `/kb-feature-task` flow
> for CHANGES to existing behavior (the difference from `/add-feature` is steps 2–3 and the doc-sync shape).

## Procedure

1. **Read the stack profile** `./.claude/stack-profile.md` — layout, conventions, Verify cmd.
2. **Find the feature + its docs** — from the KB read `_meta/manifest.yml` for the feature owning this
   endpoint/behavior and its `knowledge_anchors` / `docs/features/<slug>.md` (so you know what the docs claim).
   Run `../<KBDIR>/_meta/scripts/kb-task.py before "<term>" "<identifier>"`: rules, code, past lessons.
3. **Locate the code** — dispatch `kb-explore` (read-only, ≤4) to pin the exact files/functions that
   implement the current behavior (cite `path:line`); read them before editing.
4. **Change in this repo** following the conventions; **update/extend the tests** to cover the new behavior
   (do not delete assertions to make it pass).
5. **Verify** — run `/verify` (profile's `## Verify`). Green before syncing docs.
6. **Update the knowledge base** (write only inside `../<KBDIR>/`):
   - Run `../<KBDIR>/_meta/scripts/kb-task.py after` here and correct every line under "Likely wrong".
   - Update the affected free-form sections of `../<KBDIR>/services/<owner_service>.md`.
   - In `../<KBDIR>/docs/features/<slug>.md`: bump `Source Commit` to the repo's new HEAD and add a
     `## Changelog` row describing the change (point at the workdoc/PR if any).
   - If the API/event/DB **contract changed**, update the manifest feature's `endpoints`/schema — and if it
     adds/removes a feature, treat the addition as `/add-feature` step 6 (user-reviewed).
   - Append one line to `../<KBDIR>/CHANGELOG.md [Unreleased]`.
7. **PR gate** — from the KB, run `/kb-review` over the diff.

## Hard rules

- Code is the source of truth; if the doc disagreed with the old code, fix the doc to match the new code.
- A behavior change MUST update the feature doc's `Source Commit` + a Changelog row (KB Sync Gate).
- Never auto-change manifest features that alter the contract without user review (CLAUDE.md §6).
- Never hand-edit `<!-- BEGIN: scan-* -->` anchor blocks. Do not commit/push unless asked.
