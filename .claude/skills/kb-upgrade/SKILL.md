---
name: kb-upgrade
description: >
  Đưa Knowledge Base của team LÊN bản KB-template mới nhất — TỰ ĐỘNG nhận biết 2
  tình huống: (1) MIGRATE — KB cũ team nhận qua ZIP/bản cũ chưa pin version, mang
  DATA (services/docs/features/manifest đã gen) sang chuẩn engine + benchmark mới,
  TÁI DÙNG docs cũ + sửa cho đạt chuẩn (không gen lại từ đầu), tự vá phần thiếu;
  (2) UPGRADE — KB đã pin version + có lineage tới `main`, merge ENGINE mới từ
  `main` về nhánh team, resolve conflict theo ranh giới ENGINE/DATA/MIXED, audit
  gác cổng + vá DATA nếu chuẩn mới khắt khe hơn. Cả 2 chỉ chốt khi audit cuối đạt.
  Dùng khi user nói: "/kb-upgrade", "dùng skill kb-upgrade", "nâng cấp KB",
  "migrate KB", "upgrade KB lên version", "cập nhật KB template", "KB cũ pull bản
  mới về", "đưa KB theo kịp version mới", "pull tính năng KB mới".
  KHÔNG dùng cho: sinh/đồng bộ docs từ code lần đầu (dùng `/kb-generate`),
  implement 1 feature/task/bug (dùng `/kb-feature-task`), chỉ chấm điểm KB hiện tại
  (dùng `/kb-audit`).
metadata:
  short-description: Stub — dispatch Agent(kb-upgrade), vòng lặp checkpoint (plan approve + rollback STOP-CONFIRM)
---

# kb-upgrade — Entry stub (vòng lặp checkpoint quanh `Agent(kb-upgrade)`)

Skill này là **stub mỏng chạy INLINE trong session** (giữ `AskUserQuestion`), cầu nối
duy nhất giữa user thật và orchestrator agent. Toàn bộ logic nghiệp vụ (tự detect
MODE MIGRATE/UPGRADE, SAFETY CONTRACT 3 lớp, resolve ENGINE/DATA/MIXED, vá DATA, audit
gác cổng) đã chuyển sang [`agents/kb-upgrade.md`](../../../agents/kb-upgrade.md) — agent
đó chạy trong **context cô lập riêng** nên **KHÔNG có `AskUserQuestion`**. Mọi gate
duyệt-thật (duyệt plan, xác nhận rollback) chỉ có thể xảy ra TRƯỚC dispatch hoặc SAU
khi agent kết thúc turn — đây là lý do skill này tồn tại như tầng hỏi-thật duy nhất.

`reference.md` (phụ lục ENGINE/DATA/MIXED path list + biến thể tag-based) **không đổi**
— vẫn là phụ lục tham khảo độc lập cho `agents/kb-upgrade.md` đọc khi cần, không nằm
trong luồng chính đã đổi ở đây.

## Quy trình

1. **Nhận request của user** ("dùng skill kb-upgrade", "nâng cấp KB", `--dry-run`…).
2. **Dispatch `Agent(kb-upgrade)`** qua tool `Agent`, truyền nguyên văn request của
   user làm prompt.
3. **Đọc báo cáo agent trả về**, parse dòng `STATUS:` cuối cùng:
   - **`STATUS: DONE`** → relay `SUMMARY` cho user nguyên vẹn. **KẾT THÚC.**
   - **`STATUS: NEEDS_APPROVAL`** → đọc `CHECKPOINT` + `QUESTION`, rồi:
     - `CHECKPOINT: upgrade-plan` / `migrate-plan` → trình bày plan cho user (merge gì,
       conflict dự kiến, ranh giới ENGINE/DATA/MIXED, rủi ro), hỏi duyệt bằng
       `AskUserQuestion` nếu là lựa chọn rõ ràng ("approve / chỉnh sửa / huỷ"), hoặc
       trình bày text nếu cần phản hồi mở.
     - **`CHECKPOINT: rollback-confirm` → ĐÂY LÀ GATE AN TOÀN** (đứng ngay trước
       `git reset --hard`). **PHẢI trình bày NGUYÊN VĂN checklist STOP-CONFIRM 4 ô**
       mà agent trả về trong `QUESTION` cho user đọc kỹ — **KHÔNG rút gọn, KHÔNG tóm
       tắt, KHÔNG bỏ bớt ô nào** của checklist này — rồi mới hỏi xác nhận. Đây là lớp
       cuối trước một thao tác phá huỷ không thể hoàn tác dễ dàng; sai sót ở bước relay
       này có thể khiến user duyệt mù một lệnh họ chưa thực sự đọc đủ.
     - **`CHECKPOINT: nested:<agent>:<checkpoint>`** (vd
       `nested:kb-generate:manifest-review`) → đây là gate của một **agent con**
       mà `agents/kb-upgrade.md` dispatch nội bộ (`Agent(kb-generate)` hoặc
       `Agent(kb-audit)`) và bubble-up nguyên văn lên vì bản thân nó không có
       `AskUserQuestion`. Xử lý **giống hệt** một `NEEDS_APPROVAL` bình thường:
       trình bày `QUESTION` (đã được forward nguyên văn từ agent con) cho user,
       hỏi duyệt bằng `AskUserQuestion` nếu là lựa chọn rõ ràng, hoặc trình bày
       text nếu cần phản hồi mở — **KHÔNG cần biết chi tiết nội bộ của
       `<agent>`/`<checkpoint>`, chỉ cần relay đúng**. Sau khi có quyết định của
       user, dispatch LẠI `Agent(kb-upgrade)` với prompt viết rõ dạng lồng:
       `"Resume checkpoint nested:<agent>:<checkpoint> với quyết định:
       <câu trả lời của user>"` — để `agents/kb-upgrade.md` biết re-dispatch
       đúng xuống agent con (`<agent>`) kèm checkpoint gốc (`<checkpoint>`) và
       tiếp tục đúng chỗ nó đang dừng (không chạy lại từ đầu).
     Với các `CHECKPOINT` phẳng (`upgrade-plan`/`migrate-plan`/`rollback-confirm`),
     sau khi có quyết định của user → **dispatch LẠI `Agent(kb-upgrade)`** với
     prompt: `"Resume from checkpoint <CHECKPOINT>, user decision: <câu trả lời
     của user>"`. Quay lại bước 3.
   - **`STATUS: CONTINUE`** → interrupt kỹ thuật giữa chừng, không phải approval gate.
     Dispatch lại ngay: `"Resume from checkpoint <NEXT_CHECKPOINT>, no user input
     needed"`. Quay lại bước 3.
4. **Lặp lại bước 2-3** cho tới khi nhận được `STATUS: DONE`.

## Vì sao kiến trúc này

`Agent(kb-upgrade)` cần context cô lập vì nó chạy git phá huỷ + orchestrate nhiều agent
khác (`Agent(kb-generate)`, `Agent(kb-audit)`) mà không nên phình context chính. Nhưng
subagent bị chặn cứng `AskUserQuestion` — nên duyệt plan và (quan trọng hơn) xác nhận
rollback trước khi xoá trắng công chưa-commit của đồng đội PHẢI đi qua tầng skill này,
nơi duy nhất còn quyền hỏi user thật. Vì lý do tương tự, nếu `Agent(kb-generate)` hay
`Agent(kb-audit)` (được `kb-upgrade` dispatch nội bộ) tự chạm một gate cần duyệt, gate
đó cũng bubble-up qua `kb-upgrade` rồi lên tới đúng tầng skill này (`CHECKPOINT:
nested:<agent>:<checkpoint>` — xem bước 3).

## Hard rules

- **`rollback-confirm` là gate AN TOÀN, không phải formality.** Không tự động
  "OK để tôi confirm luôn" thay user — luôn trình bày checklist đầy đủ và chờ xác nhận
  thật trước khi dispatch lại với quyết định approve.
- KHÔNG tự quyết thay user ở bất kỳ `NEEDS_APPROVAL` nào.
- Nếu agent trả về format không đúng giao thức `STATUS:` → báo lỗi cho user, không đoán
  mò trạng thái tiếp theo.
