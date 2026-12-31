---
name: kb-which-service
description: Identify which service owns a given feature, entity, endpoint, or business concept. Reads `_meta/manifest.yml` + service docs to produce a routing answer. Use when the user says "which service handles X", "where do I add Y", "/kb-which-service X", or describes a feature without specifying the owning service.
---

## Which Service — feature owner routing

> Read-only routing skill. Resolves a feature/entity/endpoint description to its owning service + bounded context, using the project's `_meta/manifest.yml` and `services/*.md` as the canonical source.

## When to use

Yes:
- "I want to implement X — which service?"
- "/kb-which-service comment on order"
- "Which service owns the `Project` entity?"
- "Where does endpoint `POST /something/refresh` belong?"
- At the start of any feature implementation, before reading any code.

No (skip this skill):
- The user already named the service → go straight to the relevant playbook.
- The question is about coding conventions for a known service → read that service's doc directly.
- The question is about build / debug / deploy → not routing.

## Procedure

### Step 1 — Parse the query

Extract the feature description, entity name, endpoint, or domain term from the user's prompt.

### Step 2 — Resolve from the manifest

Look up in this order. **Do not Read the whole manifest** — query it:

```bash
./_meta/scripts/manifest-query.py find <word> [<word>]   # one line per matching entry
./_meta/scripts/manifest-query.py get <id>               # full entry
```

1. **`_meta/manifest.yml#features[]`** — does any feature `id`, `description`, or `endpoints[]` match the query? Return the feature's `owner_service` + `bounded_context`.
2. **`_meta/manifest.yml#bounded_contexts[]`** — does any aggregate name match the query? Return that BC's `owner_service`.
3. **`_meta/manifest.yml#services[].grpc_methods_exposed`** + `grpc_clients` — does any RPC method match? Return both the producer and any consumer.
4. **`services/*.md`** — last resort: grep each service doc for the term. If it appears in exactly one, return that service.

Use the `Explore` subagent if the search will span more than three files; cite results with file:line.

### Step 3 — Reply

Format (keep it short, ≤ 10 lines):

```
**Service:** <owner_service>  (bounded context: <bc_id>)
**Confidence:** high | medium | low

<one sentence reasoning + the source line in the manifest>

Next:
  - Read: services/<owner_service>.md
  - Cross-service touch: <yes/no + which other services>
  - Suggested playbook: playbooks/add-feature.md (or add-rpc-method.md / add-migration.md)
```

### Step 4 — Ambiguous cases

If two or more services could plausibly own the feature:

- **Do NOT pick one.** Surface the alternatives and ask the user to pick.
- Show the discriminating condition for each:
  ```
  Ambiguous — need clarification:
    a) <service A> if <condition A>
    b) <service B> if <condition B>
  Which case applies?
  ```

If the manifest has no plausible owner at all, say so and suggest a new bounded context.

## Hard rules

- This skill is **read-only**. Never modify code, manifest, or docs from inside this routing flow.
- Never invent a service that isn't in the manifest. If nothing matches, say "no owner in manifest" and stop.
- Keep the response under 10 lines unless the user explicitly asks for the full reasoning.
- Suggest the **next** skill / playbook so the user has a clear "do X next" step.

## Output example

User: `/kb-which-service add comments to orders`

Skill response:
```
**Service:** orders  (bounded context: order-lifecycle)
**Confidence:** high

Manifest feature `order.crud` already owns the orders aggregate (services/orders.md §4). "Comment" is a new sub-resource of Order.

Next:
  - Read: services/orders.md
  - Cross-service touch: none
  - Suggested playbook: playbooks/add-feature.md
```
