# `_sync/drive/` — Channel: Google Drive (PM/BA bridge)

> Two one-way sync directions between this repo and Google Drive, so PM/BA can read
> knowledge and hand back requirements **without git access**.
>
> **Transport:** every Drive call goes through the **Google Drive MCP** tools
> (`mcp__gdrive__*` / `mcp__claude_ai_Google_Drive__*`) — there is no REST client or
> service-account code in this repo. MCP is an implementation detail the RUNBOOKs
> reference; the folder is named after the **channel** (Drive), directions nest inside.
>
> **Audience of this README:** humans (dev / team lead). Agents read the per-direction
> `RUNBOOK.md`.

## 1. Layout — one folder per direction

| Path | Responsibility | Skill that drives it |
|------|----------------|----------------------|
| [`outbound/`](./outbound/README.md) | KB → Drive `knowledge-from-code/`. Push curated business docs (flows, permissions, business rules) for PM/BA to read. | `/kb-push-to-drive` |
| [`inbound/`](./inbound/README.md) | Drive `requirements-from-ba/` → `09-requirements/`. Pull PM/BA docx/xlsx, convert to markdown, open an MR draft. | `/kb-pull-from-drive` |

Each direction folder is self-contained and symmetric:
`README.md` (human overview) · `RUNBOOK.md` (agent step-by-step) · config `*.yml` + `*.schema.json` · `scripts/` · `state/`.

```
{{KNOWLEDGE_REPO}} (repo)
   │  outbound/ (one-way, agent executes)          inbound/ (one-way, MR draft — never auto-merge)
   ▼                                                ▲
Google Drive {{DRIVE_PARENT_FOLDER}}/               │
   ├── knowledge-from-code/     ◄─ outbound writes ─┘─ inbound reads ─► requirements-from-ba/
```

## 2. Validating a state file against its schema

The two concrete state schemas (`outbound/state/sync-state.schema.json`,
`inbound/state/inbound-state.schema.json`) `allOf`-reference the shared base by its `$id`
(`knowledge-base/sync-state-base.schema.json`, file at [`../sync-state-base.schema.json`](../sync-state-base.schema.json)).
A validator must be given the base schema to resolve that ref — e.g. `ajv validate -s
<state>.schema.json -r _sync/sync-state-base.schema.json -d <state>.json`, or register the base
in the schema registry first. A bare `validate(schema, data)` without the base loaded will raise
an unresolved-`$ref` error.

## 3. Drive scope guard (canonical — both sync directions)

> **Single source for the Drive scope rules.** Both `kb-push-to-drive` (outbound) and `kb-pull-from-drive`
> (inbound) obey this one list — they point here instead of each restating it, so the policy can't
> drift between the two skills. **Enforcement is not advisory:** the PreToolUse hook
> [`.claude/hooks/block-drive-out-of-scope.sh`](../../.claude/hooks/block-drive-out-of-scope.sh)
> intercepts every `mcp__claude_ai_Google_Drive__*` call and **fails closed** (blocks all Drive ops
> if no scope is configured).

- **`ALLOWED_ROOT`** = `{{DRIVE_PARENT_FOLDER_ID}}` (`{{DRIVE_PARENT_FOLDER}}`), set in the developer's
  `CLAUDE.local.md` / `settings.local.json#env` as `ALLOWED_ROOT_ID`. All sync stays inside it.
- **Never call `list_recent_files`** (leaks scope outside `ALLOWED_ROOT`).
- **Never call `search_files` without a `parentId`** scoped to `ALLOWED_ROOT`.
- **`create_file` / `copy_file` parents must equal `ALLOWED_ROOT`** (the hook rejects otherwise).
- **Announce every tool call first** ("Sẽ gọi `<tool>` với `<param>` trong subfolder `<x>` của {{DRIVE_PARENT_FOLDER}}").
- `outbound/drive-sync.yml` / `inbound/inbound-map.yml` schema checks enforce `drive_root.parent_id == ALLOWED_ROOT`.

Direction-specific subfolders (the only per-skill difference): outbound writes
`knowledge-from-code/`; inbound reads **only** `requirements-from-ba/` (must not stray into other
subfolders, including `knowledge-from-code/`).

## 4. References

- Outbound detail: [`outbound/README.md`](./outbound/README.md) · agent: [`outbound/RUNBOOK.md`](./outbound/RUNBOOK.md)
- Inbound detail: [`inbound/README.md`](./inbound/README.md) · agent: [`inbound/RUNBOOK.md`](./inbound/RUNBOOK.md)
- Module overview (all channels): [`../README.md`](../README.md)
- Source manifest: [`../../_meta/manifest.yml`](../../_meta/manifest.yml)
- Automation overview: [`../../AUTOMATION.md`](../../AUTOMATION.md)
- Drive constraints: developer's `CLAUDE.local.md` § Google Drive MCP
