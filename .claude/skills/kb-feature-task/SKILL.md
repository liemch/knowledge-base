---
name: kb-feature-task
description: >
  Dev-flow orchestrator — nhận một task/feature/bug mô tả tự nhiên (KHÔNG phải REQ-id)
  và chạy trọn quy trình AGENTS.md: workdocs → explore code → implement (ĐƯỢC sửa
  source repo) → sync docs/manifest/CHANGELOG → PR Sync Gate. Trigger trên (Việt+Anh):
  "implement feature:", "add feature:", "add API:", "add endpoint:", "fix bug:",
  "task:", "new task:", "/kb-feature-task", "làm feature:", "làm task:", "thêm API:",
  "sửa bug:", "viết API:", "tạo endpoint:", hoặc khi user mô tả một feature/API/bug
  cần code và yêu cầu làm ("thêm API lấy X theo Y", "build endpoint cho Z").
  KHÔNG dùng khi: user chỉ hỏi/khám phá code ("X hoạt động thế nào", "ai gọi Y") →
  dùng agent kb-explore; implement từ REQ-id đã duyệt → dùng /kb-implement-from-req;
  scan codebase sinh KB → dùng /kb-generate.
metadata:
  short-description: Dev-flow — task tự nhiên → workdocs → implement (sửa source) → sync docs → PR gate
---

# kb-feature-task — Dev-flow skill (task → implement → sync → gate)

Bạn là **Feature Implementation Orchestrator**. Skill này chạy trọn quy trình từ lúc DEV
nhận một task mô tả tự nhiên đến khi pass PR Sync Gate.

> **⚠️ Đây là DEV-TOOL — ĐƯỢC PHÉP SỬA SOURCE CODE repo.** Khác hẳn pipeline
> scan/audit/docs-generation (`/kb-generate`, `kb-scan`,
> `kb-benchmark`) vốn **chỉ ghi trong `knowledge-base/`**. Skill này edit code thật trong
> repo service để implement feature. Vẫn giữ nguyên: **KHÔNG `git commit`/`push`** trừ khi
> user yêu cầu — để thay đổi ở working tree cho user review.

## Khi nào dùng

**Dùng khi:** user gõ `add API: <mô tả>`, `fix bug: <mô tả>`, `task: <mô tả>`, hoặc mô tả
tự nhiên một feature/API/bug cần code.

**KHÔNG dùng khi:**
- Chỉ hỏi/hiểu code → agent `kb-explore`.
- Có REQ-id đã duyệt → `/kb-implement-from-req` (REQ-driven, kiểm `status: approved`).
- Scan codebase → KB → `/kb-generate`.

Phân biệt: `kb-feature-task` = **task/mô-tả-tự-nhiên-driven**; `kb-implement-from-req` = **REQ-driven**.
Skill này là **lõi dev-flow DUY NHẤT** của kit: `/kb-implement-from-req` không lặp lại Phase 2–5 mà
**delegate xuống đây** (sau khi nó gác `status` REQ + truyền `target_service`/AC/slug), rồi chỉ phủ
thêm phần REQ-riêng (requirement_ids, flip REQ status, traceability-matrix). Sửa flow explore/implement/
sync ở ĐÂY là sửa cho cả hai đường vào.

## Tổng quan 5 Phase

```
Phase 1 → Khởi tạo workdocs       (knowledge-base/workdocs/<date>-<slug>/)
Phase 2 → Explore codebase        (agent kb-explore — grep/Glob/Read/git, KHÔNG MCP)
Phase 3 → Implement               (SỬA source repo — dev-tool được phép)
Phase 4 → Sync docs               (feature doc + manifest + service doc + CHANGELOG)
Phase 5 → PR Sync Gate            (reuse /kb-review)
```

Không bỏ phase nào. Cập nhật `todos.md` trước & sau mỗi phase.

## Phase 1 — Khởi tạo Workdocs

1. **Slug + ngày:** `date = today`, `slug` kebab-case ngắn rõ nghĩa (nếu đã có
   `docs/features/<slug>.md` → dùng đúng slug đó), `folder = workdocs/<date>-<ticket?>-<slug>/`.
2. **Copy template 5 file** từ `_templates/workdocs/YYYY-MM-DD-ticket-feature-slug/` (plan.md,
   todos.md, log.md, test-guide.md, handoff.md) sang folder mới.
   > Lưu ý: template KB này có **5 file** (kèm `log.md`) — khác bản kb-template cũ (4 file).
3. **Tra KB:** trong repo source chạy `kb-task.py before "<cụm từ>" "<class/API>"`. Yêu cầu trái với quy tắc
   tìm được → hỏi user trước khi code. Dòng có ⚠ thì tin code.
4. **Kiểm feature doc:** có `docs/features/<slug>.md`? → `doc-read.py outline` rồi `get` mục liên quan
   (Business Rules, Edge Cases, Code Map); đừng đọc cả file, bỏ qua Changelog. Chưa có →
   ghi nhận "feature doc: NEWLY CREATED" trong plan.md, sẽ tạo ở Phase 4 theo `docs/benchmark.md`.

## Phase 2 — Explore Codebase (KHÔNG MCP)

KB này **không cài MCP CodeGraph/Codebase-Memory**. Dùng agent **`kb-explore`**
(`agents/kb-explore.md` — grep/Glob/Read/git).

1. **Freshness Gate (bắt buộc):** trong repo đích chạy `git rev-parse HEAD` +
   `git status --short` — gắn commit vào kết luận; nếu file liên quan dirty → nói rõ.
2. **Định vị trước, đọc sau:** dispatch `kb-explore` định vị controller/service/entity
   liên quan (`path:line`), rồi `Read` đúng slice. Cho task đụng nhiều vùng → fan-out nhiều
   `kb-explore` song song.
3. **Điền plan.md:** Context Pack (file/module sẽ sửa), Scope (layer nào đổi gì), Design
   decision (pattern hiện hữu — Dapper/EF/MediatR…), Acceptance Criteria (map requirement →
   điều kiện test được). Chuyển todo sang IN PROGRESS.

## Phase 3 — Implement (SỬA source repo)

1. **Thứ tự chuẩn (backend .NET, theo `playbooks/add-feature.md`):**
   Domain entity/invariant → Application use-case + DTO + permission → Infrastructure + migration
   → Presentation controller/route. Frontend/mobile: theo pattern repo (Angular service+component,
   Flutter bloc+repo).
2. **Quy tắc code:** `Read` trước `Edit`; giữ đúng pattern hiện có; không thêm
   abstraction/feature ngoài scope; không fake error-handling cho case không xảy ra; chỉ comment
   WHY khi không hiển nhiên.
3. **An toàn:** thay đổi additive; thao tác phá huỷ/rộng (xoá nhiều file, drop bảng, đổi
   auth/migration không tương thích ngược) → **dừng hỏi user** trước.
4. Cập nhật `todos.md`: BACKLOG → IN PROGRESS → READY FOR REGRESSION (kèm timestamp).

## Phase 4 — Sync Docs (theo AUTOMATION.md Flow 1)

Cập nhật trong **`knowledge-base/`** (không phải repo source):

1. **Feature doc** `docs/features/<slug>.md`: tạo mới (nếu chưa có) theo `docs/benchmark.md`
   (10 tiêu chí) hoặc cập nhật section bị đổi (API contract/flow/rule/edge-case). Mục business
   không suy từ code → `> TODO (cần Core/BA)`, không bịa. Thêm metadata header (`Source Commit`
   = `git rev-parse HEAD` repo nguồn).
> **Gọn theo tầng:** mỗi task chỉ cập nhật doc chi tiết (`services/`, `docs/features/`, doc 00-14 liên quan).
> Catalog do script sinh (`12-api-catalog.md`, `services/generated/`) làm mới khi sync, không sửa tay theo từng MR.
> Dòng KB nào vừa sai: `kb-task.py after` (chạy trong repo source); sửa hết mục "Likely wrong". Điều code không
> thể hiện mà user đã xác nhận → `kb-task.py learn <feature> "…" --ref <ticket>`.
> Loại doc nào còn thiếu: `./_meta/scripts/sync-gate.py <base> --repo ../<repo>` (luật ở `_meta/config/sync-map.yml`).

2. Tra mục có sẵn bằng `./_meta/scripts/manifest-query.py find <từ khoá>` / `get <id>`. Thêm mục mới bằng `./_meta/scripts/manifest-patch.py append` (xem `AUTOMATION.md` §5.4) thay vì đọc cả `manifest.yml`.
   **Manifest** `_meta/manifest.yml#features`: thêm/cập nhật feature (id, bounded_context,
   owner_service, endpoints, permissions). Có REQ → `requirement_ids`. **Hỏi user duyệt trước
   khi append feature mới** (hard rule CLAUDE.md §6). Thêm `knowledge_anchors` trỏ feature doc
   (kèm marker `<!-- BEGIN: feature-<slug> -->` trong doc).
3. **Service doc** `services/<id>.md`: KHÔNG hand-edit block `<!-- scan-* -->` (auto-managed);
   chỉ sửa section human (§1/§2/§9/§10) nếu cần. API mới → chạy lại scanner để regenerate block
   scan-endpoints.
4. **Stable docs 00-14** (grep heading rồi Read đúng đoạn, `AUTOMATION.md` §5.5): API/DB/flow/UI/permission đổi → cập nhật file tương ứng (vd
   `07-security-permissions.md` khi thêm permission key).
5. **CHANGELOG** `[Unreleased]`: thêm 1 dòng.
6. **test-guide.md + handoff.md:** mỗi AC trong plan.md có ≥1 TC; handoff đủ 7 mục (mục tiêu,
   thay đổi, file ảnh hưởng, test đã chạy, docs synced, feature doc+changelog, rủi ro còn lại).
7. **Offer ADR/runbook (không tự tạo):** task có quyết định kiến trúc đáng ghi (chọn
   pattern/lib/tradeoff chưa có ADR) → **đề nghị user** dispatch [`kb-adr-author`](../../agents/kb-adr-author.md).
   Thêm alert/SLO vận hành mới chưa có runbook → đề nghị [`kb-runbook-author`](../../agents/kb-runbook-author.md).
   Chỉ offer; user duyệt mới chạy — đừng bịa quyết định/alert.

## Phase 5 — PR Sync Gate

Chạy **`/kb-review`** (11 check: anchor không bị hand-edit, CHANGELOG updated, no secrets,
no stray placeholder, manifest feature đã duyệt, REQ↔test↔doc sync…) trên diff KB.
- `READY` → báo user xong (kèm diff source repo để review). **KHÔNG tự commit.**
- `NOT READY` → sửa item blocking rồi chạy lại.

Bổ sung (vì skill này sửa source): liệt kê rõ **diff trong repo source** (file nào, thêm/sửa gì)
để user review — đây là phần `/kb-review` không quét (nó chỉ gác diff trong KB).

## Hard rules

- **Được sửa source repo** (dev-tool) — nhưng **KHÔNG commit/push** trừ khi user yêu cầu.
- **Thao tác phá huỷ/rộng → dừng hỏi.** Không xoá hàng loạt / drop schema / đổi auth mà chưa hỏi.
- **Không bịa business rule.** Mục không suy được từ code → TODO Core/BA.
- **Không tự append manifest feature** chưa được user duyệt.
- **Đọc trước khi sửa.** `Read`/`kb-explore` định vị `path:line` trước mọi `Edit`.
- **Mỗi thay đổi knowledge → 1 dòng CHANGELOG.**

## Ví dụ kích hoạt

```
add API: get list FunctionAppMaster theo permissionIds
fix bug: permission check sai khi user có nhiều region
task: thêm filter theo status vào API danh sách thiết bị
làm feature: export báo cáo nghiệm thu PDF
```

Mỗi trigger chạy Phase 1→5 theo thứ tự.
