# 09 — Requirements (PM/BA → Dev/Agent)

> Folder that stores **business requirements** (to-be) — the mirror of the rest of the knowledge base, which describes the system as-is from code.
>
> **Goal:** PM/BA writes specs → dev/agent reads them → implements → verifies the feature satisfies the requirement.

## 1. Role in the data loop

```
┌──────────────────────────────────────────────────────────────────┐
│                                                                  │
│   PM/BA writes docx/xlsx on {{DRIVE_FOLDER}}/requirements-from-ba │
│                            │                                     │
│                            ▼  Inbound sync (_sync/drive/inbound/)      │
│                                                                  │
│   09-requirements/backlog/REQ-xxxx.md   ◄── source of truth      │
│   09-requirements/business-rules/BR-xxx.md                       │
│                            │                                     │
│                            ▼  /kb-implement-from-req               │
│                                                                  │
│   Feature in manifest.yml + diagrams/ + services/                │
│                            │                                     │
│                            ▼  Outbound sync (_sync/drive/outbound/drive-sync)   │
│                                                                  │
│   {{DRIVE_FOLDER}}/knowledge-from-code/   ◄── PM/BA review result │
│                                                                  │
└──────────────────────────────────────────────────────────────────┘
```

## 2. Folder structure

```
09-requirements/
├── README.md                          (this file)
├── _templates/                        (fill-in-the-blank templates for PM/BA + agent)
│   ├── README.md
│   ├── srs.md.template                (Software Requirement Specification — feature-level)
│   ├── user-story.md.template         (Agile user story Given/When/Then)
│   ├── use-case.md.template           (UC, actor + main + alternative flow)
│   ├── acceptance-criteria.md.template (AC standalone — if split from user story)
│   └── business-rule.md.template      (BR standalone, cross-feature)
├── sources/                           (URD/PRD as received — quoted by REQs, not a spec to code from)
├── backlog/                           (REQ-xxxx.md — 1 file = 1 requirement)
│   └── README.md                      (convention REQ-ID, lifecycle, status)
├── business-rules/                    (BR-xxx.md — rule shared across features)
│   └── README.md
└── traceability-matrix.md             (REQ → Feature → Test → Code path)
```

## 3. ID convention

| Type | Pattern | Example | Scope |
|------|---------|---------|-------|
| Requirement | `REQ-NNNN` | `REQ-0042` | One functional / non-functional requirement |
| User Story | `US-NNNN` | `US-0017` | One Agile story (child of REQ) |
| Use Case | `UC-NNNN` | `UC-0008` | One use case (actor + goal) |
| Business Rule | `BR-NNN` | `BR-014` | One reusable rule across features |
| Acceptance Criteria | `AC-NNN` | `AC-021` | One acceptance criterion (child of REQ/US) |
| Non-functional | `NFR-NNN` | `NFR-005` | One non-functional requirement (perf, security, …) |

- IDs increase monotonically; **never reuse** a retired ID.
- Leave a gap (5–10) when batch-importing so PM can insert later.
- File name = full ID + short slug: `REQ-0042-<short-slug>.md`.

## 4. Requirement lifecycle

```
draft → reviewing → approved → in-development → done → verified → archived
                          │                        │
                          └─── rejected ◄──────────┘
```

| Status | Meaning | Who moves it |
|--------|---------|--------------|
| `draft` | PM/BA still writing | PM/BA |
| `reviewing` | Ready for dev feasibility review | PM/BA |
| `approved` | Dev agreed to implement, on a sprint | PM + tech lead |
| `in-development` | Dev is coding | Dev |
| `done` | Code merged, deployed to staging | Dev |
| `verified` | QA pass + UAT pass | QA / PM |
| `rejected` | Won't do (out of scope, alternative chosen) | PM + tech lead |
| `archived` | Verified > 1 sprint, stable | Auto / PM |

Status is stored in each `REQ-xxxx.md`'s YAML frontmatter — see the template.

## 5. Link with manifest

When the agent finishes implementing a feature from `REQ-xxxx`, it **must** add `REQ-xxxx` to the `requirement_ids` field of the feature entry in `_meta/manifest.yml`:

```yaml
features:
  - id: {{feature.id}}
    bounded_context: {{bounded-context}}
    owner_service: {{service}}
    requirement_ids:                  # ← link back to the source REQ
      - REQ-0042
      - REQ-0043
    knowledge_anchors:
      - file: diagrams/{{diagram}}.md
        anchor: feature-{{feature-slug}}
```

Reverse trace: run `_meta/scripts/build-traceability.py` (when available) to generate `traceability-matrix.md` automatically from the manifest.

## 6. Workflow for PM/BA

### 6.1 Create a new requirement (3 paths)

**Path A — Write directly in Drive** (familiar with Word/Excel):
1. Create docx/xlsx in `{{DRIVE_FOLDER}}/requirements-from-ba/`.
2. Name it `REQ-NNNN - <slug>.docx` (matches inbound parser).
3. Trigger inbound sync (see [`../_sync/drive/inbound/RUNBOOK.md`](../_sync/drive/inbound/RUNBOOK.md)).
4. Agent converts → opens a PR draft into `09-requirements/backlog/REQ-NNNN-*.md`.
5. PM/BA reviews PR + fills any missing fields.

**Path B — Write markdown directly** (familiar with Git):
1. Copy `_templates/srs.md.template` → `backlog/REQ-NNNN-<slug>.md`.
2. Fill placeholders.
3. Commit + push.

**Path C — Hybrid** (draft in Drive, finalize in markdown):
1. Draft on Drive as in Path A.
2. After review, dev/BA edits the synced `.md` for accuracy.
3. Mark the Drive doc `[SYNCED]` to avoid parallel edits.

**Path D — From a large URD/PRD:** run `/kb-analyze-req`. It splits one function group at a time into draft
REQs that quote the document, and lists the questions BA must answer.

### 6.2 Update an approved requirement

- **Pre-implementation:** edit freely.
- **Post-implementation:** each change creates `REQ-NNNN-vN.md` (new version), preserving history. Update `supersedes:` in frontmatter.

## 7. Workflow for the agent

When the user says "implement REQ-0042":

```
1. Read 09-requirements/backlog/REQ-0042-*.md.
2. Verify status = approved (draft/reviewing → stop, ask user).
3. Read referenced business-rules/BR-*.md.
4. Diff acceptance_criteria against current code.
5. Identify owner_service from:
   - REQ.target_service (if PM specified)
   - Or use a /kb-which-service helper
6. Read services/{owner_service}.md + playbooks/add-feature.md.
7. Implement code.
8. Add feature entry to manifest.yml with requirement_ids: [REQ-0042].
9. Implement tests covering each AC (Given/When/Then).
10. Update REQ frontmatter: status: in-development → done.
11. Append CHANGELOG.md.
12. Open PR.
```

## 8. Mandatory rules

1. **One file = one REQ.** Don't bundle multiple requirements (breaks traceability).
2. **Never delete** a verified REQ — change status to `archived`. History matters for audit.
3. **A REQ must have at least one AC** before moving to `approved`. Unmeasurable AC → reject.
4. **Cross-feature business rules** → split into `business-rules/BR-xxx.md`; REQs link to it.
5. **When implementing, do NOT edit the REQ to match the code.** If code mismatches REQ → fix code, or open a change-request REQ that supersedes the old one.
6. **AC must be Given/When/Then.** "User clicks button A and sees message B" is not enough — list preconditions + test data.

## 9. Anti-patterns

Don't:
- Write "system shall be fast" — quantify it (NFR).
- Keep a REQ in `draft` for 6 months — clean up.
- Implement a feature without `requirement_ids` linkage — breaks traceability.
- Paste REQ text into commit messages — link `REQ-NNNN` instead.
- Put sensitive data (real salaries, employee IDs) in REQs — use placeholders.

Do:
- One REQ ≤ one sprint. Bigger → break into multiple REQs + an EPIC parent.
- Make each AC testable — automated script or explicit manual steps.
- Link REQ ↔ diagram ↔ feature through the manifest, not hard-coded paths.

## 10. References

- Templates: [`_templates/README.md`](./_templates/README.md)
- Inbound sync (Drive → repo): [`../_sync/drive/inbound/README.md`](../_sync/drive/inbound/README.md)
- Outbound sync (repo → Drive for PM/BA review): [`../_sync/drive/outbound/README.md`](../_sync/drive/outbound/README.md)
- Traceability matrix: [`traceability-matrix.md`](./traceability-matrix.md)
- Manifest schema (`requirement_ids` field): [`../_meta/manifest.schema.json`](../_meta/manifest.schema.json)
- Agent workflow: [`../AUTOMATION.md`](../AUTOMATION.md)

## 11. Link REQ ↔ workdoc (execution-tracking)

A REQ describes the long-lived business intent and its lifecycle status (`draft → … → verified`, see §4). The *work-in-progress* (WIP) of actually coding/testing that REQ lives in a per-task workdoc — `workdocs/<YYYY-MM-DD>-<ticket>-<slug>/todos.md` — a 6-column Kanban board (`BACKLOG`, `IN PROGRESS`, `READY FOR REGRESSION`, `BATCH REGRESSION & QA`, `DONE`, `CANCELLED`). These are two separate axes that must stay consistent.

- **One task business maps 1:1 to a REQ** (or a group of REQs of the same feature). The workdoc folder slug should embed the REQ id, e.g. `workdocs/2026-06-11-REQ-0001-comment-vao-ticket/`.
- **Execution-tracking rule:** only **one row in `IN PROGRESS`** per task business at a time; timestamps use `YYYY-MM-DD HH:mm:ss UTC+07:00`; a blocked task is noted `BLOCKED: <reason>` in the Notes column (never left `IN PROGRESS` indefinitely).
- **Kanban ↔ REQ status mapping** (don't let them contradict — e.g. Kanban `DONE` while REQ is still `draft`):

| Kanban (`todos.md`) | REQ lifecycle (§4) |
|---------------------|--------------------|
| `BACKLOG` | `approved` (a task may only be picked up once its REQ is `approved`) |
| `IN PROGRESS` | `in-development` |
| `READY FOR REGRESSION` / `BATCH REGRESSION & QA` | `in-development` (until merged + deployed to staging) |
| `DONE` | `done` |
| QA pass + UAT pass | `verified` (workdoc then enters its 2–4 week retention window) |
| `CANCELLED` | `rejected` |

When you move a task on the board, check the matching REQ frontmatter status before commit, and vice-versa. Full rule set + lifecycle/retention: [`../AUTOMATION.md`](../AUTOMATION.md) §3.6 (workdocs) and §3.6.5 (execution-tracking).
