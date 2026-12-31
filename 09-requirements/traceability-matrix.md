# Traceability Matrix

> Liên kết **Requirement → Feature → Test → Code path** xuyên suốt vòng đời dự án.
>
> File này hiện tại **manual maintained**. Phase R3 sẽ auto-generate từ `_meta/manifest.yml` + frontmatter REQ.

## 1. Mục đích

- Trả lời nhanh: "REQ-0042 đã implement chưa? Test pass chưa? Đụng file nào?"
- Reverse: "Endpoint `POST /tickets/{id}/comments` xuất phát từ REQ nào? Đáp ứng business rule nào?"
- Coverage: "Trong 100 REQ approved, bao nhiêu đã verified?"

## 2. Forward — REQ → Implementation

| REQ ID | Title | Priority | Status | Feature ID | Bounded ctx | Service | AC count | Tests | Code path | Verified |
|--------|-------|----------|--------|-----------|-------------|---------|----------|-------|-----------|----------|
| REQ-0001 | Comment vào ticket (seed) | high | approved | ticket.comment | ticket-lifecycle | ticket | 2 | — (chưa implement) | — (chưa implement) | — |

> Hàng REQ-0001 là dữ liệu mẫu (seed) minh họa flow, chưa implement code/test thật. Hàng dưới là format tham khảo:

```
| REQ-0042 | Bulk evaluate ticket | high | done | ticket.bulk-evaluate | ticket-lifecycle | ticket-request | 5 | ✅ 5/5 | TicketAppService.cs#BulkEvaluate | ⏳ QA |
```

## 3. Reverse — Feature → REQ

| Feature ID (manifest) | REQ IDs | BR IDs | Last verified |
|----------------------|---------|--------|---------------|
| ticket.comment | REQ-0001 | BR-001 | — (seed, chưa verify) |

## 4. Business Rule coverage

| BR ID | Title | Referenced by REQ | Implemented in feature | Test verified |
|-------|-------|-------------------|------------------------|---------------|
| BR-001 | Quyền thêm comment vào ticket | REQ-0001 | ticket.comment | — (seed) |

## 5. Acceptance Criteria → Test mapping

| REQ ID | AC ID | AC name | Test type | Test file | Test name | Last run | Result |
|--------|-------|---------|-----------|-----------|-----------|----------|--------|
| REQ-0001 | AC-001 | Thành viên có quyền thêm comment vào ticket đang mở | unit | — (seed) | — | — | — |
| REQ-0001 | AC-002 | Từ chối khi người dùng không có quyền | unit | — (seed) | — | — | — |

## 6. Coverage summary (target — Phase R3)

```
┌─────────────────────────────────────────────────────────────┐
│ Requirements                                                │
│   Total REQ:           N                                    │
│   Approved:            N (X%)                               │
│   In development:      N (X%)                               │
│   Done:                N (X%)                               │
│   Verified:            N (X%)                               │
│                                                             │
│ Features                                                    │
│   Linked to REQ:       N / total (X%)                       │
│   Unlinked (legacy):   N                                    │
│                                                             │
│ Acceptance Criteria                                         │
│   Total AC:            N                                    │
│   With auto-test:      N (X%)                               │
│   With manual-test:    N (X%)                               │
│   Not yet verified:    N                                    │
└─────────────────────────────────────────────────────────────┘
```

## 7. Cách dùng

### Khi PM hỏi "feature X có đáp ứng đúng REQ không?"

1. Mở matrix § 2 → tìm REQ ID.
2. Cột "Verified" `✅` → đã verified, link tới test report.
3. Cột "Verified" `⏳` → đang QA, cảnh báo PM chưa nên gold.
4. Cột "Verified" `—` → chưa implement xong.

### Khi dev hỏi "tôi đang fix endpoint X, có break REQ nào không?"

1. § 3 Reverse → tìm Feature ID liên quan endpoint.
2. Lấy danh sách REQ IDs → đọc các REQ đó để hiểu intent.
3. Đối chiếu AC trong REQ với code change → nếu break AC → tạo change request (REQ mới supersede).

### Khi audit hỏi "rule BR-014 áp dụng ở đâu?"

1. § 4 → tìm BR-014.
2. Lấy danh sách REQ + Feature → đọc code path → verify rule có enforce thật không.

## 8. Cập nhật

- **Hiện tại:** manual — khi merge REQ + implement feature, edit file này.
- **Phase R3 (planned):** script `_meta/scripts/build-traceability.py` đọc:
  - `09-requirements/backlog/*.md` (frontmatter)
  - `09-requirements/business-rules/*.md` (frontmatter)
  - `_meta/manifest.yml` (`features[].requirement_ids`)
  - Test result JSON (Vitest + dotnet test output)
  → generate `traceability-matrix.md` tự động.

## 9. Tham chiếu

- Frontmatter convention: [`_templates/srs.md.template`](./_templates/srs.md.template)
- Manifest schema: [`../_meta/manifest.schema.json`](../_meta/manifest.schema.json) (field `requirement_ids`)
- Workflow agent: [`../AUTOMATION.md`](../AUTOMATION.md) § Flow 5
