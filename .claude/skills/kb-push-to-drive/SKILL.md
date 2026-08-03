---
name: kb-push-to-drive
description: Outbound sync — push knowledge files from {{KNOWLEDGE_REPO}} to Google Drive {{DRIVE_PARENT_FOLDER}}/knowledge-from-code/ for PM/BA. Use when user says "sync drive", "push knowledge to Drive", "đồng bộ knowledge lên Drive", "PM cần đọc tài liệu mới".
metadata:
  short-description: Stub — dispatch Agent(kb-drive) (MODE: PUSH) 1 lần, relay SUMMARY cuối cùng cho user
---

# kb-push-to-drive — Entry stub (dispatch 1 lần, không vòng lặp)

Skill này là **stub mỏng chạy INLINE trong session** (giữ `AskUserQuestion`), cầu nối
giữa user và orchestrator agent. Toàn bộ logic nghiệp vụ (Phase 1 pre-flight → Phase 2
setup folder Drive lần đầu → Phase 3 sync từng file → Phase 4 post-sync/commit → Phase 5
report) đã chuyển sang [`agents/kb-drive.md`](../../../agents/kb-drive.md) (nhánh
`MODE: PUSH`) — agent đó chạy trong **context cô lập riêng** (không phải skill inline),
tránh xả toàn bộ tool-call MCP Drive lặp nhiều lần vào context chung của phiên làm việc.
`kb-drive` giờ là 1 Agent domain xử lý cả 2 hướng sync (push/pull), rẽ nhánh theo dòng
`MODE:` đầu prompt.

> Ngược chiều (Drive → knowledge): skill `kb-pull-from-drive`.

Luồng này **không có hard approval gate mid-run** (đã xác nhận — mọi tình huống "cần
dừng" trong `agents/kb-drive.md` (nhánh PUSH), như validator fail hay `create_file` lỗi,
đều là dạng **dừng & báo cáo trong SUMMARY**, không cần `AskUserQuestion` thật vì agent
con vốn không có tool đó). Vì vậy skill này **không cần vòng lặp checkpoint** — agent
luôn kết thúc bằng `STATUS: DONE` sau đúng 1 lần dispatch.

## Quy trình

1. **Dispatch `Agent(kb-drive)`** qua tool `Agent`, với prompt bắt đầu bằng dòng
   `MODE: PUSH`, theo sau là nguyên request/context của user (sync knowledge lên Drive):
   ```
   MODE: PUSH
   <nguyên văn request của user>
   ```
2. **Đọc dòng cuối `STATUS: DONE` + `SUMMARY:`** mà agent trả về → relay `SUMMARY` (tiến
   độ đã đẩy — created/updated/failed, link Drive folder, file cần xóa thủ công, việc cần
   user xử lý tiếp nếu có) cho user, **KẾT THÚC**.

## Vì sao kiến trúc này

`Agent(kb-drive)` chạy trong context cô lập riêng để giữ context chính gọn — mỗi lần sync
có thể gọi MCP `create_file` lặp nhiều lần (1 lần/file + setup folder), sinh ra nhiều
tool-call trung gian mà user không cần thấy từng bước, chỉ cần báo cáo kết quả cuối. Gộp
push+pull vào 1 Agent domain `kb-drive` (2 mode) vì đây là 2 hướng của cùng 1 khả năng
"Drive sync" (outbound/inbound), không phải 2 domain độc lập.
