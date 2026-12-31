# `agents/` — Subagent walkthroughs (canonical definitions)

> Canonical home of the KB's subagent definitions. `.claude/agents/` symlinks here so
> Claude Code picks them up; edit the files **here**, not through the symlink.
> Routing summary (which agent for which request) lives in `CLAUDE.md` §5.

| File | Responsibility |
|------|----------------|
| `kb-init.md` | Scaffold a fresh KB for a new project (drives `scripts/init-knowledge.sh` follow-up) |
| `kb-scan.md` | Scan source code → manifest entries, service deep dives, diagram stubs |
| `scan-and-update.sh` | Bash orchestrator of the scan pipeline (CI-friendly, no agent needed) |
| `kb-auditor.md` | Read-only doc↔code drift / dead link / anchor / placeholder audit |
| `kb-adr-author.md` | Author `10-adr/ADR-NNNN` + register in manifest |
| `kb-runbook-author.md` | Author `runbooks/RB-NNN` + wire alert↔runbook links |
| `kb-traceability-auditor.md` | Audit REQ → feature → code → test coverage + matrix |
| `kb-navigator.md` | Answer cross-file "how does X work / where is Y" with citations (read-only) |
| `kb-explore.md` | Explore source code (symbols, callers, call chains) before reading/editing |
| `kb-benchmark-judge.md` | JUDGEMENT half of `/kb-audit`: Panel B content scores + Pass G completeness |

Skills (user-invocable `/commands`) live in `.claude/skills/` — see `.claude/skills/README.md`.
