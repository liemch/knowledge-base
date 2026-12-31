---
name: kb-dashboard
description: Tạo và mở trang tổng quan KB với dữ liệu mới nhất (phần hay sửa lỗi, tài liệu cần xem lại, REQ, tra cứu feature, hỏi quy tắc nghiệp vụ), rồi tóm tắt điểm đáng chú ý. Dành cho tech lead, PM, BA. Dùng khi user nói "/kb-dashboard", "mở dashboard", "tạo dashboard", "cập nhật dashboard", "xem tổng quan KB", "phần nào hay lỗi nhất", "open dashboard". KHÔNG dùng để chấm điểm KB (dùng `/kb-audit`) hay cập nhật tài liệu theo code (dùng `/kb-generate`).
---

# /kb-dashboard — trang tổng quan KB

Trang là ảnh chụp tại lúc tạo, không tự cập nhật. Mỗi lần gọi skill là tạo lại từ đầu. Skill chỉ đọc KB và
repo source; không sửa tài liệu, không commit.

## Bước 1 — Lấy KB mới

```bash
git status --short && git branch --show-current
git pull --ff-only
```

Chỉ `pull` khi không có file đang sửa và đang ở nhánh chính. Nếu không, hoặc `pull` lỗi (thường do chưa bật
VPN), bỏ qua, làm tiếp và nói rõ trong phần trả lời. Không stash, không đổi nhánh của user.

## Bước 2 — Tạo và mở trang

```bash
python3 _meta/scripts/kb-dashboard.py --fetch --open
```

`--fetch` lấy lịch sử mới của các repo source, không đụng file hay nhánh đang làm. Repo nào không lấy được thì
script in dòng `⚠` và dùng dữ liệu của lần fetch trước. User đang ở xa máy thì bỏ `--open` và gửi file
`_meta/state/kb-dashboard.html`.

## Bước 3 — Tóm tắt

```bash
python3 _meta/scripts/kb-task.py report
```

Trả lời ngắn, chỉ dùng số mà hai lệnh in ra:

- Đường dẫn trang, và dữ liệu mới đến đâu. Có dòng `⚠` thì nói repo nào đang dùng số cũ.
- Tối đa 3 phần hay sửa lỗi nhất, kèm số bài học đã ghi.
- Số tài liệu cần xem lại.
- Một việc nên làm tiếp: phần hay lỗi mà chưa có bài học thì đề nghị soạn bài học nháp; nhiều tài liệu cần xem
  lại thì đề nghị `/kb-generate`. Chờ user đồng ý rồi mới làm.

Nhiều lần sửa lỗi không có nghĩa là người làm phần đó kém: phần được dùng nhiều cũng được sửa nhiều. Không
xếp hạng hay nêu tên người.

## Lưu ý

Trang chứa tên commit, tên file và quy tắc nghiệp vụ của dự án. Không commit, không đưa lên nơi công khai.
