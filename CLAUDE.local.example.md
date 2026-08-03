# Personal overrides — `CLAUDE.local.md`

This file is loaded by Claude Code in addition to the team-shared `CLAUDE.md`, but is **not** committed (each subproject's `.gitignore` should ignore `CLAUDE.local.md`). Use it for:

- Your local environment quirks (different DB / cache ports, custom hostfile entries)
- Personal workflow preferences that wouldn't apply to teammates
- Sensitive info Claude needs to know but shouldn't end up in source control (NEVER paste real secrets — use vault references or environment variable names instead)

<!-- ─────────────────────────────────────────────────────────────────
     Each section below is OPTIONAL. Delete or replace the ones you
     don't need. Nothing here is required to use the knowledge base.
     ───────────────────────────────────────────────────────────────── -->

## Local infrastructure ports (example)

```
- My local SQL Server runs on `localhost:1433`.
- Redis on `localhost:6380` instead of 6379.
```

## My active focus (example)

```
- I am currently working on the `{{FEATURE}}` feature in `{{SERVICE}}`.
  Default to that service when scope is ambiguous.
```

## Environment variables (example)

```
- I keep my IAM client secret in macOS keychain entry "{{KEYCHAIN_ENTRY}}".
  Don't paste it into any file. Reference it via:
    security find-generic-password -s {{KEYCHAIN_ENTRY}} -w
  if you need it for a one-off command.
```

---

## Google Drive MCP — scope guard (only if you use the Drive sync module)

> **Important:** The OAuth scope of the connector is broader than `drive.file` — Claude has technical access to the **entire Drive** of the authenticated account. The rules below are a **behavioural fence enforced by Claude**, not a technical one. Treat them as binding.

### Connection info

- Connector: `claude.ai Google Drive` (auth via `/mcp`).
- Authenticated account: `{{YOUR_GOOGLE_ACCOUNT_EMAIL}}`
- The only folder Claude is allowed to operate inside: **`{{ALLOWED_ROOT_NAME}}`**
  - ID: `{{ALLOWED_ROOT_FOLDER_ID}}`
  - URL: `https://drive.google.com/drive/u/N/folders/{{ALLOWED_ROOT_FOLDER_ID}}`
- Call this folder `ALLOWED_ROOT` in the rules below.

### Whitelist — Claude may ONLY do these

1. `get_file_metadata` / `read_file_content` / `download_file_content` with a **fileId whose `parentId` chain resolves to `ALLOWED_ROOT`**.
2. `search_files` with a query that **explicitly contains** `parentId = '{{ALLOWED_ROOT_FOLDER_ID}}'` (or a verified subfolder id).
3. If the user pastes a NEW Drive link/ID → call `get_file_metadata` first to verify the `parentId` chain. If not inside `ALLOWED_ROOT` → **stop and ask the user**.

### Blacklist — never

- ❌ `list_recent_files` (any orderBy) — leaks files outside scope.
- ❌ `search_files` without `parentId` (`owner='me'`, `sharedWithMe=true`, free-text alone — all forbidden).
- ❌ `create_file` / `copy_file` anywhere — including inside `ALLOWED_ROOT` — unless the user **explicitly requests it in the current turn**.
- ❌ `get_file_permissions` — not needed for the read flow; avoid leaking sharing metadata.
- ❌ Do not "broaden scope" to work around an error. If the user asks for a file that isn't in `ALLOWED_ROOT` → **tell the user, don't search elsewhere**.

### Required procedure before every Drive tool call

1. **Announce first:** one sentence stating "I'm about to call `<tool>` with `<key param>` inside `{{ALLOWED_ROOT_NAME}}`" — so the user can intervene if wrong.
2. **Verify scope:** for unknown fileId / folderId → fetch metadata first, then content.
3. **On `"Requested entity was not found"`** → DO NOT retry, DO NOT switch tools. Tell the user:
   - Is the right account authenticated?
   - Is the resource actually inside `ALLOWED_ROOT`?
   - Does the app need a separate share?

### Single exception

The user must say one of the following phrases for Claude to leave the whitelist:
- "drop the folder constraint" / "search the whole Drive"
- "read file `<ID/URL>` outside `{{ALLOWED_ROOT_NAME}}`"

After the exception completes → **revert to default whitelist on the next turn.**

---

This template is intentionally short. Edit or delete sections as needed — Claude Code reads whatever is here on every session.
