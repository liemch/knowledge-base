# Backlog — REQ-xxxx.md

> Mỗi file = 1 requirement. Đặt tên `REQ-NNNN-<slug>.md`.

## Quy tắc

1. **Một REQ, một file.** Đừng gộp nhiều REQ.
2. **Frontmatter chuẩn** — copy từ template (`../_templates/srs.md.template` hoặc `user-story.md.template` hoặc `use-case.md.template`).
3. **Đánh số tăng dần**, không tái sử dụng. Reserve gap khi import batch.
4. **Filename = ID + slug:** `REQ-0042-ticket-bulk-evaluate.md`.

## Cách tạo REQ mới

### Cách 1 — PM/BA viết trực tiếp markdown

```bash
# From the knowledge-base root
cp 09-requirements/_templates/srs.md.template \
   09-requirements/backlog/REQ-0042-ticket-bulk-evaluate.md
# Fill placeholders
```

### Cách 2 — PM/BA viết Drive trước, agent convert

1. Tạo `REQ-0042 - <title>.docx` trong `{{DRIVE_PARENT_FOLDER}}/requirements-from-ba/`.
2. Trigger: "Sync requirements từ Drive về repo" (xem `../_sync/drive/inbound/RUNBOOK.md`).
3. Agent convert docx → markdown + populate frontmatter từ heading/section.
4. Agent tạo PR draft → PM/BA review.

## Trạng thái

Status được lưu trong `frontmatter.status`:

```
draft → reviewing → approved → in-development → done → verified → archived
                          │                        │
                          └─── rejected ◄──────────┘
```

Xem chi tiết: [`../README.md` §4 Vòng đời requirement](../README.md).

## Xem nhanh tất cả REQ

```bash
# List + status
grep -H '^status:' backlog/REQ-*.md | awk -F'[: ]+' '{print $1, $3}'

# Lọc theo status
grep -l 'status: "approved"' backlog/REQ-*.md

# Đếm theo priority
grep -h '^priority:' backlog/REQ-*.md | sort | uniq -c
```

## Phụ thuộc

- Reference business rules ở `../business-rules/BR-NNN-*.md`
- Sau khi implement, link `requirement_ids` trong `_meta/manifest.yml` của feature

## Ví dụ

Khi có REQ đầu tiên thật sự, thêm vào đây 1 sample link để onboard nhanh:

- (chưa có — sẽ điền sau khi sync REQ đầu tiên từ Drive)
