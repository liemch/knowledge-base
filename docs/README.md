# `docs/` — Quality contract + curated feature docs

> Two distinct responsibilities share this folder (kept together because `/kb-audit` reads both):

| Path | Responsibility | Owned by |
|------|----------------|----------|
| `benchmark.md` | **Panel B rubric** — the 10-point per-doc content-quality scale the `kb-benchmark-judge` agent scores against during `/kb-audit`. | ENGINE |
| `completeness-checklist.md` | **Pass G checklist** — what a "complete" KB must contain per taxonomy file 00-14 + artifact counts; the judge walks it to report "what's still missing". | ENGINE |
| `engine/README.md` | **System Overview** — the KB engine's own visual map (folder interactions + skill/dev flows, 10 Mermaid diagrams). Renders when you open `docs/engine/`. Documents *this engine*, so it's engine-meta, not a documented-project artifact. | ENGINE |
| `features/` | Curated **end-to-end feature docs** (one file per shipped feature, e.g. `ticket-comment.md`), written from `_templates/feature-doc-e2e.md.template` and referenced by `_meta/manifest.yml#features.doc`. | DATA |

Don't confuse with:
- `_meta/benchmark/kb-expectations.yml` — the machine **contract** for Panel A (deterministic checks); this folder holds the human-readable **rubric** for Panel B.
- `workdocs/` — disposable task scratchpads; a feature doc here is the durable graduation of one.
