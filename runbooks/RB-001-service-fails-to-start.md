---
id: RB-001
title: "Service won't start after deploy"
severity: sev2
trigger: "Health check fails for any service for > 5 minutes after a deploy"
owner_service: "{{SERVICE_1_ID}}"
related_alerts:
  - "ALERT-001"
related_integrations: []
last_drilled: ""
---

# RB-001 — Service won't start after deploy

<!-- BEGIN: runbook-001 -->

> **Trigger:** Post-deploy smoke test or `/health` endpoint fails for ≥ 5 minutes.
> **Severity:** sev2 — user-visible if traffic isn't draining to the previous version.
> **Page:** `{{ONCALL_ROTATION}}`

## 1. First moves (≤ 5 minutes)

- [ ] Acknowledge the page.
- [ ] Confirm traffic is on the previous version (`{{ROUTING_DASHBOARD_URL}}`). If new version is taking traffic, **roll back immediately** (§3.1) before diagnosing.
- [ ] Post in `{{INCIDENT_CHANNEL}}`:
  > "Investigating `{{SERVICE}}` boot failure after deploy `{{TAG}}`. Rolled back to `{{PREV_TAG}}`."

## 2. Diagnose (5–15 minutes)

```bash
# Pod / container status
{{ORCHESTRATOR_CMD}} get pods -l service={{SERVICE}} -o wide

# Last 200 log lines
{{LOG_QUERY_CMD}} --service {{SERVICE}} --tag {{TAG}} --tail 200

# Did migrations apply?
{{MIGRATION_STATUS_CMD}}
```

Common causes:

```
Logs say "configuration missing X"        ──► §3.2 Config / secret rollout lag
Logs say "migration failed"               ──► §3.3 Migration drift
Container OOMs at startup                 ──► §3.4 Resource undersize
Health check times out                    ──► §3.5 Downstream dep down
Image won't pull                          ──► §3.6 Registry / auth
```

Dashboards:

- [{{SERVICE}} request rate]({{DASHBOARD_REQUESTS_URL}})
- [{{SERVICE}} pod restarts]({{DASHBOARD_RESTARTS_URL}})

## 3. Mitigate

### 3.1 Roll back to previous version

```bash
{{ROLLBACK_CMD}} --service {{SERVICE}} --tag {{PREV_TAG}}
```

Expected effect: traffic returns to the previous version within `{{N}}` minutes. Confirm with the smoke test:

```bash
{{SMOKE_TEST_CMD}}
```

### 3.2 Config / secret rollout lag

If the secret was just rotated but the new version isn't picking it up:

```bash
{{SECRET_REFRESH_CMD}}
{{RESTART_CMD}} --service {{SERVICE}}
```

### 3.3 Migration drift

If a migration failed mid-way:

```bash
# Check pending migrations
{{MIGRATION_STATUS_CMD}}

# Roll service back (§3.1) — migrations are forward-only;
# the previous version must be compatible with the partial migration state.
```

> **Do not** attempt to "fix forward" by re-running migrations under load. Page the data-platform on-call.

### 3.4 Resource undersize

Bump CPU/memory in the deployment manifest, redeploy. Note the change in the post-incident review — adjusting limits without justification masks a real leak.

### 3.5 Downstream dependency down

Check `06-integrations.md` for the failing dependency's runbook. Common offenders:

- Auth provider — see runbook for `{{AUTH_RUNBOOK_ID}}`.
- Database primary — see runbook for `{{DB_RUNBOOK_ID}}`.

### 3.6 Registry / auth

```bash
# Re-pull as the deploying service account
{{REGISTRY_LOGIN_CMD}}
{{REDEPLOY_CMD}}
```

## 4. Resolve

- [ ] File a follow-up ticket linking the root cause.
- [ ] If a missing pre-deploy check would have caught this, add it to `08-deployment-cicd.md §9 Pre-deploy checklist`.
- [ ] If a smoke test would have caught it earlier, update `{{SMOKE_TEST_PATH}}`.

## 5. Post-incident

- [ ] Blameless review within 3 business days.
- [ ] Update this runbook if any of §2's "common causes" was wrong or missing.
- [ ] Confirm the rollback procedure (§3.1) is still the recommended path; if rollback was slow, file an action to speed it up.

## 6. Known false positives

| Symptom | Why it's not a real fire | What to do instead |
|---------|--------------------------|---------------------|
| Health check fails briefly during rolling update | Old/new pods overlap | Wait 2 min; re-check |
| 503 spike during `{{CRON_TIME}}` cron | Migration job holds connection pool | Verify `{{MIGRATION_JOB_NAME}}` is the cause |

<!-- END: runbook-001 -->
