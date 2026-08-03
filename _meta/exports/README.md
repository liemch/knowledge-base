# `_meta/exports/` — Generated export artifacts (gitignored)

> **Responsibility:** landing zone for machine-generated exports of the KB. Everything here is reproducible output — regenerate, don't edit. Contents are gitignored (see `.gitignore` in this folder); only this README and the `.gitignore` are committed.

| Path | Produced by | Purpose |
|------|-------------|---------|
| `okf/` | `../scripts/export-okf.py` | OKF bundle of the KB (CI job `export-okf` smoke-tests it) |

## Regenerate

```bash
python3 ./_meta/scripts/export-okf.py
```
