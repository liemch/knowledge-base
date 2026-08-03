# Test Guide: <Tên Task / Feature / Bug>

## Phạm vi test

- Feature / requirement: `09-requirements/backlog/REQ-NNNN-*.md` hoặc `services/<service-id>.md`
- Code area: `<repo/service/module>`
- Loại test: Manual / Unit / Integration / E2E / Smoke

## Điều kiện tiên quyết

- `<yêu cầu env / config / dữ liệu>`

## Dữ liệu test

| Tên | Giá trị | Ghi chú |
|---|---|---|
| `<data>` | `<value>` | `<ghi chú>` |

## Các bước kiểm chứng

> Mỗi Acceptance Criteria trong `plan.md` phải có ít nhất 1 bước kiểm chứng ở đây.

| # | Bước | Kết quả mong đợi | Bằng chứng |
|---|---|---|---|
| 1 | `<hành động>` | `<mong đợi>` | `<screenshot / log / test output>` |

## Edge case

| Case | Kết quả mong đợi | Trạng thái |
|---|---|---|
| `<case>` | `<mong đợi>` | Pending / Pass / Fail |

## Lệnh đã chạy

```text
<lệnh và tóm tắt kết quả>
```

## Kết quả

- Trạng thái: Pending / Pass / Fail / Partial
- Ghi chú: `<tóm tắt>`
