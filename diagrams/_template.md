# Diagrams — `{{MODULE_NAME}}`

> Sequence / state / flowchart for `{{MODULE_NAME}}` scenarios.
>
> Related text walkthroughs: `05-flows.md`. Owning service: `services/{{OWNER_SERVICE}}.md`.

<!-- ─────────────────────────────────────────────────────────────────
     One <!-- BEGIN: diagram-<slug> --> block per scenario.
     The slug becomes the anchor referenced from _meta/manifest.yml#features[].knowledge_anchors[].
     ───────────────────────────────────────────────────────────────── -->

## 1. `{{SCENARIO_1_NAME}}`

<!-- BEGIN: diagram-{{SCENARIO_1_SLUG}} -->

**Trigger:** `{{TRIGGER}}`
**Entry point:** `{{ENTRY_FILE}}`

```mermaid
sequenceDiagram
  participant {{ACTOR_1}} as {{ACTOR_1_LABEL}}
  participant {{ACTOR_2}} as {{ACTOR_2_LABEL}}

  {{ACTOR_1}}->>{{ACTOR_2}}: {{message_1}}
  {{ACTOR_2}}-->>{{ACTOR_1}}: {{response_1}}
```

Notes:
- `{{NOTE_1}}`
- `{{NOTE_2}}`

<!-- END: diagram-{{SCENARIO_1_SLUG}} -->

---

## 2. `{{SCENARIO_2_NAME}}`

<!-- BEGIN: diagram-{{SCENARIO_2_SLUG}} -->

```mermaid
stateDiagram-v2
  [*] --> {{State1}}
  {{State1}} --> {{State2}}: {{event}}
  {{State2}} --> [*]
```

<!-- END: diagram-{{SCENARIO_2_SLUG}} -->
