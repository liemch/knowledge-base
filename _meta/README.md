# `_meta/` — Machine-readable brain of the knowledge base

> Everything agents and CI read/write *about* the KB lives here: the manifest index, version pins, benchmark contract, sync state, scanner config, and the deterministic tooling. Human-facing knowledge lives in the numbered docs (00-14), `services/`, `runbooks/`.

## Layout — one folder per responsibility

| Path | Responsibility | Owned by (ENGINE/DATA) |
|------|----------------|------------------------|
| `manifest.yml` | Machine-readable index of the whole KB (services, features, ADRs, runbooks). **Entry point for multi-file questions.** Stays at `_meta/` root — it is one of the two sentinels (`CLAUDE.md` + `_meta/manifest.yml`) that identify the KB root for every script/hook. | DATA |
| `manifest.schema.json` | JSON-Schema that `manifest.yml` must validate against (`scripts/validate-manifest.sh`, CI gate) | ENGINE |
| [`versions/`](./versions/README.md) | Pin of the KB-template **engine version** in use + upgrade history (`kb-version.yml`). Read/bumped by `/kb-upgrade`. | DATA |
| [`benchmark/`](./benchmark/README.md) | Benchmark **contract** (`kb-expectations.yml`): which checks run, weights, verdict tiers. Read by `scripts/kb-benchmark.py` (`/kb-audit`). | ENGINE |
| [`state/`](./state/README.md) | Code↔KB **sync checkpoint** (`kb-sync-state.yml`): which phases/services `/kb-generate` finished, at which source commit. | DATA |
| [`config/`](./config/README.md) | **Scanner configuration** (`scan-config.yml`): where the source code lives, which services/languages to scan. | DATA |
| [`scripts/`](./scripts/README.md) | Deterministic tooling: scan, diff, benchmark, validate, export, generate. | ENGINE |
| [`stack-profiles/`](./stack-profiles/README.md) | Per-stack scan rules + doc guidance (dotnet, go, python, react, angular, flutter) used by the scanner and `gen-repo-skills.py`. | ENGINE |
| [`snapshots/`](./snapshots/README.md) | JSON inventories produced by `scripts/scan-code.py` + drift reports vs the manifest. | DATA (generated) |
| [`exports/`](./exports/README.md) | Generated export artifacts (OKF bundle, …) — gitignored. | DATA (generated) |

## Invariants (keep in sync — enforced by `/kb-review`)

- `versions/kb-version.yml#engine_version` **must match** `benchmark/kb-expectations.yml#suite_version`.
- Every `*.yml` that ships as team data has a committed `*.example.yml` sibling in the same folder.
- `manifest.yml` must validate against `manifest.schema.json` (`./scripts/validate-manifest.sh`).

## Three version axes — don't mix them up

1. `versions/kb-version.yml#engine_version` — which **engine** (template) version the team runs. TEAM ↔ UPSTREAM.
2. `state/kb-sync-state.yml` — how far docs are **synced against the team's codebase**. TEAM ↔ CODEBASE.
3. `manifest.yml#version` — the team's manifest **content** version. Internal to the team.
