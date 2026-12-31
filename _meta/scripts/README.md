# `_meta/scripts/` — Deterministic KB tooling (ENGINE)

> **Responsibility:** every deterministic operation on the KB lives here — scan code, diff against the manifest, grade the KB, validate structure, export. Agents/skills orchestrate these scripts; they never re-implement the logic ad-hoc. Shared helpers live in the `kb_tools/` package at the repo root.

| Script | Purpose | Called by |
|--------|---------|-----------|
| `scan-code.py` | Scan the source repo per `../config/scan-config.yml` → JSON inventory in `../snapshots/` | `/kb-generate`, `agents/scan-and-update.sh`, CI `kb:drift` |
| `diff-manifest.py` | Diff the latest snapshot vs `../manifest.yml` → drift report | scan pipeline, CI `kb:drift` |
| `add-anchors.py` | Insert/refresh auto-managed `<!-- BEGIN/END: scan-* -->` blocks in docs | scan pipeline |
| `gen-knowledge.py` | Fill anchor blocks in service docs from a snapshot | scan pipeline |
| `gen-repo-skills.py` | Generate per-repo stack-tuned dev skills from `../config/scan-config.yml` + `../stack-profiles/` | `/kb-generate` Bước 5.9 |
| `kb-benchmark.py` | Panel A structural scorecard per `../benchmark/kb-expectations.yml` | `/kb-audit`, CI `kb:benchmark` |
| `kb-sync-status.py` | Compare `../state/kb-sync-state.yml` vs source-repo HEAD → "is the KB stale?" | `/kb-generate`, `/kb-audit` |
| `doctor.sh` | Check this machine can run the KB tooling: Python, packages, guard hooks really block, symlinks | first setup, or when a hook fails |
| `validate-manifest.sh` | Validate `../manifest.yml` against `../manifest.schema.json` + referential checks | every edit (CLAUDE.md §4), CI |
| `check-frontmatter.py` | Validate doc frontmatter conventions | CI, `/kb-review` |
| `export-okf.py` | Export the KB as an OKF bundle into `../exports/` | CI `export-okf`, on demand |

Run any script with `--help` for usage. All scripts resolve the KB root by walking up to the `CLAUDE.md` + `_meta/manifest.yml` sentinels (`kb_tools/roots.py`) — they work from any CWD.

`manifest-patch.py` — append/update/remove một mục trong `manifest.yml` mà không đọc cả file (`AUTOMATION.md` §5.4).

`manifest-query.py` — tìm/lấy đúng entry trong `manifest.yml`, không đọc cả file.

`audit-cache.py` — `/kb-audit` chỉ chấm lại doc đã đổi, doc có code trích dẫn đã đổi, hoặc khi rubric đổi.

`citations.py` — kiểm trích dẫn `file:line` bằng git (`check`) và liệt kê doc cần mở khi sync (`impact`).

`doc-read.py` — xem mục lục kèm số token (`outline`), lấy đúng một mục (`get`), tìm mục chứa từ khoá (`find`); không đọc cả doc.

`req-check.py` — kiểm REQ có trích đúng URD/PRD (`check`), so hai bản tài liệu và liệt kê REQ bị ảnh hưởng (`diff`).

`kb-task.py` — chạy trong repo source: `before` (KB biết gì), `after` (dòng KB vừa sai), `learn` (ghi bài học), `report` (điểm yếu cho tech lead).

`kb-dashboard.py` + `kb-dashboard.html` — trang tổng quan chỉ để xem; chạy lại để cập nhật (`--fetch` lấy commit mới của repo source trước). Không commit file kết quả.

`kb-update.py` — ghép cải tiến từ KB base vào KB đã clone: `check` (có gì mới), `apply` (áp trên nhánh riêng), `pin` (ghi mốc).

`doc-size.py` — cảnh báo doc quá lớn. `gen-knowledge.py --split-endpoints` chuyển bảng endpoint sang `services/generated/`.

`sync-gate.py` — báo khi code đổi mà doc tương ứng chưa đổi (bắt cả file mới). Luật: `_meta/config/sync-map.yml`. Dùng `--strict` để chặn trong CI.
