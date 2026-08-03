# Playbook — Add a cross-service RPC method

> Adding a method to the contract between two services. Same shape whether the transport is gRPC, NATS, internal HTTP, or a typed message broker.

## 0. Before you start

- [ ] Identify the **server** (the service that owns the data).
- [ ] List every **consumer** that will call this method.
- [ ] Confirm the change is **backward-compatible** — only *add* methods or *add* optional fields in this release. Never rename / remove / reorder in a single release.
- [ ] Read `01-architecture.md` §6 to see the existing contracts and naming convention.

## 1. Define the contract

**Where:** the shared contracts package / `.proto` file / OpenAPI document / `*.Contracts/` project.

What to add:

- Method signature with request + response message types.
- Field numbers (for protobuf) — never reuse a retired number.
- Optional fields only — required fields are a breaking change.

Naming follows `03-conventions.md` §2.

## 2. Implement the server

**Where:** the owning service.

- Implement the handler.
- Authorize the call. If the server should check permission on behalf of the caller, validate the incoming token / metadata (see `07-security-permissions.md` §3).
- Throw a typed error for known failures; let infrastructure errors propagate.

## 3. Update every consumer

Before the server's PR can merge, every consumer must accept the new contract.

| Consumer service | File touched | Status |
|------------------|--------------|--------|
| `{{CONSUMER_1}}` | `{{path}}` | ☐ |
| `{{CONSUMER_2}}` | `{{path}}` | ☐ |

> For protobuf / typed transports: regenerate stubs; the build will fail until the message types are imported.

## 4. Rollout order

Backward-compatible changes can be deployed in any order. **Backward-incompatible changes require a multi-step rollout:**

1. Add the new method **alongside** the old one (additive).
2. Deploy server. Consumers still call the old method.
3. Roll consumers over to the new method.
4. After ALL consumers have migrated, deploy a release that removes the old method.

If you're tempted to skip a step, re-read `01-architecture.md` §6 "backward-compatible during rollout."

## 5. Tests

- **Server:** one happy-path + one error case per method.
- **Consumer:** integration test that exercises the actual call (using a fake or test instance of the server).
- **Contract:** a contract test (consumer-driven if you use Pact, schema-diff if you use proto evolution checks).

## 6. Knowledge base updates

- [ ] Add the method to `_meta/manifest.yml#services[].grpc_methods_exposed` (server side).
- [ ] Add the method to `_meta/manifest.yml#services[].grpc_clients` (every consumer).
- [ ] Update `01-architecture.md` §6 inter-service contracts table.
- [ ] Update `services/<server>.md` §6 cross-service contracts section.
- [ ] Update `services/<consumer>.md` §6 for every consumer.
- [ ] Run `./_meta/scripts/validate-manifest.sh`.
- [ ] CHANGELOG entry.

## 7. PR checklist

- [ ] Method is additive (no rename / no required field added to existing message).
- [ ] Every consumer was updated and built.
- [ ] Contract documented in manifest + service docs.
- [ ] Rollout order written into the PR description if the change is multi-step.
