# `.claude/skills/` — Skills for the knowledge-base scaffold

> Each skill is a **directory containing a `SKILL.md`** that Claude Code loads when its trigger phrases match. The command name comes from the directory name (`commit/` → `/kb-commit`). The frontmatter `name:` **must equal that directory slug** (lowercase letters, numbers, hyphens) — Claude Code validates this and warns when it drifts.

## Skills shipped with the scaffold

| Skill | Purpose | Trigger phrases |
|-------|---------|-----------------|
| [`kb-which-service`](./kb-which-service/SKILL.md) | Resolve a feature / entity / endpoint to its owning service from `_meta/manifest.yml` | "which service handles X", "where do I add Y", "/kb-which-service X" |
| [`kb-push-to-drive`](./kb-push-to-drive/SKILL.md) | Stub — dispatch `Agent(kb-drive)` once with `MODE: PUSH` (outbound: push knowledge → Google Drive folder for PM/BA) and relay the final SUMMARY; no checkpoint loop | "sync drive", "push knowledge to Drive" |
| [`kb-pull-from-drive`](./kb-pull-from-drive/SKILL.md) | Stub — dispatch `Agent(kb-drive)` once with `MODE: PULL` (inbound: pull PM/BA docx/xlsx from Drive → `09-requirements/`, PR draft, never auto-merge) and relay the final SUMMARY; no checkpoint loop | "sync requirements", "import REQ from Drive" |
| [`kb-commit`](./kb-commit/SKILL.md) | Local commit per Conventional Commits v1.0 + optional `[AI]` tag + blocker scans | "commit", "/kb-commit", "git commit", "tạo commit" |
| [`kb-implement-from-req`](./kb-implement-from-req/SKILL.md) | Implement a feature from a `09-requirements/backlog/REQ-NNNN` file end-to-end | "implement REQ-NNNN", "/kb-implement-from-req REQ-0042" |
| [`kb-review`](./kb-review/SKILL.md) | Stub — dispatch `Agent(kb-review)` once (read-only gate of the Hard Rules + PR Sync Gate — anchors, CHANGELOG, secrets, placeholders, REQ↔test↔doc sync — over the diff before `/kb-commit`) and relay the final SUMMARY; no checkpoint loop. Dispatched standalone or by `Agent(kb-feature-task)` Phase 5 | "knowledge review", "/kb-review", "check before commit" |
| [`kb-scan`](./kb-scan/SKILL.md) | Stub — dispatch `Agent(kb-generate)` once with `MODE: SCAN-ONLY` (pre-flight + explore + wire `_meta/config/scan-config.yml` + run the 5-link scan pipeline scan-code→add-anchors→gen-knowledge→diff-manifest→validate-manifest, persist diff for `kb-synthesize` — now runs directly inside `kb-generate`, no separate `kb-scan` agent) and relay the final SUMMARY; no checkpoint loop | "chạy scan", "/kb-scan", "scan codebase", "quét lại code", "bootstrap docs from this codebase" |
| [`kb-synthesize`](./kb-synthesize/SKILL.md) | Turn `kb-scan`'s diff (`_meta/snapshots/latest-diff.json`) into docs: review/approve manifest features, generate `docs/features/<slug>.md`, fill taxonomy 00-14 + service-doc human sections + diagram stubs. Standalone or dispatched from `Agent(kb-generate)` | "tổng hợp knowledge", "/kb-synthesize", "duyệt feature từ scan", "sinh docs/features", "điền taxonomy 00-14" |
| [`kb-wire-agent-context`](./kb-wire-agent-context/SKILL.md) | Stub — dispatch `Agent(kb-generate)` once with `MODE: WIRE-ONLY` (generate curated agent-context `.claude/`+`CLAUDE.md` for workspace root/each repo + stack-tuned dev-skills via `gen-repo-skills.py` + refine via coding-subagent reading code directly — now runs directly inside `kb-generate`, no separate `kb-wire-agent-context` agent) and relay the final SUMMARY; no checkpoint loop | "gen agent-context", "wire dev-skills cho repo", "/kb-wire-agent-context", "refresh dev-kit" |
| [`kb-generate`](./kb-generate/SKILL.md) | Entry stub (inline, keeps `AskUserQuestion`) — dispatches `Agent(kb-generate)` for the scan→synthesize→wire-agent-context→audit pipeline (MODE INIT/RESUME/SYNC) and loops on `NEEDS_APPROVAL` checkpoints (e.g. manifest feature review) by asking the user, then re-dispatching the agent to resume | "generate knowledge", "/kb-generate", "scan codebase to KB", "sinh knowledge base", "scan & audit codebase" |
| [`kb-feature-task`](./kb-feature-task/SKILL.md) | Entry stub (inline) — dispatches `Agent(kb-feature-task)` once (MAY edit source repos: task → workdocs → explore → implement → docs sync → `/kb-review` gate) and relays the final SUMMARY; no checkpoint loop. Distinct from `kb-implement-from-req` (REQ-driven) | "kb-feature-task", "/kb-feature-task", "implement feature:", "add API:", "fix bug:", "làm task:" |
| [`kb-audit`](./kb-audit/SKILL.md) | Stub — dispatch `Agent(kb-audit)` once (KB-wide benchmark & audit, read-only: Panel A structural scorecard + Panel B content quality judgement via `Agent(kb-benchmark-judge)` + **VERDICT TỔNG "KB READY?"**) and relay the final SUMMARY; no checkpoint loop. Dispatched standalone or by `Agent(kb-generate)`/`Agent(kb-upgrade)` as a sub-step. Entry point for all audit, migrate, and upgrade flows | "/kb-audit", "audit KB", "chạy audit", "benchmark KB", "kiểm tra KB" |
| [`kb-upgrade`](./kb-upgrade/SKILL.md) | Entry stub (inline, keeps `AskUserQuestion`) — dispatches `Agent(kb-upgrade)`, which auto-detects **MIGRATE** (old ZIP KB without git lineage → clone fresh `main`, carry team DATA over, patch to new benchmark) vs **UPGRADE** (pinned KB with lineage → `git merge origin/main`, before/after audit gate); stub loops on `NEEDS_APPROVAL` checkpoints (plan approval, rollback STOP-CONFIRM) by asking the user, then re-dispatching to resume. Pins the in-use version in `_meta/versions/kb-version.yml` | "/kb-upgrade", "nâng cấp KB", "migrate KB", "tôi cần upgrade KB" |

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
3. Make sure `description:` lists trigger phrases — Claude Code uses them to decide when to auto-load the skill.

## Removing or disabling a skill

- Delete the skill's directory, or change the `description:` so it stops matching.
- Set `disable-model-invocation: true` in frontmatter to keep `/name` but stop Claude auto-triggering it.

## When NOT to add a skill

- A one-off task that won't be repeated.
- Something the user can do faster by reading a playbook in `playbooks/`.
- An end-to-end *agent* walkthrough that needs subagent delegation — those belong in `agents/<name>.md` instead (see `agents/kb-init.md`, `agents/kb-navigator.md`).

## Convention

Skills are short, focused, and **read-only by default**. If a skill writes files, the procedure must say so explicitly and prompt before destructive actions. If it modifies the source repo being documented, that's a bug — fix the skill to write only inside this knowledge-base repo.
