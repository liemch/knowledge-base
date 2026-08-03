# Requirement Templates

> Mẫu fill-in-the-blank cho PM/BA viết yêu cầu. Agent cũng dùng để convert từ docx/xlsx (qua inbound sync).

## Templates

| File | Khi nào dùng | Output target |
|------|--------------|---------------|
| [`srs.md.template`](./srs.md.template) | Đặc tả 1 feature đầy đủ (chi tiết nhất) | `backlog/REQ-NNNN-<slug>.md` |
| [`user-story.md.template`](./user-story.md.template) | Story Agile ngắn gọn (As a / I want / So that) | `backlog/REQ-NNNN-<slug>.md` hoặc inline trong SRS |
| [`use-case.md.template`](./use-case.md.template) | Use case có actor + flow + alternative + exception | `backlog/REQ-NNNN-<slug>.md` |
| [`acceptance-criteria.md.template`](./acceptance-criteria.md.template) | Chỉ AC, nếu đã có REQ và muốn bổ sung AC sau | Append vào REQ-NNNN.md |
| [`business-rule.md.template`](./business-rule.md.template) | Rule cross-feature (nhiều REQ tham chiếu) | `business-rules/BR-NNN-<slug>.md` |

## Chọn template nào?

```
Bạn đang mô tả gì?
├── 1 feature đầy đủ (UI + API + biz logic + AC)        → srs.md.template
├── 1 story sprint (xong trong 1-3 ngày)                → user-story.md.template
├── 1 workflow actor-driven (login, đăng ký, đánh giá)  → use-case.md.template
├── 1 quy tắc dùng chung cho nhiều feature              → business-rule.md.template
└── Bổ sung AC cho REQ đã có                            → acceptance-criteria.md.template
```

## Placeholder convention

- `{{REQ_ID}}` — `REQ-0042`
- `{{SLUG}}` — kebab-case ngắn (`ticket-bulk-evaluate`)
- `{{TITLE}}` — tiếng Việt human-readable
- `{{PRIORITY}}` — `critical` / `high` / `medium` / `low`
- `{{STATUS}}` — `draft` / `reviewing` / `approved` / `in-development` / `done` / `verified` / `rejected` / `archived`
- `{{TARGET_SERVICE}}` — service owner (must match a `services[].id` in `_meta/manifest.yml`)
- `{{BOUNDED_CONTEXT}}` — match `_meta/manifest.yml` `bounded_contexts[].id`
- `{{AUTHOR}}` — email PM/BA
- `{{REVIEWERS}}` — danh sách email reviewers
- `{{DATE}}` — `YYYY-MM-DD`
- `{{SPRINT}}` — sprint ID nếu đã plan (`2026-S22`)

## Quy tắc fill

1. **Frontmatter bắt buộc** — Agent parse YAML frontmatter để build traceability. Đừng xóa field.
2. **Field optional viết `null` hoặc bỏ trống** — đừng để placeholder `{{...}}` chưa fill (validator sẽ fail).
3. **AC phải Given/When/Then** — block khác sẽ bị warning.
4. **Liên kết qua `[[REQ-xxxx]]` hoặc `[[BR-xxx]]`** — chứ không hard-code path.

## Sửa template

- Backward-compat: thêm placeholder mới được, không xóa/đổi tên placeholder cũ.
- Sửa template phải bump version trong frontmatter của template file.
- Test bằng 1 REQ thật trước khi merge.
