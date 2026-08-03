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
  short-description: Stub — dispatch Agent(kb-feature-task) 1 lần, relay SUMMARY cuối cùng cho user
---

# kb-feature-task — Entry stub (dispatch 1 lần, không vòng lặp)

Skill này là **stub mỏng chạy INLINE trong session**, cầu nối giữa user và orchestrator
agent. Toàn bộ logic nghiệp vụ (5 Phase: workdocs → explore → implement → sync docs →
PR Sync Gate) đã chuyển sang [`agents/kb-feature-task.md`](../../../agents/kb-feature-task.md)
— agent đó chạy trong **context cô lập riêng**, ĐƯỢC PHÉP sửa source code repo.

Khác với `kb-generate`/`kb-upgrade`, luồng này **không có hard approval gate
mid-pipeline** (đã xác nhận qua rà soát thiết kế — Phase 5 chỉ CHẠY `Agent(kb-review)`
để BÁO CÁO pass/fail, việc commit là quyết định riêng của user ở turn khác). Vì vậy
skill này **không cần vòng lặp checkpoint** như 2 stub kia — agent luôn kết thúc bằng
`STATUS: DONE` sau đúng 1 lần dispatch.

## Quy trình

1. **Dispatch `Agent(kb-feature-task)`** qua tool `Agent`, truyền nguyên văn request
   của user (task/feature/bug mô tả tự nhiên) làm prompt.
2. **Relay `SUMMARY` cuối cùng cho user** — bao gồm: việc đã làm, file source đã sửa
   (diff tóm tắt), kết quả `Agent(kb-review)` (READY/NOT READY + lý do), feature
   manifest đề xuất (nếu chưa pre-approve, cần user duyệt ở lượt sau), offer ADR/runbook
   (soft, nếu agent có đề cập), và bất kỳ thao tác phá huỷ/rộng nào đã bị hoãn chờ
   user quyết. **KHÔNG tự commit** — đó vẫn là quyết định riêng của user.

> Trường hợp hiếm agent trả về `STATUS: NEEDS_APPROVAL` (bị chặn cứng bởi một quyết
> định không thể tự suy đoán, vd thao tác phá huỷ/rộng) → xử lý như 1 vòng đơn: hỏi
> user thật rồi dispatch lại `Agent(kb-feature-task)` với `"Resume, user decision:
> <câu trả lời>"`, tương tự pattern của `kb-generate`/`kb-upgrade` — nhưng đây KHÔNG
> phải hành vi mặc định của luồng này.
