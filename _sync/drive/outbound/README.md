# `_sync/drive/outbound/` — Knowledge → Google Drive

> One-way sync direction: knowledge files → Google Drive so PM/BA can read without git access.
>
> **Audience of this README:** humans (dev / team lead). Agents read [`RUNBOOK.md`](./RUNBOOK.md).
> Shared policy (Drive scope guard, state-schema validation) lives in [`../README.md`](../README.md).

## 1. Overview

```
{{KNOWLEDGE_REPO}} (repo)
        │
        │ One-way sync (agent execute)
        ▼
Google Drive: {{DRIVE_PARENT_FOLDER}}/knowledge-from-code/
        ├── 00-overview/      (PM + BA — read first)
        ├── 01-flows/         (PM + BA — sequence diagrams)
        ├── 02-permissions/   (PM — permission tree)
        └── 03-business-rules/ (BA — per-service detail)
```

## 2. Files in this direction

| File | Purpose |
|------|---------|
| [`drive-sync.yml`](./drive-sync.yml) | Config: which local file → which Drive folder/file |
| [`drive-sync.schema.json`](./drive-sync.schema.json) | JSON Schema validating the config |
| [`state/sync-state.json`](./state/sync-state.json) | Runtime state — `drive_file_id` + `content_hash` + timestamp |
| [`state/sync-state.schema.json`](./state/sync-state.schema.json) | Schema for the state file (outbound-specific fields; shared envelope via `allOf` → [`../sync-state-base.schema.json`](../../sync-state-base.schema.json)) |
| [`scripts/validate-sync-config.sh`](./scripts/validate-sync-config.sh) | Config validator |
| [`scripts/compute-hashes.py`](./scripts/compute-hashes.py) | SHA-256 hashes + sync plan generator |
| [`scripts/prepare-uploads.py`](./scripts/prepare-uploads.py) | Builds `state/prepared-uploads.json` (content + hint header) for the agent upload loop |
| [`scripts/extract-upload.py`](./scripts/extract-upload.py) | Prints one prepared upload (metadata or content) by index |
| [`RUNBOOK.md`](./RUNBOOK.md) | Step-by-step agent execution guide |

## 3. When to use

### Use case 1 — first sync (initial setup)

User says: "Create a knowledge folder on Drive and upload all business files for PM/BA."

→ Agent reads `RUNBOOK.md` §2 → §3 → §4. Creates subfolders + uploads (first run = N creates).

### Use case 2 — incremental sync

User says: "Sync knowledge to Drive."

→ Agent runs `compute-hashes`, uploads only changed files.

### Use case 3 — add a new file to the sync list

User: "Also sync `06-integrations.md` for PM."

→ Edit `drive-sync.yml`, add an entry under `mappings:`, remove from `excluded:`.

→ Validate: `./_sync/drive/outbound/scripts/validate-sync-config.sh`

→ Trigger sync.

### Use case 4 — remove a file from sync

User: "Stop syncing `services/web-app.md`."

→ Set `include: false` or move to `excluded:`.

→ ⚠ Drive file is NOT auto-deleted (`policy.delete_orphan_drive_files = false`). Delete manually.

## 4. Filter logic — what gets synced?

| Criterion | Sync? |
|-----------|-------|
| Business rules / domain logic? | ✅ |
| Sequence diagram / flow? | ✅ |
| Permission tree? | ✅ (for PM) |
| Code conventions / tech stack / CI-CD? | ❌ |
| Dev playbook? | ❌ |
| Agent automation infra (`_meta/`, `_templates/`, `_sync/`)? | ❌ |

See [`drive-sync.yml`](./drive-sync.yml) — `mappings:` vs `excluded:`.

## 5. Mermaid diagrams on Drive

⚠ Google Drive does **not render** Mermaid in markdown previews.

| Option | Trade-off |
|--------|-----------|
| Keep raw codeblocks | PM must copy-paste into <https://mermaid.live> to view |
| Render PNG embed | Mermaid-cli + PNG upload (extra tooling) |
| Convert to Google Doc with inline image | Loses markdown fidelity |
| Export to PDF | Best fidelity but not editable on Drive |

A short hint is prepended to each synced file pointing PM to <https://mermaid.live>.

## 6. Conflict policy

- **Knowledge wins** — the repo is always the source of truth.
- If PM/BA edits a file on Drive → that edit is **overwritten** on the next sync.
- PM/BA propose changes via Drive comments or issues on the repo.

## 7. References

- Agent execution: [`RUNBOOK.md`](./RUNBOOK.md)
- Shared Drive scope guard: [`../README.md` §3](../README.md)
- Inbound counterpart: [`../inbound/README.md`](../inbound/README.md)
- Source manifest: [`../../../_meta/manifest.yml`](../../../_meta/manifest.yml)
- Changelog: [`../../../CHANGELOG.md`](../../../CHANGELOG.md)
