---
id: RB-NNN
title: "{{ONE_LINE_TITLE}}"
severity: sev2          # sev1 | sev2 | sev3 | sev4 | informational
trigger: "{{ALERT_NAME_OR_SYMPTOM}}"
owner_service: "{{SERVICE_ID}}"
related_alerts: []      # alert ids from manifest#observability.alerts
related_integrations: []
last_drilled: ""        # YYYY-MM-DD of the last time this was exercised
---

# RB-NNN — {{ONE_LINE_TITLE}}

<!-- BEGIN: runbook-NNN -->

> **Trigger:** `{{ALERT_NAME_OR_SYMPTOM}}`
> **Severity:** `{{SEV}}`
> **Page:** `{{ROTATION_OR_PERSON}}`
> **Time budget per step:** stop and escalate if a step exceeds its time-box.

## 1. First moves (≤ 5 minutes)

- [ ] Acknowledge the page in `{{PAGER_TOOL}}`.
- [ ] If the impact is unclear, default to **declaring an incident** at sev `{{SEV}}` in `{{INCIDENT_TOOL}}`. Cheaper to downgrade later than to under-call.
- [ ] Post in `{{INCIDENT_CHANNEL}}`:
  > "Investigating `{{ALERT_NAME}}` triggered at `{{TIMESTAMP}}`. Will update in 10 min."
- [ ] Page `{{ESCALATION_OWNER}}` if `{{ESCALATION_CONDITION}}`.

## 2. Diagnose (5–15 minutes)

> Confirm the cause. Don't skip — mitigating the wrong cause makes the page recur.

```bash
# Check service health
{{HEALTH_CHECK_CMD}}

# Recent error log lines
{{LOG_QUERY_CMD}}

# Dependency status
{{DEPS_HEALTH_CMD}}
```

Dashboards:

- [{{DASHBOARD_1_NAME}}]({{DASHBOARD_1_URL}}) — `{{WHAT_IT_SHOWS}}`
- [{{DASHBOARD_2_NAME}}]({{DASHBOARD_2_URL}}) — `{{WHAT_IT_SHOWS}}`

Decision tree:

```
Is {{SYMPTOM_1}}? ──► §3.1 Mitigate ({{MITIGATION_1}})
Is {{SYMPTOM_2}}? ──► §3.2 Mitigate ({{MITIGATION_2}})
Otherwise        ──► §3.3 Escalate
```

## 3. Mitigate (15–45 minutes)

### 3.1 `{{MITIGATION_1}}`

```bash
{{CMD_OR_PROCEDURE}}
```

Expected effect within `{{N}}` minutes: `{{EXPECTED_SYMPTOM_CHANGE}}`.

### 3.2 `{{MITIGATION_2}}`

```bash
{{CMD_OR_PROCEDURE}}
```

### 3.3 Escalate

Page `{{ESCALATION_OWNER}}` with:

- The incident id from `{{INCIDENT_TOOL}}`.
- Output of §2 commands.
- Any mitigations already applied.

## 4. Resolve (permanent fix)

> Mitigation buys time; resolve permanently in working hours unless severity warrants overnight.

- [ ] File a follow-up ticket against `{{OWNER_SERVICE}}`.
- [ ] Link the ticket from §5 below.
- [ ] If the resolution introduces a code change, follow `playbooks/add-feature.md`.

## 5. Post-incident

- [ ] Schedule a blameless review within 3 business days. Template: `{{REVIEW_TEMPLATE_URL_OR_PATH}}`.
- [ ] Update this runbook with anything that was missing or wrong during the incident.
- [ ] If the alert was noisy or late, tune the alert in `_meta/manifest.yml#observability.alerts`.
- [ ] Note the runbook in CHANGELOG `[Unreleased]` if you changed it.

## 6. Known false positives

| Symptom | Why it's not a real fire | What to do instead |
|---------|--------------------------|---------------------|
| `{{FALSE_POSITIVE_1}}` | `{{REASON}}` | `{{ACTION}}` |

<!-- END: runbook-NNN -->
