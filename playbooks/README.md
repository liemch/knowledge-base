# `playbooks/` — "How do I add X?" step-by-step guides

> Human/agent-followable recipes for recurring dev tasks in the **source repo**, kept here so
> the steps stay consistent with the KB's conventions (`03-conventions.md`) and get updated
> when the architecture changes. Routing: CLAUDE.md §2 sends every "How do I add X?" here.

| File | Covers |
|------|--------|
| `add-feature.md` | End-to-end: REQ → workdocs → code → docs/manifest/CHANGELOG sync |
| `add-rpc-method.md` | Adding a gRPC method: proto, server, client, catalog (`12-api-catalog.md`) |
| `add-migration.md` | Schema migration: writing, applying, documenting in `13-data-dictionary.md` |

Each playbook ends with the doc-sync checklist (which of 00-14 / `services/` / `_meta/manifest.yml`
must change). Add a new playbook when the same "how do I…" question comes up twice.
