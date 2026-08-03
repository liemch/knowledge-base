---
name: kb-audit
description: Benchmark & audit TOÀN BỘ knowledge base (KB-wide, không phải chấm 1 doc lẻ) — chạy scorecard cấu trúc deterministic (Panel A) qua `_meta/scripts/kb-benchmark.py` VÀ Panel B judgement (LUÔN chạy: nội dung doc + Pass G completeness "KB còn thiếu gì, cần làm gì tiếp"), in báo cáo 2-panel kiểu ossf/scorecard + **VERDICT TỔNG `KB READY / NOT READY`** (Definition of Done: Panel A đạt VÀ Pass G hết gap bắt buộc — chỉ còn TODO-cần-BA) + REQUIRED FIXES, và đo % luồng thêm-feature. Đây là gác cổng chung cho cả init / migrate / upgrade. Use when the user says "/kb-audit", "audit knowledge base", "benchmark toàn bộ KB", "đánh giá độ hoàn thiện KB", "chấm điểm KB", "chạy lại kb-audit", "KB còn thiếu gì", "audit sắp tới chấm KB bao nhiêu điểm".
metadata:
  short-description: Stub — dispatch Agent(kb-audit) 1 lần, relay SUMMARY cuối cùng cho user
---

# kb-audit — Entry stub (dispatch 1 lần, không vòng lặp)

Skill này là **stub mỏng chạy INLINE trong session**, cầu nối giữa user và orchestrator
agent. Toàn bộ logic nghiệp vụ (Step 1 Panel A → Step 2 dispatch Panel B judge → Step 3
báo cáo 2-panel + VERDICT `KB READY`) đã chuyển sang
[`agents/kb-audit.md`](../../../agents/kb-audit.md) — agent đó chạy trong **context cô
lập riêng** (không phải skill inline), tránh xả tool-call/output của cả pipeline chấm
điểm (script + fan-out `Agent(kb-benchmark-judge)`) vào context chung của phiên làm việc.

Khác với `kb-generate`/`kb-upgrade`, luồng này **không có hard approval gate mid-run**
(đã xác nhận — `agents/kb-audit.md` chỉ đọc script + đọc + in báo cáo; agent này không có
`AskUserQuestion` nên gợi ý cuối "chạy `/kb-generate`?" chỉ được NÊU trong SUMMARY, không
tự hỏi). Vì vậy skill này **không cần vòng lặp checkpoint** như 2 stub kia — agent luôn
kết thúc bằng `STATUS: DONE` sau đúng 1 lần dispatch.

## Quy trình

1. **Dispatch `Agent(kb-audit)`** qua tool `Agent`, truyền nguyên request/context của
   user (audit toàn KB, "chỉ Panel A", v.v.) làm prompt.
2. **Đọc dòng cuối `STATUS: DONE` + `SUMMARY:`** mà agent trả về → relay `SUMMARY`
   (báo cáo 2-panel + VERDICT `KB READY`/`NOT-READY` + COMPLETENESS Pass G + REQUIRED
   FIXES + gợi ý `/kb-generate` nếu có) cho user, **KẾT THÚC**.

> Trường hợp hiếm agent trả về `STATUS: NEEDS_APPROVAL` (rule phòng hờ tương lai — hiện
> tại KHÔNG xảy ra, vì `agents/kb-benchmark-judge.md` không có checkpoint nào cần hỏi):
> đọc `CHECKPOINT` + `QUESTION` agent trả về, hỏi user thật qua `AskUserQuestion`, rồi
> dispatch lại `Agent(kb-audit)` với prompt `"Resume from checkpoint <CHECKPOINT>, user
> decision: <câu trả lời>"`. Đây chỉ là 1 đoạn ngắn phòng hờ — KHÔNG cần vòng lặp phức
> tạp như `kb-generate`/`kb-upgrade` vì gate này chưa từng xảy ra thật.

## Vì sao kiến trúc này

`Agent(kb-audit)` chạy trong context cô lập riêng để fan-out `Agent(kb-benchmark-judge)`
(có thể lên tới nhiều bản song song khi KB nhiều doc — xem shard mode) mà không làm
phình context chính của phiên làm việc hiện tại.
