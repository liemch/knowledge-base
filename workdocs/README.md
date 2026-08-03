# `workdocs/` — Per-task scratchpads (task working memory)

> One folder per in-flight task: `<YYYY-MM-DD>-<ticket>-<slug>/`, created by copying
> [`_templates/workdocs/YYYY-MM-DD-ticket-feature-slug/`](../_templates/workdocs/YYYY-MM-DD-ticket-feature-slug/)
> (5 files: `plan.md`, `todos.md`, `log.md`, `test-guide.md`, `handoff.md`).
>
> `todos.md` is the Kanban source of truth — only **one** task IN PROGRESS at a time.

## Lifecycle (full rules: `AUTOMATION.md` §3.6)

1. Task starts → copy the template folder, fill `plan.md`.
2. During work → append decisions to `log.md`, keep `todos.md` current.
3. Task done → **sync anything durable back into the stable docs** (00-14, `services/`,
   `_meta/manifest.yml`, CHANGELOG) *before* archiving or deleting the folder.
4. Workdocs are disposable after sync — they never count as canonical knowledge.

Feature docs with lasting value graduate to `docs/features/`; requirements live in
`09-requirements/`, never here.
