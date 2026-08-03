# `agents/` — Subagent walkthroughs (canonical definitions)

> Canonical home of the KB's subagent definitions. `.claude/agents/` symlinks here so
> Claude Code picks them up; edit the files **here**, not through the symlink.
> Routing summary (which agent for which request) lives in `CLAUDE.md` §5.

| File | Responsibility |
|------|----------------|
| `kb-init.md` | Scaffold a fresh KB for a new project (drives `scripts/init-knowledge.sh` follow-up) |
| `kb-generate.md` | Orchestrator "Generate Knowledge" (isolated context) — drives MODE INIT/RESUME/SYNC; runs Bước 0-3 scan + agent-context/dev-skills wiring DIRECTLY in its own context (no longer dispatches a separate `kb-scan`/`kb-wire-agent-context` agent — supports narrow `MODE: SCAN-ONLY` / `MODE: WIRE-ONLY` for the `kb-scan`/`kb-wire-agent-context` stub skills), then `Skill(kb-synthesize)` → `Agent(kb-audit)`; checkpoint/resume via `_meta/state/kb-sync-state.yml`. Dispatched by the `kb-generate` stub skill |
| `kb-upgrade.md` | Orchestrator "Upgrade KB" (isolated context) — auto-detects MIGRATE vs UPGRADE, runs the 3-layer safety contract (dry-run/backup-tag/STOP-CONFIRM) + resolves ENGINE/DATA/MIXED boundaries + audit gate. Dispatched by the `kb-upgrade` stub skill |
| `kb-feature-task.md` | Orchestrator "Feature Task" dev-flow (isolated context) — single-dispatch: workdocs → explore (`Agent(kb-explore)`) → implement (may edit source repos) → sync docs/manifest/CHANGELOG → PR Sync Gate (`Agent(kb-review)`). Dispatched by the `kb-feature-task` stub skill |
| `kb-audit.md` | Benchmark & audit the WHOLE KB (isolated context) — Panel A structural scorecard + Panel B judgement via `Agent(kb-benchmark-judge)`, prints the 2-panel report + VERDICT `KB READY / NOT READY`. Dispatched by the `kb-audit` stub skill, or by `kb-generate`/`kb-upgrade` as a sub-step |
| `kb-review.md` | Gate the Hard Rules + PR Sync Gate over the current diff (isolated context) — anchors, CHANGELOG, secrets, placeholders, REQ↔test↔doc sync; read-only. Dispatched by the `kb-review` stub skill, or by `kb-feature-task` Phase 5 as a sub-step |
| `kb-drive.md` | Drive domain agent (isolated context) — handles BOTH outbound (push knowledge `.md` files to Google Drive for PM/BA) and inbound (fetch PM/BA docx/xlsx from Drive, convert + import into `09-requirements/`, open a PR draft, never auto-merge) via a `MODE: PUSH`/`MODE: PULL` branch read from the first prompt line. Dispatched by the `kb-push-to-drive` stub skill (`MODE: PUSH`) or the `kb-pull-from-drive` stub skill (`MODE: PULL`) |
| `scan-and-update.sh` | Bash orchestrator of the scan pipeline (CI-friendly, no agent needed) |
| `kb-doctor.md` | Read-only doc↔code drift / dead link / anchor / placeholder audit |
| `kb-adr-author.md` | Author `10-adr/ADR-NNNN` + register in manifest |
| `kb-runbook-author.md` | Author `runbooks/RB-NNN` + wire alert↔runbook links |
| `kb-traceability-auditor.md` | Audit REQ → feature → code → test coverage + matrix |
| `kb-navigator.md` | Answer cross-file "how does X work / where is Y" with citations (read-only) |
| `kb-explore.md` | Explore source code (symbols, callers, call chains) via grep/Glob/Read/git + optional kb-graph topology accelerator, before reading/editing |
| `kb-benchmark-judge.md` | JUDGEMENT half of `/kb-audit`: Panel B content scores + Pass G completeness |

Skills (user-invocable `/commands`) live in `.claude/skills/` — see `.claude/skills/README.md`.
