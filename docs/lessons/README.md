# Lessons

Điều mà đọc code không biết được, rút ra từ task đã làm: bẫy đã gặp, lý do của một cách làm lạ, quyết định
của BA. Mỗi feature một file, cùng tên với `docs/features/<feature>.md`.

```bash
./_meta/scripts/kb-task.py learn <feature> "<bài học>" --ref <ticket>
```

`kb-task.py before` tự đưa bài học ra khi có người làm lại feature đó. Chỉ ghi điều dev đã xác nhận.
Bài học không còn đúng thì xoá dòng đó. Quy tắc nghiệp vụ thì ghi vào feature doc, không ghi ở đây.
