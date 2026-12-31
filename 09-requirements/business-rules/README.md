# Business Rules — BR-xxx.md

> Rule độc lập, tách khỏi REQ chính khi:
> - Apply cho ≥ 2 feature (cross-cutting)
> - Logic đủ phức tạp để tách
> - Có khả năng thay đổi độc lập với feature

## Quy tắc

1. **Filename:** `BR-NNN-<slug>.md` (3 chữ số đủ — rule ít hơn REQ).
2. **Mỗi BR có frontmatter** với `applies_to.bounded_contexts/services/entities`.
3. **REQ link tới BR** qua field `business_rules: [BR-NNN]` trong frontmatter REQ.
4. **Không inline** business rule trong REQ nếu đã có BR — link `[[BR-xxx]]`.

## Khi nào tạo BR riêng vs inline trong REQ?

| Tiêu chí | Tách BR riêng | Inline REQ |
|----------|---------------|------------|
| Apply ≥ 2 feature | ✅ Tách | ❌ |
| Rule có công thức / threshold | ✅ Tách (dễ update) | ❌ |
| Compliance / legal driven | ✅ Tách (audit trail) | ❌ |
| Đơn giản (1 if-else) | ❌ | ✅ |
| Specific cho 1 REQ duy nhất | ❌ | ✅ |

## Categories

| Category | Ý nghĩa | Ví dụ |
|----------|---------|-------|
| `validation` | Kiểm tra dữ liệu hợp lệ | "Email phải đúng format" |
| `calculation` | Công thức tính | "Effort = man_day × 8h × rate" |
| `authorization` | Ai được phép làm gì | "Chỉ Department Head được approve ticket" |
| `workflow` | Quy trình bước | "Ticket phải Draft → Submit → Review → Approve" |
| `constraint` | Ràng buộc dữ liệu / nghiệp vụ | "Một Employee chỉ thuộc 1 Department" |
| `policy` | Chính sách tổ chức | "Retention log 90 ngày" |

## Vòng đời

```
draft → active → deprecated → superseded
```

- `deprecated`: vẫn còn dùng, không khuyến khích — kế hoạch retire.
- `superseded`: đã thay bằng BR mới (link `superseded_by`).

## Tạo BR mới

```bash
cp 09-requirements/_templates/business-rule.md.template \
   09-requirements/business-rules/BR-042-effort-calculation.md
```

## Phụ thuộc

- Reverse lookup REQ → BR: grep `business_rules:` trong `backlog/REQ-*.md`
- Forward lookup BR → REQ: field `referenced_by_requirements` trong BR frontmatter (cập nhật khi REQ thêm reference).
