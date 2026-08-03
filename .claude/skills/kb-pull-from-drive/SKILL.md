---
name: kb-pull-from-drive
description: Inbound sync — fetch docx/xlsx files PM/BA write in Drive {{DRIVE_PARENT_FOLDER}}/requirements-from-ba/ then convert to markdown and import into {{KNOWLEDGE_REPO}}/09-requirements/. Creates an MR draft (never auto-merges). Use when user says "sync requirements", "import REQ from Drive", "PM vừa viết spec mới", "update knowledge from BA".
metadata:
  short-description: Stub — dispatch Agent(kb-drive) (MODE: PULL) 1 lần, relay SUMMARY cuối cùng cho user
---

# kb-pull-from-drive — Entry stub (dispatch 1 lần, không vòng lặp)

Skill này là **stub mỏng chạy INLINE trong session** (giữ `AskUserQuestion`), cầu nối
giữa user và orchestrator agent. Toàn bộ logic nghiệp vụ (dependency check → Phase 1
pre-flight → Phase 2 setup folder lần đầu → Phase 3 scan + fetch + convert + phân loại
Scenario A/B/C/E → Phase 4 tạo branch/commit/push/MR draft → Phase 5 report) đã chuyển
sang [`agents/kb-drive.md`](../../../agents/kb-drive.md) (nhánh `MODE: PULL`) — agent đó
chạy trong **context cô lập riêng** (không phải skill inline), tránh xả toàn bộ tool-call
MCP Drive + convert docx/xlsx vào context chung của phiên làm việc. `kb-drive` giờ là 1
Agent domain xử lý cả 2 hướng sync (push/pull), rẽ nhánh theo dòng `MODE:` đầu prompt.

> Ngược chiều (knowledge → Drive cho PM/BA đọc): skill `kb-push-to-drive`.

Luồng này **không có hard approval gate mid-run** (đã xác nhận — mọi tình huống "cần
dừng" trong `agents/kb-drive.md` (nhánh PULL), như dependency thiếu, validator fail,
folder chưa tồn tại, hay conflict Scenario C/E, đều là dạng **dừng & báo cáo trong
SUMMARY**, không cần `AskUserQuestion` thật vì agent con vốn không có tool đó — conflict
luôn đi vào `.pending-conflicts/` cho human merge sau, không phải hỏi giữa chừng). Vì vậy
skill này **không cần vòng lặp checkpoint** — agent luôn kết thúc bằng `STATUS: DONE` sau
đúng 1 lần dispatch.

## Quy trình

1. **Dispatch `Agent(kb-drive)`** qua tool `Agent`, với prompt bắt đầu bằng dòng
   `MODE: PULL`, theo sau là nguyên request/context của user (sync requirements từ
   Drive):
   ```
   MODE: PULL
   <nguyên văn request của user>
   ```
2. **Đọc dòng cuối `STATUS: DONE` + `SUMMARY:`** mà agent trả về → relay `SUMMARY` (tiến
   độ scan/fetch — created/updated/conflicts/failed parse, branch + MR draft URL, file
   cần human action, warnings, việc cần user xử lý tiếp nếu có) cho user, **KẾT THÚC**.

## Vì sao kiến trúc này

`Agent(kb-drive)` chạy trong context cô lập riêng để giữ context chính gọn — 5 Phase
(dependency, scan, download, convert docx/xlsx, git branch/commit/push) sinh ra nhiều
tool-call/output trung gian mà user không cần thấy từng bước, chỉ cần báo cáo kết quả
cuối kèm link MR draft cho human review. Gộp push+pull vào 1 Agent domain `kb-drive`
(2 mode) vì đây là 2 hướng của cùng 1 khả năng "Drive sync" (outbound/inbound), không
phải 2 domain độc lập.
