---
type: domain
title: Business Domain
description: DDD bounded contexts, aggregates, entities, value objects, and the rules
  that constrain them.
tags:
- ddd
- bounded-context
- aggregates
- business-rules
audience: anyone writing business logic
updated: '2026-06-21'
---
# Business Domain — {{PROJECT_NAME}}

> DDD bounded contexts, aggregates, entities, value objects, and the **rules** that constrain them. This is the "what does the system actually mean" file.
>
> **Audience:** Anyone writing business logic. The code in the `Domain` layer should be reachable from this file, and vice versa.

<!-- ─────────────────────────────────────────────────────────────────
     HOW TO FILL THIS FILE
     For each bounded context:
       1. State the context's purpose in one sentence.
       2. List its aggregates + their roots.
       3. List the ubiquitous language (terms that mean something
          specific in this context).
       4. List the business rules — each rule with an ID (BR-NNN)
          so requirements and tests can reference it.

     Tip: A "business rule" is something the system enforces (you'd
     write a test for it). "Display the date in EU format" is not a
     business rule; "an unapproved leave request cannot be evaluated"
     is.
     ───────────────────────────────────────────────────────────────── -->

## 1. Bounded-context map

```
┌────────────────────────────────┐    ┌────────────────────────────────┐
│      {{BC_1}}                  │    │      {{BC_2}}                  │
│   Owner: {{SERVICE_1}}         │◄──►│   Owner: {{SERVICE_2}}         │
│   Aggregates: {{AGG_1, AGG_2}} │    │   Aggregates: {{AGG_3}}        │
└────────────────────────────────┘    └────────────────────────────────┘
                  │
                  ▼ uses
┌────────────────────────────────┐
│      {{BC_3}}                  │
│   Owner: {{SERVICE_3}}         │
└────────────────────────────────┘
```

Cross-context relationships:

- `{{BC_1}} → {{BC_2}}`: **Customer/Supplier** — `{{BC_2}}` provides `{{capability}}`; `{{BC_1}}` consumes it via gRPC.
- `{{BC_1}} → {{BC_3}}`: **Shared kernel** — both depend on `{{SHARED_LIB}}` (versioned package).

---

## 2. `{{BC_1}}` — `{{ONE_LINE_PURPOSE}}`

<!-- BEGIN: bc-{{BC_1_SLUG}} -->

**Owner service:** `{{SERVICE_1}}`
**Schema:** `{{SCHEMA}}`
**Knowledge files:** `services/{{SERVICE_1}}.md`, `diagrams/{{DIAGRAM}}.md`

### Ubiquitous language

| Term | Meaning in this context |
|------|-------------------------|
| `{{TERM_1}}` | `{{ONE_SENTENCE}}` |
| `{{TERM_2}}` | … |

### Aggregates

| Aggregate root | Children | Identity | Notes |
|----------------|----------|----------|-------|
| `{{AGG_1}}` | `{{CHILD_1}}, {{CHILD_2}}` | `Guid` | `{{NOTES}}` |
| `{{AGG_2}}` | — | `int` | Reference data, read-mostly |

### Entities & value objects

```
{{AGG_1}}                          (aggregate root)
├── Id: Guid
├── Status: {{StatusEnum}}         (value object: see lifecycle below)
├── {{Field}}: {{Type}}
└── Children:
    └── {{CHILD_1}}                 (entity)
```

### Lifecycle / state machine

```
{{State1}} ──submit──► {{State2}} ──approve──► {{State3}} ──complete──► {{State4}}
                          │
                          └──reject──► {{State1}}
```

Allowed transitions are enforced in `{{AGG_1}}.<MethodName>()` (domain method). Any state change must go through that method — direct property writes are forbidden.

### Business rules

| ID | Rule | Enforced where |
|----|------|----------------|
| `BR-{{NNN}}` | `{{ONE_SENTENCE_INVARIANT}}` | `{{AGG_1}}.<MethodName>()` |
| `BR-{{NNN}}` | … | `{{AppService}}` |

### Domain events

| Event | When raised | Consumed by |
|-------|-------------|-------------|
| `{{Event1}}Created` | After `{{Agg1}}` is persisted | `{{SERVICE_2}}` (gRPC handler) |
| `{{Event1}}StatusChanged` | On state transition | Notification pipeline |

<!-- END: bc-{{BC_1_SLUG}} -->

---

## 3. `{{BC_2}}` — `{{ONE_LINE_PURPOSE}}`

<!-- BEGIN: bc-{{BC_2_SLUG}} -->

(Repeat the structure above.)

<!-- END: bc-{{BC_2_SLUG}} -->

---

## 4. `{{BC_3}}` — `{{ONE_LINE_PURPOSE}}`

<!-- BEGIN: bc-{{BC_3_SLUG}} -->

…

<!-- END: bc-{{BC_3_SLUG}} -->

---

## 5. Cross-context business rules

> Rules that span more than one context. List them once here; reference from each context section.

| ID | Rule | Contexts touched |
|----|------|------------------|
| `BR-{{NNN}}` | `{{e.g. A user can only see projects in their department, except for PMO}}` | `{{BC_1}}`, `{{BC_2}}` |

## 6. Glossary of statuses & enums

> One source of truth for every status / enum value used in the domain.

### `{{StatusEnum_1}}` (used by `{{AGG_1}}`)

| Value | Meaning | Transitions to |
|-------|---------|----------------|
| `Draft` | Created, not yet submitted | `Submitted`, `Cancelled` |
| `Submitted` | Awaiting review | `Approved`, `Rejected` |
| `Approved` | Approved by reviewer | `Completed`, `Cancelled` |
| … | … | … |

## 7. What's NOT in the domain

> Things sometimes mistaken for domain concepts:

- **Audit trails** — infrastructure concern (`AuditedEntity` base class).
- **Notification preferences** — owned by the notification BC, not the originating context.
- **Localization** — UI concern; stored alongside the user, not the entity.
