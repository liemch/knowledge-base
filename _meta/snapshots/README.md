# Code-scan snapshots

> Output of `_meta/scripts/scan-code.py`. Each snapshot is a JSON inventory of the codebase at one point in time.

## Files (created by the scanner)

| File | Written by | Purpose |
|------|------------|---------|
| `latest.json` | every scan | Current scan output — overwritten each run |
| `YYYY-MM-DD.json` | every scan | Dated archive — never overwritten, lets you diff across days |
| `drift.json` | `diff-manifest.py` | Differences between the latest scan and `_meta/manifest.yml` |
| `drift-report.md` | `diff-manifest.py` | Human-readable drift report |

Snapshots are checked into git so audit / CI workflows can diff them. They contain no secrets — just file paths, method signatures, route templates.

## How to regenerate

```bash
./_meta/scripts/scan-code.py --json -o _meta/snapshots/latest.json
./_meta/scripts/diff-manifest.py
```

For a full pipeline walkthrough, see [`../../.claude/skills/kb-scan/SKILL.md`](../../.claude/skills/kb-scan/SKILL.md).

## When to commit

- Manual run: only if you intend to advance the dated archive. Don't commit a transient `latest.json` that nobody else can reproduce.
- CI run: yes, always — the CI bot is the canonical scanner.
