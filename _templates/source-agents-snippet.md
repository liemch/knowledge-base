<!-- Chép phần dưới vào AGENTS.md (hoặc CLAUDE.md) của repo source. Đổi {{KBDIR}} thành đường dẫn tương đối tới KB. -->

## Knowledge base

Dev gõ yêu cầu trực tiếp, không cần REQ. Với mọi thay đổi hành vi (tính năng, sửa bug), agent tự chạy:

1. **Trước khi code:** `python3 {{KBDIR}}/_meta/scripts/kb-task.py before "<cụm từ nghiệp vụ>" "<tên class/API>"`.
   Đưa 2–4 cụm từ. Dòng có ⚠ thì tin code. Yêu cầu trái với quy tắc tìm được thì hỏi dev trước khi code.
2. **Sau khi code, trước khi báo xong:** `python3 {{KBDIR}}/_meta/scripts/kb-task.py after`.
   Báo dev các dòng KB bị sai kèm câu sửa đề xuất. Dev đồng ý thì sửa trong repo KB, đọc `CLAUDE.md` ở đó trước.
3. **Nếu dev cho biết điều code không thể hiện** (lý do, bẫy, quyết định của BA), đề nghị ghi lại:
   `python3 {{KBDIR}}/_meta/scripts/kb-task.py learn <feature> "<bài học>" --ref <ticket>`.

Sửa chữ, format, đổi tên nội bộ thì bỏ qua. Không tìm thấy KB hoặc thiếu Python thì nói rõ rồi làm tiếp.
