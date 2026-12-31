# Skills for Codex and Claude Code

Each skill lives in `.claude/skills/<name>/SKILL.md`. Its YAML `name` must match its directory. Codex discovers this directory through `.agents/skills`. Use `$kb-review` in Codex and `/kb-review` in Claude Code. See [setup and permissions](../../README.md#5-agent-integration).

## Skills shipped with the scaffold

| Skill | Purpose | Trigger phrases |
|-------|---------|-----------------|
| [`kb-which-service`](./kb-which-service/SKILL.md) | Resolve a feature / entity / endpoint to its owning service from `_meta/manifest.yml` | "which service handles X", "where do I add Y", "/kb-which-service X" |
| [`kb-sync-drive`](./kb-sync-drive/SKILL.md) | Outbound: push knowledge → Google Drive folder for PM/BA | "sync drive", "push knowledge to Drive" |
| [`kb-sync-knowledge`](./kb-sync-knowledge/SKILL.md) | Inbound: pull PM/BA docx/xlsx from Drive → `09-requirements/` (PR draft, never auto-merge) | "sync requirements", "import REQ from Drive" |
| [`kb-analyze-req`](./kb-analyze-req/SKILL.md) | URD/PRD → draft REQs with quoted sources + questions for BA; impact of a revised document | "phân tích PRD", "BA vừa sửa PRD", `/kb-analyze-req` |
| [`kb-update`](./kb-update/SKILL.md) | Pull improvements from the KB base into a cloned KB; keeps project docs and team edits | "cập nhật từ KB base", "KB base có gì mới", `/kb-update` |
| [`kb-dashboard`](./kb-dashboard/SKILL.md) | Build and open the read-only overview page with fresh data, then sum it up for tech lead / PM / BA | "mở dashboard", "phần nào hay lỗi nhất", `/kb-dashboard` |
| [`kb-commit`](./kb-commit/SKILL.md) | Local commit per Conventional Commits v1.0 + optional `[AI]` tag + blocker scans | "commit", "/kb-commit", "git commit", "tạo commit" |
| [`kb-implement-from-req`](./kb-implement-from-req/SKILL.md) | Implement a feature from a `09-requirements/backlog/REQ-NNNN` file end-to-end | "implement REQ-NNNN", "/kb-implement-from-req REQ-0042" |
| [`kb-review`](./kb-review/SKILL.md) | Read-only gate of the Hard Rules (anchors, CHANGELOG, secrets, placeholders) over the diff before `/kb-commit` | "knowledge review", "/kb-review", "check before commit" |
| [`kb-generate`](./kb-generate/SKILL.md) | Orchestrate the full scan→docs→audit pipeline: explore repos → wire scan-config → run scanner → review features → generate `docs/features` from code → seed curated agent-context (Bước 5.8) + per-repo stack-tuned dev skills via `gen-repo-skills.py` (Bước 5.9) → `/kb-audit`. Writes only KB content + agent-context/`.claude/` kits (never source code) | "generate knowledge", "/kb-generate", "scan codebase to KB", "sinh knowledge base", "scan & audit codebase" |
| [`kb-feature-task`](./kb-feature-task/SKILL.md) | DEV-flow (MAY edit source repos): task → workdocs → `kb-explore` → implement → docs sync → `/kb-review` gate. Distinct from `kb-implement-from-req` (REQ-driven) | "kb-feature-task", "/kb-feature-task", "implement feature:", "add API:", "fix bug:", "làm task:" |
| [`kb-audit`](./kb-audit/SKILL.md) | KB-wide benchmark & audit (read-only): Panel A structural scorecard (automated) + Panel B content quality judgement via `kb-benchmark-judge` + **VERDICT TỔNG "KB READY?"** (Definition of Done). Entry point for all audit, migrate, and upgrade flows | "/kb-audit", "audit KB", "chạy audit", "benchmark KB", "kiểm tra KB" |
| [`kb-upgrade`](./kb-upgrade/SKILL.md) | Nâng engine version KB-template tuần tự từng bậc (audit 2 lớp gác cổng before/after mỗi bậc + tự rollback khi regression); pin version ở `_meta/versions/kb-version.yml` | "/kb-upgrade", "nâng cấp KB", "upgrade KB lên version", "nâng version KB" |

## Adding a new skill

1. Create `.claude/skills/<name>/SKILL.md` with this frontmatter:
   ```markdown
   ---
   name: <name>
   description: <One-line description that includes the trigger phrases>
   ---
   ```
   The directory name (`<name>`) is what becomes the `/<name>` command, and the `name:` frontmatter **must match it exactly** (lowercase-hyphen slug) or Claude Code flags it.
2. The body is the skill's procedure. Keep it focused; one skill = one outcome. Supporting files (scripts, examples) can live alongside `SKILL.md` in the same directory.
3. Include trigger phrases in `description`. Register the skill here and in [CLAUDE.md §5](../../CLAUDE.md#5-subagents--skills-this-repo). Run `python3 -m pytest tests/test_codex_integration.py` from the KB root.

## Removing or disabling a skill

- Delete the skill's directory, or change the `description:` so it stops matching.
- Set `disable-model-invocation: true` in frontmatter to keep `/name` but stop Claude auto-triggering it.

## When NOT to add a skill

- A one-off task that won't be repeated.
- Something the user can do faster by reading a playbook in `playbooks/`.
- An end-to-end *agent* walkthrough that needs subagent delegation — those belong in `agents/<name>.md` instead (see `agents/kb-init.md`, `agents/kb-scan.md`).

## Convention

Skills are short, focused, and **read-only by default**. If a skill writes files, the procedure must say so explicitly and prompt before destructive actions. If it modifies the source repo being documented, that's a bug — fix the skill to write only inside this knowledge-base repo.
