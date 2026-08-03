# Diagrams — Per-feature flows

> Mermaid sequence / state / flowchart diagrams. Complement to `05-flows.md` (which is text-only).
>
> **Render:** GitLab / VSCode + Mermaid extension renders inline. Standalone: paste a code block into <https://mermaid.live>.

## Convention

- One file per module / feature group. Example: `diagrams/auth.md`, `diagrams/billing.md`.
- Each file starts with `<!-- BEGIN: diagram-<slug> -->` anchors per scenario so the manifest can reference them.
- Use Mermaid for sequence and state diagrams. Use ASCII / text for very simple flows where Mermaid would be overkill.
- Keep diagrams **focused** — one scenario per anchor. If a file grows past ~5 scenarios, split it.

## How to read

### Sequence diagram

```mermaid
sequenceDiagram
  participant U as User
  participant S as Service
  U->>S: request
  S-->>U: response
```

### State machine

```mermaid
stateDiagram-v2
  [*] --> Draft
  Draft --> Submitted: submit
  Submitted --> Approved: approve
  Submitted --> Rejected: reject
  Approved --> Completed
```

### Flowchart

```mermaid
flowchart TB
  A[Start] --> B{Condition}
  B -->|yes| C[Path A]
  B -->|no| D[Path B]
```

## Index

> Add a row when you add a diagram file. Per-feature granularity helps the manifest's `diagrams:` index resolve to anchors.

> This folder is **DATA** — feature-flow diagrams of the system you document (one file per module). The KB **engine's own** overview lives at [`docs/engine/README.md`](../docs/engine/README.md), not here.

| Module | File | Scenarios covered |
|--------|------|-------------------|
| `editorial-workflow` | [`editorial-workflow.md`](./editorial-workflow.md) | Run one workflow step (`POST /articles/:id/actions`), Article status state machine |

## Starting a new diagram

Copy [`_template.md`](./_template.md) → `diagrams/<module>.md`. Each scenario gets its own `<!-- BEGIN: diagram-<slug> -->` block.

After adding a new anchor, update `_meta/manifest.yml#diagrams[]` so the feature ↔ diagram link survives reorganization.
