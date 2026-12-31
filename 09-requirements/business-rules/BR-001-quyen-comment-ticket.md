---
id: "BR-001"
title: "Quyền thêm comment vào ticket"
type: "business-rule"
category: "authorization"
status: "active"
applies_to:
  bounded_contexts:
    - "ticket-lifecycle"
  services:
    - "ticket"
  entities:
    - "Ticket"
    - "TicketComment"
referenced_by_requirements:
  - "REQ-0001"
author: "seed-data"
reviewers: []
created: "2026-06-11"
updated: "2026-06-11"
effective_from: "2026-06-11"
effective_until: null
supersedes: null
superseded_by: null
source_docs: []
---

# BR-001 — Quyền thêm comment vào ticket

> Dữ liệu mẫu (seed). Rule này minh họa liên kết REQ -> BR trong knowledge base; nội dung là giả định.

## 1. Phát biểu (Rule statement)

Chỉ thành viên có quyền `Ticket.Comment.Create` trên một ticket đang ở trạng thái `open` mới được thêm comment vào ticket đó, và nội dung comment phải dài 1..2000 ký tự sau khi trim khoảng trắng đầu/cuối.

## 2. Mục đích nghiệp vụ

Đảm bảo chỉ những người được phép mới ghi vào dòng trao đổi của ticket, tránh nhiễu dữ liệu và giữ tính toàn vẹn của lịch sử trao đổi.

## 3. Phạm vi áp dụng

### Khi nào rule kích hoạt?

- Trigger: người dùng gửi yêu cầu tạo comment cho một ticket.
- Actor: thành viên dự án đã đăng nhập.
- Entity: `Ticket`, `TicketComment`.

### Khi nào KHÔNG áp dụng?

- Ticket không tồn tại (đã trả lỗi `404` trước khi đến rule này).
- Tiến trình hệ thống nội bộ ghi comment tự động (ngoài phạm vi seed này).

## 4. Logic chi tiết

### 4.1 Đầu vào

| Field | Kiểu | Nguồn | Mô tả |
|-------|------|-------|-------|
| userId | Guid | Phiên đăng nhập | Người dùng đang gửi request |
| ticketId | Guid | Path param | Ticket nhận comment |
| ticketStatus | enum | Ticket entity | Trạng thái hiện tại của ticket |
| hasPermission | bool | Cơ chế permission | Người dùng có `Ticket.Comment.Create` trên ticket không |
| content | string | Request body | Nội dung comment; đo độ dài 1..2000 ký tự sau khi trim |

### 4.2 Công thức / điều kiện

```
IF NOT hasPermission(userId, "Ticket.Comment.Create", ticketId) THEN
    REJECT 403 "Ticket.Comment.Forbidden"
ELSE IF ticketStatus != "open" THEN
    REJECT 409 "Ticket.Comment.TicketNotOpen"
ELSE IF length(trim(content)) < 1 OR length(trim(content)) > 2000 THEN
    REJECT 400 "Ticket.Comment.InvalidContent"
ELSE
    ALLOW create comment
END IF
```

### 4.3 Đầu ra / hệ quả

- Khi ALLOW: tạo `TicketComment`, tăng `Ticket.commentCount`.
- Khi REJECT: không ghi dữ liệu, trả mã lỗi tương ứng.

## 5. Ví dụ minh họa

### Ví dụ 1 — Happy case

| Input | Value |
|-------|-------|
| hasPermission | true |
| ticketStatus | open |

→ Expected output: comment được tạo, trả `201 Created`.

### Ví dụ 2 — Edge case

| Input | Value |
|-------|-------|
| hasPermission | true |
| ticketStatus | closed |

→ Expected: từ chối với mã lỗi `Ticket.Comment.TicketNotOpen` (`409`).

### Ví dụ 3 — Invalid case

| Input | Value |
|-------|-------|
| hasPermission | false |

→ Expected: rule không apply / báo lỗi `Ticket.Comment.Forbidden` (`403`).

### Ví dụ 4 — Nội dung không hợp lệ

| Input | Value |
|-------|-------|
| hasPermission | true |
| ticketStatus | open |
| content | `"   "` (chỉ khoảng trắng → rỗng sau trim) |

→ Expected: từ chối với mã lỗi `Ticket.Comment.InvalidContent` (`400`).

## 6. Quan hệ với rule khác

- **Depends on:** không.
- **Conflicts with:** không.
- **Supersedes:** không.

## 7. Implementation hint (dev đọc)

### Vị trí code dự kiến

- Domain method: `Ticket.AddComment()`
- Layer: `Domain` — kiểm tra trạng thái ticket ở đây; kiểm tra permission ở tầng Application/Authorization.
- File hint: service `ticket`, thư mục domain của aggregate `Ticket`.

### Test cases bắt buộc

- [ ] Happy path: có quyền + ticket open → tạo được.
- [ ] Edge case: có quyền + ticket không open → `409`.
- [ ] Invalid input: không có quyền → `403`.
- [ ] Invalid content: nội dung rỗng / chỉ whitespace / > 2000 ký tự sau trim → `400`.
- [ ] Rule không apply ngoài scope (ticket không tồn tại → `404` trước rule).

## 8. Câu hỏi mở

- [ ] Có vai trò nào được comment kể cả khi ticket đã closed không? (assignee: business owner)

## 9. Lịch sử

| Date | Author | Change |
|------|--------|--------|
| 2026-06-11 | seed-data | Initial seed |
