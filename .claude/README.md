# `.claude/` — Claude Code configuration for this knowledge base

> Workspace-level settings for Claude Code (and other agents) operating inside this knowledge-base repo. Distinct from any service-level `.claude/` directories in the codebase being documented.

## Layout

```
.claude/
├── README.md                   (this file — read first)
├── settings.json               (permission deny + allow + hook registration)
├── settings.local.json         (your local overrides — gitignored)
├── hooks/
│   ├── block-git-at-root.sh    (PreToolUse/Bash: refuse `git` at a configured non-repo root)
│   ├── block-secret-read.sh    (PreToolUse/Bash: block reader commands targeting secret files)
│   ├── block-write-outside-kb.sh  (PreToolUse/Edit|Write|MultiEdit: block writes outside KB root)
│   ├── block-drive-out-of-scope.sh  (PreToolUse/mcp Drive: fail-CLOSED Google Drive scope guard)
│   ├── inject-kb-routing.sh    (SessionStart: inject KB-first orientation once per session)
│   └── inject-kb-nudge.sh      (UserPromptSubmit: short KB-first nudge every prompt)
├── agents/                     (subagent registration — symlinks into repo-root agents/)
│   ├── kb-adr-author.md           → ../../agents/kb-adr-author.md
│   ├── kb-explore.md     → ../../agents/kb-explore.md
│   ├── kb-init.md       → ../../agents/kb-init.md
│   ├── kb-benchmark-judge.md   → ../../agents/kb-benchmark-judge.md
│   ├── kb-doctor.md    → ../../agents/kb-doctor.md
│   ├── kb-navigator.md  → ../../agents/kb-navigator.md
│   ├── kb-runbook-author.md       → ../../agents/kb-runbook-author.md
│   ├── kb-traceability-auditor.md → ../../agents/kb-traceability-auditor.md
│   ├── kb-generate.md    → ../../agents/kb-generate.md        (Orchestrator: MODE INIT/RESUME/SYNC, tools: +Skill+Agent(scoped))
│   ├── kb-upgrade.md     → ../../agents/kb-upgrade.md         (Orchestrator: MODE UPGRADE/MIGRATE, tools: +Skill+Agent(scoped))
│   ├── kb-feature-task.md → ../../agents/kb-feature-task.md   (Orchestrator: 5-Phase dev-flow, tools: +Skill+Agent(scoped))
│   ├── kb-audit.md       → ../../agents/kb-audit.md           (Wrapper: Panel A + Agent(kb-benchmark-judge), tools: no Skill/Agent-fanout beyond judge)
│   ├── kb-review.md      → ../../agents/kb-review.md          (Wrapper: Hard Rules + PR Sync Gate, tools: read-only)
│   └── kb-drive.md       → ../../agents/kb-drive.md           (Wrapper: Drive domain, MODE PUSH/PULL, tools: +mcp Drive create_file/search_files/download_file_content)
└── skills/
    ├── README.md                    (index)
    ├── commit/SKILL.md              (Conventional Commits + optional AI tag + blocker scans — /kb-commit)
    ├── kb-feature-task/SKILL.md        (stub: dispatch Agent(kb-feature-task), relay báo cáo cuối — /kb-feature-task)
    ├── kb-generate/SKILL.md  (stub: dispatch Agent(kb-generate) + vòng lặp checkpoint khi NEEDS_APPROVAL — /kb-generate)
    ├── kb-implement-from-req/SKILL.md  (implement a feature from a REQ-NNNN file end-to-end — /kb-implement-from-req)
    ├── kb-scan/SKILL.md      (stub: dispatch Agent(kb-generate) với MODE: SCAN-ONLY, relay báo cáo cuối — /kb-scan)
    ├── kb-synthesize/SKILL.md (duyệt manifest feature+sinh docs/features+taxonomy 00-14+human parts+diagram — /kb-synthesize)
    ├── kb-wire-agent-context/SKILL.md (stub: dispatch Agent(kb-generate) với MODE: WIRE-ONLY, relay báo cáo cuối — /kb-wire-agent-context)
    ├── kb-audit/SKILL.md            (stub: dispatch Agent(kb-audit), relay báo cáo cuối — /kb-audit)
    ├── kb-upgrade/SKILL.md          (stub: dispatch Agent(kb-upgrade) + vòng lặp checkpoint khi NEEDS_APPROVAL — /kb-upgrade)
    ├── kb-review/SKILL.md    (stub: dispatch Agent(kb-review), relay báo cáo cuối — /kb-review)
    ├── kb-push-to-drive/SKILL.md          (stub: dispatch Agent(kb-drive) với MODE: PUSH, relay báo cáo cuối — see _sync/drive/outbound/RUNBOOK.md)
    ├── kb-pull-from-drive/SKILL.md      (stub: dispatch Agent(kb-drive) với MODE: PULL, relay báo cáo cuối — see _sync/drive/inbound/RUNBOOK.md)
    └── kb-which-service/SKILL.md       (route a question to the owning service via manifest — /kb-which-service)
```

## Editing per project

### 1. `settings.json`

- **`permissions.deny`** ships with a generic safety baseline (secret files, destructive git, system rm). Add project-specific patterns if your codebase has its own secret-file conventions.
- **`permissions.allow`** lists tool prefixes pre-approved so the agent doesn't prompt for them on every turn. Add the build/test commands your project uses (`Bash(dotnet build:*)`, `Bash(npm run build:*)`, `Bash(go build:*)`, …).
- **`env`** holds environment variables Claude Code exports for every Bash call. Fill `KNOWLEDGE_BASE_DIR` + `CODE_ROOT` once per workspace.

### 2. `hooks/block-git-at-root.sh`

The hook **refuses `git` commands at a configured non-repo root** so a monorepo workspace root (which has no `.git`) doesn't accidentally use a parent's `.git` directory. Set the root by exporting `BLOCK_GIT_ROOT` in your shell or `.claude/settings.local.json`:

```json
{
  "env": { "BLOCK_GIT_ROOT": "/absolute/path/to/workspace/root" }
}
```

If `BLOCK_GIT_ROOT` is unset, the hook is a no-op — safe to ship as-is.

### 3. `hooks/block-secret-read.sh`

**Matcher: `Bash`** — runs on every Bash PreToolUse event.

`permissions.deny` only protects the `Read` tool. This hook closes the gap by inspecting the Bash command text:

- It triggers when a **reader verb** (`cat`, `less`, `more`, `head`, `tail`, `xxd`, `od`, `strings`, `grep`, `sed`, `awk`, `nl`, `base64`, `dd`, or `python3 -c "…open(…"`) is combined with a **secret-looking path** matching patterns mirrored from the deny list: `.env.production`, `.env.staging`, `.env.prod`, `*secret*.json`, `*credentials*.json`, `*firebase*admin*sdk*.json`, `*.pem`, `*.key`, `*.pfx`, `*.p12`, `id_rsa`, `id_ed25519`, `secrets/`, `appsettings.Production.json`, `appsettings.Staging.json`.
- **Always-allow exceptions:** editing the hook scripts themselves (`.claude/hooks/`), `git status/log/diff` (only checks existence, not content), and `test -f` checks.
- **Fail-open:** any JSON parse error or unexpected exception exits 0 so the session is never wedged.

### 4. `hooks/block-write-outside-kb.sh`

**Matcher: `Edit|Write|MultiEdit`** — runs on every write-tool PreToolUse event.

Enforces CLAUDE.md §6 "Never modify the source repo from inside the KB":

- Resolves the target `file_path` to an absolute path.
- Detects the KB root by walking up from `cwd` looking for a directory that contains **both** `CLAUDE.md` and `_meta/manifest.yml`; falls back to `git rev-parse --show-toplevel`; falls back to `cwd` (fail-open).
- **Allows** any path under the KB root.
- **Allows** paths under `$TMPDIR`, `/tmp`, `/private/tmp`, or any path containing `/scratchpad` (per-session scratchpad convention).
- **Allows** agent-context files (`CLAUDE.md`, `CLAUDE.local.md`, `AGENTS.md`, anything under a `.claude/` dir) **anywhere in the workspace subtree** (the KB's parent dir = scan-config `code_root`). This is the carve-out that lets `kb-generate` Bước 5.8 seed per-repo + workspace-root operating manuals; it is bounded to the workspace and to agent-context filenames, so real source code stays read-only.
- **Blocks** everything else with exit 2 and a clear message.
- **Fail-open:** any parse error exits 0.

### 5. `hooks/block-drive-out-of-scope.sh`

**Matcher: `mcp__claude_ai_Google_Drive__*`** — runs on every MCP Google Drive PreToolUse event.

Encodes the `CLAUDE.local.md` "Google Drive MCP — scope guard" policy that was previously pure prose (the connector's OAuth scope covers the WHOLE Drive):

- **Fail-CLOSED** (unlike the two Bash guardrail hooks): if `ALLOWED_ROOT_ID` is unset/empty, **every** Drive tool is blocked — "no scope configured" must never mean whole-Drive access.
- Blacklisted tools (`list_recent_files`, `get_file_permissions`, …) are always blocked; other tools are allowed only inside the configured `ALLOWED_ROOT`.
- Exit `2` (with stderr returned to the model) on block, `0` on allow.

### 6. `hooks/inject-kb-routing.sh`

**Event: `SessionStart`** — injects a rich KB-first orientation block into session context **once** at the start of a session.

- Detects a KB (a dir with **both** `_meta/manifest.yml` and `CLAUDE.md`) via env → self → child → sibling, then prints a routing block (incl. a service→doc map read from the manifest) so an agent reads the curated KB before falling back to grepping source.
- Fully guarded: missing files / no git / no `yq` never error. **Always exits 0** (non-blocking).
- **Wiring note:** this hook is meant to be wired at a **workspace root** `settings.json#hooks.SessionStart` (which is where the workspace-root `.claude/` wires it). The KB's own `.claude/settings.json` wires only the four `PreToolUse` guardrails, not the two inject hooks.

### 7. `hooks/inject-kb-nudge.sh`

**Event: `UserPromptSubmit`** — prints a short KB-first nudge on **every** prompt (complements the once-per-session `inject-kb-routing.sh`).

- Deliberately minimal (no `yq`, no manifest read, no service listing — that would be expensive every turn): just detects the KB path and prints a short "read the KB first, don't grep what it already records" block at the moment the "jump to search" reflex fires.
- **Always exits 0** (non-blocking). Same workspace-root wiring note as `inject-kb-routing.sh` (event `UserPromptSubmit`).

### 8. `skills/`

Each skill is a directory `skills/<name>/SKILL.md`. The directory name becomes the `/<name>` command. Edit the `description:` frontmatter to tune when it auto-triggers. Delete the directory for skills you don't need; add new ones using the same shape (see `skills/README.md`).

> Legacy note: flat files in `.claude/commands/<name>.md` still work as slash commands, but skills (directory + `SKILL.md`) are preferred — they support supporting files and richer frontmatter. This scaffold ships skills only.

### 9. `agents/`

Claude Code discovers subagents in `.claude/agents/<name>.md`. The project authors its agent definitions in the repo-root `agents/` directory (so CLAUDE.md §5 and AGENTS.md can cross-reference them as docs), and this directory **registers** them via relative symlinks — `agents/` stays the single source of truth, no duplicated content to drift. The relative form (`../../agents/<name>.md`) is portable — it survives `git clone` (how a new KB is created) and any directory copy, unlike an absolute symlink. To add a new agent: author it under repo-root `agents/<name>.md` with `name`/`description`/`tools` frontmatter, then `ln -sf ../../agents/<name>.md .claude/agents/<name>.md`.

## Hard rules

- Anything inside `.claude/` is committed to the team repo EXCEPT `settings.local.json`.
- Never write `permissions.allow` patterns broad enough to bypass the secret deny list (e.g. `Bash(cat:*)` would defeat `Read(**/.env.production)` AND `block-secret-read.sh`).
- When you add a new hook, document it here and update `settings.json#hooks`.
- The two guardrail hooks (`block-secret-read.sh`, `block-write-outside-kb.sh`) are designed fail-open — they never block on parse error. If you observe a false-positive, fix the hook pattern rather than removing the hook.
