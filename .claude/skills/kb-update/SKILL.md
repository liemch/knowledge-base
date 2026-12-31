---
name: kb-update
description: Lấy cải tiến mới từ bộ KB base về một KB đã clone từ nó (script, skill, hook, template), giữ nguyên tài liệu dự án và phần team đã sửa. Chạy được cả khi KB có `origin` riêng và không chung lịch sử git với base. Dùng khi user nói "/kb-update", "cập nhật từ KB base", "kéo bản mới của template về", "KB base có gì mới", "update KB from base". KHÔNG dùng để cập nhật tài liệu theo code (dùng `/kb-generate`) hay chuyển KB quá cũ sang chuẩn mới (dùng `/kb-upgrade`).
---

# /kb-update — kéo cải tiến từ KB base về

Công cụ ghép ba chiều từng file (base lần trước, base hiện tại, KB này). Tài liệu dự án không bị ghi. Thứ
team đã gỡ không bị đưa lại. File hai bên cùng sửa một chỗ thì để người quyết.

## Bước 1 — Xem có gì mới (không thay đổi gì)

```bash
./_meta/scripts/kb-update.py check
```

- Báo chưa biết base → hỏi user URL, rồi thêm `--source <url hoặc thư mục>`.
- Báo chưa có commit gốc → công cụ đoán bản gần nhất. Cho user xem, đồng ý thì chạy lệnh `pin` nó in ra
  (dùng URL, đừng ghi thư mục trên máy cá nhân vào `kb-base.yml`), rồi commit file đó.
- KB cũ chưa có script này → chạy script của base:
  `python3 <base>/_meta/scripts/kb-update.py --root <KB> check --source <base>`.

Tóm tắt cho user: cải tiến nào đáng chú ý, file nào sẽ cần quyết. Bản mới chứa hook và script chạy trên máy
dev, nên nêu rõ thay đổi ở `.claude/hooks/` và `.claude/settings.json`. **User đồng ý mới sang Bước 2.**

## Bước 2 — Áp dụng trên nhánh riêng

```bash
./_meta/scripts/kb-update.py apply
```

Lệnh yêu cầu không còn thay đổi chưa commit, tạo nhánh `kb-update/<commit>` và không commit gì.

## Bước 3 — Xử lý file cần quyết

Đọc cả hai phía của từng file:

- Có dấu `<<<<<<< this KB` → ghép tay: giữ tuỳ chỉnh có chủ đích của team, nhận phần mới của base.
- Không có dấu → base đã bỏ file mà team đang sửa, hoặc đó là symlink. Mặc định giữ của team.
- Không rõ team cố ý hay không → hỏi user. File team luôn muốn tự giữ → thêm vào `skip` trong `kb-base.yml`.

Đọc lướt phần "Merged": ghép sạch về chữ chưa chắc đúng về nghĩa. Phần mới có nhắc tới skill hay file team đã
gỡ thì bỏ dòng đó.

## Bước 4 — Kiểm tra rồi báo cáo

```bash
./_meta/scripts/validate-manifest.sh
python3 .claude/skills/kb-review/scripts/check-cross-file-sync.py
python3 -m pytest -q
```

Thêm một dòng vào `CHANGELOG.md`. Báo user: nhận gì, giữ gì của team, kiểm tra ra sao. Không commit hay push khi
user chưa yêu cầu. Muốn bỏ: quay lại nhánh cũ sau khi `git restore --staged --worktree .`, rồi xoá nhánh này.
