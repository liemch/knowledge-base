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

**Read sections, not files.** KB docs run to 20k+ tokens each; find the section first, then open only that:

```bash
./_meta/scripts/manifest-query.py find <word>        # which feature / service / ADR
./_meta/scripts/kb-task.py before "<term>" "<term>"   # before a code change: rules, code, lessons
./_meta/scripts/doc-read.py find <word> [<word>]     # which section of which doc
./_meta/scripts/doc-read.py outline <doc>            # sections + token cost
./_meta/scripts/doc-read.py get <doc> <heading>      # only that section
```

## 3. Service map

> Update this table per project. The init scaffolder leaves it as placeholders.

| Service | Stack | Schema | HTTP | gRPC | Owns |
|---------|-------|--------|------|------|------|
| `{{SERVICE_1}}` | `{{S1_STACK}}` | `{{S1_DB}}` | `{{S1_HTTP_PORT}}` | `{{S1_GRPC_PORT}}` | `{{S1_DOMAIN}}` |
| `{{SERVICE_2}}` | `{{S2_STACK}}` | `{{S2_DB}}` | `{{S2_HTTP_PORT}}` | `{{S2_GRPC_PORT}}` | `{{S2_DOMAIN}}` |

## 4. How to work

### When asked to update knowledge

1. Read the `AUTOMATION.md` section for what you are changing (`doc-read.py outline AUTOMATION.md`): §2 feature docs, §3.5 REQ, §3.6 workdocs, §5 manifest, §6 anchors, §7 pre-commit.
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

Full descriptions: `.claude/skills/README.md` and `agents/README.md`.

| Need | Use |
|------|-----|
| Implement a task, feature or bug (edits source repos) | `/kb-feature-task` |
| Implement an approved REQ (edits source repos) | `/kb-implement-from-req` |
| Which service owns X | `/kb-which-service` |
| Cross-file question about the system | `agents/kb-navigator.md` |
| Locate code: symbols, callers, impact | `agents/kb-explore.md` |
| Check the diff, then commit | `/kb-review`, then `/kb-commit` |
| Generate or sync the KB from code | `/kb-generate` (scan only: `agents/kb-scan.md`, CI: `agents/scan-and-update.sh`) |
| Score the whole KB | `/kb-audit` (content judge: `agents/kb-benchmark-judge.md`) |
| Migrate an old KB to the current standard | `/kb-upgrade` |
| Pull improvements from the KB base into this KB | `/kb-update` |
| Overview page for tech lead, PM, BA | `/kb-dashboard` |
| Exchange docs with PM/BA on Drive | `/kb-sync-drive` (out), `/kb-sync-knowledge` (in) |
| Turn a URD/PRD into REQs, or see what a revised one changes | `/kb-analyze-req` |
| Write an ADR / a runbook | `agents/kb-adr-author.md` / `agents/kb-runbook-author.md` |
| Audit doc drift / requirement coverage | `agents/kb-auditor.md` / `agents/kb-traceability-auditor.md` |
| Scaffold a KB for another project | `agents/kb-init.md` |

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
