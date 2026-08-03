# Knowledge Templates

> Fill-in-the-blank templates for agents (Claude Code) or developers when authoring a new feature, endpoint, gRPC method, or bounded context.

## Templates available

| File | When to use | Output target |
|------|-------------|---------------|
| [feature-doc-e2e.md.template](./feature-doc-e2e.md.template) | Documenting a new feature end-to-end (intent + flow + endpoint + business rule + data + edge cases) | New file `docs/features/{slug}.md` (self-contained, carries its own `feature-{slug}` anchor) |
| [endpoint-diagram.md.template](./endpoint-diagram.md.template) | Sequence diagram for one endpoint | Insert into `diagrams/{module}.md` inside an anchor block |
| [service-section.md.template](./service-section.md.template) | New section in `services/{service}.md` | Service file |
| [grpc-method.md.template](./grpc-method.md.template) | New cross-service contract method (gRPC / RPC) | Insert into both producer + consumer service docs |
| [bounded-context.md.template](./bounded-context.md.template) | New bounded context | Insert into `04-business-domain.md` |
| [manifest-feature-entry.yml.template](./manifest-feature-entry.yml.template) | Feature entry for `_meta/manifest.yml` | Append into `features:` array |
| [adr-entry.yml.template](./adr-entry.yml.template) | ADR entry for `_meta/manifest.yml` | Append into `adrs:` array (markdown: copy `10-adr/_template.md`) |
| [runbook-entry.yml.template](./runbook-entry.yml.template) | Runbook entry for `_meta/manifest.yml` | Append into `runbooks:` array (markdown: copy `runbooks/_template.md`) |
| [repo-skills/](./repo-skills/) | Canonical stack-agnostic flows for the per-repo dev skills (`add-feature`, `update-feature`, `implement-req`, `verify`) + `_wrapper.SKILL.md.template` | Consumed by `_meta/scripts/gen-repo-skills.py` (`/kb-generate` Bước 5.9) → written into each repo's `.claude/skills/` as thin wrappers. Stack specifics live in `_meta/stack-profiles/<stack>.md`. |

## Placeholder convention

- `{{FEATURE_ID}}` — kebab-case, dot-separated (e.g. `ticket.evaluate`)
- `{{FEATURE_NAME}}` — human-readable name
- `{{SERVICE_ID}}` — service id as listed in `_meta/manifest.yml`
- `{{BOUNDED_CONTEXT}}` — must match a value in `_meta/manifest.yml#bounded_contexts`
- `{{HTTP_METHOD}}` — GET / POST / PUT / PATCH / DELETE
- `{{ROUTE_PATH}}` — service-relative path (e.g. `/tickets/{id}/evaluates`)
- `{{PERMISSION}}` — full permission key (e.g. `Ticket.Request.Evaluate`)
- `{{ANCHOR_ID}}` — kebab-case anchor (e.g. `diagram-evaluate-ticket`)
- `{{DATE}}` — ISO `YYYY-MM-DD`
- `{{AUTHOR}}` — email of the contributor

> Replace each `{{PLACEHOLDER}}` exactly once. The validator script flags any remaining placeholders.

## Agent workflow

```
1. Agent receives task: "Add endpoint POST /tickets/{id}/comments"
2. Read _meta/manifest.yml → owner service = "ticket-request"
3. Read playbooks/add-feature.md → know which files to touch
4. Copy templates:
   - feature-doc-e2e.md.template → docs/features/{slug}.md (fill placeholders)
   - endpoint-diagram.md.template → fill the sequence
   - manifest-feature-entry.yml.template → fill manifest entry (knowledge_anchors → docs/features/{slug}.md)
5. Write the feature doc + insert any diagram into target files at the correct anchor:
   - <!-- BEGIN: anchor-id --> ... <!-- END: anchor-id -->
6. Run _meta/scripts/validate-manifest.sh
7. Update CHANGELOG.md
```

## Rules when editing a template

- Backward-compatible — adding a placeholder is fine; renaming/removing is not.
- Test against at least one real feature before merging.
- Update `manifest.schema.json` if a new manifest field is introduced.
