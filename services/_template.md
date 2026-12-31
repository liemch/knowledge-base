# Service Deep-Dive — `{{SERVICE_ID}}`

> `{{ONE_LINE_DESCRIPTION}}` — owns `{{DOMAIN_AREA}}`.

<!-- ─────────────────────────────────────────────────────────────────
     This file is the canonical reference for {{SERVICE_ID}}.
     Sections are auto-updatable via _meta/scripts/gen-knowledge.py
     — DO NOT rename anchor markers (`<!-- BEGIN: scan-* -->`).
     Free-form sections (§1, §2, §10) are human-maintained.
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

| Client class | External system | File | Notes |
|--------------|-----------------|------|-------|
| `{{ExternalClient}}` | `{{SYSTEM}}` | `{{path}}` | `{{RETRY_TIMEOUT}}` |

## 10. Pitfalls

> The traps a newcomer to this service falls into. One bullet per trap; cite the file or symptom.

- **`{{PITFALL_1}}`** — `{{ONE_SENTENCE_DESCRIPTION}}`. Look at `{{FILE_OR_FUNCTION}}`.
- **`{{PITFALL_2}}`** — …
