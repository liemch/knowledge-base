# Comment vào ticket

<!-- seed-data: purge khi onboard dự án thật (xem /kb-generate Bước 2 · /kb-upgrade M2.0) -->

> Source Commit: `Chưa xác định` (seed — chưa gắn repo nguồn thật)
> Scan Coverage: `feature ticket.comment (POST /tickets/{id}/comments)`
> Evidence: `seed data — REQ-0001 + BR-001 + services/ticket.md (chưa có file inspection trên repo nguồn)`
> Last Audited: `2026-06-11`

> Dữ liệu mẫu (seed). Feature doc end-to-end minh hoạ **đủ 10/10 tiêu chí nội dung** của benchmark `docs/benchmark.md` cho flow `REQ -> feature doc -> service doc`, nhưng **Sync Gate FAIL** vì là seed: `Source Commit` còn `Chưa xác định` và workdoc tham chiếu trong Changelog chưa được tạo — giống `services/ticket.md`. Nội dung nghiệp vụ là giả định, không phản ánh hệ thống thật.

<!-- BEGIN: feature-ticket-comment -->

## Business Intent

Thành viên dự án cần trao đổi trực tiếp trên từng ticket thay vì qua email/chat rời rạc. Feature `ticket.comment` cho phép thành viên có quyền thêm comment dạng text vào một ticket đang ở trạng thái `open`, giữ toàn bộ lịch sử trao đổi gắn liền với ticket để có thể truy vết khi audit hoặc bàn giao. Giá trị nghiệp vụ: giảm phụ thuộc vào kênh ngoài hệ thống và tạo một dòng thời gian trao đổi có thể truy vết theo từng ticket. Nguồn: [REQ-0001](../../09-requirements/backlog/REQ-0001-comment-vao-ticket.md).

## Actors / Roles

| Actor / Role | Quyền / Trách nhiệm |
|---|---|
| `Thành viên dự án (đã đăng nhập)` | Actor chính — gửi comment vào ticket; cần quyền `Ticket.Comment.Create` trên ticket |
| `Service ticket` | Enforce permission, kiểm tra trạng thái ticket, lưu `TicketComment`, tăng `commentCount` |
| `Trưởng nhóm vận hành ticket` | Business owner — đưa quyết định cuối về phạm vi feature |

## Main Flow

```mermaid
flowchart TD
    A[Người dùng gửi POST /tickets/id/comments] --> B{Có quyền Ticket.Comment.Create?}
    B -- Không --> E1[403 Ticket.Comment.Forbidden]
    B -- Có --> C{Ticket đang open?}
    C -- Không --> E2[409 Ticket.Comment.TicketNotOpen]
    C -- Có --> D{Nội dung 1..2000 ký tự sau trim?}
    D -- Không --> E3[400 Ticket.Comment.InvalidContent]
    D -- Có --> F[Lưu TicketComment, gán authorId + createdAt, tăng commentCount]
    F --> G[201 Created trả comment kèm id]
```

## APIs / Events / Jobs

| Type | Method / Event / Job | Path / Topic | Mục đích | Payload / Notes |
|---|---|---|---|---|
| API | `POST` | `/tickets/{id}/comments` | Tạo comment text vào ticket đang mở | Request `{ "content": "..." }`; Response 201 `{ id, ticketId, content, authorId, createdAt }` |

> Feature seed này không dùng event/job async. Side effect đồng bộ: tăng `Ticket.commentCount`.

## Data Schema

| Entity / Table | Trường khóa / quan trọng | Quan hệ / Notes |
|---|---|---|
| `TicketComment` | `id (Guid)`, `ticketId`, `authorId`, `content`, `createdAt` | Bất biến sau khi tạo (phạm vi REQ-0001); thuộc aggregate `Ticket` |
| `Ticket` | `id (Guid)`, `status`, `commentCount` | Aggregate root; `commentCount` tăng khi thêm comment |

## Dependencies

| Dependency | Loại | Mục đích | Tác động khi lỗi |
|---|---|---|---|
| Cơ chế permission của service `ticket` | Service (nội bộ) | Kiểm tra `Ticket.Comment.Create` trước khi ghi | Không xác thực được quyền -> phải fail-closed, trả `403`, không tạo comment |
| DB schema `TKT` | DB | Lưu `TicketComment` + cập nhật `commentCount` | Ghi thất bại -> rollback, không tăng `commentCount`, trả lỗi 5xx |

## Business Rules

- Người dùng phải có quyền `Ticket.Comment.Create` trên ticket; enforce ở tầng Application trước khi ghi, không chỉ ẩn nút UI. Xem [BR-001](../../09-requirements/business-rules/BR-001-quyen-comment-ticket.md).
- Chỉ cho comment khi ticket ở trạng thái `open`; ticket `closed`/`archived` bị từ chối.
- Nội dung comment phải dài 1..2000 ký tự sau khi trim khoảng trắng đầu/cuối.
- `authorId` gán theo người dùng hiện tại; `createdAt` gán theo thời điểm server (không tin client).

## Edge Cases & Error Handling

| Case | Hành vi mong đợi | Notes |
|---|---|---|
| Không có quyền `Ticket.Comment.Create` | `403 Forbidden`, mã `Ticket.Comment.Forbidden`, không tạo comment | Ex-1 trong REQ-0001 |
| Ticket không ở trạng thái `open` | `409 Conflict`, mã `Ticket.Comment.TicketNotOpen` | Ex-2 trong REQ-0001 |
| Nội dung rỗng / chỉ khoảng trắng / > 2000 ký tự | `400 Bad Request`, mã `Ticket.Comment.InvalidContent` | Ex-3 trong REQ-0001; trim trước khi đo độ dài (Alt-1) |
| Ghi DB thất bại sau khi qua validation | Rollback, không tăng `commentCount`, trả lỗi 5xx | Đảm bảo tính nhất quán của `commentCount` |

## Code Map

> Path dạng `(seed)` do chưa gắn repo nguồn thật; định vị bằng grep/Glob/Read khi có source. Trỏ chéo về service doc và REQ seed.

| Area | Path / Symbol | Trách nhiệm |
|---|---|---|
| Controller / API | `(seed) src/HttpApi/TicketCommentController` | Nhận `POST /tickets/{id}/comments`, map DTO, trả 201/4xx |
| Service / Logic | `(seed) src/Application/TicketCommentAppService` | Enforce permission, kiểm tra trạng thái + nội dung, lưu comment |
| Data / Entity | `(seed) src/Domain/TicketComment`, `src/Domain/Ticket` | Aggregate `Ticket` + entity `TicketComment`, tăng `commentCount` |
| Service doc | [`services/ticket.md`](../../services/ticket.md) | Tài liệu service `ticket`, anchor `feature-ticket-comment` |

## Test / Verification

- AC-001: thành viên có quyền + ticket `open` + nội dung hợp lệ -> `201 Created`, comment có `id`, `ticketId`, `authorId` đúng, `createdAt` do server gán.
- AC-002: người dùng KHÔNG có quyền `Ticket.Comment.Create` -> `403 Ticket.Comment.Forbidden`, không tạo comment nào.
- Edge: ticket `closed` -> `409 Ticket.Comment.TicketNotOpen`; nội dung 0 ký tự sau trim -> `400 Ticket.Comment.InvalidContent`.

## Known Limitations

- Phạm vi REQ-0001 không hỗ trợ sửa/xóa comment, đính kèm file, mention, hay reply lồng nhau.
- Rate-limit chống spam comment nằm ở tầng gateway, ngoài phạm vi feature này.
- Chưa gắn repo nguồn thật nên Code Map ở dạng `(seed)`; cần file inspection khi có source.

## Changelog

| Version | Date | Workdoc | Summary | Updated By |
|---|---|---|---|---|
| v1.0.0 | 2026-06-11 | — (seed, chưa có workdoc) | Tạo feature doc end-to-end seed cho `ticket.comment` từ REQ-0001 + BR-001 | seed-data |

<!-- END: feature-ticket-comment -->
