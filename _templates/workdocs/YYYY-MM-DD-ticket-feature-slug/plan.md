# Plan: <Tên Task / Feature / Bug>

## Context Pack

- Feature chính: `09-requirements/backlog/REQ-NNNN-*.md` hoặc feature doc liên quan
- Feature liên quan:
  - `<đường dẫn doc liên quan>`
- Workdocs liên quan:
  - `workdocs/<task-gần-đây-cùng-feature-slug>/`
- Service sở hữu (tra `_meta/manifest.yml`):
  - `services/<service-id>.md`
- Code area dự kiến chạm:
  - `<repo-hoặc-service>/<module>`

## Freshness (HEAD Commit)

> Freshness dựa trên `git rev-parse HEAD` của repo source. KHÔNG dùng MCP index.
> Lấy commit: `git -C <đường-dẫn-repo-source> rev-parse HEAD`.

| Repo / Service | Branch | HEAD Commit | Trạng thái | Ghi chú |
|---|---|---|---|---|
| `<repo>` | `<branch>` | `<sha từ git rev-parse HEAD>` | Fresh / Stale / N/A | `<ghi chú>` |

## Goal

<Task này phải đạt được điều gì — 1-2 câu mô tả behavior cần đạt.>

## Scope

- Trong scope: `<các hạng mục>`
- Ngoài scope: `<các hạng mục>`

## Acceptance Criteria

- [ ] `<tiêu chí 1>`
- [ ] `<tiêu chí 2>`

## Implementation Plan

> Mỗi bước PHẢI có `-> verify:` mô tả cách kiểm chứng bước đó.

1. `<bước>` -> verify: `<cách kiểm chứng>`
2. `<bước>` -> verify: `<cách kiểm chứng>`

## Risks / Open Questions

- `<rủi ro hoặc câu hỏi mở>`

## Docs Sync Plan

> Map thay đổi sang taxonomy 00-14 của knowledge-base. Chỉ liệt kê file thực sự cần đổi.

- Feature / requirement doc cần cập nhật: `09-requirements/backlog/REQ-NNNN-*.md` hoặc `services/<service-id>.md`
- Stable docs cần kiểm tra:
  - `01-architecture.md` — nếu đổi cách hệ thống wiring / thêm service-dependency
  - `03-conventions.md` — nếu thay đổi convention code/naming/pattern
  - `06-integrations.md` — nếu thêm/đổi integration với hệ thống ngoài
  - `12-api-catalog.md` — nếu thêm/đổi endpoint / RPC / event contract
  - `13-data-dictionary.md` — nếu đổi table / column / đánh dấu PII
  - `14-events.md` — nếu thêm/đổi event / topic published
- Anchor / manifest cần cập nhật: `_meta/manifest.yml#features` (nếu là feature mới)
- Không cần đổi stable docs → ghi rõ lý do tại đây.
