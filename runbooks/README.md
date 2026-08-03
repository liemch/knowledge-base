# Runbooks — Operational incident response

> One file per runbook. Each runbook answers a single page-able symptom: "What do I do when X is on fire?". Aim for "executable by an engineer woken at 2 am with no context."

## 1. When to add a runbook

- An alert routes to a human (sev1–sev3).
- A failure mode has happened ≥ 2 times in the last quarter.
- A risky deploy / migration step needs explicit rollback instructions.
- A vendor outage has a recurring playbook (auth provider, payment, email).

> If a runbook would just say "page the owning team and wait" — don't write it. Make the alert route correctly instead.

## 2. ID convention

| Type | Pattern | Example |
|------|---------|---------|
| Runbook | `RB-NNN` | `RB-014` |

- File name: `RB-NNN-<short-slug>.md` (e.g. `RB-014-auth-provider-5xx-storm.md`).
- IDs are monotonic and never reused.

## 3. Required sections (template enforces)

Every runbook must contain:

1. **Trigger** — the alert name or symptom that opens this runbook.
2. **Severity** — `sev1` … `sev4` (matches alert severity).
3. **First moves** — what to do in the first 5 minutes (declare incident? page owner? mitigate?).
4. **Diagnose** — commands / dashboards to confirm the cause.
5. **Mitigate** — temporary measures (rate-limit, switch traffic, restart).
6. **Resolve** — permanent fix path.
7. **Post-incident** — blameless review template link, what to update in code or docs.

## 4. Routing rule for the agent

When asked "what do I do when X breaks?", look up by **trigger** in `_meta/manifest.yml#runbooks[]`. Match keywords; if more than one candidate, list all. Never invent a runbook — if no entry matches, tell the user no runbook exists yet and offer to draft one from `_template.md`.

## 5. Conventions

- **Commands first, prose second.** Every diagnose / mitigate step starts with the exact command.
- **No placeholders in `prod` paths.** If a command uses `{{ENV}}`, the runbook is half-written.
- **Link the dashboard URL inline** (don't make the on-call grep).
- **Time-box every step.** "If this didn't help in 5 min, jump to §X".
- **Update after every fire.** A runbook that survived an incident unchanged is suspicious.

## 6. Index

| ID | Severity | Trigger | Owner service | File |
|----|----------|---------|---------------|------|
| [RB-001](./RB-001-service-fails-to-start.md) | sev2 | Health check fails post-deploy | any | `RB-001-service-fails-to-start.md` |

> Keep this index in sync with `_meta/manifest.yml#runbooks[]`. The validator script flags drift.

## 7. References

- `_meta/manifest.schema.json#$defs/runbook`
- `08-deployment-cicd.md` §10 — list of runbook URLs this folder replaces.
- `11-observability.md` — alerts are wired here; runbooks are the routing target.
