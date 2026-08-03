# `_meta/stack-profiles/` — Per-stack scan rules & doc guidance (ENGINE)

> **Responsibility:** encapsulate what is stack-specific so the scanner and skill generator stay generic. Each stack ships a pair of files; `../config/scan-config.yml#services[].language` selects which profile applies to a service.

| File pair | Purpose |
|-----------|---------|
| `<stack>.rules.yml` | Machine-readable scan rules: file globs, endpoint/entity regexes, ignore patterns for that stack |
| `<stack>.md` | Prose guidance: idioms, layering conventions, what "good docs" look like for that stack — consumed by `gen-repo-skills.py` when generating per-repo dev skills |
| `_generic.md` | Fallback guidance when no specific profile matches |

Available stacks: `dotnet`, `go`, `python`, `react`, `angular`, `flutter`, `nextjs`.

## Adding a stack

1. Copy the closest existing pair (e.g. `go.rules.yml` + `go.md`).
2. Adjust globs/regexes; keep rule keys identical to the other `.rules.yml` files.
3. Reference the new `language:` value from `../config/scan-config.yml` and run `../scripts/scan-code.py` to verify.
