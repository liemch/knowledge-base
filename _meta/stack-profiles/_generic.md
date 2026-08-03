---
stack: generic
language: "*"
display: Generic (stack without a dedicated profile)
---

# Stack profile — Generic fallback

> Read by the repo-local dev skills (`/add-feature`, `/update-feature`, `/implement-req`, `/verify`).
> Used when the repo's `language` has no dedicated profile yet. It keeps the dev flow usable but
> asks you to confirm the commands/layout from the repo. Code is the source of truth.
>
> **To make this repo first-class:** add `_meta/stack-profiles/<stack>.md` in the KB (copy this
> file's shape, fill real commands/layout) and re-run `gen-repo-skills.py` — the mechanism already
> supports every stack; only the profile file is missing.

<!-- BEGIN: repo-specifics -->
- **Build:** `> TODO (confirm from repo): build command`
- **Test:** `> TODO (confirm from repo): test command`
- **Lint:** `> TODO (confirm from repo): lint command`
- (auto-filled by `gen-repo-skills.py` with whatever build/test files it detects; otherwise TODO)
<!-- END: repo-specifics -->

## Verify (run before declaring a change done)

Run the repo's documented build + test + lint. If undocumented, ask the user / read the CI config
(`.gitlab-ci.yml`, `Makefile`) and capture the commands back into this profile.

## Layout

Confirm from the repo before editing:

| Concern | Where (confirm) |
|---------|-----------------|
| Entrypoints | `> TODO` |
| Endpoints / routes | `> TODO` |
| Business logic | `> TODO` |
| Persistence | `> TODO` |
| Tests | `> TODO` |

## Conventions

Read the repo's existing code and any `CONTRIBUTING`/style config; match the surrounding code.

## How to add a feature

1. Locate the analogous existing feature (use the `kb-explore` agent).
2. Mirror its structure (route → logic → data → test).
3. Add a test alongside the existing tests.
4. Run the repo's build + test + lint.

## Where tests go

Wherever the repo already keeps tests — mirror the existing convention.
