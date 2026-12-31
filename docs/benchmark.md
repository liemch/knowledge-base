# Chuẩn benchmark tài liệu AI v2

> **SINGLE SOURCE OF TRUTH — rubric 10/10.** Đây là nơi DUY NHẤT định nghĩa rubric chấm
> điểm tài liệu. Các agent (`agents/kb-benchmark-judge.md`, `agents/kb-auditor.md`)
> KHÔNG được sao chép lại nội dung 10 tiêu chí / Sync Gate / Pass-Fail rule vào file của
> chúng — chỉ được TRỎ về file này. Việc nhân bản bị chặn bởi
> `.claude/skills/kb-review/scripts/check-cross-file-sync.py` (check `RUBRIC-SINGLE-SOURCE`).

Mọi file mô tả service (`services/*.md`) và feature doc phải vượt qua checklist này trước khi được dùng làm source of truth cho Core, DEV hoặc Lead review.

Điểm chuẩn: **10/10 + Sync Gate PASS**.

## Metadata bắt buộc

Mỗi feature doc / service doc nên có metadata gần đầu file:

```markdown
> Source Commit: `<repo>@<commit>`
> Scan Coverage: `<service/module/API/entity đã rà soát>`
> Evidence: `<git commit / file inspection>`
> Last Audited: `YYYY-MM-DD`
```

Nếu chưa có đủ thông tin, ghi `Chưa xác định` và nêu nguồn cần xác minh. `Source Commit` lấy từ `git rev-parse HEAD` của repo nguồn tại thời điểm rà soát.

## A. Business & Flow (3 điểm)

- [ ] **1 điểm - Business Intent:** nêu rõ feature giải quyết bài toán gì, ai cần, tác động nghiệp vụ chính.
- [ ] **2 điểm - Main Flow Mermaid:** có Mermaid flowchart/sequence thể hiện luồng xử lý chính, không dùng ảnh làm source chính.
- [ ] **3 điểm - Actors/Roles:** xác định user/system/role có quyền tương tác, gồm service hoặc job nếu là flow backend.

## B. Data & Integration (3 điểm)

- [ ] **4 điểm - High-level Data Schema:** nêu bảng/entity chính, quan hệ, trường quan trọng; không copy raw SQL/schema dài.
- [ ] **5 điểm - APIs / Events / Jobs:** có method/path/payload mẫu, Kafka/event/job/cron nếu feature dùng async flow.
- [ ] **6 điểm - Dependencies:** liệt kê service/repo/module/Redis/cache/3rd-party/queue liên quan và mục đích phụ thuộc.

## C. Rules & Code Context (4 điểm)

- [ ] **7 điểm - Business Rules:** mô tả rule, validation, state transition, thuật toán hoặc policy quan trọng.
- [ ] **8 điểm - Edge Cases & Error Handling:** nêu timeout, rollback, retry, permission fail, missing data, conflict, network/API fail.
- [ ] **9 điểm - Code Map:** trỏ đúng controller/service/component/entity/file/module liên quan để DEV tìm nhanh.
- [ ] **10 điểm - Token Optimization:** Markdown sạch, ngắn, không raw source code dài, không secrets, không copy log rác.

## Sync Gate

Auditor phải kiểm tra thêm các điều kiện ngoài điểm số:

- [ ] Có `## Changelog` cuối file.
- [ ] Changelog mới nhất trỏ về `workdocs/<task>/` nếu doc được cập nhật từ task/bug/feature cụ thể.
- [ ] Nếu có workdoc liên quan, `handoff.md` và `test-guide.md` tồn tại hoặc lý do thiếu được ghi rõ.
- [ ] Feature doc phản ánh latest stable behavior, không chỉ là execution log.
- [ ] Evidence (git commit / file inspection) không stale so với `Source Commit` đã ghi; xác minh bằng `git rev-parse HEAD` và `grep`/`Read` trên source.

## Pass / Fail rule

- `10/10` + Sync Gate PASS: tài liệu được dùng làm source of truth.
- `< 10/10` hoặc Sync Gate FAIL: tài liệu chưa đạt, Scanner/DEV phải bổ sung trước khi Core/Lead duyệt.
- Không cho điểm lẻ (no partial point): mỗi tiêu chí chỉ được tính điểm khi thỏa mãn cụ thể, ngược lại 0 điểm.

## Auditor output bắt buộc

Auditor phải trả về:

- Score `X/10`
- Status `PASS` hoặc `FAIL`
- bảng từng tiêu chí với evidence/gap
- Sync Gate result
- required fixes cụ thể
- Lead Review Notes: file nào cần đọc trước merge
