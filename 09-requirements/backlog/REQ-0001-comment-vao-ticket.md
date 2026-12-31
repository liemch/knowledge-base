---
id: "REQ-0001"
title: "Comment vào ticket"
type: "srs"
status: "approved"
priority: "high"
target_service: "ticket"
bounded_context: "ticket-lifecycle"
author: "seed-data"
reviewers: []
created: "2026-06-11"
updated: "2026-06-11"
sprint: "seed"
supersedes: null
superseded_by: null
related_requirements: []
parent_epic: null
business_rules:
  - "BR-001"
source_docs: []
acceptance_criteria_count: 2
---

# REQ-0001 — Comment vào ticket

> Dữ liệu mẫu (seed). File này được tạo để minh họa flow REQ -> feature -> service doc -> manifest -> scan pipeline. Nội dung nghiệp vụ là giả định, không phản ánh hệ thống thật.

## 1. Tóm tắt (Summary)

Người dùng cần trao đổi trực tiếp trên từng ticket thay vì qua email rời rạc. Feature này cho phép thành viên dự án thêm comment dạng text vào một ticket đang mở, để giữ lịch sử trao đổi gắn liền với ticket.

## 2. Bối cảnh & Lý do (Context & Rationale)

### 2.1 Tình trạng hiện tại

Ticket hiện chỉ có các trường mô tả tĩnh (title, description, status). Mọi trao đổi bổ sung diễn ra ngoài hệ thống (chat, email), khó truy vết về sau.

### 2.2 Vấn đề / Cơ hội

Khi audit hoặc bàn giao, không ai tìm lại được lý do một quyết định trên ticket. Gắn comment vào ticket tạo một dòng thời gian trao đổi có thể truy vết.

### 2.3 Mục tiêu nghiệp vụ

- Giữ toàn bộ trao đổi của một ticket trong cùng một nơi, có thể truy vết theo thời gian.
- Giảm phụ thuộc vào kênh trao đổi ngoài hệ thống cho các thông tin liên quan ticket.

### 2.4 Phạm vi (In scope / Out of scope)

**In scope:**
- Thêm comment dạng text vào một ticket đang ở trạng thái mở (open).

**Out of scope:**
- Sửa/xóa comment đã tạo (sẽ tách REQ riêng nếu cần).
- Đính kèm file, mention, hoặc reply lồng nhau.

## 3. Các bên liên quan (Stakeholders)

| Vai trò | Người | Trách nhiệm |
|---------|-------|-------------|
| Business owner | Trưởng nhóm vận hành ticket | Đưa quyết định cuối |
| End user | Thành viên dự án có quyền trên ticket | Sử dụng feature |
| Tech lead | Phụ trách service ticket | Quyết định kiến trúc |
| QA lead | QA của bounded context ticket-lifecycle | Test plan |

## 4. Mô tả chức năng (Functional Requirements)

### 4.1 Actor + use case chính

- **Actor chính:** Thành viên dự án (project member) đã đăng nhập.
- **Mục tiêu:** Thêm một comment text vào ticket đang mở.
- **Trigger:** Người dùng gửi nội dung comment từ màn hình chi tiết ticket.

### 4.2 Luồng chính (Main flow)

1. Người dùng mở chi tiết ticket và nhập nội dung comment.
2. Hệ thống kiểm tra quyền `Ticket.Comment.Create` của người dùng trên ticket (theo BR-001).
3. Hệ thống kiểm tra ticket đang ở trạng thái `open` và nội dung comment hợp lệ (1..2000 ký tự).
4. Hệ thống lưu comment, gắn `authorId` = người dùng hiện tại và `createdAt` = thời điểm server.
5. Hệ thống trả về comment vừa tạo kèm `id`.

### 4.3 Luồng phụ (Alternative flows)

**Alt-1:** Nội dung comment chứa khoảng trắng thừa ở đầu/cuối.
1. Hệ thống trim khoảng trắng trước khi kiểm tra độ dài và lưu.

### 4.4 Luồng ngoại lệ (Exception flows)

**Ex-1:** Người dùng không có quyền `Ticket.Comment.Create` trên ticket.
- Xử lý: trả về lỗi `403 Forbidden`, mã lỗi `Ticket.Comment.Forbidden`, không tạo comment.

**Ex-2:** Ticket không ở trạng thái `open` (đã closed/archived).
- Xử lý: trả về lỗi `409 Conflict`, mã lỗi `Ticket.Comment.TicketNotOpen`.

**Ex-3:** Nội dung comment không hợp lệ (rỗng / chỉ chứa khoảng trắng / dài hơn 2000 ký tự sau khi trim).
- Xử lý: trả về lỗi `400 Bad Request`, mã lỗi `Ticket.Comment.InvalidContent`, không tạo comment.

## 5. Tiêu chí chấp nhận (Acceptance Criteria)

### AC-001 — Thành viên có quyền thêm comment vào ticket đang mở

**Given** một thành viên dự án có quyền `Ticket.Comment.Create` trên ticket `T` đang ở trạng thái `open`
**When** thành viên gửi `POST /tickets/{id}/comments` với nội dung text hợp lệ (1..2000 ký tự)
**Then** hệ thống trả về `201 Created` kèm comment có `id`, `ticketId = T`, `authorId` = người dùng hiện tại và `createdAt` do server gán.

### AC-002 — Từ chối khi người dùng không có quyền

**Given** một người dùng KHÔNG có quyền `Ticket.Comment.Create` trên ticket `T`
**When** người dùng gửi `POST /tickets/{id}/comments` với nội dung hợp lệ
**Then** hệ thống trả về `403 Forbidden` với mã lỗi `Ticket.Comment.Forbidden` và KHÔNG tạo comment nào.

## 6. Yêu cầu phi chức năng (Non-functional)

| Loại | Chỉ số | Threshold |
|------|--------|-----------|
| Performance | p95 latency của endpoint tạo comment | < 300 ms |
| Security | Bắt buộc kiểm tra permission trước khi ghi | 100% request |
| Accessibility | Form nhập comment | WCAG 2.1 AA |
| Audit/Log | Lưu log tạo comment (ai, ticket nào, khi nào) | Giữ 90 ngày |

## 7. Dữ liệu (Data)

### 7.1 Entity / DTO mới

- `TicketComment` — một comment text gắn vào một ticket, bất biến sau khi tạo (trong phạm vi REQ này).

### 7.2 Field thay đổi trên entity cũ

| Entity | Field | Kiểu | Bắt buộc | Mô tả |
|--------|-------|------|----------|-------|
| Ticket | commentCount | int | Không | Bộ đếm số comment, tăng khi thêm comment |

### 7.3 Mẫu input/output

```json
// Request — POST /tickets/{id}/comments
{
  "content": "Đã liên hệ khách hàng, chờ phản hồi."
}

// Response — 201 Created
{
  "id": "c1a2b3c4-0001-0001-0001-000000000001",
  "ticketId": "t0000000-0000-0000-0000-000000000001",
  "content": "Đã liên hệ khách hàng, chờ phản hồi.",
  "authorId": "u0000000-0000-0000-0000-000000000001",
  "createdAt": "2026-06-11T03:00:00Z"
}
```

## 8. UI / UX (nếu có)

- Wireframe / mockup: chưa có (seed).
- Page / route: `/tickets/{id}` (tab Comments).
- Component cần mới: ô nhập comment + danh sách comment theo thời gian.

## 9. Tích hợp & phụ thuộc (Integration & Dependencies)

### 9.1 Service nội bộ

- gRPC: không.
- HTTP gateway: route `POST /tickets/{id}/comments` của service `ticket`.

### 9.2 Hệ thống ngoài

- Không có.

### 9.3 Permission cần mới

- `Ticket.Comment.Create` — quyền thêm comment vào ticket.

## 10. Rủi ro & Giả định

| ID | Rủi ro | Tác động | Mitigation |
|----|--------|----------|------------|
| R1 | Người dùng spam comment | Nhiễu dữ liệu | Rate-limit ở tầng gateway (ngoài phạm vi REQ này) |

**Giả định:**
- Quyền trên ticket đã được quản lý bởi cơ chế permission hiện có của service `ticket`.

## 11. Business rules tham chiếu

- [[BR-001]] — Quyền thêm comment vào ticket

## 12. Câu hỏi mở (Open questions)

- [ ] Có cần cho phép sửa/xóa comment trong tương lai không? (assignee: business owner)

## 13. Lịch sử thay đổi

| Date | Author | Change |
|------|--------|--------|
| 2026-06-11 | seed-data | Initial seed draft |
