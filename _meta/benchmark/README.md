# `_meta/benchmark/` — Benchmark contract for the whole KB

> **Responsibility:** define *what* the KB is graded on. `kb-expectations.yml` is the data-driven contract that `../scripts/kb-benchmark.py` (invoked by `/kb-audit` and CI `kb:benchmark`) executes: the set of checks, per-tier weights, and verdict rules. No weights are hardcoded in the script.

| File | Purpose |
|------|---------|
| `kb-expectations.yml` | The contract: `suite_version` (SemVer), tiers (Critical/High/Medium/Low), checks with weights, verdict gates. ENGINE — released upstream, but teams may tune weights (bump `suite_version` when you do). |

## Versioning rules

- Change the check set / tiers → **MAJOR**; add a check / reword descriptions → **MINOR**; typo → **PATCH**.
- `suite_version` must equal `../versions/kb-version.yml#engine_version` — enforced by `/kb-review` (ENGINE-VERSION-SYNC).

## Philosophy (borrowed from ossf/scorecard, great-expectations)

- Each check scores 0..10 × tier weight → risk-weighted total; never trust the total alone, read the per-check lines.
- Critical checks can veto the verdict (gate) — they are not averaged away.
- N/A is first-class: a Critical check that is N/A because code was never scanned caps the verdict at UNVERIFIED.
