# ContentWrite (ContentTechhub) — Knowledge Base

> This file is the **operating manual** for Claude Code (and any other agent) inside this knowledge-base repo. It tells the agent what this repo is, where to look, and what NOT to touch.
>
> Audience: agents. Human onboarding lives in [`README.md`](./README.md).

<!-- ─────────────────────────────────────────────────────────────────
     HOW TO FILL THIS FILE
     1. Replace {{PROJECT_NAME}} with your project name.
     2. Replace the §3 "Service map" placeholders with your real services.
     3. Replace the §6 "Hard rules" with rules specific to your project
        (e.g. forbidden cross-service patterns, secrets locations).
     4. Anything left in {{PLACEHOLDER}} form is intentional — it tells
        the agent the section needs a human decision.
     ───────────────────────────────────────────────────────────────── -->

## 1. What this repo is

This is the **knowledge base** for `ContentWrite (ContentTechhub)` — it documents how the system works, not the system itself. Source code lives in `../liemch2` (repo `liemch/contentwrite`; the one deployable service, `web`, is at `../liemch2/web` — a Next.js 16 App Router app; `../liemch2/AI-TFES/` is a content/prompt-template tree, not runtime code). Code is the source of truth; this repo is the curated, agent-readable summary.

## 2. Routing rule (read first)

Before answering a question, identify which file(s) hold the answer:

| Question | File |
|----------|------|
| "What is X?" (term, acronym) | `00-glossary.md` |
| "How is the system wired?" | `01-architecture.md` |
| "What version / library?" | `02-tech-stack.md` |
| "What's the convention for …?" | `03-conventions.md` |
| "What does X mean in our domain?" | `04-business-domain.md` |
| "How does flow X work?" | `05-flows.md` + `diagrams/` |
| "How do we talk to system X?" | `06-integrations.md` |
| "Who can do X? Where are secrets?" | `07-security-permissions.md` |
| "How do we deploy / roll back?" | `08-deployment-cicd.md` |
| "What's the PM/BA asking for?" | `09-requirements/` |
| "Why did we choose X over Y?" | `10-adr/` (ADR-NNNN) |
| "What's the SLO / alert / dashboard?" | `11-observability.md` |
| "Which endpoint / RPC / event exists?" | `12-api-catalog.md` |
| "Which table / column? Is it PII?" | `13-data-dictionary.md` |
| "Which event / topic is published?" | `14-events.md` |
| "Page goes off at 2am — what do I do?" | `runbooks/RB-NNN-*.md` |
| "How does service X work in detail?" | `services/<service-id>.md` |
| "How do I add X?" | `playbooks/` |
| "Which service owns X?" | `_meta/manifest.yml` (machine-readable) |
| "What's the context of the task currently in progress?" | `workdocs/<date>-<ticket>-<slug>/` |

If the answer would span more than one file, **start at `_meta/manifest.yml`** — it points to every other file.

## 3. Service map

> Single-service monolith — only one deployable service exists today. See `_meta/manifest.yml`
> for the machine-readable source of truth (services/bounded_contexts/features); update this
> table if a second service is ever onboarded.

| Service | Stack | Schema | HTTP | gRPC | Owns |
|---------|-------|--------|------|------|------|
| `web` | Next.js 16 (App Router) + Prisma 7 + PostgreSQL | `public` | `3000` (local dev only — prod is Vercel serverless, no fixed port) | none | `editorial-content`, `distribution`, `identity`, `administration`, `operations` (see `services/web.md`) |

## 4. How to work

### When asked to update knowledge

1. Read `AUTOMATION.md` (always).
2. Identify the right file(s) using the routing table above.
3. Edit **only between the relevant anchor markers** (`<!-- BEGIN: id -->` / `<!-- END: id -->`) if the section is auto-managed.
4. If you add a new feature: append an entry to `_meta/manifest.yml#features` in the same edit.
5. Run `./_meta/scripts/validate-manifest.sh` before reporting done.
6. Append a one-line entry under `CHANGELOG.md` → `[Unreleased]`.

### When asked to scan the codebase and produce docs

Use the [`kb-scan`](.claude/skills/kb-scan/SKILL.md) skill (pre-flight + explore + wire scan-config + pipeline scan → fill anchors → persist diff). It hands off to the `kb-synthesize` skill (review feature diff → generate docs) — both are orchestrated end-to-end by dispatching the `kb-generate` agent. Do not invent docs by reading code ad-hoc when the scan pipeline can produce them deterministically.

### When asked to scaffold a NEW knowledge base for another project

Use the [`kb-init`](./agents/kb-init.md) agent walkthrough, or run `./scripts/init-knowledge.sh --help`.

### When working on a task (workdocs)

For a multi-step task (feature / bug / requirement), create a per-task scratchpad at `workdocs/<YYYY-MM-DD>-<ticket>-<slug>/` by copying `_templates/workdocs/YYYY-MM-DD-ticket-feature-slug/` (5 files: `plan.md`, `todos.md`, `log.md`, `test-guide.md`, `handoff.md`). Keep `todos.md` as the Kanban source of truth (only one task IN PROGRESS at a time). Before archiving or deleting a workdoc, sync anything durable back into the stable docs (00-14) / `services/` / `_meta/manifest.yml` — see `AUTOMATION.md` §3.6 for the lifecycle and retention rules.

### When the user asks a question

Prefer pointing them at a specific section (file + heading) over restating it. The knowledge base is the canonical text — your job is to navigate it, not paraphrase it. For a cross-file "how does X work / where is Y" question, dispatch the [`kb-navigator`](./agents/kb-navigator.md) agent — it routes via the table above + `_meta/manifest.yml` and returns a cited answer.

## 5. Subagents & skills (this repo)

| Path | When to use |
|------|-------------|
| `agents/kb-init.md` | Scaffold a new knowledge base for another project |
| `agents/kb-generate.md` | Orchestrator Agent (isolated context) for "Generate Knowledge" — drives MODE INIT/RESUME/SYNC; runs Bước 0-3 scan + agent-context/dev-skills wiring DIRECTLY in its own context (no separate `kb-scan`/`kb-wire-agent-context` agent anymore — narrow `MODE: SCAN-ONLY` / `MODE: WIRE-ONLY` cover those sub-steps standalone), then `Skill(kb-synthesize)` → `Agent(kb-audit)`; ends each turn with `STATUS: CONTINUE / NEEDS_APPROVAL / DONE` for the `kb-generate` stub skill to relay to the user |
| `agents/kb-upgrade.md` | Orchestrator Agent (isolated context) for "Upgrade KB" — auto-detects MIGRATE vs UPGRADE, runs the 3-layer safety contract (dry-run/backup-tag/STOP-CONFIRM) + resolves ENGINE/DATA/MIXED boundaries + audit gate; dispatched/looped by the `kb-upgrade` stub skill |
| `agents/kb-feature-task.md` | Orchestrator Agent (isolated context) for the dev-flow — workdocs → explore (`Agent(kb-explore)`) → implement (may edit source repos) → sync docs/manifest/CHANGELOG → PR Sync Gate (`Agent(kb-review)`); single dispatch, no checkpoint loop; dispatched by the `kb-feature-task` stub skill |
| `agents/kb-audit.md` | Agent (isolated context) — Benchmark & audit the WHOLE KB: Panel A structural scorecard + Panel B judgement via `Agent(kb-benchmark-judge)`, prints the 2-panel report + VERDICT `KB READY / NOT READY`; read-only. Dispatched by the `kb-audit` stub skill, or by `kb-generate`/`kb-upgrade` as a sub-step |
| `agents/kb-review.md` | Agent (isolated context) — Gate the Hard Rules + PR Sync Gate over the current diff (anchors, CHANGELOG, secrets, placeholders, REQ↔test↔doc sync); read-only. Dispatched by the `kb-review` stub skill, or by `kb-feature-task` Phase 5 as a sub-step |
| `agents/kb-drive.md` | Agent (isolated context) — Drive domain: BOTH outbound sync (push knowledge `.md` files to Google Drive for PM/BA) and inbound sync (fetch PM/BA docx/xlsx from Drive, convert + import into `09-requirements/`, open a PR draft, never auto-merge), branching on `MODE: PUSH`/`MODE: PULL` read from the first prompt line. Dispatched by the `kb-push-to-drive` stub skill (`MODE: PUSH`) or the `kb-pull-from-drive` stub skill (`MODE: PULL`) |
| `.claude/skills/kb-scan/SKILL.md` | Stub — dispatch `Agent(kb-generate)` once with `MODE: SCAN-ONLY`, relay the final SUMMARY to the user |
| `.claude/skills/kb-synthesize/SKILL.md` | Turn `kb-scan`'s diff (`_meta/snapshots/latest-diff.json`) into docs: review/approve manifest features, generate `docs/features/<slug>.md`, fill taxonomy 00-14 + service-doc human sections + diagram stubs |
| `.claude/skills/kb-wire-agent-context/SKILL.md` | Stub — dispatch `Agent(kb-generate)` once with `MODE: WIRE-ONLY`, relay the final SUMMARY to the user |
| `agents/scan-and-update.sh` | Bash orchestrator for the scan pipeline (CI-friendly) |
| `agents/kb-doctor.md` | Audit doc↔code drift, dead links, broken anchors, stray placeholders — check for doc rot, is the knowledge stale, find broken links, which doc needs fixing first (read-only) |
| `agents/kb-adr-author.md` | Author a new `10-adr/ADR-NNNN` + register it in the manifest |
| `agents/kb-runbook-author.md` | Author a new `runbooks/RB-NNN`, link it to an alert, register it |
| `agents/kb-traceability-auditor.md` | Audit REQ→feature→code→test coverage + the traceability matrix |
| `agents/kb-navigator.md` | Answer cross-file "how does X work / where is Y" questions with citations (read-only) |
| `agents/kb-explore.md` | Explore code (find symbols, callers, impact, call chains, architecture) via grep/Glob/Read/git + optional kb-graph topology accelerator — locate before reading/editing |
| `agents/kb-benchmark-judge.md` | JUDGEMENT subagent for `/kb-audit` (opt-in, read-only): Panel B content 10/10 per-doc, base-equivalence verdict (Task 1), feature-flow JUDGEMENT% (Task 5). Every score cites `file:line`; never writes Panel A |
| `.claude/skills/kb-audit/SKILL.md` | Stub — dispatch `Agent(kb-audit)` once, relay the final SUMMARY to the user |
| `.claude/skills/kb-which-service/SKILL.md` | Identify the owning service for a feature |
| `.claude/skills/kb-review/SKILL.md` | Stub — dispatch `Agent(kb-review)` once, relay the final SUMMARY to the user |
| `.claude/skills/kb-commit/SKILL.md` | Create a Conventional Commits commit over the diff (infer type/scope/subject, optional `[AI]` tag, blocker scans for debug code/secrets/PII), with user confirmation — run after `/kb-review` is green |
| `.claude/skills/kb-push-to-drive/SKILL.md` | Stub — dispatch `Agent(kb-drive)` once with `MODE: PUSH`, relay the final SUMMARY to the user |
| `.claude/skills/kb-pull-from-drive/SKILL.md` | Stub — dispatch `Agent(kb-drive)` once with `MODE: PULL`, relay the final SUMMARY to the user |
| `.claude/skills/kb-implement-from-req/SKILL.md` | Implement a feature from a `09-requirements/backlog/REQ-NNNN` file |
| `.claude/skills/kb-generate/SKILL.md` | Entry stub (inline, keeps `AskUserQuestion`) — dispatches `Agent(kb-generate)` for the scan→synthesize→wire-agent-context→audit pipeline (MODE INIT/RESUME/SYNC) and loops on `NEEDS_APPROVAL` checkpoints (e.g. manifest feature review) by asking the user, then re-dispatching the agent to resume |
| `.claude/skills/kb-feature-task/SKILL.md` | Entry stub (inline) — dispatches `Agent(kb-feature-task)` once (workdocs → explore → **implement in source repo** → sync docs/manifest/CHANGELOG → PR gate via `Agent(kb-review)`) and relays the final `STATUS: DONE` SUMMARY to the user; no checkpoint loop needed. One of the two flows allowed to edit source code (the other is `/kb-implement-from-req`, REQ-driven) |
| `.claude/skills/kb-upgrade/SKILL.md` | Entry stub (inline, keeps `AskUserQuestion`) — dispatches `Agent(kb-upgrade)`, which auto-detects **MIGRATE** (old ZIP KB without git lineage → clone fresh `main`, carry team DATA over, patch to new benchmark) vs **UPGRADE** (pinned KB with lineage → `git merge origin/main`, before/after audit gate); stub loops on `NEEDS_APPROVAL` checkpoints (plan approval, rollback STOP-CONFIRM) by asking the user, then re-dispatching to resume. Pins the in-use version in `_meta/versions/kb-version.yml`. "/kb-upgrade", "nâng cấp KB", "migrate KB", "tôi cần upgrade KB" |

## 6. Hard rules (don't violate)

- **Never commit secrets.** Production credentials, vendor SDK JSON files, `.env.production`, `.env.staging` are read-blocked at `.claude/settings.json`. If you discover a secret in the diff, refuse to write.
- **Code is the source of truth.** If `services/<id>.md` says one thing and the code says another, fix the doc.
- **Never modify the source repo from inside this knowledge-base repo.** The scan pipeline reads code and writes only inside `services/`, `diagrams/`, `_meta/`, etc.
- **Anchor blocks are auto-managed.** Don't hand-edit text between `<!-- BEGIN: scan-* -->` / `<!-- END: scan-* -->`. Free-form sections (§1, §2, §10 of a service file) are yours.
- **Manifest features need user review.** Don't blindly append features to `_meta/manifest.yml`; show the user the proposed entry and get confirmation.
- **CHANGELOG every behavior change.** Even doc-only PRs append a one-line entry.
- **Keep cross-file invariants in sync.** Some facts live in more than one file (e.g. `engine_version` in `_meta/versions/kb-version.yml` must match `suite_version` in `_meta/benchmark/kb-expectations.yml`; every skill must be registered in BOTH `.claude/skills/README.md` and §5 here). When you change one side, change the other in the same edit. `/kb-review` (Step 2c, `check-cross-file-sync.py`) enforces this before commit.

## 7. Pointers

- `GUIDEBOOK.md` — comprehensive reference: structure, lifecycle, all skills/agents, the "why" behind the design. Read when you want the full picture.
- `README.md` — human onboarding (quick start, scaffold overview)
- `AGENTS.md` — agent context card + role/ownership + Lead PR Review Pack
- `AUTOMATION.md` — agent workflow detail (anchors, manifest, CHANGELOG, workdocs lifecycle)
- `_meta/manifest.yml` — machine-readable index (start here for multi-file questions)
- `_meta/config/scan-config.example.yml` — copy + edit to enable scanner
- `.claude/README.md` — what's in `.claude/`
