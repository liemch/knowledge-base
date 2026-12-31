# {{PROJECT_NAME}} — Knowledge Base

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

This is the **knowledge base** for `{{PROJECT_NAME}}` — it documents how the system works, not the system itself. Source code lives in `{{CODE_REPO_OR_PATH}}`. Code is the source of truth; this repo is the curated, agent-readable summary.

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

> Update this table per project. The init scaffolder leaves it as placeholders.

| Service | Stack | Schema | HTTP | gRPC | Owns |
|---------|-------|--------|------|------|------|
| `{{SERVICE_1}}` | `{{S1_STACK}}` | `{{S1_DB}}` | `{{S1_HTTP_PORT}}` | `{{S1_GRPC_PORT}}` | `{{S1_DOMAIN}}` |
| `{{SERVICE_2}}` | `{{S2_STACK}}` | `{{S2_DB}}` | `{{S2_HTTP_PORT}}` | `{{S2_GRPC_PORT}}` | `{{S2_DOMAIN}}` |

## 4. How to work

### When asked to update knowledge

1. Read `AUTOMATION.md` (always).
2. Identify the right file(s) using the routing table above.
3. Edit **only between the relevant anchor markers** (`<!-- BEGIN: id -->` / `<!-- END: id -->`) if the section is auto-managed.
4. If you add a new feature: append an entry to `_meta/manifest.yml#features` in the same edit.
5. Run `./_meta/scripts/validate-manifest.sh` before reporting done.
6. Append a one-line entry under `CHANGELOG.md` → `[Unreleased]`.

### When asked to scan the codebase and produce docs

Use the [`kb-scan`](./agents/kb-scan.md) agent walkthrough. It orchestrates the full pipeline (scan → fill anchors → diff → propose features). Do not invent docs by reading code ad-hoc when the scan pipeline can produce them deterministically.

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
| `agents/kb-scan.md` | Generate the knowledge base from source code |
| `agents/scan-and-update.sh` | Bash orchestrator for the scan pipeline (CI-friendly) |
| `agents/kb-auditor.md` | Audit doc↔code drift, dead links, broken anchors, stray placeholders (read-only) |
| `agents/kb-adr-author.md` | Author a new `10-adr/ADR-NNNN` + register it in the manifest |
| `agents/kb-runbook-author.md` | Author a new `runbooks/RB-NNN`, link it to an alert, register it |
| `agents/kb-traceability-auditor.md` | Audit REQ→feature→code→test coverage + the traceability matrix |
| `agents/kb-navigator.md` | Answer cross-file "how does X work / where is Y" questions with citations (read-only) |
| `agents/kb-explore.md` | Explore code (find symbols, callers, impact, call chains, architecture) via grep/Glob/Read/git — locate before reading/editing |
| `agents/kb-benchmark-judge.md` | JUDGEMENT subagent for `/kb-audit` (opt-in, read-only): Panel B content 10/10 per-doc, base-equivalence verdict (Task 1), feature-flow JUDGEMENT% (Task 5). Every score cites `file:line`; never writes Panel A |
| `.claude/skills/kb-audit/SKILL.md` | Benchmark & audit the WHOLE KB (read-only): runs the Panel A structural scorecard, prints a 2-panel ossf-style report + verdict, optionally dispatches `kb-benchmark-judge` for Panel B |
| `.claude/skills/kb-which-service/SKILL.md` | Identify the owning service for a feature |
| `.claude/skills/kb-review/SKILL.md` | Gate Hard Rules + PR Sync Gate (anchors, CHANGELOG, secrets, placeholders, REQ↔test↔doc sync) over the diff before `/kb-commit` |
| `.claude/skills/kb-commit/SKILL.md` | Create a Conventional Commits commit over the diff (infer type/scope/subject, optional `[AI]` tag, blocker scans for debug code/secrets/PII), with user confirmation — run after `/kb-review` is green |
| `.claude/skills/kb-sync-drive/SKILL.md` | Push knowledge → Drive for PM/BA |
| `.claude/skills/kb-sync-knowledge/SKILL.md` | Pull PM/BA docx/xlsx → `09-requirements/` |
| `.claude/skills/kb-implement-from-req/SKILL.md` | Implement a feature from a `09-requirements/backlog/REQ-NNNN` file |
| `.claude/skills/kb-generate/SKILL.md` | Orchestrate the full scan→docs→audit pipeline (explore repos → wire scan-config → scan/anchor/gen → review features → reverse docs/features from code → seed curated agent-context **Bước 5.8** + per-repo stack-tuned dev skills **Bước 5.9** via `_meta/scripts/gen-repo-skills.py` → `/kb-audit`). Writes KB content + agent-context/`.claude/` kits into the workspace; never edits source code |
| `.claude/skills/kb-feature-task/SKILL.md` | DEV-flow: take a task/feature/bug → workdocs → explore via `kb-explore` → **implement in source repo** → sync docs/manifest/CHANGELOG → PR gate via `/kb-review`. One of the two skills allowed to edit source code (the other is `/kb-implement-from-req`, REQ-driven) |
| `.claude/skills/kb-upgrade/SKILL.md` | Bring the KB up to the latest template — auto-detects **MIGRATE** (old ZIP KB without git lineage → clone fresh `main`, carry team DATA over, patch to new benchmark) vs **UPGRADE** (pinned KB with lineage → `git merge origin/main`, before/after audit gate). Both loop audit→patch until the audit's **KB READY** verdict; pins the in-use version in `_meta/versions/kb-version.yml`. "/kb-upgrade", "nâng cấp KB", "migrate KB", "tôi cần upgrade KB" |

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
