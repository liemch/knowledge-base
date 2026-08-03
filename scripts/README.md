# `scripts/` — Human-facing bootstrap (run once per project)

> **Responsibility:** one-time personalization of a freshly-cloned KB, run by a **human** at onboarding. Recurring, agent/CI-driven tooling does NOT live here — that is [`_meta/scripts/`](../_meta/scripts/README.md)'s job.

| Script | Purpose |
|--------|---------|
| `init-knowledge.sh` | Personalize this clone IN PLACE: substitute the `{{...}}` placeholder tokens across git-tracked text files, seed `CLAUDE.local.md`, re-seed the `_meta/versions/kb-version.yml` engine pin to this project's init point. `--dry-run` to preview, `--help` for all flags. |

## Canonical flow for a new project

```bash
git clone <this-repo> <my-project>-knowledge && cd <my-project>-knowledge
./scripts/init-knowledge.sh --name "Demo Platform" --code demo
# then, inside Claude Code:
/kb-generate     # scan the code repos → generate docs
/kb-audit        # benchmark & verify the KB
```

## Why this is NOT in `_meta/scripts/`

- **Different lifecycle:** this runs **once** at clone time; `_meta/scripts/` tools run repeatedly during KB operation (scan/benchmark/validate) and are invoked by skills/CI.
- **Different audience:** a newcomer's first command should be visible at the repo root, not buried in machine-internal `_meta/`.
- **Permission boundary:** `.claude/settings.json` auto-allows `Bash(./_meta/scripts/*)` for agents. This script rewrites the whole repo — keeping it outside that allowlist means an agent can't run it without an explicit prompt.

The other script outside `_meta/scripts/` is [`agents/scan-and-update.sh`](../agents/scan-and-update.sh) — the CI-friendly bash twin of the [`kb-scan`](../.claude/skills/kb-scan/SKILL.md) walkthrough; it stays paired with its skill doc.
