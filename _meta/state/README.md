# `_meta/state/` — Code ↔ KB sync checkpoint

> **Responsibility:** record how far `/kb-generate` got when generating/syncing docs from the team's source code — which pipeline phases completed, and which source-repo commit each service was last scanned at. This is what makes `/kb-generate` resumable and lets `../scripts/kb-sync-status.py` answer "did the code change since the last scan?".

| File | Purpose |
|------|---------|
| `kb-sync-state.yml` | Live checkpoint: `status`, `phases_done`, per-service `scanned_at_commit`. Written by `/kb-generate` after each phase; read by `kb-sync-status.py`. Committed (provenance + resume baseline). |
| `kb-sync-state.example.yml` | Fully-documented sample of every field. |
| `gen-runs.jsonl` | Append-only run-log của `/kb-generate` — mỗi dòng 1 lần chạy: `date`, `started_at`/`ended_at`, `duration_*`, `tokens`, `cost_usd`, `mode`, `audit_verdict`. Ghi bởi `gen-run-log.py start`/`end` (Bước S / Bước CP). Committed (lịch sử thời-gian/chi-phí gen). |
| `gen-run.current.json` | Bản ghi ĐANG MỞ giữa `start` và `end` (tạm). `end` đọc nó rồi xoá. Không commit. |

> **tokens & cost đến từ đâu:** hai số này chỉ có từ lệnh `/cost` của Claude Code (hoặc dashboard usage) — model không tự đo được token của chính phiên chạy. `gen-run-log.py end` nhận chúng qua `--tokens`/`--cost`; thiếu thì ghi `null` (không bịa).

## Conventions

- `scanned_at_commit` = git HEAD of the **source repo** when that service was scanned and locked in.
- `phases_done` ⊂ explore → wire-config → scan-pipeline → manifest-review → docs-features → taxonomy-fill → audit. A missing phase = resume from there.
- `status: in-progress` while a run is unfinished; `done` once it reached audit.

## Not to be confused with

`../versions/kb-version.yml` — which ENGINE version the team runs (TEAM ↔ UPSTREAM). Two files, two jobs, independent lifecycles.
