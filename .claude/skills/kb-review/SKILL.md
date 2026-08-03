---
name: kb-review
description: Gate the knowledge base's Hard Rules (CLAUDE.md §6) AND the PR Sync Gate (AGENTS.md) over the current diff before committing — checks that auto-managed scan-* anchor blocks weren't hand-edited, CHANGELOG [Unreleased] was updated, no secrets/PII are in the diff, no stray {{PLACEHOLDER}} was introduced, manifest features were user-reviewed, plus semantic sync checks (REQ done/verified has a test mapping, new/changed manifest features carry requirement_ids, behavior-changing feature docs gained a Changelog row pointing at workdocs/, stable docs 00-14 were updated when API/DB/flow/UI changed, REQ↔doc drift flagged for human review). Read-only; reports pass/fail with a checklist. Use when the user says "review knowledge", "/kb-review", "check before commit", "is this diff safe to commit", or right before invoking /kb-commit on knowledge edits.
metadata:
  short-description: Stub — dispatch Agent(kb-review) 1 lần, relay SUMMARY cuối cùng cho user
---

# kb-review — Entry stub (dispatch 1 lần, không vòng lặp)

Skill này là **stub mỏng chạy INLINE trong session**, cầu nối giữa user và orchestrator
agent. Toàn bộ logic nghiệp vụ (Step 1 capture diff → Step 2 mechanical Hard-Rules checks
1-6 → Step 2b semantic PR Sync Gate checks 7-11 → Step 2c cross-file consistency → Step 3
report pass/fail) đã chuyển sang [`agents/kb-review.md`](../../../agents/kb-review.md) —
agent đó chạy trong **context cô lập riêng** (không phải skill inline), tránh xả toàn bộ
output `git diff`/grep/script của 12 check vào context chung của phiên làm việc.

Khác với `kb-generate`/`kb-upgrade`, luồng này **không có hard approval gate mid-run**
(đã xác nhận — `agents/kb-review.md` là read-only, mọi phát hiện mơ hồ trở thành `⚠`
trong báo cáo, không có `AskUserQuestion` mid-run). Vì vậy skill này **không cần vòng lặp
checkpoint** — agent luôn kết thúc bằng `STATUS: DONE` sau đúng 1 lần dispatch.

## Quy trình

1. **Dispatch `Agent(kb-review)`** qua tool `Agent`, truyền nguyên request/context của
   user (review diff hiện tại trước commit) làm prompt.
2. **Đọc dòng cuối `STATUS: DONE` + `SUMMARY:`** mà agent trả về → relay `SUMMARY`
   (checklist BLOCKING/⚠ should-fix/✓ passed đầy đủ + verdict `READY`/`NOT READY`) cho
   user, **KẾT THÚC**. Nếu verdict `READY`, gợi ý `/kb-commit` (không tự commit).

## Vì sao kiến trúc này

`Agent(kb-review)` chạy trong context cô lập riêng để giữ context chính gọn — 12 check
(`git diff`, grep, 2 script) sinh ra nhiều output trung gian mà user không cần thấy từng
bước, chỉ cần checklist kết quả cuối cùng.
