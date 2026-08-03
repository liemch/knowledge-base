---
name: verify
description: Build + test + lint this repo using its stack's exact commands, then report pass/fail. Use before declaring a change done or before a PR.
triggers: ["/verify", "verify the change", "run build and tests", "does it build", "chạy test", "build và test"]
flow: repo-skill
---

# verify — build + test + lint (stack-exact)

> Canonical flow for the repo-local `/verify` skill. The generated repo wrapper points here and
> supplies the stack via `./.claude/stack-profile.md`. Logic lives in the KB (this file) — single source.

## Procedure

1. **Read the stack profile** `./.claude/stack-profile.md` → its `## Verify` section + the
   `<!-- BEGIN: repo-specifics -->` block (the auto-detected build/test/lint commands for THIS repo).
2. **Run, in order, stopping at first failure:** lint → test → build (use the profile's exact commands;
   they were detected from the repo, so prefer them over generic defaults).
3. **On failure:** show the failing command + the relevant output tail; do not "fix" by weakening tests
   or deleting assertions. Triage: compile error → fix code; test failure → fix code or, if the test is
   genuinely stale, flag it for the user (never silently edit a test to pass).
4. **On success:** report the three commands run + a one-line green summary.

## Hard rules

- Use the **repo-specifics** commands from the profile, not assumptions. If they are still `TODO`
  (generic profile), read the repo's CI config (`.gitlab-ci.yml` / `Makefile`)
  to recover the real commands, run them, and report the commands back so the profile can be updated.
- Read-only on the KB; this skill only runs the repo's own tooling.
