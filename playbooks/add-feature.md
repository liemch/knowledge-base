# Playbook — Add a backend feature (entity + CRUD)

> End-to-end checklist for adding a new entity + CRUD endpoints to one backend service. Stack-agnostic — the steps are the same whether the service is .NET / Node / Python / Go; only the *file names* differ.

## 0. Before you start

- [ ] Identify the owning service. If unclear, read `01-architecture.md` §3 + `04-business-domain.md`.
- [ ] Read `03-conventions.md` (naming, layering, routes).
- [ ] Read `services/<service-id>.md` for the service's existing patterns.
- [ ] Confirm the entity belongs to ONE bounded context — never cross.
- [ ] If this implements a requirement, locate it in `09-requirements/backlog/REQ-NNNN-*.md` and capture the REQ id.

## 1. Domain layer — entity + invariants

**Where:** the project / module dedicated to domain logic (e.g. `*.Domain`, `domain/`, `internal/domain/`).

What to add:

- The entity class / struct.
- An aggregate root (if this entity is the head of an aggregate).
- A domain method per state transition. **Do not** expose mutable properties — push every change through a method that enforces the invariant.
- A domain event per externally-interesting transition.

> Domain layer must have ZERO infrastructure dependencies. No ORM, no HTTP, no message-bus types. If you need to reach those, you're in the wrong layer.

## 2. Application layer — use-case service

**Where:** `*.Application` / `app/` / `usecases/`.

What to add:

- An application service / use-case per business operation (Create, Update, Delete, List, GetById).
- DTOs for input and output. Never leak the entity outside this layer.
- Mapping (manual or auto) at the boundary.
- Permission check at the top of each method (see §4).
- Transaction scope: one application-service method = one transaction.

## 3. Infrastructure layer — persistence

**Where:** `*.Infrastructure` / `infra/` / `internal/storage/`.

What to add:

- The repository implementation (or DAO).
- The schema migration (see [`./add-migration.md`](./add-migration.md)).
- Any required indexes (foreign keys, search columns).

## 4. Permission

What to add:

- A new permission key following `03-conventions.md` §2 — e.g. `<Service>.<Resource>.<Action>`.
- Register the key in the service's permission-definition module so the admin UI can grant it.
- Decorate each application-service method (or controller endpoint) with the permission check.

Update `07-security-permissions.md` §7 with the new key in the same PR.

## 5. Presentation layer — controller / handler

**Where:** `*.HttpApi` / `controllers/` / `routes/` / `handlers/`.

What to add:

- A controller / handler class per resource. Methods are thin: deserialize → call app service → return.
- Route follows `03-conventions.md` §3 (plural noun, verbs only when CRUD doesn't fit).
- Validation: rely on the framework's request-validation pipeline + DTO annotations, not ad-hoc checks.

## 6. Migration

See [`./add-migration.md`](./add-migration.md). One migration per PR; reviewed for forward-compatibility.

## 7. Cross-service impact

Does this feature need data the service doesn't own?

- **Yes → cross-service contract.** Define an RPC method (see [`./add-rpc-method.md`](./add-rpc-method.md)) or publish/subscribe via the event bus.
- **No → done.** Don't reach into another service's DB.

## 8. Tests

| Layer | What to cover |
|-------|---------------|
| Domain | Every business rule + every invariant. One test per state transition. |
| Application | One happy-path + at least one failure case per method. |
| Infrastructure | One round-trip per repository method (insert + read back). |
| HTTP | One contract test per endpoint (status code + schema). |

Pull `03-conventions.md` §7 for the project's naming + framework choices.

## 9. Knowledge base updates (in the same PR)

- [ ] Append the feature to `_meta/manifest.yml#features` — id, owner service, bounded context, endpoints, permissions, knowledge anchors.
- [ ] Update `services/<service-id>.md`:
  - `<!-- BEGIN: scan-endpoints-* -->` block auto-regenerates via the scanner, but human-maintained sections (§9, §10) may need a note.
- [ ] Add a diagram block to `diagrams/<module>.md` if the feature has a non-trivial flow.
- [ ] If from a REQ: update `09-requirements/backlog/REQ-NNNN-*.md` `status: in-development → done` and add the REQ id to `feature.requirement_ids` in the manifest.
- [ ] Append a line to `CHANGELOG.md [Unreleased]`.

## 10. Validate before commit

```bash
./_meta/scripts/validate-manifest.sh
{{BUILD_CMD}}
{{TEST_CMD}}
{{LINT_CMD}}
```

## 11. PR checklist

- [ ] Domain method for every state transition (no setter mutation).
- [ ] Permission key added + registered + tested.
- [ ] Migration reviewed for backward compatibility.
- [ ] Cross-service contract (if any) is additive only.
- [ ] Knowledge base updated.
- [ ] CHANGELOG updated.
