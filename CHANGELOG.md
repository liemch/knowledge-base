# Changelog

> Change history for this knowledge base. Format: [Keep a Changelog](https://keepachangelog.com/en/1.1.0/).
> Versioning: SemVer when the manifest schema changes; date-based for content updates.

> **Commit rule:** Every PR that edits knowledge updates the `[Unreleased]` section here.
> On release, rename `[Unreleased]` to a version + date heading.

## [Unreleased]

### Added
- `/kb-dashboard`: lấy dữ liệu mới, tạo và mở trang tổng quan rồi tóm tắt; `kb-dashboard.py` có thêm `--fetch`.
- `kb-dashboard.py`: trang HTML tổng quan (phần hay sửa lỗi, tài liệu cần xem lại, REQ, tra cứu feature), ô hỏi quy tắc nghiệp vụ cho BA và nút chép yêu cầu cho AI. `kb-task.py report` nay đọc nhánh KB quét thay vì nhánh đang mở.
- `kb-task.py` tự thử lại khi editor hoặc agent khác đang giữ khoá git của repo source.
- `/kb-update` + `kb-update.py`: KB đã clone kéo được cải tiến từ base về, kể cả khi có `origin` riêng; `init-knowledge.sh` tự ghi nguồn vào `_meta/config/kb-base.yml`.
- `kb-task.py`: dev gõ yêu cầu trực tiếp thì agent tự tra KB trước khi code, và biết dòng KB nào sai sau khi code; `docs/lessons/` giữ bài học theo feature; `report` cho tech lead.
- `/kb-analyze-req` + `req-check.py`: tách URD/PRD thành REQ nháp có trích nguồn; BA sửa tài liệu thì biết REQ nào bị ảnh hưởng. `09-requirements/sources/` giữ tài liệu gốc.
- `docx-to-md.py`: đọc file Word khi máy không có pandoc. `doc-read.py` nhận cả heading kiểu Google Docs.
- `doc-read.py`: đọc đúng một mục của doc (`outline`, `get`, `find`) thay vì cả file.
- `doctor.sh`: kiểm tra máy đã đủ điều kiện chạy KB chưa (Python, thư viện, hook có chặn thật không, symlink).
- `citations.py` kiểm cả file cấu hình (`.yml`, `.json`); lệnh `stamp`; `services/README.md` tự điền bảng service; `sync-map` mẫu có file CI.
- `scan-config.yml`: `ref`/`scan_ref` (quét một git ref) và `extract:` (quyền, job, bảng, topic, route web theo cấu hình).
- `citations.py`, `sync-gate.py`, `audit-cache.py`, `manifest-query.py`, `doc-size.py`; `gen-knowledge.py --split-endpoints`.
- `manifest-patch.py`: sửa manifest từng mục, giữ comment.

### Changed
- Agent đọc theo mục thay vì cả doc; `CLAUDE.md` gọn hơn; `/kb-generate` và `/kb-upgrade` tách phần INIT, MIGRATE, tag-based ra file riêng.
- `/kb-audit` chỉ chấm lại doc đã đổi; sync chỉ mở doc bị ảnh hưởng.
- `diff-manifest.py`: route trùng giữa nhiều service được so theo service sở hữu.

### Fixed
- `kb-task.py`: nhận ra khoá git cả khi git báo lỗi mà không in lý do (git trên runner CI).
- Chạy được trên Windows: kết quả quét luôn dùng đường dẫn `/`, script luôn xuất UTF-8, `validate-manifest.sh` không còn báo thiếu file oan; `*.sh` luôn dùng LF.
- Controller khai nhiều `[Route]` giờ liệt kê đủ endpoint.
- Quyền nằm trong comment không còn bị quét.
- `init-knowledge.sh` không còn thoát im lặng.

## [1.5.0] — 2026-07-11 — kb-graph, composed-permission scanner, ENGINE_CHANGED re-scan, gen run-log, folder/kit refactors

### Added
- **Backfill unit test cho 3 thay đổi 1.5 chưa có test (chuẩn bị release).** (1) `tests/test_gen_run_log_units.py` (17 test) phủ `_meta/scripts/gen-run-log.py`: `start` mở đúng 1 bản ghi + `start` lần 2 bị từ chối (không đè), `end` chốt/append/xoá current, duration tính deterministic qua monkeypatch `_now`, tokens/cost **null khi không truyền** (không bịa), `end` không có bản ghi mở vẫn ghi tối thiểu, `_read_runs` bỏ qua dòng jsonl hỏng, `log --json` cắt đuôi. (2) 4 test memory-store trong `tests/test_block_write_outside_kb_hook.py` cho `is_agent_memory_target` — hiện thực hoá lời hứa "test xác nhận" ở entry hook memory bên dưới (trước đó CHANGELOG khẳng định có test nhưng chưa tồn tại): allow `~/.claude/projects/<slug>/memory/**`, block `~/.claude/projects/<slug>/notes.md` (không có segment `memory`) + `~/.claude/settings.json` (ngoài `projects/`); fake `HOME` neo dưới repo (tránh temp allow-list) + ngoài workspace subtree để verdict ALLOW chứng minh đúng nhánh memory chứ không phải carve-out agent-context. (3) `tests/test_init_knowledge_changelog.py` (3 test) phủ khối reset CHANGELOG của `scripts/init-knowledge.sh` — chạy script THẬT trên fixture git tối thiểu: reset drop engine-history còn đúng 1 heading `[Unreleased]` + marker + giữ preamble + đặt tên dự án; **idempotent** — lần chạy 2 (marker present) để CHANGELOG byte-identical, không xoá entry/`[1.5.0]` dự án thêm sau init; xử lý được cả shape CHANGELOG không có preamble (preamble rỗng, không crash). Tổng suite 399→423 pass, ruff + mypy clean.
- **Run-log cho `/kb-generate` — ghi lại mỗi lần gen: ngày, giờ bắt đầu/kết thúc, thời gian tốn, tokens, cost.** Người dùng muốn biết mỗi lần chạy `/kb-generate` bắt đầu/kết thúc lúc nào, tốn bao lâu và hết bao nhiêu token/tiền. Thêm script standalone `_meta/scripts/gen-run-log.py` (chỉ stdlib, không import `kb_tools` → an toàn khi tách khỏi cây script) với 3 lệnh: `start` (mở bản ghi ở Bước S: ngày + giờ bắt đầu + mode + HEAD của KB → `_meta/state/gen-run.current.json`), `end` (chốt cuối Bước CP: tự tính `duration` từ giờ start + nhận `--tokens`/`--cost`/`--verdict`, append 1 dòng JSON vào `_meta/state/gen-runs.jsonl` rồi xoá file current), `log` (in bảng các lần chạy gần nhất, có `--json`). **tokens & cost là TUỲ CHỌN** vì model không tự đo được token của chính phiên chạy — chỉ lấy từ lệnh `/cost` của Claude Code; thiếu thì ghi `null`, tuyệt đối không bịa. Wire vào `kb-generate/SKILL.md`: Bước S gọi `start` (cặp đối xứng), Bước CP gọi `end`; thêm dòng bảng "Bản đồ tài nguyên" + 1 Hard rule. Tài liệu hoá 2 file mới ở `_meta/state/README.md` (`gen-runs.jsonl` committed = lịch sử thời-gian/chi-phí; `gen-run.current.json` tạm, gitignored).
- **File-based knowledge graph `kb-graph` (không SQL, không daemon).** Lấy cảm hứng từ `codebase-memory-mcp` nhưng giữ triết lý KB "mọi thứ là file, git-versioned": package mới `kb_tools/graph/` chiếu 2 nguồn có cấu trúc sẵn của KB — `_meta/manifest.yml` (luôn) + scanner inventory JSON (`kb-scan --json`, tùy chọn) — thành graph phẳng `_meta/graph/{nodes,edges}.jsonl` + `graph.meta.yml` (provenance + freshness). Query nạp JSONL vào RAM trong 1 lần gọi CLI rồi thoát (in-memory, không index thường trú). Console-script `kb-graph` (Typer, đăng ký ở `pyproject.toml [project.scripts]` + package `kb_tools.graph`) với các lệnh: `build`, `stats`, `search`, `neighbors`, `trace` (BFS topology), `impact` (blast-radius theo file), `orphans` (khe hở traceability cho kb-auditor). Node: service/feature/bounded_context/requirement/endpoint/rpc/worker/webroute/permission/adr/runbook/event; edge: OWNED_BY/IMPLEMENTS/EXPOSES/DEFINES/SECURED_BY/CROSS_SERVICE_DEP/EXPOSES_GRPC/GRPC_CLIENT_OF/CALLS/AFFECTS/FOR. **Cầu nối traceability**: endpoint khai báo ở feature (manifest, `EXPOSES`) và endpoint quét từ code (scan, `DEFINES` + `file` + `SECURED_BY`) gộp vào cùng 1 node → chuỗi Requirement→Feature→Endpoint→file→Permission xuyên manifest↔code. Cross-service `CALLS` (client gRPC method → service expose method đó) gắn cờ `confidence: heuristic`. **Phạm vi cố ý**: topology graph — KHÔNG phải call-graph mức hàm (scanner không trích lời gọi hàm); `trace` đi theo kiến trúc, không theo "ai gọi hàm X". Graph là artifact DẪN XUẤT (gitignored như OKF bundle; nguồn sự thật vẫn là manifest+scan) — `_meta/graph/.gitignore` + README theo tiền lệ `_meta/exports/`. Freshness: query cảnh báo stderr khi `manifest_sha256` đổi so với lúc build. Test: `tests/test_graph_units.py` (13 test hermetic — projection, merge, heuristic CALLS, trace, impact, orphans, staleness, determinism byte-stable); cập nhật `tests/test_cli_smoke.py` (assert `[project.scripts]` + resolver callable theo đúng module đích). Đạt ruff + mypy (gate `kb_tools`). Không đụng source code, không sửa manifest. **Wire vào agent `agents/kb-explore.md`** (topology-first): thêm quy tắc vàng #5 + mục "Graph accelerator" kèm 2 sơ đồ mermaid (luồng dựng graph `manifest+scan → kb-graph build → _meta/graph/*.jsonl`; luồng agent quyết định `topology → kb-graph` / `mức hàm → grep`), bảng lệnh, mục "khi KHÔNG dùng", bổ sung Freshness Gate (cảnh báo STALE → `kb-graph build`), anti-patterns + hard rules; cập nhật 2 dòng bảng tool-map (kiến trúc/cross-service ưu tiên `kb-graph`, grep verify cạnh `~heuristic`). **Tài liệu người dùng** `README.md`: thêm mục §5.1 "Code intelligence graph — `kb-graph`" (ghi chú scope/mechanics/derived-artifact + 2 sơ đồ mermaid build & agent-decision + ví dụ "Who implements REQ-0001?" + bảng lệnh) và 2 dòng bảng scaffold (`_meta/graph/`, `kb_tools/graph/`).

### Fixed
- **`/kb-generate` re-scan lại khi ENGINE đổi — hết cảnh "sửa scanner nhưng docs không cập nhật".** Người dùng fix scanner rồi chạy lại `/kb-generate` nhưng docs y nguyên: orchestrator resume theo checkpoint, thấy `scan-pipeline` đã trong `phases_done` + source-commit không đổi → **SKIP scan**, nên bản vá engine không bao giờ tới docs (snapshot cũ → anchor cũ). Gốc rễ: checkpoint chỉ theo *phase* + *source-commit*, **mù với phiên bản engine**. Vá ở `kb-sync-status.py`: thêm helper thuần `engine_changed()` + verdict mới **`ENGINE_CHANGED`** (ưu tiên ngay sau `RESUME_NEEDED`, trước `CODE_AHEAD`) — so `_meta/versions/kb-version.yml#engine_version` hiện tại với `kb-sync-state.yml#scan_engine_version` (engine lúc scan cuối); khác (kể cả absent ở checkpoint cũ) + đã có snapshot → buộc SYNC re-scan (vô hiệu `scan-pipeline`), không skip vì "source chưa đổi". Chỉ fire khi biết engine hiện tại (thiếu `kb-version.yml` → không báo động giả). Wire: checkpoint template + `_meta/state/kb-sync-state.example.yml` thêm field `scan_engine_version`; skill `kb-generate/SKILL.md` thêm dòng bảng verdict→mode `ENGINE_CHANGED` + Bước CP ghi `scan_engine_version` = engine_version hiện tại khi chốt `scan-pipeline`; `render()` in cảnh báo engine. Test `test_kb_sync_status_units.py` (6 test cho `engine_changed`: fire khi khác/absent, không fire khi khớp/không-snapshot/engine-unknown, normalise whitespace) + verify end-to-end `compute()` ra `ENGINE_CHANGED`. Không đụng source code. ruff + mypy clean.
- **Scanner C# giờ bắt được permission khai báo bằng hằng ghép chuỗi (idiom ABP + mọi dự án composed-const) — trước đây emit 0 key, chỉ lọt literal.** Người dùng phát hiện `services/*.md` §scan-permissions của một dự án ABP thật chỉ liệt kê **1 key** (`Crm.FileManagement`) dù source có hàng chục — trong khi feature doc (viết tay) và code lại có đủ (`Opportunity.ViewByProductDepartment`, ADR-001…), gây drift service↔feature↔code. Gốc rễ: `PERMISSION_DECL_RE_DEFAULT` chỉ match **literal dotted-string** `"Abc.Def"`, nhưng ABP khai báo permission bằng **hằng ghép** `public const string View = Default + ".View"` (với `Default = GroupName + ".Opportunity"`), nên **không literal đầy đủ nào tồn tại** → miss sạch; `Crm.FileManagement` lọt vì tình cờ là literal đầy đủ ở file khác. Vá bằng resolver **framework-neutral** `resolve_permission_constants()` (trong `kb_tools/scanners/regex_scanners.py`, dùng chung cả 2 path AST `csharp_ast.py` + regex fallback): duyệt `const string NAME = <rhs>;` theo thứ tự nguồn, resolve chuỗi `+` gồm literal + hằng đã thấy, rồi chỉ emit **leaf** = tên không bị hằng khác tham chiếu làm base (tự loại `GroupName`/`Default` **không cần hard-code ABP hay magic dot-count** → đúng cho mọi độ sâu lồng nhau + mọi hình dạng group-name) và có **permission-shape** (segment chữ ngăn bởi dấu chấm → loại URL/path/version). Comment-aware (bỏ block comment + khai báo `//`-disabled). **An toàn cho dự án non-ABP:** thuần additive (không thay literal regex), chạy trong gate file-permission sẵn có, dự án dùng literal → output y hệt (resolver ra cùng value → dedup), dự án không có file permission → không đụng. Verify trên file thật: 0→**45 key** (gồm `ViewByProductDepartment`; loại đúng `Opportunity.SelfAssign` đang bị comment; giữ `SalesLead.SelfAssign`). Test: `TestComposedPermissionConstants` (7 test — ABP composed, loại root, bỏ comment, leaf 1-dot non-ABP, literal-only bất biến, loại URL/path/version, integration qua `scan_dotnet`); cập nhật docstring `csharp_ast.py`. Toàn bộ 400 test pass, ruff + mypy clean. Không đụng source code dự án.
- **Reset `CHANGELOG.md` khi scaffold KB dự án — hết trộn lịch sử phát triển ENGINE với changelog dự án.** Người dùng báo: sau `/kb-generate`, changelog phát triển engine (kb_tools/pipeline/version 1.x — log của upstream) KHÔNG bị xoá, mà các entry tài liệu dự án lại được append LÊN TRÊN → hai log trộn vĩnh viễn, nhầm lẫn "đây là thay đổi của engine hay của dự án". Gốc rễ: `scripts/init-knowledge.sh` đã reset `_meta/versions/kb-version.yml` (bỏ history upstream) nhưng BỎ SÓT `CHANGELOG.md` (clone verbatim → mang nguyên 9 heading version engine), và `CHANGELOG.md` KHÔNG được phân loại trong bản đồ ranh giới ENGINE/DATA của `/kb-upgrade`. Vá 3 điểm: (1) `init-knowledge.sh` thêm khối reset `CHANGELOG.md` (ngay sau khối reset `kb-version.yml`) — giữ preamble (phần trước heading `## [` đầu tiên), bỏ history engine, mở `[Unreleased]` sạch với 1 entry init; **marker-gated** (`<!-- project-changelog: … -->`) → idempotent, không bao giờ xoá entry dự án đã có; (2) `/kb-generate` Bước 2 thêm mục 5 RESET CHANGELOG (chỉ INIT, cùng marker-gate) làm **lưới an toàn** cho luồng bỏ qua initializer (vd migrate) + assert `grep -c '^## \[' = 1`; (3) `.claude/skills/kb-upgrade/reference.md` phân loại `CHANGELOG.md` là **DATA** — `/kb-upgrade` chỉ append 1 dòng `[Unreleased]`, TUYỆT ĐỐI không đè bằng CHANGELOG engine của upstream. Engine history KHÔNG mất: `/kb-upgrade` vốn đọc nó từ `origin/main` (git), không từ file local. Benchmark `changelog-currency` vẫn xanh (chỉ đòi `## [Unreleased]` tồn tại + được đụng trong diff).
- **`block-write-outside-kb.sh` cho phép ghi vào agent memory store (trước đây chặn oan).** Hook gác ranh giới KB (CLAUDE.md §6) chặn MỌI `Write`/`Edit` ngoài KB root, vô tình chặn luôn thư mục memory bền của agent tại `~/.claude/projects/<slug>/memory/` — vốn là state của Claude Code (index `MEMORY.md` + các file fact), KHÔNG phải source code hay doc KB, nên đáng ra phải được allow. Thêm allow-list `is_agent_memory_target()` (early-exit cạnh nhánh temp/scratchpad): chỉ nới cho path có segment `memory` NẰM DƯỚI `~/.claude/projects/` — bounded chặt để không mở toang cả `~/.claude/` (test xác nhận `~/.claude/projects/foo/notes.md` không có `memory` và `~/.claude/settings.json` vẫn bị chặn). Cập nhật khối comment "ALWAYS ALLOW" ở header. Source repo anh em + file ngoài workspace vẫn bị chặn như cũ.
- **`diff-manifest.py` chạy standalone không còn crash khi thiếu `kb_tools/` (vá 3 test benchmark đỏ).** Commit "kb_root migration" thêm `from kb_tools.roots import kb_root` cứng vào đầu `diff-manifest.py`, nhưng chính khối comment ngay trên lại tuyên bố mục tiêu là "run standalone (CI lightweight jobs don't pip install -e .)". Khi `tests/test_benchmark_integration.py` copy script này vào một fixture KB cô lập (chỉ mang 2 script shell-out, KHÔNG có package `kb_tools/`), `import kb_tools` ném `ModuleNotFoundError` → subprocess exit≠0 → benchmark check `manifest-code-drift` trả N/A (`na_noscan`) → verdict trần UNVERIFIED. Cascade làm hỏng 3 test: `test_build_report_returns_pass_verdict` (mong PASS, ra UNVERIFIED), `test_manifest_code_drift_not_na_and_matches` (mong không-N/A), `test_insufficient_sample_flips_to_indicative_only` (UNVERIFIED đè INDICATIVE_ONLY). Vá: bọc import trong `try/except ModuleNotFoundError` với fallback `kb_root` inline sao chép đúng walk-sentinel của `kb_tools/roots.py` (CLAUDE.md + `_meta/manifest.yml`, backstop `parents[2]`) → script tự resolve KB root từ `__file__` thay vì làm chết caller. Repo thật vẫn import `kb_tools` như cũ (không đụng đường chính). 385/385 test pass, ruff clean.
- **Wire scan JSON vào luồng build của `kb-graph` (endpoint→file mức code giờ mới thật sự chạy).** Trước đây graph im lặng KHÔNG bao giờ nhặt được code surface: `build.py` tìm scan ở `_meta/state/scan.json`/`_meta/snapshots/scan.json`, còn pipeline `agents/scan-and-update.sh` lại ghi ra `_meta/snapshots/latest.json` → lệch path, nên `impact --files` và tra cứu endpoint→handler không có `file` để trỏ. Vá 3 điểm: (1) `DEFAULT_SCAN_CANDIDATES` thêm `_meta/snapshots/latest.json` làm ứng viên ĐẦU TIÊN (giữ 2 path cũ để back-compat) → `kb-graph build` trần tự resolve scan pipeline vừa ghi; (2) thêm **Step 7/7** vào `scan-and-update.sh` chạy `python3 -m kb_tools.graph.cli build --scan _meta/snapshots/latest.json` (non-fatal — graph là accelerator dẫn xuất, exit code vẫn do Step 6 validate-manifest quyết); (3) đồng bộ path trong doc (`agents/kb-explore.md`, `README.md`, `_meta/graph/README.md` mermaid + `cli.py` help). Schema đã khớp sẵn (`_project_scan` đọc đúng `endpoints[].file/handler/permission`, `rpc_methods[].direction/file`, `workers[].name/file`, `web_routes[].path/file` mà `kb_tools/inventory.py` emit) nên không đụng scanner. Verify end-to-end: có scan → endpoint mang `file` + edge `DEFINES`/`SECURED_BY`; không scan → về manifest-only (byte-stable). Test mới `test_scan_auto_resolves_from_pipeline_snapshot` (14 test graph pass). Không đụng source code, không sửa manifest.
- **Chống leak seed "ticket" + siết nhãn seed nhất quán.** Người dùng lo doc seed demo (`services/ticket.md`, `docs/features/ticket-comment.md`, `REQ-0001`, `BR-001`, hàng traceability) leak vào KB dự án thật. Xác nhận seed là fixture cố ý (ví dụ 10/10 cho benchmark + smoke-test pipeline) nên GIỮ, nhưng vá 2 lỗ hổng purge thật: (1) `/kb-generate` Bước 2 chỉ dọn `manifest` mà KHÔNG xoá doc seed mồ côi → thêm bước 4 PURGE doc-seed + assert (mirror `/kb-upgrade` M2.0), chống leak ở luồng INIT; (2) assert net của `/kb-upgrade` M2.0 `grep -rl 'author: *seed-data' . --include='*.md' | grep -v _templates` **false-positive** trên chính `.claude/skills/kb-{generate,upgrade}/SKILL.md` (chứa chuỗi ví dụ `author: seed-data`, không nằm trong `_templates`) và **bỏ sót** `services/ticket.md` + `ticket-comment.md` (không có `author: seed-data` ở header) → đổi sang `grep -rilE 'seed-data|sprint: *seed' services docs/features 09-requirements` (scope đúng thư mục DATA, bắt đủ cả 4 file md seed). Thêm nhãn greppable `<!-- seed-data: purge khi onboard … -->` đầu `services/ticket.md` + `docs/features/ticket-comment.md` (2 file trước đây chỉ đánh dấu bằng prose "(seed)", không có token thống nhất). Không genericize/di dời seed — giữ nguyên ví dụ benchmark.

### Removed
- **Xoá folder `prompts/`** (`PROMPT-onboard-kb.md`, `PROMPT-upgrade-kb.md`, `README.md`) — redundant với 2 skill đã cover đủ chức năng. 2 prompt chỉ là launcher mỏng trỏ vào `.claude/skills/kb-generate` / `kb-upgrade` (không chứa logic pipeline) + lặp lại "gotchas"/bảng lệnh vốn đã có ở GUIDEBOOK/README → gánh nặng drift. Lý do tồn tại cũ ("workspace chưa có `.claude/` kit") không đúng thực tế: cả luồng onboard lẫn migrate đều mở Claude bên trong KB đã kèm kit → gõ thẳng `/kb-generate` / `/kb-upgrade` (hoặc mô tả tự nhiên, skill auto-trigger). Cập nhật reference: `README.md` (§quick-start, §0, mermaid §8 + ví dụ lệnh §8.1/§8.2), `GUIDEBOOK.md` (entrypoint §0, bảng file structure, lifecycle GĐ4, bảng "tôi nên gõ gì" §12 — bỏ luôn 1 dòng trùng). Entry lịch sử trong CHANGELOG giữ nguyên.

### Changed
- **Tái cấu trúc `_sync/` theo kênh + chiều đồng bộ (`_sync/<channel>/<direction>/`) — tiếp nối đợt `_meta/`.** Trước đây phần outbound nằm rời ở root `_sync/` (RUNBOOK.md, drive-sync.yml + schema, `scripts/`, `state/`) còn inbound có folder riêng (bất đối xứng), và đọc cây folder không biết sync với hệ nào. Nay gom thành `_sync/drive/{outbound,inbound}/` — tên kênh (Drive) nằm ngay trong path, mỗi chiều tự chứa README/RUNBOOK/config/scripts/state, thêm kênh mới (Confluence/Jira…) chỉ việc thêm `_sync/<channel>/`. KHÔNG đặt tên folder theo transport (`mcp/`) — MCP gdrive chỉ là cách gọi Drive, được ghi rõ ở đầu `_sync/drive/README.md`; khai báo MCP server thật nằm ở `.mcp.json` + hook `.claude/hooks/block-drive-out-of-scope.sh`. `_sync/README.md` mới = overview module (layout kênh + quy tắc thêm kênh); `_sync/drive/README.md` = overview kênh Drive, giữ **Drive scope guard canonical** (§7 cũ → §3, các skill trỏ theo); `sync-state-base.schema.json` GIỮ ở root `_sync/` vì là envelope channel-agnostic. Sửa path resolution 6 script (`parents[]` +1 cấp, `SYNC_DIR`/`INBOUND_DIR`; sửa luôn lỗi tiềm ẩn `validate-inbound-config.sh` còn trỏ `_sync/drive-sync.yml` cũ dạng path-component) + cập nhật tham chiếu ở `.claude/settings.json` (allowlist Bash), skills `kb-sync-drive`/`kb-sync-knowledge`/`kb-upgrade`, `agents/kb-init.md`, `AGENTS.md`, `AUTOMATION.md`, `GUIDEBOOK.md`, `README.md`, `09-requirements/`, `.claude/README.md`, tests (`test_cli_argv_guards`, `test_sync_validators_fail_closed`). Gitignore thêm `_sync/drive/outbound/state/prepared-uploads.json` (artifact transient của `prepare-uploads.py`). Không đổi hành vi script — chỉ đổi vị trí.

### Added
- **README nhiệm vụ cho 6 folder root còn thiếu** (chuẩn "mỗi folder có README" sau `_meta/`/`scripts/`): `agents/` (walkthrough subagent — canonical, `.claude/agents` symlink tới đây), `docs/` (2 nhiệm vụ: rubric Panel B + checklist Pass G [ENGINE] vs `features/` doc theo feature [DATA]), `playbooks/` (recipe "How do I add X?"), `prompts/` (prompt copy-paste cho workspace khác), `tests/` (bảng nhóm test ↔ engine được bảo vệ), `workdocs/` (lifecycle scratchpad theo AUTOMATION.md §3.6).

### Changed
- **Tái cấu trúc `_meta/` theo nhiệm vụ (one folder per responsibility).** 7 file YAML rời ở root `_meta/` gom vào 4 folder mới, mỗi folder có README nêu vai trò: `versions/` (kb-version.yml + example — pin engine version, `/kb-upgrade`), `benchmark/` (kb-expectations.yml — hợp đồng chấm điểm, `/kb-audit`), `state/` (kb-sync-state.yml + example — checkpoint `/kb-generate`), `config/` (scan-config.yml + example — cấu hình scanner). `manifest.yml` + `manifest.schema.json` GIỮ ở root `_meta/` vì manifest là sentinel nhận diện KB root (`kb_tools/roots.py`, hook `block-write-outside-kb.sh`). Thêm `_meta/README.md` (bản đồ tổng) + README cho `scripts/`, `stack-profiles/`, `exports/` (kèm `!README.md` vào `exports/.gitignore`). Cập nhật toàn bộ tham chiếu path (60+ file: CLAUDE.md, GUIDEBOOK, AUTOMATION, AGENTS, skills, agents, hooks, `.gitlab-ci.yml`, `kb_tools/scan.py`, `_meta/scripts/*`, `check-cross-file-sync.py`, tests). Không đổi hành vi script — chỉ đổi vị trí file config/data.
- **Clean-code (không đổi hành vi/output).** Dọn 4 điểm sau khi kiểm impact graph: xoá constant chết `CHANGELOG` trong `_meta/scripts/kb-benchmark.py` (+ dòng monkeypatch tương ứng ở `tests/test_benchmark_integration.py`); xoá dead branch `if False` và gộp 2 lần gọi `_pkg_manager()` thừa trong `_meta/scripts/gen-repo-skills.py`; rút helper `_match_brace()` cho logic brace-matching bị lặp 2 lần trong `kb_tools/scanners/regex_scanners.py` (giữ nguyên cap 8000 của vòng ngoài); rút helper `_ensure_anchor_blocks()` gom lõi lặp giữa `ensure_anchors`/`ensure_catalog_anchors` trong `_meta/scripts/add-anchors.py` (giữ 2 hàm public làm wrapper, marker BEGIN/END + section format byte-for-byte theo invariant với `gen-knowledge.py`).

### Added
- **`scripts/README.md` — folder tự mô tả.** Nêu vai trò của `scripts/` (bootstrap một-lần cho người, `init-knowledge.sh`) và lý do tách khỏi `_meta/scripts/` (khác lifecycle/audience/permission boundary — `_meta/scripts/*` được auto-allow cho agent, script ghi đè toàn repo thì không). Hoàn thiện chuẩn "mỗi folder có README nhiệm vụ" sau đợt tái cấu trúc `_meta/`.
- **Wire OKF export vào pipeline.** `_meta/scripts/export-okf.py` (adapter một chiều KB→Open Knowledge Format v0.1) trước không có CI/test/skill nào dùng; nay thêm test contract `tests/test_export_okf.py` (mọi concept emit ra có `type` — cùng contract với `check-frontmatter`; đủ index.md/log.md; rerun sạch) + CI job blocking `okf:export` (stage quick-audit, chạy standalone trên KB thật) + ghi consumer/wiring trong `GUIDEBOOK.md`. Không đổi hành vi script.

### Fixed
- **`.claude/README.md` hook layout drift.** README chỉ liệt kê 3 hook nhưng `.claude/hooks/` có 6; bổ sung `block-drive-out-of-scope.sh` (PreToolUse/mcp Drive, fail-CLOSED), `inject-kb-routing.sh` (SessionStart) và `inject-kb-nudge.sh` (UserPromptSubmit) vào cây layout + mục mô tả §5/§6/§7, kèm ghi chú 2 hook inject được wire ở workspace root chứ không ở `settings.json` của KB. Không đổi hook/settings — chỉ đồng bộ doc với thực tế (invariant `claude-hooks↔claude-readme`).

### Changed
- **`scripts/init-knowledge.sh` → khởi tạo IN-PLACE (bỏ `cp -R`/`--target`).** Luồng tạo KB mới nay là: `git clone` repo (clone đã mang trọn engine) → chạy `init-knowledge.sh` cá nhân hoá **tại chỗ** (thay placeholder qua `git ls-files` — tự bỏ `.git`/`.venv`/cache; tự loại chính script vì nó chứa các key `{{…}}`; seed `CLAUDE.local.md`; reset `_meta/versions/kb-version.yml`) → `/kb-generate` → `/kb-audit`. Mô hình copy-subset cũ đã stale (INCLUDE thiếu `kb_tools/`/CI/`docs/`/10-14 ⇒ KB tạo ra không chạy được engine) và trùng việc `git clone` đã làm tốt hơn. Đồng bộ `README.md` §1 (quick-start), `agents/kb-init.md` (§1-§7: bỏ `--target`, thêm con trỏ `/kb-generate`), `GUIDEBOOK.md`, `.claude/README.md` (symlink tương đối sống sót `git clone` thay vì `cp -R`), `.claude/skills/kb-upgrade/reference.md`.
- **Kit naming convention → `kb-` prefix.** Renamed every engine claude-kit skill and subagent to a
  consistent `kb-` convention (dropping the now-redundant `knowledge` where doing so left an
  unambiguous name). Skills: `which-service→kb-which-service`, `sync-drive→kb-sync-drive`,
  `sync-knowledge→kb-sync-knowledge`, `commit→kb-commit`, `implement-from-req→kb-implement-from-req`,
  `knowledge-review→kb-review`, `generate-knowledge→kb-generate`, `feature-task→kb-feature-task`
  (`kb-audit`/`kb-upgrade` already conformed). Subagents: `codebase-explore→kb-explore`,
  `scan-to-knowledge→kb-scan`, `knowledge-navigator→kb-navigator`, `knowledge-auditor→kb-auditor`,
  `init-knowledge→kb-init`, `adr-author→kb-adr-author`, `runbook-author→kb-runbook-author`,
  `traceability-auditor→kb-traceability-auditor` (`kb-benchmark-judge` already conformed). Moved the
  skill dirs + `agents/*.md` files (recreating the `.claude/agents/*` relative symlinks), updated every
  cross-reference (skills `README.md`, `CLAUDE.md` §5 router, `GUIDEBOOK.md`, dispatch mentions, hooks,
  the CI enforcer path) and the `RUBRIC_GUARDED_AGENTS` guard in `check-cross-file-sync.py`. The
  packaging script `scripts/init-knowledge.sh` is **not** the `kb-init` agent and is unchanged.

## [1.4.0] — 2026-06-27 — Agent-context KB-first hooks, manifest feature edges, KIT-XREF gate, nested-kit dedup

### Fixed
- Seed feature-doc convention split: the `ticket.comment` seed embedded its feature prose as a §11
  anchor inside `services/ticket.md` **and** shipped an orphan `docs/features/ticket-comment.md` the
  manifest never referenced — contradicting the de-facto convention (generator + GUIDEBOOK + real
  deployments) that feature prose lives in `docs/features/<slug>.md`. Standardized on that single home:
  repointed `_meta/manifest.yml#features` `ticket.comment.knowledge_anchors` to
  `docs/features/ticket-comment.md` (which now carries the in-file `feature-ticket-comment` anchor),
  removed the embedded §11 section from `services/ticket.md` (service docs carry only `scan-*` output),
  rewrote `AUTOMATION.md` §2.2–2.3 to teach creating `docs/features/<slug>.md` instead of inserting
  into `services/{owner}.md`, and deleted the conflicting `_templates/feature.md.template` (superseded
  by `feature-doc-e2e.md.template`), updating `_templates/README.md` accordingly.
- `generate-knowledge` `mk_settings` carried an illustrative `.claude/hooks/x.sh` in a comment that
  matched the `check-cross-file-sync.py` **KIT-XREF-INTEGRITY** reference pattern (`.claude/hooks/<name>.sh`),
  so the gate tried to resolve a file that does not exist and failed CI. Reworded to the angle-bracket
  placeholder `hooks/<name>.sh`, which the lowercase-only regex does not match.
- `generate-knowledge` `mk_settings` registered scaffolded hooks with a **relative** command path
  (`.claude/hooks/<x>.sh`), which fails with `No such file or directory` whenever Claude Code runs a
  hook from a cwd other than the project root (hit at a generated workspace root). Hooks now use the
  absolute `$CLAUDE_PROJECT_DIR/.claude/hooks/<x>.sh` form — the same convention the engine's own kit
  uses. Affects `block-git-at-root.sh`, `block-secret-read.sh`, and the new `inject-kb-routing.sh`.

### Added
- `generate-knowledge` (Bước 5.8) now wires **two role-split KB-first hooks** into the agent-context
  it scaffolds for the workspace root and every code repo, so agents read the curated knowledge
  instead of defaulting to source search:
  - **`inject-kb-routing.sh` (SessionStart)** — rich one-time orientation: auto-discovers the
    sibling/child KB (a dir with both `_meta/manifest.yml` and `CLAUDE.md`) and injects the KB-first
    rule + a service→doc map read from the manifest.
  - **`inject-kb-nudge.sh` (UserPromptSubmit)** — a terse per-prompt reminder ("consult the KB
    first; don't grep what it documents") fired at the exact moment the jump-to-search reflex
    triggers. Deliberately minimal (no yq, low timeout) since it runs every turn.

  `mk_settings` registers both (`SessionStart` + `UserPromptSubmit`); the generated workspace
  `CLAUDE.md` *Routing rule* was hardened to an imperative; the idempotency precheck flags `.claude/`
  scaffolded before this change (missing the hooks, sentinel = `inject-kb-nudge`) as drift so a
  `/generate-knowledge` re-run re-wires it. Existing KBs adopt it via `/kb-upgrade` or a re-run of
  Bước 5.8.
- Manifest schema (`_meta/manifest.schema.json`) gained two **declarative feature edges** the
  scanner cannot derive from code: `api_version` (string `^v\d+$`, e.g. `v1` — groups a feature's
  endpoints by API version in `12-api-catalog.md` and flags backward-compat scope on change) and
  `cross_service_dependencies` (list of service ids the feature also touches beyond `owner_service`
  — the cross-service impact edge for "if I change service X, which features break?"). Both are
  optional, user-reviewed like every feature entry, and never written by the scanner. Documented in
  `engine-knowledge/08-content-model.md`; locked by `tests/test_manifest_schema.py`; the seed
  `ticket.comment` feature now carries `api_version: v1` + `cross_service_dependencies: []` to
  exercise the new fields end-to-end. `validate-manifest.sh` gained a referential-integrity check
  (section 3b): a `cross_service_dependencies` id that names no declared `services[].id` is an error.
- `check-cross-file-sync.py` (the `/knowledge-review` Step 2c gate) gained a 7th invariant
  **KIT-XREF-INTEGRITY**: every reference to a kit *file* (`agents/<x>.md`,
  `.claude/skills/<x>/SKILL.md`, `.claude/hooks/<x>.sh`) from another kit file must resolve to an
  existing file — catching the "renamed/deleted/moved an agent|skill|hook but left a dangling
  reference" drift class that previously slipped past every gate (this is how the consolidation's
  stale references went unnoticed until a manual review). Scoped to the closed, committed
  agent/skill/hook vocabulary so it never touches runtime/instance paths → zero false-positive.
  File-level only by design: a renamed *section* (e.g. a prose "Pass F" citation) has no path to
  resolve and stays a manual-review concern — a generic heading matcher would break the script's
  zero-false-positive guarantee.

### Changed
- Nested KB-authoring kit (`.claude/` + `agents/`) — de-duplicated three overlapping responsibilities
  so each lives in a single source (no behavior change to any flow):
  (1) **Audit:** `agents/knowledge-auditor.md` no longer re-implements structural doc-rot checks by
  hand-`grep`; its old Pass A–E now **consume** the deterministic Panel A scorecard
  (`_meta/scripts/kb-benchmark.py`, declared in `_meta/benchmark/kb-expectations.yml`) + `validate-manifest.sh`
  and add triage/prioritization/fix-proposals, and its content pass (old Pass F) now defers the
  scoring *procedure* to `agents/kb-benchmark-judge.md` §1 + the `docs/benchmark.md` rubric instead of
  restating it. (2) **Scan pipeline:** `/generate-knowledge` Bước 3 no longer copies the 6-command
  pipeline block — `agents/scan-to-knowledge.md` §2–5 is now the single-source pipeline reference the
  skill points to. (3) **Dev-flow:** `/implement-from-req` is now a thin wrapper that keeps its unique
  REQ-status gate + traceability-matrix/REQ-status steps and **delegates** the explore→implement→
  doc-sync→PR-gate core to `/feature-task` (the one dev-flow implementation), rather than duplicating
  Phases 2–5. Cross-references made bidirectional; `check-cross-file-sync.py` still passes.
- Skill frontmatter `name:` fields normalized to match their directory slug (lowercase-hyphen),
  clearing the Claude Code skill-name validation warnings: `commit`, `implement-from-req`,
  `kb-audit`, `knowledge-review`, `which-service`, `sync-drive`, `sync-knowledge` (the others
  already matched). Command names were always the directory name, so this is display-label only —
  no trigger/invocation change. `.claude/skills/README.md` updated to state `name:` must equal the
  folder slug.
- Drive-sync state schemas de-duplicated. The envelope shared by the outbound
  (`_sync/state/sync-state.schema.json`) and inbound (`_sync/inbound/state/inbound-state.schema.json`)
  state files — `_schema_version`, `last_full_sync_at/status`, the per-file
  `last_synced_at`/`last_sync_status`/`last_sync_error` fields, and the folder-id map — is now
  single-sourced in a new `_sync/sync-state-base.schema.json` that both concrete schemas pull in via
  `allOf` + `$ref` (by `$id`), so they can no longer drift. Both `sync-drive`/`sync-knowledge`
  SKILL.md now point at the schema file as the authoritative state shape (the inline JSON block is
  illustrative), and both `_sync` README tables list the base. Fixed a latent bug surfaced by the
  refactor: the outbound schema declared `folders.*.drive_folder_id` as a non-nullable `string` while
  the real state file stores `null` until the folder is created — now nullable via the shared
  `folderRef`. Both committed state files validate against the refactored schemas. Note: the shared
  `fileSyncCommon.last_sync_status` enum is the union `[success, failed, skipped, conflict]`, so the
  outbound schema now also tolerates `conflict` (a status outbound never emits — a harmless widening,
  inbound unchanged). `_sync/README.md` documents that a validator must be given the base schema to
  resolve the `$ref`.
- Drive scope guard single-sourced. The near-verbatim "Ràng buộc tuyệt đối" block (ALLOWED_ROOT, no
  `list_recent_files`, no `search_files` without `parentId`, announce-before-call) was duplicated in
  both `sync-drive` and `sync-knowledge`; it now lives once in `_sync/README.md §7`, and both skills
  point there keeping only their direction-specific subfolder. Both now name the enforcing hook
  `.claude/hooks/block-drive-out-of-scope.sh` (fail-closed) — previously the prose read as advisory.
- Post-consolidation review fixes (found by fresh-context QA agents, no behavior change): broke a
  circular reference where `knowledge-auditor` §3 deferred the content-scoring procedure to
  `kb-benchmark-judge` §1 while the judge still cited the deleted `knowledge-auditor` "Pass F" as its
  source — the judge §1 is now the self-contained owner. Fixed stale section labels left by the
  `knowledge-auditor` rename: `kb-audit/SKILL.md` and two `_meta/benchmark/kb-expectations.yml` check
  descriptions cited the removed "Pass F"/"Pass B"/"Pass D". Restored the explicit "required context
  reads" list (`03-conventions.md`, service §10 pitfalls, `playbooks/add-feature.md`, business-rules,
  diagrams) into `/implement-from-req`'s `/feature-task` hand-off, and hardened the CHANGELOG step to
  edit-in-place (no duplicate `[Unreleased]` line per REQ).

### Removed
- GitHub/non-GitLab CI cleanup — the toolchain is now GitLab-only (company uses Claude Code + GitLab).
  Deleted the dead `.github/` directory (`PULL_REQUEST_TEMPLATE.md` + `ISSUE_TEMPLATE/` — never had
  functional CI; the real gate is `.gitlab-ci.yml`). Removed the `gh pr create` fallback from the
  `sync-knowledge` skill and the `.github/PULL_REQUEST_TEMPLATE.md` reference from `implement-from-req`,
  and converted PR→MR terminology there. Trimmed "GitHub Actions / Jenkins" CI placeholders in
  `02-tech-stack.md` / `08-deployment-cicd.md` and dropped `.github/` from the `kb-upgrade` ENGINE
  boundary map (`SKILL.md` + `reference.md`), `GUIDEBOOK.md`, `docs/completeness-checklist.md`,
  the `_generic` / `verify` repo-skill templates, and the Mermaid-renderer notes. No output-contract,
  golden-fixture, scanner-behavior, or version change. Kept: the external ADR-examples link, the `gfm`
  pandoc output format, and historical CHANGELOG entries.
- Dead-code cleanup (behavior-frozen, no output change). Removed two provably-unused symbols
  flagged by a dead-code audit: (1) the unused module constant `_PRIMARY_ARTIFACT_KEYS` in
  `kb_tools/scan.py` (a 6-tuple that was never read — `_is_empty_inventory()` hardcodes the same
  six artifact fields inline; its explanatory comment was folded into that function's docstring),
  and (2) the orphan function `check_manifest_validity()` in `_meta/scripts/kb-benchmark.py`
  (never called — `build_report()` inlines the equivalent manifest-validity scoring off the single
  shared `validate-manifest.sh` run). Both verified to have zero references before removal. No
  output-contract, golden-fixture, scanner-behavior, or version change; benchmark
  `--determinism-check` remains byte-identical.

## [1.3.1] — 2026-06-27 — diff-manifest explicit-null guard

> Engine PATCH release. Bug fix only — no output-contract, golden-fixture, or scanner-behavior
> change. Hardens `diff-manifest` against explicit-null YAML fields.

### Fixed
- `_meta/scripts/diff-manifest.py`: the five per-item list extractor loops (`manifest_endpoints`, `manifest_permissions`, `scan_endpoints`, `scan_permissions`, `scan_grpc` rpc side) used `d.get("key", [])`, which returns `None` — not the default — when a YAML author writes an explicit null (`endpoints: ~` / `endpoints: null`), causing `TypeError: 'NoneType' object is not iterable`. Guarded each with `(d.get("key") or [])`, matching the style already used by the sibling `grpc_methods_exposed`/`grpc_clients`/`notes`/`empty_services` loops. Explicit-null fields now behave identically to missing/empty fields; no output change for inputs that previously worked. Regression coverage added in `tests/test_diff_manifest_units.py` (5 explicit-null cases). No output-contract, golden-fixture, or version change.

## [1.3.0] — 2026-06-25 — Per-repo dev-kit generation, parallel onboarding, CLI smoke coverage

> Engine MINOR release. Adds backward-compatible functionality — per-repo, stack-tuned dev
> kits generated at onboarding (`_meta/scripts/gen-repo-skills.py` + `_meta/stack-profiles/`,
> path-scoped `.claude/rules/` bound to each repo's real layout, plus a `--drift` guard and a
> coding-agent refinement layer), parallelized `/generate-knowledge` write phases backed by a
> curated agent-context, `/kb-audit` Shard mode for parallel Panel B scoring, clearer
> wrong-`code_root` scan diagnostics, and direct CLI smoke tests for the Typer entrypoints. The
> scan inventory output contract (keys/record shapes) is unchanged and no golden fixtures were
> regenerated. KBs pinned at `1.2.0` can `/kb-upgrade` to `1.3.0` without migrating content.

### Added
- **Direct smoke tests for the Typer console entrypoints (`tests/test_cli_smoke.py`).** Closes the long-standing coverage gap on `kb_tools/cli.py` (it had no direct test). The suite pins the three `pyproject.toml [project.scripts]` declarations to real callables (`kb-scan`/`kb-diff-manifest`/`kb-benchmark` → `main_scan`/`main_diff_manifest`/`main_benchmark`), exercises the native `scan` command's `--json` / `-o` / `--service` branches with `scan_all` monkeypatched (deterministic — no real KB tree needed), asserts the single-command app shape (`kb-scan --json`, not `kb-scan scan`), and verifies the two delegating entrypoints load the correct `_meta/scripts` `main` and propagate its exit code. Option presence is checked via the registered command's signature rather than rendered `--help` text, so it is robust to click/typer help-rendering version drift.
- **Per-repo, stack-tuned dev skills (`/generate-knowledge` Bước 5.9).** Onboarding now optionally generates, for each scanned repo, a small set of *repo-native* dev skills that run with cwd = the repo (so they edit source directly) instead of only the KB-side `/feature-task`. New deterministic generator `_meta/scripts/gen-repo-skills.py` reads `_meta/config/scan-config.yml`, maps each `language` to a shipped **stack profile** (`_meta/stack-profiles/{dotnet,react,angular,flutter,python,go,_generic}.md`), auto-fills the profile's `repo-specifics` block from the actual repo (`.sln` + TargetFramework, `package.json` scripts + package manager, `go.mod`, `pubspec.yaml`, pyproject/framework), and writes thin **wrapper** SKILL.md files (`add-feature`, `update-feature`, `implement-req`, `verify`) that point back to the canonical flow in `_templates/repo-skills/<name>.md` (single source of truth — no logic duplicated into repos). The skill set is **adaptive, not a fixed pile**: `verify`/`add-feature`/`update-feature` are generated for any code repo, while `implement-req` is generated *only* when the KB actually uses the REQ workflow (a populated `09-requirements/` or manifest features carrying `requirement_ids`), so it is never a dead command. Generation is idempotent and write-scoped (only `.claude/**`, never source; team-authored files are skipped via a `generated-by` marker). `--dry-run` prints the plan + per-skill reason; `--check` validates the shipped library. Covered by `tests/test_repo_skill_generation.py` (mapping, `--check`, adaptive selection + `implement-req` gating, real generation into a temp workspace with repo-specifics detection, idempotent refresh, team-file preservation). Adding a new stack = adding one `_meta/stack-profiles/<stack>.md` (the mechanism already supports every stack).
- **Path-scoped convention rules in the generated dev-kits (`/generate-knowledge` Bước 5.9).** `gen-repo-skills.py` now also emits, per repo, a small set of `.claude/rules/<name>.md` files carrying a `paths:` frontmatter glob, so each rule loads **only when the agent touches a matching file** — cheaper and better-timed than the same conventions sitting as always-on prose in `CLAUDE.md` (per Anthropic's "steering Claude Code" guidance: cross-cutting constraints belong in path-scoped rules, not nested CLAUDE.md). The rule content is shipped per stack in a new sidecar `_meta/stack-profiles/<stack>.rules.yml` (`{dotnet,react,angular,flutter,python,go}` — 12 rules total; `_generic` ships none on purpose, and a missing sidecar is not an error), derived from each profile's Conventions / Layout (e.g. .NET controllers must keep the route under the resource prefix + register DI in the same change, scoped to `**/Controllers/*Controller.cs`; React components must not `fetch` ad-hoc, scoped to `src/{components,features,pages}/**/*.tsx`). **The `paths:` glob is bound to each repo's REAL layout, not a hard-coded convention** — so the rule still fires on projects that don't follow the textbook structure: (a) rules tagged `derive_from: <scanner category>` (`dotnet-controllers`/`python-api`/`go-handlers` → `endpoints`) rebind their globs to the directories where the scanner actually detected that artifact in this repo (e.g. endpoints living in `src/Modules/Pay/` → `src/Modules/Pay/**`, not `**/Controllers/**`); (b) every rule's globs are then **pruned to what exists** in the repo (a glob whose literal base directory is absent is dropped), and a rule left with no surviving glob is **not shipped at all** (no dead rules). The shipped `paths:` is the fallback used only when no scan is available at generation time. Generation is idempotent and write-scoped exactly like the wrappers (only `.claude/**`, never source; team-authored rule files without the `generated-by` marker are skipped). `--check` validates every sidecar (non-empty `rules:`, each rule has `name`/non-empty `paths` list/`body`, no duplicate names, `derive_from` is a known scanner category) and `--drift` flags a repo missing a rule that its layout warrants. Covered by `tests/test_repo_skill_generation.py` (sidecar well-formedness for every stack, `_generic` ships none, rule frontmatter + `paths` on generation, scanner-derived globs follow a non-conventional endpoint dir, pruning drops rules whose structure is absent, idempotent refresh + team-file preservation, drift on a deleted rule).
- **Drift guard for the generated dev-kits** (`gen-repo-skills.py --drift`). Keeps the per-repo kits honest with the code: it reports any repo whose generated `stack-profile.md` no longer matches what the generator would detect now (the repo's build/test/layout changed) or that is missing a skill the adaptive rule now selects (e.g. the project started using the REQ workflow after onboarding, so `/implement-req` should exist). Team-authored profiles (no generator marker) are left alone. Wired into `/generate-knowledge`: MODE SYNC (`CODE_AHEAD`) now refreshes the changed repo's kit (`gen-repo-skills.py --service <id>`, which both updates the profile and re-evaluates the optimal skill set), the Bước 6 audit runs `--drift` and surfaces stale kits as REQUIRED FIXES, and the Bước S "even if UP_TO_DATE" guard uses `--drift` to catch changed (not just missing) kits. Covered by `tests/test_repo_skill_generation.py` (`compute_drift`: clean-after-gen, stale-on-repo-change, missing profile/skill, team-owned profile skipped).

### Changed
- **`/generate-knowledge` Bước 5.9b — coding-agent refinement of the generated dev-kit (hybrid two-layer).** The deterministic generator (`gen-repo-skills.py`) is the reproducible *floor* — correct `paths:` (scanner-derived), structure, idempotency, drift — but its rule *bodies* are still generic per stack. Bước 5.9b adds a refinement layer: after the scaffold is written, fan-out coding subagents (≤4, write-capable, one repo each) read the repo's **real code** + the scaffold and tune it to the actual codebase — rewrite rule bodies to the repo's observed conventions (real lint/test config, naming, layering), add repo-specific rules the shipped library doesn't cover, and correct the `stack-profile.md` Layout/Conventions where they drift from reality. A clean **marker handoff** keeps regen safe: a refined file swaps `generated-by: gen-repo-skills.py` → `refined-by: agent`, so the existing `_should_write` idempotency treats it as authoritative (team-owned) and never clobbers the agent's work; `--drift` still recognizes it as present. Write-scope is bounded to each repo's own `.claude/**` (never source / other repos / KB-shared, enforced by `block-write-outside-kb.sh`); only repos whose scaffold is un-refined are dispatched. The handoff contract is locked by `tests/test_repo_skill_generation.py::test_agent_refined_rule_survives_regen`.
- **Synced the info docs to the Bước 5.8/5.9 feature.** Brought the human/agent reference docs in line with the now-committed per-repo dev-skill generator: `GUIDEBOOK.md` (§2.2 `_templates/repo-skills/`, §2.3 `_meta/stack-profiles/`, §9 `gen-repo-skills.py`, Nhóm A INIT/SYNC flow + write-scope note), `README.md` (`_meta/scripts/*` table now lists `gen-repo-skills.py`), the skill registry in both `CLAUDE.md` §5 and `.claude/skills/README.md` (generate-knowledge row now names Bước 5.8/5.9 and corrects the stale "writes only inside the KB" claim — it also seeds agent-context/`.claude/` kits, but never source code).
- `.claude/skills/generate-knowledge/SKILL.md`: **Bước 5.8 now generates a CURATED agent-context instead of symlinking the KB's whole `.claude/{skills,agents}` into the workspace root + every sibling repo.** The previous wholesale symlink exposed all 10 skills + 9 agents everywhere, but most are KB-authoring tools that only work with cwd inside the KB (skills resolve the KB root by walking up for `CLAUDE.md`+`_meta/manifest.yml`, which fails from a sibling repo/root) — a pile of non-functional `/menu` entries. Bước 5.8 now symlinks **per-item from an allow-list**: read-only agents `codebase-explore` + `knowledge-navigator` (work regardless of cwd) at both the root and each repo; hook `block-secret-read.sh` everywhere, `block-git-at-root.sh` at the root only (repos have their own `.git`); **no skills are symlinked out** (each `CLAUDE.md` routing section lists them with a "`cd <KBDIR>` to run" note instead). `block-write-outside-kb.sh`/`block-drive-out-of-scope.sh` are never exposed outside the KB. A depth-agnostic `rel_link` helper (via `os.path.relpath`) keeps relative symlinks correct for nested repo paths and skips real (team-authored) files; a `mk_settings` helper writes a minimal per-target `settings.json` (secret-deny baseline + only the curated hooks). The Verify step now asserts no skill leaked out. Idempotency, the fan-out file-ownership model, and the write-scope carve-out are unchanged.
- `.claude/skills/generate-knowledge/SKILL.md`: the heavy write phases (Bước 5 `docs/features/`, Bước 5.5 taxonomy `00-14`, Bước 5.8 per-repo agent-context) now **fan-out write-capable writer-subagents in parallel** instead of the main agent writing every file sequentially. The safety model is preserved and made explicit as a **file-ownership invariant**: each writer owns exactly one independent output file (one feature doc / one `NN-*.md` / one repo `CLAUDE.md`) and never touches shared files; the main agent keeps exclusive, serialized ownership of shared resources (`_meta/manifest.yml`, `CHANGELOG.md`, `_meta/state/kb-sync-state.yml`, `scan-*` anchors). Read fan-out cap unified to ≤4 (matching `/kb-audit`). A writer that owns a file containing auto-managed `scan-*` anchors (e.g. `12-api-catalog.md`, generated by `gen-knowledge.py` at Bước 3) edits only the free-form sections and never the anchor blocks. No gate/verdict logic changed.
- `agents/kb-benchmark-judge.md` (+ `/kb-audit`, `/kb-upgrade`): added **Shard mode** for scoring Panel B in parallel when a KB has many docs. The judge agent now reads its dispatch prompt to run as **SHARD** (score Panel B per-doc for a disjoint subset, skip Pass G + Task 5) or **AGGREGATE/FULL** (Pass G + Task 5 holistic). `/kb-audit` Step 2 and `/kb-upgrade` audit-before/after fan out K shards + 1 aggregate (≤4) when >8 docs; the main agent merges the per-doc tables into one repo-level histogram (mean + INSUFFICIENT badge over **total n**, not per-shard). All shards read-only over disjoint docs. No verdict/score logic changed.
- `kb_tools/scan.py` (`scan_all`): added stderr-only guidance for the wrong-`code_root` silent-failure mode — a clear one-line warning when the resolved `code_root` does not exist (pointing at the `code_root` key in `scan-config.yml` instead of N per-service "path missing" lines), plus an aggregate hint when every configured service scans empty/skipped. The JSON output contract and the `EMPTY_SCAN_MARKER` note in `notes` are unchanged. Covered by `tests/test_scanner_empty_warning.py::TestScanAllCodeRootHint`.
- `scripts/init-knowledge.sh`: `--code` / `PROJECT_CODE` is now normalized to UPPERCASE letters/digits (so `--code demo` → `DEMO`) and rejected with a clear error if it contains no usable characters; the scaffolder now emits a prominent security warning if the target KB ends up without a `.gitignore` (which protects the per-developer `CLAUDE.local.md`).
- `.claude/skills/implement-from-req/SKILL.md` (+ `CLAUDE.md` §4): Step 2 ("Cross-check against current code") now **locates before reading** via the `codebase-explore` agent (grep/Glob/Read/git, fan-out ≤4) behind a source-repo freshness gate (`git rev-parse HEAD` + `git status --short`), matching `/feature-task` Phase 2 instead of `cat`-ing whole service files blindly; a "Locate before edit" hard rule was added. `CLAUDE.md` §4 ("When the user asks a question") now points cross-file "how does X work / where is Y" questions at the `knowledge-navigator` agent, which was registered in §5 but referenced by no entrypoint. Guidance-only — no skill flow, gate/verdict, or output contract changed.
- Wired the three previously-orphaned authoring agents into entrypoints (none was reachable from a skill before): `/feature-task` Phase 4 and `/generate-knowledge` Bước 6 now **offer** (user-approved, never auto-created) to dispatch `agents/adr-author.md` for an undocumented architectural decision and `agents/runbook-author.md` for a new alert/SLO without a runbook; `agents/adr-author.md`+`agents/runbook-author.md` added to the `/generate-knowledge` resource map. `agents/traceability-auditor.md` clarified that it edits the already-existing scaffold `traceability-matrix.md` with `Edit` and intentionally omits `Write` (creates no new files). All additive guidance — no skill flow, gate/verdict, or output contract changed.

### Fixed
- CI test determinism (Linux runner): two pre-existing tests passed on macOS but failed on the GitLab Linux runner. (1) `tests/test_block_write_outside_kb_hook.py` rooted its synthetic workspace under pytest's `tmp_path`, which on Linux lives under `/tmp` — a path the hook treats as a temp allow-path — so the KB-boundary block tests were masked (exit 0 instead of 2); the fixture now roots the tree under the repo (a non-temp location) so the boundary logic is exercised on every platform, with no change to the hook itself. (2) `tests/test_repo_skill_generation.py` removed a dead `statuses` assignment (ruff `F841` plus an always-false `if False` branch) that failed the BLOCKING `ruff check` lint gate.
- `.claude/hooks/block-write-outside-kb.sh`: resolved a contradiction between the hook and `generate-knowledge` **Bước 5.8** (agent-context generation). Bước 5.8 is the one pipeline phase documented to write *outside* the KB — it seeds `CLAUDE.md`/`.claude/` operating manuals at the workspace root and in each sibling source repo — but the guard blocked **all** writes outside the KB root, so the phase could never land its files (observed live: a scaffolded KB's checkpoint recorded `agent-context # workspace-root CLAUDE.md staged (KB-boundary hook blocked write)`). The hook now allows agent-context files (`CLAUDE.md`/`CLAUDE.local.md`/`AGENTS.md`/anything under a `.claude/` dir) **within the workspace subtree** (the KB's parent dir = scan-config `code_root`), bounded to those filenames + that subtree so real source code stays read-only. Covered by new `tests/test_block_write_outside_kb_hook.py` (first test for this hook), including a proof-of-teeth that only the basename flips allow→block in the same repo dir. Existing KBs scaffolded before this fix carry their own frozen copy of the hook and inherit the carve-out via `/kb-upgrade`.
- `.claude/skills/generate-knowledge/SKILL.md`: **agent-context (Bước 5.8) is now reachable on a code-synced KB and produces a functional kit.** (1) Bước S no longer short-circuits on `UP_TO_DATE` — the verdict only measures code↔doc drift and is blind to whether `CLAUDE.md`/`.claude/` exist at the workspace root + repos, so the skill now verifies their presence (catching a user-deleted or pre-5.8 KB) and routes to Bước 5.8 (idempotent) before declaring "nothing to do". (2) Bước 5.8 output shape upgraded from a bare README pointer to a **router-aware operating manual** (`../CLAUDE.md` now lists the available skills + agents from `<KBDIR>/CLAUDE.md §5`, with a "run from inside the KB" note) plus symlinks back to the KB's real kit (mirroring how the KB symlinks its own `agents/`; no content duplication, no drift). Per-repo generation stays idempotent — team-authored `.claude/`/`CLAUDE.md` are never clobbered. (Superseded below: the symlink set is now **curated per-item** from an allow-list rather than the whole `.claude/{skills,agents}`.)

## [1.2.0] — 2026-06-24 — Scanner AST≡regex parity hardening + accumulated engine fixes

> Engine MINOR release. Adds backward-compatible functionality (Drive scope-guard now
> ENFORCED via a PreToolUse hook, empty-service silent-miss detection, a structure-documented
> cross-file-sync invariant, stale-snapshot warning) and restores AST≡regex byte-parity for the
> C# gRPC-server and worker detectors (Hard Rule 2). The scan inventory output contract
> (keys/record shapes) is unchanged; the C# golden fixture `tests/fixtures/golden/csharp_sample.json`
> was regenerated for the worker- and gRPC-detection fixes (new gRPC + multi-worker sample fixtures).
> KBs pinned at `1.1.1` can `/kb-upgrade` to `1.2.0` without migrating content.

### Fixed
- gRPC-server detection: modifier matching is now order-independent (set check of `{public, override, async}`) in both the regex (`kb_tools/scanners/regex_scanners.py`) and AST (`kb_tools/scanners/csharp_ast.py`) paths; the return-type pattern in the regex path was widened to handle arbitrarily-nested generics (`Task<List<Foo>>`, `Task<Dictionary<string, List<Foo>>>`), matching the AST path's depth-agnostic `Task<…>` check. Previously the regex required the exact token order `public override async` and matched only `Task<\w+>` (no nested generics), diverging from the AST path — a parity violation of Hard Rule 2. Output contract keys/shapes are unchanged. Known limitation (documented in `csharp_ast.py`): a *method-generic* server signature (`Task<Foo> Bar<T>(...)`) is detected by the AST path but not the regex path; this cannot occur in proto-generated gRPC overrides, so it is left as a documented limitation rather than fixed.
- Worker detection: regex path (`regex_scanners.scan_dotnet`) now emits one `Worker` record per class whose base-list contains a worker marker via `_WORKER_CLASS_RE`, matching the AST path. Previously a worker marker anywhere in the file text (including comments and using directives) produced a false positive. Golden fixture `tests/fixtures/golden/csharp_sample.json` regenerated (now 3 workers, 5 rpc_methods — 4 server + 1 client); new fixture files `tests/fixtures/csharp-sample/Grpc/ProductGrpcService.cs` and `tests/fixtures/csharp-sample/Workers/MultiWorker.cs` added. Contract change: golden fixture updated — contract-guardian/reviewer should confirm version + golden alignment.
- AST traversal order: `_all_descendants` in `kb_tools/scanners/csharp_ast.py` now walks in document (pre-order, source) order instead of reverse-sibling order, so multi-class files emit workers/methods in the same order as the regex path; byte-identical emission sequence restored. New order-sensitive parity tests added to `tests/test_scanner_ast_vs_regex.py`.
- All 7 `_meta/scripts/*.py` (diff-manifest, gen-knowledge, add-anchors, kb-benchmark, kb-sync-status, export-okf, check-frontmatter) now resolve the KB root via `kb_root()` (walk-sentinel: first ancestor dir containing both `CLAUDE.md` and `_meta/manifest.yml`) instead of the fragile hardcoded `Path(__file__).resolve().parents[2]`. Behavior is identical on the standard layout; resilient to file moves. Each migrated script now prepends its repo root to `sys.path` before importing `kb_tools` (matching the long-standing pattern in `scan-code.py`), so the scripts still run in the CI *lightweight* jobs (`.kb_base` installs only `pyyaml`/`jsonschema`, not `-e .`) where `python3 _meta/scripts/<x>.py` previously raised `ModuleNotFoundError: No module named 'kb_tools'`. New regression test `tests/test_meta_scripts_standalone_import.py` runs each `kb_tools`-importing script under `python -S` (editable install hidden) to lock this in.
- `add-anchors.py`: removed dead constant `OPTIONAL_ANCHOR_KINDS`; `ensure_anchors()` success message changed from `"all 4 anchors present"` to `"all anchors present"` (the hardcoded count was wrong when optional routes/state anchors were also checked).
- `gen-knowledge.py`: `render_endpoints`, `render_grpc`, and `render_workers` now materialize their input to list via `list()` for consistency with the other render functions (no behavior change on well-formed input; guards against single-pass iterators).

### Security
- Drive scope-guard is now ENFORCED, not just prose (issue #4). New PreToolUse hook `.claude/hooks/block-drive-out-of-scope.sh` (matcher `mcp__claude_ai_Google_Drive__.*` in `.claude/settings.json`) encodes the CLAUDE.local.md whitelist/blacklist: it **fails CLOSED** when `ALLOWED_ROOT_ID` is unset (blocks every Drive tool — no scope must never mean whole-Drive access), always blocks `list_recent_files`/`get_file_permissions`, blocks `search_files` unless the query is parent-scoped to `ALLOWED_ROOT_ID`, and blocks `create_file`/`copy_file` whose destination parent (`parents[]`/`parentId`/…) isn't `ALLOWED_ROOT_ID` (ambiguous destination → block). FileId reads (`read_file_content`/`download_file_content`/`get_file_metadata`) can't have their parent chain resolved offline, so the hook enforces the scope-set default + any parent hint and documents the residual as covered by the behavioural fence. Both sync validators (`_sync/scripts/validate-sync-config.sh`, `_sync/inbound/scripts/validate-inbound-config.sh`) now ERROR (exit 1) when `ALLOWED_ROOT_ID` is unset instead of silently skipping the Drive-root check.
- `block-secret-read.sh` hook now blocks `jq`/`yq`/`bat`/`rg`/`tee`/`find`/`xargs` when pointed at a secret path (issue #1). These verbs sit in `permissions.allow` (`.claude/settings.json`), so they bypassed both the Read-tool `permissions.deny` list and the hook's old reader-verb regex — `jq . secret.json` could read a secret. The hook is the real enforcement layer for Bash (deny-list only covers the `Read` tool); `jq`/`yq` stay allowed for non-secret files and are blocked only when an arg resolves to a secret path. Always-allow guards (`test -[efds]`, `git status/log/diff/ls-files`, `.claude/hooks/` self-edits) keep existence checks and hook edits passing.

### Changed
- `kb-benchmark.py` now WARNS about stale on-disk snapshots after a version bump (issue #7). New `stale_snapshots(current_suite_version, snapshots_dir)` globs `_meta/snapshots/kb-benchmark-*.json` (skips `latest.json`, skips malformed/missing-key/non-JSON files without crashing) and returns each file whose recorded `suite_version` (preferring `envelope.suite_version`, falling back to `report.suite_version`) drifts from the current suite. `main()` calls it after writing the fresh snapshot and prints a clear stderr WARNING listing each stale file + its version vs the current one, recommending the dev delete/regenerate them; the guard lives in `main()` (NOT `build_report`) so the deterministic payload + `--determinism-check` are unaffected, and it never auto-deletes. Added opt-in `--fail-on-stale-snapshot` (exit 3) for CI; default stays a non-fatal warning.
- Scanner now flags configured-but-empty services instead of failing silently (issue #6). The regex detectors' default failure mode is a SILENT false-negative — a wrong router-var (Go), a non-`*Controller*` filename (C#), or a framework mismatch (Python) makes a detector return 0 results with no warning, and the drift report then reports "in sync / nothing wrong". Fixed GENERALLY (not per-detector): `kb_tools/scan.py::scan_all` now detects, CENTRALLY after each detector returns (so detector outputs + golden fixtures stay byte-identical), any service that HAS scan-config yet produced zero primary artifacts (endpoints/rpc/workers/web_routes/permissions/state_modules), and (a) appends a stable greppable note (`EMPTY_SCAN_MARKER = "0 results"`, "…may be a SILENT MISS…") to that service's `notes[]`, (b) sets `stats[sid]["empty"] = True`, (c) adds a top-level `warnings.empty_services` list — all additive keys, existing consumers (`kb-benchmark.py`, `diff-manifest.py`) unaffected. `_meta/scripts/diff-manifest.py` gained a "POSSIBLE MISS (scanned empty)" section (text + `--json` via the new `possible_miss_services` bucket) that reads those structured signals (with note-marker fallback for legacy snapshots) and reports "⚠ N service(s) scanned empty — possible scanner miss" instead of letting an empty scan masquerade as "0 differences = in sync".
- `kb_tools` is now inside the blocking mypy gate (issue #5). Added `"kb_tools"` to `[tool.mypy].files` in `pyproject.toml` and removed the `[[tool.mypy.overrides]] module = "kb_tools.*"` block that set `ignore_errors = true` / `follow_imports = "silent"`, so the contract-rich scan logic (AST node handling, dispatch table, scan assembly) is now type-checked under the same rules as `_meta/scripts` + `_sync`. The CI `lint:mypy` job now runs `mypy _meta/scripts _sync kb_tools` (was `_meta/scripts _sync`) with `allow_failure: false`, so a type error in `kb_tools` fails the pipeline; verified clean under the CI-pinned `mypy==1.11.2`.

### Fixed
- `validate-manifest.sh` no longer no-ops when `yq` is absent (issue #13). The whole ✗ MISSING-FILE / ✗ MISSING ADR·RUNBOOK FILE / anchor-marker block lived inside an `if command -v yq` guard, so on the CI shell runner (which installs only `pytest` + the package, no `yq`) every check was skipped → `ERRORS=0` → `exit 0`. That silently disabled the **Critical** `manifest-validity` check in `kb-benchmark.py` (weight 10): it scored a perfect 10.0 on CI no matter how broken the manifest was (anchors pointing at non-existent files, missing ADR/runbook files). Manifest field extraction is now factored into a `manifest_rows <selector>` helper that prefers `yq` and falls back to **python3 + pyyaml** (always present on CI via `-e .`), so the existence/anchor checks — and the YAML-syntax check in section 1 — run in EVERY environment. Detector outputs and the ✗/⚠ line format are unchanged.
- `kb_tools` + `_meta/scripts` + `_sync` are now clean under **both** the CI-pinned mypy (`1.11.2`) and mypy 2.x (issue #12). Two sites errored only under 2.x — so a future CI mypy bump would have turned the blocking gate red without warning: `kb_tools/scanners/csharp_ast.py` (`_CS_LANGUAGE` inferred as `Language`, incompatible with the `None` fallback) is now annotated `Language | None`; `kb_tools/scan.py`'s `import yaml  # type: ignore` (redundant — `[tool.mypy]` already sets `ignore_missing_imports` + `disable_error_code=["import-untyped"]`, so 2.x flagged it as an unused ignore) dropped the inline comment, matching every other `import yaml` in the gated tree.
- Drift & hygiene cleanup, 6 items (issue #11): (1) `sync-knowledge/SKILL.md` "Related skills" pointed at a non-existent `add-feature` skill → corrected to `implement-from-req`; (2) registered the `commit` skill with a proper path-form row in `CLAUDE.md` §5 (it previously passed cross-file-sync only via the `/commit` fallback form); (3) `.claude/README.md` listed only 2 of the 9 real `agents/` symlinks → now lists all 9; (4) git hygiene — `CLAUDE.local.md` (may hold real Drive IDs/emails) is now gitignored + untracked, with the template shipped as `CLAUDE.local.example.md`; `scripts/init-knowledge.sh` ships the example + `.gitignore` and seeds a per-developer `CLAUDE.local.md`; (5) the `placeholders:no-new` CI job no longer pairs `exit 1` with `allow_failure: true` (warn-but-never-block) — it is now an honest non-blocking advisory (exits 0, prints a WARNING); (6) added a live `_meta/state/kb-sync-state.yml` baseline (only the `.example` existed) so `kb-sync-status.py` has a provenance/resume baseline. Also de-duplicated the issue-#5 entry above (it was accidentally pasted twice).

### CI
- Pinned `mypy` from a single source of truth (issue #12). `mypy` was unpinned in `pyproject.toml` while `.gitlab-ci.yml` pinned `mypy==1.11.2`, so dev boxes ran whatever mypy they had (2.x) and saw type errors CI did not — version drift that could fail the blocking `lint:mypy` gate on a CI bump. Added a `[project.optional-dependencies].dev` group pinning the dev/CI toolchain (`mypy==1.11.2`, `ruff==0.6.9`, `pytest==8.3.3`) as the single source of truth; the existing `.gitlab-ci.yml` `uv pip install` lines keep the same pins (DUPLICATED — bump together, CLAUDE.md rule 7) with a comment pointing at pyproject.
- Aligned dependency pins between `pyproject.toml` and `.gitlab-ci.yml` (issue #10). The CI jobs pinned `pyyaml==6.0.2` / `jsonschema==4.23.0` while `pyproject.toml#dependencies` pinned `pyyaml==6.0.1` / `jsonschema==4.26.0` — the repo was validated under two different dependency sets. CI now installs the same versions as `pyproject.toml` (`pyyaml==6.0.1` / `jsonschema==4.26.0`) in both the `.kb_base` and `lint:mypy` jobs, with a comment marking `pyproject.toml` as the single source of truth.
- The AST scanner path is now verified in CI instead of silently skipped (issue #9). `tests/test_scanner_ast_vs_regex.py` previously gated its AST tests with `skipif(not TREE_SITTER_AVAILABLE)`, so a missing tree-sitter grammar made the AST path tests vanish while the suite stayed green — the AST scanner could ship broken. The gate is now environment-aware: locally it still skips for dev convenience, but when `KB_REQUIRE_TREE_SITTER=1` a missing grammar is a HARD FAILURE. The CI `test:pytest` job sets `KB_REQUIRE_TREE_SITTER=1` and adds a fail-fast pre-test assertion (`assert csharp_ast.TREE_SITTER_AVAILABLE`) so an unbuilt grammar fails the pipeline loudly.
- Bootstrap is no longer a single point of failure (issue #8). The hardcoded FPT proxy in `.gitlab-ci.yml#variables` is now driven by `KB_HTTP_PROXY` / `KB_NO_PROXY` (sane defaults in YAML, overridable via a CI/CD project variable when the proxy changes — no YAML edit needed). The `&bootstrap_py` uv install gained a fallback chain so an unreachable `astral.sh` or a proxy change can't kill the whole pipeline: (1) reuse uv already on PATH, (2) fetch `$UV_INSTALL_URL` (default astral.sh, repointable at an internal mirror via CI/CD var) with curl then wget, (3) fall back to `python3 -m pip install --user uv` (honors an internal `$PIP_INDEX_URL`; the uv wheel ships the binary and installs on the runner's Py3.6), failing only if ALL paths fail with an actionable message. User-base bin added to PATH so a pip-installed uv is found.

### Tests
- Un-skipped the two verdict-flip tests in `tests/test_benchmark_integration.py` (issue #13). `test_broken_manifest_anchor_drops_validity_score` and `test_critical_validity_zero_yields_fail` were gated behind `@requires_yq` precisely because the validator was a no-op without `yq`; with the python3/pyyaml fallback they now run in every environment (incl. the CI shell runner) and genuinely prove `manifest-validity` drops below 10.0 / clamps to 0 → verdict FAIL when the manifest references missing anchor files. Verified RED→GREEN with `yq` removed from `PATH`.
- Added `test_ast_gate_fails_when_required_but_unavailable` to `tests/test_scanner_ast_vs_regex.py` (issue #9) — extracts the AST-gate decision into a pure `_require_or_skip_tree_sitter(available, required)` helper and proves it raises `Failed` when required-but-unavailable (CI), `Skipped` when unavailable-and-not-required (local), and passes through when available.
- Added `tests/test_snapshot_version_drift.py` (issue #7) — unit-tests `stale_snapshots()`: a mix of stale (`1.0.0`/`1.1.0`) + current (`1.1.1`) snapshots returns exactly the stale ones with their recorded versions; malformed/non-JSON/missing-`suite_version`/non-dict files and `latest.json` are skipped without error; no false positive when all match; `report.suite_version` fallback when `envelope` is absent; missing/empty dir → `[]`. Proof-of-teeth: neutering `stale_snapshots` to always return `[]` turns the drift-detection assertions RED.
- Added `tests/test_scanner_empty_warning.py` (issue #6) — proves the silent-miss fix: `_is_empty_inventory`/`_empty_scan_note` helpers; `scan_all` against an isolated tmp KB + scan-config asserts an empty Go service (unrecognised router var) gets the note + `stats.empty=True` + `warnings.empty_services`, a populated service gets NONE of those, and a mixed scan flags only the empty one; `diff-manifest` `possible_miss_services`/`diff`/`text_report` distinguish "POSSIBLE MISS" from "in sync" across all three signal sources (top-level warnings, `stats.empty`, legacy note marker). Proof-of-teeth: reverting the `scan_all` note/flag emission turns the empty-service assertions RED.
- Added `tests/test_block_drive_out_of_scope_hook.py` + `tests/test_sync_validators_fail_closed.py` (issue #4) — the hook test invokes the real `block-drive-out-of-scope.sh` as a subprocess with crafted MCP Drive events: BLOCK(2) for unset `ALLOWED_ROOT_ID` (fail-closed), `list_recent_files`/`get_file_permissions`, un-scoped `search_files`, and `create_file`/`copy_file` outside the root; ALLOW(0) for parent-scoped `search_files`, fileId reads with scope set, writes into `ALLOWED_ROOT_ID`, and non-Drive tools. The validator test runs both sync validators with the env cleared and asserts non-zero exit + the fail-closed error line. Both suites verified to go RED when the fail-closed default is reverted to the old silent-skip logic.
- Added `tests/test_benchmark_integration.py` — a real integration test that calls `kb-benchmark.py` `build_report` directly on a tmp-built KB fixture, asserting the PASS verdict + per-check results on a healthy KB and that the verdict flips (FAIL / UNVERIFIED / INDICATIVE_ONLY) when a real rule is broken; closes the gap where Panel A verdict logic had no caller and the unit suite only tested a copy (issue #2).
- Added `tests/test_block_secret_read_hook.py` — invokes the real `block-secret-read.sh` hook as a subprocess (event JSON on stdin) and asserts exit codes: BLOCK(2) for `jq`/`yq`/`bat`/`rg`/`tee`/`find`/`xargs` (and original `cat`/`head`/`awk`/`python3 open()`) against secret paths; ALLOW(0) for the same verbs on non-secret paths, `test -f` existence checks, `git status/log` on secret filenames, hook self-edits, and non-Bash tools (issue #1).
- Added `tests/test_add_anchors_roundtrip.py` + `tests/test_gen_knowledge_golden.py` — first coverage for the KB write/edit scripts (`add-anchors.py`, `gen-knowledge.py`), which previously had zero tests despite being the highest-blast-radius part of the engine: a round-trip/idempotency/content-preservation suite for anchor injection (re-runs are byte-identical no-ops, partial docs only gain missing anchors, free-form prose survives) and a golden-output test for `gen-knowledge` rendering (service docs + 12-api-catalog, with `UPDATE_GOLDEN=1` regeneration) backed by `tests/fixtures/gen_knowledge/` + `tests/fixtures/golden/gen_knowledge_output.md`; both verified to fail-red on a perturbed script (issue #3).
- Added a STRUCTURE-DOCUMENTED regression suite to `tests/test_check_cross_file_sync_units.py` (PASS when every top-level dir is named in `GUIDEBOOK.md`, FAIL on an undocumented dir, excluded dotfiles/`__pycache__` + build artifacts like `*.egg-info`/`build`, no-GUIDEBOOK skip, real-repo holds).

### Added
- `check-cross-file-sync.py` (knowledge-review Step 2c) gained a **STRUCTURE-DOCUMENTED** invariant: every top-level directory must be named in `GUIDEBOOK.md` (the whole-repo tour), so a new component can't ship undocumented like `kb_tools/` did across `1.1.0`/`1.1.1`. State-based (no diff, no renumbering of the existing 11 checks), zero-false-positive on the current tree; excludes dotfiles, `__pycache__`, and generated build artifacts (`*.egg-info` from `pip install -e .`, `build`/`dist`/`node_modules`/`.venv`/`.pytest_cache`/etc).

### Docs
- Synced `GUIDEBOOK.md` + `README.md` with the repo's actual state (they had drifted behind the `1.1.0`/`1.1.1` engine work): documented the `kb_tools/` packaged scanner (tree-sitter AST for C#/.NET + regex fallback), `pyproject.toml`, `tests/`, `prompts/`, and `docs/completeness-checklist.md` in GUIDEBOOK §2.2/§2.3; clarified that `_meta/scripts/scan-code.py` is now a thin shim over `kb_tools` and that AST scanning is C#-only today (other stacks use the regex fallback) in GUIDEBOOK §9 + README §5; added GUIDEBOOK §9.1 (test suite + GitLab CI gate that guards Panel A determinism); listed `check-frontmatter.py` + `export-okf.py` in GUIDEBOOK §9; fixed the CI reference (`.github/` is templates-only, real gate is `.gitlab-ci.yml`).

## [1.1.1] — 2026-06-23 — Agent-context generation (`.claude/` + `CLAUDE.md`) + audit gate

> Engine PATCH release. Fixes a gap in the onboarding flow: `/generate-knowledge` produced
> KB docs but never generated the workspace-root / per-repo `CLAUDE.md` agents need to
> navigate from docs into the actual code repos, so the dev flow stalled. Manifest schema,
> BEGIN/END anchors, traceability and the scan inventory contract are unchanged, so KBs
> pinned at `1.1.0` can `/kb-upgrade` to `1.1.1` without migrating content. **`KB READY`
> gate now enforces it:** when source repos are accessible, a missing workspace-root /
> per-repo `CLAUDE.md` is a blocking gap — satisfy it by running `/generate-knowledge`
> Bước 5.8 (SOURCE-ABSENT audits report it as `N/A` and are never blocked).

### Changed
- `generate-knowledge` skill: added **Bước 5.8 — gen agent-context** (`.claude/` + `CLAUDE.md`) for the workspace root + each code repo when missing. The root file is one overarching operating-manual covering all repos and routing knowledge questions back to the KB; per-repo files point at `<KB>/services/<id>.md` + `docs/features/`. Idempotent (only generates where missing, never overwrites hand-written files); registered the new `agent-context` checkpoint phase (between `taxonomy-fill` and `audit`). Documented its write-scope as the single exception that may write outside `knowledge-base/` — agent-context files only, never source, never commits the source repos (`.claude/skills/generate-knowledge/SKILL.md`).
- Audit/completeness side now verifies agent-context: new **Phần 6 — Agent-context** in `docs/completeness-checklist.md` (root + per-repo `CLAUDE.md` coverage, `N/A` under SOURCE-ABSENT); `agents/kb-benchmark-judge.md` Pass G gained the agent-context check + output rows; `kb-audit` Panel B COMPLETENESS line + Pass G description + the `KB READY` rule now report and enforce it. **Blocking tier** — when source is accessible, missing root/per-repo `CLAUDE.md` is a required gap that flips the verdict to `NOT-READY` (rationale: the KB is docs-only, so an agent must open at the workspace root and self-navigate via `CLAUDE.md` into the code repos to implement anything); surfaced in REQUIRED FIXES ("run `/generate-knowledge` Bước 5.8"). SOURCE-ABSENT → `N/A`, never blocks.

## [1.1.0] — 2026-06-21 — OKF interop, tree-sitter scanner, CI & guardrail hardening

> Engine MINOR release. Additive only — manifest schema, BEGIN/END anchors,
> traceability and the scan inventory contract are unchanged, so KBs pinned at
> `1.0.0` can `/kb-upgrade` to `1.1.0` without migrating content.

### Added — OKF interop: self-describing frontmatter + OKF export adapter (2026-06-21)
- **Gap 01 (self-describing):** every taxonomy doc `00–14` now opens with an OKF-style YAML frontmatter block (`type / title / description / tags / audience / updated`) above the existing `# H1`, making each file machine-queryable without reading its prose. Backward-compatible (body/anchors/links untouched). New tool `_meta/scripts/check-frontmatter.py` (`--apply` backfills, default CHECK gates shape, `--json` for machines). Enforced by new CI job `frontmatter:present`, `knowledge-review` Step 2 check 6b, and surfaced in `kb-audit` Panel A. Unit tests in `tests/test_frontmatter_units.py` (16 cases). Source: SA assessment "KB Engine ⟷ OKF" §03 Gap 01 + roadmap step 1 (Nên làm).
- **Gap 02 (interop):** new one-way adapter `_meta/scripts/export-okf.py` projects `manifest + taxonomy docs + services + features` into a vendor-neutral OKF v0.1 bundle (flat markdown + `type` frontmatter, `index.md` graph entry point, `log.md` provenance). Additive — the engine stays the source of truth; the bundle is a derived artifact (gitignored via `_meta/exports/.gitignore`). Implements roadmap step 3 (Cân nhắc / on-demand). See `workdocs/2026-06-21-okf-interop-frontmatter/`.
- Golden dual-mode test pinning the C#/.NET scanner's tree-sitter AST path *and* its regex fallback against one golden inventory, asserting the two paths agree — fails on divergence (`tests/test_scanner_ast_vs_regex.py`, `tests/fixtures/csharp-sample/`, `tests/fixtures/golden/csharp_sample.json`) (2026-06-21).

### Changed
- kb-upgrade hardening (G6): added a SAFETY CONTRACT (`--dry-run` print-only mode, mandatory annotated `backup-pre-upgrade` tag + stash + recovery instructions, STOP-CONFIRM precondition gate) wrapping every destructive `git reset --hard`/`git clean -fd` in `.claude/skills/kb-upgrade/SKILL.md`; added `tests/test_kb_upgrade_safety.py` regression rule asserting each destructive op is preceded by a backup-tag step and a confirm gate (2026-06-21).
- Single-sourced the 10/10 scoring rubric in `docs/benchmark.md`: `agents/kb-benchmark-judge.md` + `agents/knowledge-auditor.md` now point to it instead of duplicating the criteria/Sync Gate/Pass-Fail rule, and `check-cross-file-sync.py` gained a `RUBRIC-SINGLE-SOURCE` check (with tests) that fails if the rubric is re-copied into the agent files (2026-06-21).
- Consolidated 5 entrypoint docs to 2 front doors (`CLAUDE.md` for agents, `README.md` for humans); Hard Rules now single-sourced in `CLAUDE.md §6`; `AGENTS.md`, `AUTOMATION.md`, `GUIDEBOOK.md` converted to focused references with pointer links; `CHANGELOG.md` trimmed + 1.0.0 version cut; `ADR-0002` added for design rationale (see `10-adr/ADR-0002-kb-meta-doc-architecture.md`).

### Added
- cross-file-sync: new `HARD-RULES-SINGLE-SOURCE` check — fails if Hard Rules bullets from `CLAUDE.md §6` are re-pasted verbatim into `AGENTS.md`/`AUTOMATION.md`/`GUIDEBOOK.md`/`README.md` (pointer links + reworded summaries still allowed); documented in `knowledge-review` SKILL Step 2c (2026-06-21).

### Fixed
- CLI input hardening: `_sync/scripts/extract-upload.py`, `_sync/scripts/compute-hashes.py`, and `_sync/inbound/scripts/scan-drive.py` now validate argv (missing/wrong-count/non-integer index, unexpected flags) with a `usage:` message on stderr + exit code 2 instead of a raw traceback; added `tests/test_cli_argv_guards.py` covering the bad-input branch (2026-06-21).
- cross-file-sync: enforce skill-registration via path match, not naive substring; add missing `kb-audit` row + refresh `.claude/README.md` skill list (2026-06-21).
- dotnet scanner controller guard: removed the always-true `or "Controller" in text` clause and the regex-as-literal `":\\s*ControllerBase"` check in both `kb_tools/scanners/regex_scanners.py` and `kb_tools/scanners/csharp_ast.py` (the bug had been copied into the new AST path); the guard now matches real controllers only (`[ApiController]` or `ControllerBase`). Added 2 regression tests in `tests/test_scan_code_units.py` — real controller still detected, non-controller `*Controller`-named file no longer false-matched (2026-06-21).

### Changed — mypy is now a blocking CI gate (2026-06-21)
- `.gitlab-ci.yml`: `lint:mypy` flipped from advisory → blocking (`allow_failure: false`, dropped the `|| true` and the flip-TODO); annotated `_meta/scripts` + `_sync` (param/return types, `dict[str, Any]` for JSON-shaped containers, `str | None` for implicit-Optional params, removed dead `# type: ignore`) so mypy passes; `[tool.mypy]` in `pyproject.toml` now scopes the surface (`files`), enables `check_untyped_defs`/`no_implicit_optional`, disables `import-untyped` (pyyaml ships no stubs), and silences the separately-typed `kb_tools.*`. Verified clean under the CI-pinned `mypy==1.11.2`.

### Changed — CI runs the test suite (2026-06-21)
- `.gitlab-ci.yml`: added a blocking `test` stage (`test:pytest`) that installs the package (`-e .`, so the tree-sitter AST path is exercised, not just the regex fallback) and runs `pytest`. Closes the gap where the deterministic-core tests existed but no CI gate ran them.
- `.gitlab-ci.yml`: runner tag `su2-dev` → `devenv`; added FPT internal proxy vars (`http(s)_proxy`/`HTTP(S)_PROXY` → `proxy.hcm.fpt.vn:80`, `no_proxy`/`NO_PROXY` bypass for `localhost`/`git.fpt.net`/`.fpt.net`) so the runner can `pip install` through the corporate proxy.
- `.gitlab-ci.yml`: the devenv runner is a **SHELL executor with Python 3.6.8** — too old for the engine (deps need ≥3.8; `pip install -e .` needs `setuptools>=68`). Since switching the runner to Docker / installing python3.12 are admin actions, each job **self-provisions Python 3.12 with `uv`** (no admin/root): a `&bootstrap_py` anchor installs the uv binary, runs `uv python install 3.12`, creates+activates a venv, and deps are installed with `uv pip install`. Uses the configured corporate proxy. `image: python:3.12` is kept as a no-op fallback for if/when the runner becomes a Docker executor.
- `pyproject.toml`: dropped the non-existent ruff selector `W503` (ruff 0.6.9 hard-errored parsing the config, masking the lint entirely), added `E702` to ignore; made the repo ruff-clean (import-sort/escape/f-string auto-fixes across `_meta`/`_sync`/`kb_tools`/`tests`) so the first real `lint:ruff` run is green.

### Added — pytest suite + golden fixtures for the deterministic core (2026-06-21)
- `tests/` — 144 deterministic tests: golden-fixture regression for all 6 scanner languages + unit tests for `kb-benchmark` scoring/verdict, `diff-manifest` set-algebra, and `scan-code` helpers; `conftest.py` loads scripts via `importlib`.
- `pyproject.toml` tool config only — `[tool.pytest.ini_options]`, `[tool.ruff]`, `[tool.mypy]`.

### Added — PreToolUse guardrail hooks: block-secret-read + block-write-outside-kb (2026-06-21)
- `.claude/hooks/block-secret-read.sh` — blocks reader commands (`cat`/`head`/`grep`/`awk`/`python3 -c open()` …) targeting secret-looking paths; mirrors `permissions.deny`; fail-open.
- `.claude/hooks/block-write-outside-kb.sh` — blocks `Write`/`Edit`/`MultiEdit` outside the KB root (allows `$TMPDIR`/`/tmp`/`scratchpad`); enforces CLAUDE.md §6; fail-open. Both wired into `.claude/settings.json`; documented in `.claude/README.md`.

### Added — tree-sitter AST scanner (C#/.NET) + Python packaging (2026-06-21)
- `kb_tools/` package + root `pyproject.toml` packaging sections + Typer console-scripts (`kb-scan`/`kb-diff-manifest`/`kb-benchmark`): C#/.NET scanner moved to tree-sitter AST (hybrid — regex fallback for not-yet-migrated languages & when grammar absent), added `kb_root()` walk-sentinel; `_meta/scripts/scan-code.py` reduced to a thin shim that re-exports detector helpers, JSON inventory contract byte-identical.

### Added — GitLab CI merge gate (2026-06-21)
- `.gitlab-ci.yml` — lint (ruff/mypy) + quick-audit (manifest/anchors/changelog/secrets/cross-file-sync) + benchmark verdict + `--determinism-check` + drift/report; runs on MRs into `dev`/`main`; pinned deps. Retired the dead `.github/workflows/validate-knowledge.yml`.

---

## [1.0.0] — 2026-06-21

This release cuts the first stable version of the KB scaffold engine. All entries previously under `[Unreleased]` are collected here. Design rationale for the meta-doc structure is in `10-adr/ADR-0002-kb-meta-doc-architecture.md`.

### Added — KB completeness audit + /kb-upgrade 2-mode + entrypoint prompts (2026-06-16)

- `docs/completeness-checklist.md` — rubric for KB-wide completeness (Pass G source); `agents/kb-benchmark-judge.md` extended with Pass G (reads every 00-14 file + manifest features → gap table + REQUIRED FIXES); `/kb-audit` SKILL gains VERDICT TỔNG "KB READY?" gate; `/generate-knowledge` adds `taxonomy-fill` phase.
- `/kb-upgrade` rewritten as 2-mode auto-detect (branch-based, merge from `main`): **MIGRATE** (ZIP/foreign KB → clone main + carry DATA + audit loop) and **UPGRADE** (lineage clone → git merge origin/main + before/after gate). FOREIGN sub-case salvages knowledge by artifact type.
- `prompts/PROMPT-onboard-kb.md` + `prompts/PROMPT-upgrade-kb.md` — one-shot entrypoint prompts; registered in GUIDEBOOK + README.
- `_meta/versions/kb-version.yml` history: adds `action: migrate` + `status: complete|incomplete` + `pending`.

### Added — cross-file sync gate + scripts reorganised by skill (2026-06-16)

- `.claude/skills/knowledge-review/scripts/check-cross-file-sync.py` — deterministic gate for 3 cross-file invariants (engine_version sync, skill registration, example-pair); wired into `/knowledge-review` Step 2c.
- Scripts reorganised: skill-specific helpers moved to `skills/<name>/scripts/`; shared pipeline scripts stay in `_meta/scripts/`.

### Added — /generate-knowledge skill + kb-sync-status checkpoint (2026-06-15)

- `/generate-knowledge` SKILL — E2E orchestration (INIT / RESUME / SYNC modes, checkpoint via `kb-sync-state.yml`); never touches source repo.
- `_meta/scripts/kb-sync-status.py` — single entry point for session status (compares checkpoint vs live HEAD vs drift); flags `INIT_NEEDED / RESUME_NEEDED / CODE_AHEAD / DOCS_AHEAD / UP_TO_DATE`.
- `_meta/state/kb-sync-state.example.yml` — scaffold mẫu.

### Added — /kb-upgrade skill + kb-version.yml pin (2026-06-15)

- `/kb-upgrade` SKILL (initial version, tag-based, superseded by 2-mode branch-based above) — sequential per-version upgrade with audit 2-layer gate (before/after) + rollback on regression.
- `_meta/versions/kb-version.yml` (DATA side) — pins `engine_version` + append-only `history[]`; separate from `kb-sync-state.yml`.
- `.claude/skills/kb-upgrade/scripts/kb-upgrade-diff.py` — deterministic gate: compares audit JSON before↔after per check; exit 1 on any regression.
- `.claude/skills/kb-upgrade/reference.md` — ENGINE/DATA/MIXED boundary map.

### Added — Angular + Flutter detectors + scan-routes/scan-state anchors (2026-06-15)

- `_meta/scripts/scan-code.py` — `scan_angular` (route + permission + HTTP from `*.service.ts`) and `scan_flutter` (route + BLoC/Cubit + URL constants) detectors; Angular/Flutter `language:` dispatch.
- `add-anchors.py` + `gen-knowledge.py` — `scan-routes-<id>` / `scan-state-<id>` anchors (only emitted when scan finds routes/state).
- `_meta/config/scan-config.example.yml` — examples 5 (Angular) + 6 (Flutter).

### Added — /feature-task skill (DEV-flow, may edit source) (2026-06-15)

- `/feature-task` SKILL — 5-phase DEV orchestrator: workdocs → `codebase-explore` → implement (source allowed) → sync docs/manifest/CHANGELOG → `/knowledge-review` gate. Distinct from `/implement-from-req` (REQ-driven).

### Fixed — kb-benchmark.py anchor-integrity false-positive (2026-06-11)

- `_meta/scripts/kb-benchmark.py` — `anchor-integrity` was counting anchor syntax inside prose/fenced-code; fixed to match only line-leading anchors + strip fenced blocks before counting. Aggregate UNVERIFIED 6.7 → 8.3.

### Added — kb-benchmark-judge subagent (Panel B + Task 5) (2026-06-11)

- `agents/kb-benchmark-judge.md` + symlink — read-only subagent for content quality (Panel B, 10/10 per-doc, citation required) and feature-flow JUDGEMENT% (Task 5). Registered in `CLAUDE.md §5`.

### Added — /kb-audit skill (Panel A entrypoint) (2026-06-11)

- `.claude/skills/kb-audit/SKILL.md` — thin entrypoint: runs `kb-benchmark.py` (Panel A), prints 2-panel ossf-style report + verdict, optionally dispatches `kb-benchmark-judge` for Panel B.

### Added — kb-benchmark.py (deterministic Panel A scorer) (2026-06-11)

- `_meta/scripts/kb-benchmark.py` — 9-check scorecard (manifest-validity, manifest-code-drift, anchor-integrity, requirement-traceability, doc-coverage, source-freshness, link-integrity, placeholder-hygiene, changelog-currency); JSON + text output; deterministic.

### Added — kb-expectations.yml (benchmark contract) (2026-06-11)

- `_meta/benchmark/kb-expectations.yml` — declared benchmark contract (`suite_version: 1.0.0`, 9 checks with tier/weight/na_when, verdict tiers FAIL/UNVERIFIED/INDICATIVE_ONLY/PASS, `min_sample: 3`).

### Fixed — knowledge-review PR Sync Gate hardening (2026-06-11)

- `/knowledge-review` SKILL — Check 7 (REQ done → test artifact, not prose mention), Check 8 (features scope to `features[]` not entire manifest), Check 7+11 pathspec fix for REQ at repo root.
- `agents/scan-and-update.sh` — capture validate exit code, single scan pass, dry-run banner.
- `_meta/scripts/validate-manifest.sh` — Source Freshness Gate non-fatal (`|| true`).

### Added — knowledge-review PR Sync Gate (checks 7-11) (2026-06-11)

- `/knowledge-review` extended with 5 semantic checks: REQ done→test, feature→requirement_ids, behavior-change→changelog row, stable doc sync (⚠), REQ↔doc drift flag (⚠).

### Fixed — token cleanup + snapshot gitignore (2026-06-11)

- `AUTOMATION.md §3.6.1` — removed `codegraph` token (genericize sweep).
- `_meta/snapshots/.gitignore` — ignore `*.json` + `drift-report.*` artifacts.

### Added — execution-tracking Kanban WIP + REQ↔workdoc link (2026-06-11)

- `AUTOMATION.md §3.6.5` — Kanban 6-column board rule: 1 IN PROGRESS per task, UTC+07:00 timestamps, BLOCKED note, Kanban↔REQ status mapping table.
- `09-requirements/README.md §11` — REQ↔workdoc 1:1 link rule.

### Added — Vai trò Core/DEV/Lead + Lead PR Review Pack (2026-06-11)

- `AGENTS.md §11` — Core/DEV/Lead ownership model.
- `AGENTS.md §12` — Lead PR Review Pack + 7-step review order.

### Added — feature doc template + ticket.comment seed + SRS Workdoc column (2026-06-11)

- `_templates/feature-doc-e2e.md.template` — 10-criteria feature doc template (Source Commit via git, no MCP dependency).
- `docs/features/ticket-comment.md` — real feature doc for REQ-0001 seed.
- `09-requirements/_templates/srs.md.template` — added `Workdoc / PR` column.

### Added — Source Freshness Gate for scanner (2026-06-11)

- `_meta/scripts/scan-code.py` — `source_commit = git rev-parse HEAD` per service.
- `_meta/scripts/validate-manifest.sh` — non-fatal freshness check (⚠) comparing snapshot commit vs live HEAD.

### Added — workdocs/ scratchpad + per-task templates (2026-06-11)

- `workdocs/` + `_templates/workdocs/YYYY-MM-DD-ticket-feature-slug/` — 5-file per-task scratchpad (plan/todos/log/test-guide/handoff); Kanban todos, UTC+07:00 timestamps.
- `AUTOMATION.md §3.6` — workdocs lifecycle, retention 2-4 weeks, sync-back checklist.

### Added — codebase-explore agent (grep/Read/git, no MCP) (2026-06-11)

- `agents/codebase-explore.md` + symlink — explore code via Grep/Glob/Read/git; freshness via `git rev-parse HEAD`; no CodeGraph/MCP dependency.

### Added — end-to-end seed data REQ-0001 + ticket service + scan-config (2026-06-11)

- Seed: `09-requirements/backlog/REQ-0001-comment-vao-ticket.md`, `business-rules/BR-001`, `services/ticket.md`, `09-requirements/traceability-matrix.md`, `_meta/manifest.yml` with real ticket/ticket.comment entries.
- `_meta/config/scan-config.yml` — minimal config pointing at `.` + ticket service (pipeline runs clean without real source).

### Added — benchmark 10/10 rubric + content-quality pass for auditor (2026-06-11)

- `docs/benchmark.md` — 10-criteria AI doc benchmark (git-based freshness, no MCP).
- `agents/knowledge-auditor.md` — Pass F content scoring (10/10, no partial, Sync Gate).

### Fixed — scan orchestrator pipeline + validator exit code (2026-06-11)

- `agents/scan-and-update.sh` — removed phantom flags; correct pipeline order (scan → add-anchors → gen-knowledge → diff-manifest → validate).
- `_meta/scripts/validate-manifest.sh` — fixed `exit 0` bug (subshell variable leak); missing file/anchor now exits 1.

### Added — knowledge-navigator + /knowledge-review (initial) (2026-06-11)

- `agents/knowledge-navigator.md` — read-only cross-file Q&A with citations.
- `.claude/skills/knowledge-review/SKILL.md` — pre-commit hard-rules gate (checks 1-6: anchors, CHANGELOG, secrets, placeholders, manifest review, validate).

### Added — four lifecycle agents (2026-06-09)

- `agents/knowledge-auditor.md` — doc↔code health check (stale docs, dead links, anchors, placeholders).
- `agents/adr-author.md` — author ADR-NNNN + register manifest.
- `agents/runbook-author.md` — author RB-NNN + wire alert↔runbook.
- `agents/traceability-auditor.md` — REQ→feature→code→test coverage audit.
- `.claude/agents/` symlinks for all four.

### Added — register existing agents as Claude Code subagents (2026-06-09)

- `.claude/agents/` — symlinks for `init-knowledge` + `scan-to-knowledge` so Claude Code discovers them as subagents.
- `.claude/README.md` — documented new `agents/` directory.

### Fixed — `.claude/` skill directory form + naming (2026-06-09)

- Skills converted from flat `.md` to directory form (`<name>/SKILL.md`) — flat files were silently not loaded.
- `/implement-from-requirement` → `/implement-from-req` (consistent naming).
- Removed dead skill references in `AGENTS.md` (`check-drift.md`, `which-feature.md`).

### Fixed — audit cleanup: dead cross-refs + TODO marker (2026-05-28)

- `03-conventions.md §11` + `08-deployment-cicd.md §6.2` — fix broken playbook links (`ef-migration.md` → `add-migration.md`, `add-grpc-method.md` → `add-rpc-method.md`).
- `_meta/manifest.yml §5 diagrams` — remove bogus `diagrams/auth.md` example.

### Added — Wave 5: KB extension (ADRs, runbooks, observability, API catalog, data dictionary, events) (2026-05-28)

- `10-adr/` — MADR folder, README, `_template.md`, seed `ADR-0001`.
- `runbooks/` — README, `_template.md`, seed `RB-001`.
- `11-observability.md`, `12-api-catalog.md`, `13-data-dictionary.md`, `14-events.md` — new taxonomy files.
- `_meta/manifest.schema.json` — added `adrs[]`, `runbooks[]`, `observability{}`, `data_entities[]`, `events[]`.
- `validate-manifest.sh`, `add-anchors.py`, `gen-knowledge.py` — extended for new sections.

### Fixed — Wave 4: full-repo genericize (HRM/FPT → placeholders) (2026-05-28)

- Removed all HRM/FPT-specific tokens from schemas, state files, inbound module, validators, templates. Drive folder IDs → `{{DRIVE_PARENT_FOLDER_ID}}`; email → `{{REVIEWER_EMAIL}}`; project code → generic.

### Added — Wave 3: CLAUDE.md, CLAUDE.local.md, .claude/ as templates (2026-05-28)

- `CLAUDE.md` rewritten as project-agnostic agent operating manual.
- `CLAUDE.local.md` genericized (Drive scope guard template).
- `CHANGELOG.md` reset to Keep-a-Changelog template (HRM history preserved in git).
- `.claude/` directory genericized: deleted HRM skills/hooks; genericized settings, hooks, skills.

---

## Convention for new entries

```
## [version-or-Unreleased] — YYYY-MM-DD — Short title

### Added
- What new docs / features / templates were added

### Changed
- Which files were restructured + why

### Fixed
- Drift between knowledge and code that was caught and corrected

### Removed
- What was retired

### Schema
- If `_meta/manifest.schema.json` changed: bump version, note breaking changes
```

## Tips

- Keep entries **what + why**, not what someone could read from the diff.
- Reference manifest feature ids, REQ ids, file paths — not commit SHAs.
- When you rename a file, add a `### Removed` line alongside the `### Added` so the rename is discoverable.
- For multi-day work, keep all the daily updates under one `[Unreleased]` block; collapse into a dated release when shipping.
