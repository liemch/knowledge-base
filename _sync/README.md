# `_sync/` — Sync bridges: knowledge base ↔ external PM/BA channels

> Everything that syncs this repo with a system PM/BA actually use lives here —
> **one folder per channel, one subfolder per direction**, so the tree itself tells you
> what talks to what:
>
> ```
> _sync/
> └── drive/            ← channel: Google Drive (transport: Google Drive MCP)
>     ├── outbound/     ← KB → Drive  (/kb-push-to-drive)
>     └── inbound/      ← Drive → KB  (/kb-pull-from-drive)
> ```

## Layout

| Path | Responsibility |
|------|----------------|
| [`drive/`](./drive/README.md) | Google Drive channel — the only channel today. Both directions + the canonical **Drive scope guard** live there. |
| [`sync-state-base.schema.json`](./sync-state-base.schema.json) | **Shared** state envelope (`_schema_version`, `last_full_sync_*`, per-file status, folder-id map) referenced by every direction-specific state schema via `allOf` → `$id`. Channel-agnostic, so it stays at `_sync/` root. |

## Adding a new channel (e.g. Confluence, Jira)

Create `_sync/<channel>/` mirroring `drive/`: a channel `README.md` (overview + channel scope
guard), then `<direction>/` folders each self-contained with `README.md` · `RUNBOOK.md` ·
config `*.yml` + `*.schema.json` · `scripts/` · `state/`. Reuse
`sync-state-base.schema.json` for the state envelope.

## References

- Drive channel: [`drive/README.md`](./drive/README.md)
- Automation overview: [`../AUTOMATION.md`](../AUTOMATION.md)
- Source manifest: [`../_meta/manifest.yml`](../_meta/manifest.yml)
