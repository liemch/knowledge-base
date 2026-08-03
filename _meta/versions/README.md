# `_meta/versions/` — Engine version pin & upgrade history

> **Responsibility:** record which version of the KB-template ENGINE (scripts + skills + benchmark rubric released upstream by SemVer tag) this KB is running, and the history of upgrades. This is the file `/kb-upgrade` reads to compute the delta and bumps after each upgrade step passes audit.

| File | Purpose |
|------|---------|
| `kb-version.yml` | The live pin: `engine_version`, upstream remote/tag, upgrade history. Committed — team-owned DATA. |
| `kb-version.example.yml` | Reference template with full field documentation. Copy when bootstrapping a KB that predates version pinning. |

## Invariant

`kb-version.yml#engine_version` must equal `../benchmark/kb-expectations.yml#suite_version` — enforced by `/kb-review` (`check-cross-file-sync.py`, ENGINE-VERSION-SYNC).

## Not to be confused with

- `../state/kb-sync-state.yml` — how far `/kb-generate` synced docs against the team codebase (TEAM ↔ CODEBASE).
- `../manifest.yml#version` — the team's manifest content version. `/kb-upgrade` never touches it.
