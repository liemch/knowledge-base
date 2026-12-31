# Kanban — <Tên Task / Feature / Bug>

_Last updated: YYYY-MM-DD HH:mm:ss UTC+07:00_

> Quy tắc:
> - Chỉ **1 task IN PROGRESS** tại một thời điểm cho mỗi task business — không để nhiều task chạy song song.
> - Timestamp format: `YYYY-MM-DD HH:mm:ss UTC+07:00`.
> - Mỗi phase bắt đầu / kết thúc: cập nhật bảng tương ứng trước/sau khi làm.
> - Task bị chặn: ghi `BLOCKED: <lý do>` trong cột Notes, KHÔNG để IN PROGRESS vô thời hạn.
> - KHÔNG đổi ID task sau khi đã tạo.

## BACKLOG

| ID | Task | Priority | Labels | Created At | Updated At | Notes |
| --- | --- | --- | --- | --- | --- | --- |

## IN PROGRESS

> Tối đa 1 dòng cho mỗi task business.

| ID | Task | Started At | Updated At | Assignee | Priority | Expected Done At | Notes |
| --- | --- | --- | --- | --- | --- | --- | --- |

## READY FOR REGRESSION

| ID | Task | Code Finished At | Dev Note / PR Link |
| --- | --- | --- | --- |

## BATCH REGRESSION & QA

| Scope / Module | Checklist / Test Cases | Testing Method | Status | QA / Tester | Bug Found |
| --- | --- | --- | --- | --- | --- |

## DONE

| ID | Task | Completed At | Duration | Verification | Notes |
| --- | --- | --- | --- | --- | --- |

## CANCELLED

| ID | Task | Cancelled At | Reason | Notes |
| --- | --- | --- | --- | --- |
