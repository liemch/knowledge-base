# Service Deep-Dive — `ticket`

<!-- seed-data: purge khi onboard dự án thật (xem /kb-generate Bước 2 · /kb-upgrade M2.0) -->

> Service quản lý vòng đời ticket — owns `ticket-lifecycle`.

> Dữ liệu mẫu (seed). File này minh họa flow REQ -> feature -> service doc -> manifest -> scan pipeline. Không có source code thật phía sau; các block `scan-*` để rỗng do `_meta/scripts/gen-knowledge.py` sở hữu.

> Source Commit: `Chưa xác định` (seed — chưa gắn repo nguồn thật)
> Scan Coverage: `feature ticket.comment (POST /tickets/{id}/comments)`
> Evidence: `seed data — chưa có file inspection trên repo nguồn`
> Last Audited: `2026-06-11`

<!-- ─────────────────────────────────────────────────────────────────
     This file is the canonical reference for ticket.
     Sections are auto-updatable via _meta/scripts/gen-knowledge.py
     — DO NOT rename anchor markers (`<!-- BEGIN: scan-* -->`).
     Free-form sections (§1, §2, §10) are human-maintained.
     ───────────────────────────────────────────────────────────────── -->

## 1. Quick facts

| Property | Value |
|----------|-------|
| Folder / repo | `(seed — chưa gắn repo nguồn)` |
| Runtime | `.NET 8` |
| Primary framework | `ASP.NET Core` |
| DB schema | `TKT` |
| HTTP port (local) | `5101` |
| gRPC port (local) | `none` |
| Route prefix | `/tickets` |
| Owns bounded contexts | `ticket-lifecycle` |

## 2. Responsibilities (in one paragraph)

`ticket` chịu trách nhiệm quản lý vòng đời của ticket và các trao đổi gắn với ticket. Nó owns aggregate `Ticket` và entity `TicketComment`. Trong phạm vi seed này, service cung cấp khả năng thêm comment text vào một ticket đang mở (feature `ticket.comment`). Service được tiêu thụ bởi UI chi tiết ticket và không phụ thuộc service nội bộ nào khác trong phạm vi seed.

## 3. Project / folder layout

```
(seed — chưa gắn repo nguồn)/
├── src/
│   ├── Domain/            # Ticket, TicketComment aggregate + business rules
│   ├── Application/       # TicketCommentAppService (use case tạo comment)
│   └── HttpApi/           # TicketCommentController (POST /tickets/{id}/comments)
├── tests/
└── …
```

> Layout mang tính minh họa cho seed; cập nhật lại khi gắn repo nguồn thật.

## 4. Domain model (this service)

Entity owned bởi service này. Business rule chi tiết sống ở `04-business-domain.md` và `09-requirements/business-rules/`; section này là góc nhìn "code nằm đâu".

| Aggregate / entity | Identity | File | Notes |
|--------------------|----------|------|-------|
| `Ticket` | `Guid` | `(seed)` | Aggregate root; có `commentCount` |
| `TicketComment` | `Guid` | `(seed)` | Bất biến sau khi tạo (phạm vi REQ-0001) |

## 5. HTTP endpoints

<!-- BEGIN: scan-endpoints-ticket -->

> Auto-populated by `_meta/scripts/scan-code.py` + `gen-knowledge.py`. Do not edit between the BEGIN/END markers — your edits will be overwritten.

| Method | Path | Controller | Permission | Notes |
|--------|------|------------|------------|-------|
| _no endpoints scanned yet — run `_meta/scripts/scan-code.py`_ |

<!-- END: scan-endpoints-ticket -->

## 6. Cross-service contracts (gRPC / RPC)

<!-- BEGIN: scan-grpc-ticket -->

| Direction | Service | Method | File |
|-----------|---------|--------|------|
| _no gRPC scanned yet_ |

<!-- END: scan-grpc-ticket -->

## 7. Background workers / jobs

<!-- BEGIN: scan-workers-ticket -->

| Worker class | Schedule | Purpose |
|--------------|----------|---------|
| _no workers scanned yet_ |

<!-- END: scan-workers-ticket -->

## 8. Permissions

<!-- BEGIN: scan-permissions-ticket -->

| Permission key | Action |
|----------------|--------|
| _no permissions scanned yet_ |

<!-- END: scan-permissions-ticket -->

## 9. External clients used by this service

| Client class | External system | File | Notes |
|--------------|-----------------|------|-------|
| _(không có trong phạm vi seed)_ | — | — | — |

## 10. Pitfalls

> Các bẫy mà người mới vào service hay mắc. Một bullet một bẫy; trỏ file hoặc triệu chứng.

- **Kiểm tra permission ở sai tầng** — quyền `Ticket.Comment.Create` phải được enforce ở Application service trước khi ghi, không chỉ ẩn nút trên UI. Xem BR-001.
- **Cho comment vào ticket đã đóng** — phải chặn khi ticket không ở trạng thái `open`, trả `409 Ticket.Comment.TicketNotOpen`.

## Changelog

| Date | Change | Workdoc |
|------|--------|---------|
| 2026-06-11 | Tạo service doc seed `ticket` + feature `ticket.comment` để minh họa pipeline | — (seed, chưa có workdoc) |
