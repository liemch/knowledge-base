# `_meta/config/` — Scanner configuration

> **Responsibility:** tell the scan pipeline (`../scripts/scan-code.py`, orchestrated by `/kb-generate` / `agents/scan-and-update.sh`) *what* to scan: where the source repo lives (`code_root`), which services exist, what language/stack each uses, and which globs to ignore.

| File | Purpose |
|------|---------|
| `scan-config.yml` | Live config. The template ships a SEED config (`code_root: "."`, no real source repo) so the pipeline runs cleanly end-to-end; wire it to the real codebase when onboarding. Committed — team-owned DATA. |
| `scan-config.example.yml` | Fully-documented sample covering every supported language/stack option. Copy + edit to enable the scanner. |

## Consumers

- `scripts/scan-code.py` — produces `../snapshots/latest.json` from it.
- `scripts/gen-repo-skills.py` — derives per-repo stack-tuned dev skills from each service's `language`.
- `scripts/kb-sync-status.py` — compares `code_root` HEAD vs `../state/kb-sync-state.yml`.
- CI job `kb:drift` — skips when this file is absent/unconfigured.

Stack-specific scan rules referenced by `language:` live in [`../stack-profiles/`](../stack-profiles/README.md).
