---
id: ADR-NNNN
title: "{{ONE_LINE_DECISION_TITLE}}"
status: proposed   # proposed | accepted | rejected | superseded | deprecated
date: {{DATE}}
deciders:
  - "{{NAME_OR_EMAIL}}"
consulted: []
informed: []
supersedes: []     # ADR-NNNN ids this replaces (if any)
superseded_by: ""  # set when a later ADR replaces this one
related_services: []   # service ids from manifest
related_features: []
---

# ADR-NNNN — {{ONE_LINE_DECISION_TITLE}}

<!-- BEGIN: adr-NNNN -->

## Context and problem statement

> What is the situation forcing this decision? Write it so a reader from outside the team can understand. Two paragraphs max.

`{{Describe the technical, business, or organisational pressure. Include constraints (deadline, budget, regulation) and the concrete pain we hit without a decision.}}`

## Decision drivers

> The criteria the chosen option must satisfy. Sort by weight.

- `{{DRIVER_1}}` — e.g. *latency budget < 100 ms p95 for read path*.
- `{{DRIVER_2}}` — e.g. *team has zero Kafka operational experience*.
- `{{DRIVER_3}}` — e.g. *must be reversible within one sprint*.

## Considered options

1. **`{{OPTION_1}}`** — `{{ONE_LINE_DESCRIPTION}}`.
2. **`{{OPTION_2}}`** — `{{ONE_LINE_DESCRIPTION}}`.
3. **`{{OPTION_3}}`** — `{{ONE_LINE_DESCRIPTION}}`.

## Decision outcome

**Chosen option:** `{{OPTION_X}}` — because `{{ONE_PARAGRAPH_RATIONALE}}`.

### Positive consequences

- `{{POSITIVE_1}}`
- `{{POSITIVE_2}}`

### Negative consequences (costs we accept)

- `{{NEGATIVE_1}}`
- `{{NEGATIVE_2}}`

### Triggers to revisit

> What would make us reopen this decision?

- `{{TRIGGER_1}}` — e.g. *p95 latency exceeds 200 ms for two consecutive weeks*.
- `{{TRIGGER_2}}` — e.g. *we hire two engineers with deep Kafka experience*.

## Pros and cons per option

### `{{OPTION_1}}`

- ✅ `{{PRO_1}}`
- ❌ `{{CON_1}}`

### `{{OPTION_2}}`

- ✅ `{{PRO_1}}`
- ❌ `{{CON_1}}`

### `{{OPTION_3}}`

- ✅ `{{PRO_1}}`
- ❌ `{{CON_1}}`

## Links

- Supersedes: `{{ADR-NNNN}}` (if any)
- Related code: `{{path/to/code}}` (set after implementation)
- Related diagram: `diagrams/{{flow}}.md`
- Related requirement: `09-requirements/backlog/REQ-NNNN-{{slug}}.md` (if any)

<!-- END: adr-NNNN -->
