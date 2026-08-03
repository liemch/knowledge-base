---
name: kb-scan
description: >
  Quét codebase (các repo cạnh knowledge-base/) và populate knowledge base: pre-flight,
  khám phá repo, wire `_meta/config/scan-config.yml`, chạy pipeline scan 5 mắt xích
  (scan-code → add-anchors → gen-knowledge → diff-manifest → validate-manifest), persist
  diff ra file cho bước sau. Có thể chạy ĐỘC LẬP (standalone) khi user nói: "chạy scan",
  "/kb-scan", "scan codebase", "quét lại code", "populate service docs from code",
  "bootstrap docs from this codebase" — HOẶC được **dispatch từ agent `kb-generate`**
  (orchestrator, Segment A của MODE INIT/SYNC) như một bước con. Output cuối cùng
  (manifest cập nhật + anchor `scan-*` đã điền + diff persist ở
  `_meta/snapshots/latest-diff.json`) là input cho skill `kb-synthesize` chạy sau —
  kể cả ở session khác. KHÔNG dùng cho: duyệt/gộp feature từ diff, điền phần *human*
  service doc, hay draft diagram stub (cả ba đều ở `kb-synthesize`), sinh agent-context/
  dev-skills (dùng `kb-wire-agent-context`).
metadata:
  short-description: Stub — dispatch Agent(kb-generate) (MODE: SCAN-ONLY) 1 lần, relay SUMMARY cuối cùng cho user
---

# kb-scan — Entry stub (dispatch 1 lần, không vòng lặp)

Skill này là **stub mỏng chạy INLINE trong session**, cầu nối giữa user và orchestrator
agent. Toàn bộ logic nghiệp vụ (Bước 0 pre-flight → Bước 1 khám phá codebase fan-out
`Agent(kb-explore)` → Bước 2 wire scan-config + dọn seed manifest → Bước 3 pipeline scan
5 mắt xích) đã chuyển vào [`agents/kb-generate.md`](../../../agents/kb-generate.md)
(nhánh `MODE: SCAN-ONLY`) — `kb-generate` giờ tự làm luôn phần scan nội bộ, không còn
dispatch 1 agent `kb-scan` riêng nữa. Agent đó chạy trong **context cô lập riêng** (không
phải skill inline), tránh xả toàn bộ tool-call script + fan-out explore vào context chung
của phiên làm việc.

> **Vì sao tên trùng `kb-scan`:** thư mục này trùng tên với CLI binary `kb-scan`
> (`pyproject.toml`) — **có chủ đích**, không phải lỗi copy-paste. Skill cùng tên này là
> stub mỏng dispatch sang `Agent(kb-generate)` với `MODE: SCAN-ONLY`, chỉ là 1 "cổng vào"
> gọn cho riêng nhu cầu "chỉ scan thôi" của user; agent giữ toàn bộ chi tiết script/flag —
> nguồn duy nhất, không tách nơi khác.

Luồng này **không có hard approval gate mid-run** (đã xác nhận — mọi tình huống "cần
dừng" trong nhánh `MODE: SCAN-ONLY` của `agents/kb-generate.md`, như một service ra
`endpoints=0 + routes=0 + state=0`, đều là dạng **fail-fast, dừng & báo cáo trong
SUMMARY**, không phải hỏi-duyệt giữa các phương án). Vì vậy skill này **không cần vòng
lặp checkpoint** — agent luôn kết thúc bằng `STATUS: DONE` sau đúng 1 lần dispatch.

## Quy trình

1. **Dispatch `Agent(kb-generate)`** qua tool `Agent`, với prompt bắt đầu bằng dòng
   `MODE: SCAN-ONLY`, theo sau là nguyên request/context của user (chạy scan codebase,
   hoặc context truyền từ `kb-generate` khi được gọi làm bước con):
   ```
   MODE: SCAN-ONLY
   <nguyên văn request của user>
   ```
2. **Đọc dòng cuối `STATUS: DONE` + `SUMMARY:`** mà agent trả về → relay `SUMMARY` (3
   điều bàn giao — manifest đã cập nhật thế nào, anchor `scan-*` đã điền ở đâu, diff đã
   persist ở đâu — kèm gợi ý chạy `kb-synthesize` tiếp) cho user, **KẾT THÚC**.

## Vì sao kiến trúc này

`Agent(kb-generate)` chạy trong context cô lập riêng để fan-out `Agent(kb-explore)` (≤4
bản song song khảo sát các repo) mà không làm phình context chính của phiên làm việc
hiện tại. `kb-generate` giờ tự làm luôn phần scan nội bộ (không còn dispatch agent
`kb-scan` riêng) vì scan vốn dĩ chỉ là 1 bước con của cùng pipeline "sinh KB" mà
`kb-generate` đã là domain owner — skill `kb-scan` chỉ là cổng vào gọn cho user muốn
chạy riêng bước scan (dùng `MODE: SCAN-ONLY` để dừng ngay sau Bước 3, không chạy tiếp
Segment B/Bước 6).
