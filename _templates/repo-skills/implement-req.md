---
name: implement-req
description: Implement an approved PM/BA requirement (09-requirements/backlog/REQ-NNNN) in this repo following its stack conventions, then update manifest + traceability matrix + REQ status. Repo-native entry to the KB /kb-implement-from-req flow.
triggers: ["/implement-req", "implement REQ-", "ship requirement", "làm REQ-", "triển khai REQ-"]
flow: repo-skill
requires: req-workflow
---

# implement-req — implement an approved REQ in this repo (stack-aware, KB-synced)

> Canonical flow for the repo-local `/implement-req` skill. Generated ONLY for repos in a KB that
> actually uses the REQ workflow (a populated `09-requirements/`), so it is never a dead command.
> Repo-native entry to the KB `/kb-implement-from-req` orchestration; supplies the stack via
> `./.claude/stack-profile.md`.

## Procedure

1. **Read the REQ** — `../<KBDIR>/09-requirements/backlog/REQ-NNNN-*.md`. Verify it is approved/ready
   (status), and read its Acceptance Criteria + business rules. If not approved, stop and tell the user.
2. **Read the stack profile** `./.claude/stack-profile.md` — layout, conventions, "How to add", Verify cmd.
3. **Locate the owning service + code** — `/kb-which-service` from the KB for the REQ's feature, then
   `kb-explore` (read-only, ≤4) to pin the files/layers to touch in THIS repo (cite `path:line`).
4. **Implement in this repo** to satisfy every Acceptance Criterion, following the profile + conventions.
   Add tests that map to the ACs (one test per AC where feasible).
5. **Verify** — run `/verify` (profile's `## Verify`). Green before updating the KB.
6. **Update the knowledge base** (write only inside `../<KBDIR>/`):
   - Update `services/<owner_service>.md` free-form sections + `docs/features/<slug>.md` if present.
   - Update `_meta/manifest.yml` feature with `requirement_ids: [REQ-NNNN]` (user-reviewed if it adds a feature).
   - Update the traceability matrix (REQ → feature → code → test) and set the REQ status (in-progress/done).
   - Append one line to `CHANGELOG.md [Unreleased]`.
   - Full orchestration: `../<KBDIR>/.claude/skills/kb-implement-from-req/SKILL.md` — follow it for the details.
7. **PR gate** — from the KB, run `/kb-review` (it checks REQ↔test↔doc sync).

## Hard rules

- Only implement an **approved** REQ; do not invent ACs. Unknown business rules → ask, don't guess.
- Every done/verified REQ needs a test mapping (KB Sync Gate enforces this).
- Code is the source of truth for what exists; the REQ is the source of truth for intent.
- Do not commit/push unless asked.
