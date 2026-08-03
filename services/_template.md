# Service Deep-Dive — `{{SERVICE_ID}}`

> Source Commit: `{{SOURCE_REPO}}@{{SOURCE_COMMIT}}`
> Scan Coverage: `{{SCAN_COVERAGE}}`
> Evidence: `{{EVIDENCE}}`  <!-- git commit / file inspection -->
> Last Audited: `{{LAST_AUDITED}}`  <!-- YYYY-MM-DD hoặc "Chưa audit" -->

> `{{ONE_LINE_DESCRIPTION}}` — owns `{{DOMAIN_AREA}}`.

<!-- ─────────────────────────────────────────────────────────────────
     This file is the canonical reference for {{SERVICE_ID}}.
     Sections §5-8 are auto-updatable via _meta/scripts/gen-knowledge.py
     — DO NOT rename anchor markers (`<!-- BEGIN: scan-* -->`) or hand-edit
     content between them.
     Free-form sections (everything else — §1-4, §9-14, Changelog) are
     human-maintained, and are what docs/benchmark.md's 10-point rubric
     grades (this template maps 1:1 onto it — see the mapping in each
     heading's HTML comment below).
     ───────────────────────────────────────────────────────────────── -->

## 1. Quick facts

| Property | Value |
|----------|-------|
| Folder / repo | `{{REPO_OR_DIR}}` |
| Runtime | `{{RUNTIME}}` (`{{VERSION}}`) |
| Primary framework | `{{FRAMEWORK}}` |
| DB schema | `{{SCHEMA}}` |
| HTTP port (local) | `{{HTTP_PORT}}` |
| gRPC port (local) | `{{GRPC_PORT_OR_NONE}}` |
| Route prefix | `{{ROUTE_PREFIX}}` |
| Owns bounded contexts | `{{BC_LIST}}` |

## 2. Responsibilities (in one paragraph)

<!-- Tiêu chí 1 (Business Intent) của docs/benchmark.md — bài toán nghiệp vụ, cho ai, tác động chính. -->

`{{SERVICE_ID}}` is responsible for `{{RESPONSIBILITY_SENTENCE}}`. It owns `{{ENTITIES_AND_AGGREGATES}}`. It is consumed by `{{CONSUMER_LIST}}` and itself depends on `{{DEPENDENCY_LIST}}`.

## 3. Project / folder layout

```
{{REPO_OR_DIR}}/
├── src/
│   ├── {{LAYER_1}}/        # description
│   ├── {{LAYER_2}}/        # description
│   └── {{LAYER_3}}/
├── tests/
└── …
```

> Aim for the depth a newcomer needs to *find* things. Don't enumerate every file.

## 4. Domain model (this service)

<!-- Tiêu chí 4 (High-level Data Schema) của docs/benchmark.md. -->

Entities owned by this service. Detailed business rules live in `04-business-domain.md`; this section is the file-level "where is the code" view.

| Aggregate / entity | Identity | File | Notes |
|--------------------|----------|------|-------|
| `{{ENTITY_1}}` | `{{Guid}}` | `{{path}}` | `{{NOTE}}` |
| `{{ENTITY_2}}` | `{{int}}` | `{{path}}` | `{{NOTE}}` |

## 5. HTTP endpoints

<!-- BEGIN: scan-endpoints-{{SERVICE_ID}} -->

> Auto-populated by `_meta/scripts/scan-code.py` + `gen-knowledge.py`. Do not edit between the BEGIN/END markers — your edits will be overwritten.

| Method | Path | Controller | Permission | Notes |
|--------|------|------------|------------|-------|
| _no endpoints scanned yet — run `_meta/scripts/scan-code.py`_ |

<!-- END: scan-endpoints-{{SERVICE_ID}} -->

## 6. Cross-service contracts (gRPC / RPC)

<!-- BEGIN: scan-grpc-{{SERVICE_ID}} -->

| Direction | Service | Method | File |
|-----------|---------|--------|------|
| _no gRPC scanned yet_ |

<!-- END: scan-grpc-{{SERVICE_ID}} -->

## 7. Background workers / jobs

<!-- BEGIN: scan-workers-{{SERVICE_ID}} -->

| Worker class | Schedule | Purpose |
|--------------|----------|---------|
| _no workers scanned yet_ |

<!-- END: scan-workers-{{SERVICE_ID}} -->

## 8. Permissions

<!-- BEGIN: scan-permissions-{{SERVICE_ID}} -->

| Permission key | Action |
|----------------|--------|
| _no permissions scanned yet_ |

<!-- END: scan-permissions-{{SERVICE_ID}} -->

## 9. External clients used by this service

<!-- Tiêu chí 6 (Dependencies) của docs/benchmark.md. -->

| Client class | External system | File | Notes |
|--------------|-----------------|------|-------|
| `{{ExternalClient}}` | `{{SYSTEM}}` | `{{path}}` | `{{RETRY_TIMEOUT}}` |

## 10. Main flow (service-level overview)

<!-- Tiêu chí 2 (Main Flow Mermaid) của docs/benchmark.md. Không lặp lại chi tiết từng feature
     (đã có ở docs/features/<slug>.md) — vẽ luồng request-lifecycle CHUNG của service (vd
     client -> middleware/auth -> route/controller -> domain logic -> persistence/external
     calls -> response), hoặc luồng nghiệp vụ trung tâm nhất nếu service có 1 flow chủ đạo. -->

```mermaid
flowchart TD
    A[{{ACTOR_ENTRY}}] --> B[{{AUTH_OR_MIDDLEWARE_STEP}}]
    B --> C[{{HANDLER_STEP}}]
    C --> D[{{DOMAIN_LOGIC_STEP}}]
    D --> E[{{PERSISTENCE_OR_EXTERNAL_STEP}}]
    E --> F[{{RESPONSE_STEP}}]
```

## 11. Actors / Roles

<!-- Tiêu chí 3 (Actors/Roles) của docs/benchmark.md. -->

| Actor / Role | Quyền / Trách nhiệm |
|---|---|
| `{{ACTOR_1}}` | `{{ACTOR_1_RESPONSIBILITY}}` |
| `{{ACTOR_2}}` | `{{ACTOR_2_RESPONSIBILITY}}` |

## 12. Business Rules (cross-cutting)

<!-- Tiêu chí 7 (Business Rules) của docs/benchmark.md. Rule riêng của từng feature đã có trong
     docs/features/<slug>.md — mục này chỉ liệt rule ÁP DỤNG CHO CẢ SERVICE (vd auth model chung,
     invariant toàn cục), tránh lặp lại toàn bộ nội dung feature doc. -->

- `{{CROSS_CUTTING_RULE_1}}`
- `{{CROSS_CUTTING_RULE_2}}`

## 13. Edge Cases & Error Handling (cross-cutting)

<!-- Tiêu chí 8 (Edge Cases & Error Handling) của docs/benchmark.md. -->

| Case | Hành vi mong đợi | Notes |
|---|---|---|
| `{{EDGE_CASE_1}}` | `{{EXPECTED_BEHAVIOR_1}}` | `{{EDGE_NOTES_1}}` |
| `{{EDGE_CASE_2}}` | `{{EXPECTED_BEHAVIOR_2}}` | `{{EDGE_NOTES_2}}` |

## 14. Pitfalls

> The traps a newcomer to this service falls into. One bullet per trap; cite the file or symptom.
> Pitfalls are tribal knowledge — don't fabricate; ask the team. If none known yet, say so.

- **`{{PITFALL_1}}`** — `{{ONE_SENTENCE_DESCRIPTION}}`. Look at `{{FILE_OR_FUNCTION}}`.
- **`{{PITFALL_2}}`** — …

## Changelog

<!-- Sync Gate (docs/benchmark.md). Changelog mới nhất phải trỏ về workdocs/<task>/ nếu doc cập
     nhật từ task/bug/feature cụ thể. -->

| Version | Date | Workdoc | Summary | Updated By |
|---|---|---|---|---|
| v1.0.0 | `{{DATE}}` | `workdocs/{{WORKDOC_TASK}}/` | Tạo tài liệu service ban đầu | `{{AUTHOR}}` |
