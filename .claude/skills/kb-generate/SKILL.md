---
name: kb-generate
description: >
  Sinh / cập nhật / đồng bộ toàn bộ Knowledge Base từ codebase — orchestrate
  luồng scan → wire config → pipeline → review feature → docs/features → audit,
  CÓ checkpoint resume + sync theo git commit. Dùng khi user nói:
  "generate knowledge", "/kb-generate", "scan codebase to KB",
  "sinh knowledge base", "scan & audit codebase", "tạo knowledge base từ code",
  "onboard codebase vào KB", "scan toàn bộ repo", "sync knowledge", "resume scan",
  "kb có cần cập nhật không", "code đổi rồi sync lại docs", "check kb sync".
  KHÔNG dùng cho: implement 1 feature/task (dùng `/kb-feature-task`), chấm 1 doc
  lẻ (dùng `/kb-audit`), hỏi 1 câu về code (dùng agent `kb-explore`).
metadata:
  short-description: Stub — dispatch Agent(kb-generate), vòng lặp checkpoint hỏi user thật khi NEEDS_APPROVAL
---

# kb-generate — Entry stub (vòng lặp checkpoint quanh `Agent(kb-generate)`)

Skill này giờ là một **stub mỏng chạy INLINE trong session** (giữ `AskUserQuestion`)
đóng vai trò **cầu nối duy nhất giữa user thật và orchestrator agent**. Toàn bộ logic
nghiệp vụ (mode INIT/RESUME/SYNC, scan → synthesize → wire-agent-context → audit) đã
chuyển sang [`agents/kb-generate.md`](../../../agents/kb-generate.md) — agent đó chạy
trong **context cô lập riêng** nên **KHÔNG có `AskUserQuestion`** (bị chặn cứng dù có
khai trong `tools:`). Vì vậy mọi lần cần hỏi-thật user (duyệt feature đề xuất…) agent
BẮT BUỘC kết thúc turn và trả lại cho đúng skill này — đây là lý do kiến trúc tồn tại:
**session gọi mình mới có quyền hỏi user thật; agent con chỉ có thể dừng và báo cáo.**

> **Không tự suy diễn thay user.** Skill này KHÔNG được tự quyết định hộ các câu hỏi
> `NEEDS_APPROVAL` (vd tự chọn cách gom feature) — luôn hỏi user thật rồi mới dispatch
> lại.

## Quy trình

1. **Nhận request của user** (mới muốn scan lần đầu, hay resume, hay chỉ hỏi "kb có
   cần sync không" — Agent tự detect MODE INIT/RESUME/SYNC ở Bước S của nó, skill này
   KHÔNG cần tự phân biệt trước).
2. **Dispatch `Agent(kb-generate)`** qua tool `Agent`, truyền nguyên văn request của
   user làm prompt (lần đầu không có checkpoint/decision gì thêm).
3. **Đọc báo cáo agent trả về**, tìm dòng `STATUS:` ở cuối, parse đúng 1 trong 3 giá
   trị:
   - **`STATUS: DONE`** → relay `SUMMARY` cho user nguyên vẹn (verdict audit, feature
     đã duyệt, REQUIRED FIXES nếu có, offer ADR/runbook…). **KẾT THÚC** — không dispatch
     thêm.
   - **`STATUS: NEEDS_APPROVAL`** → đọc `CHECKPOINT` + `QUESTION`. Hỏi user **THẬT**:
     - Câu hỏi có dạng lựa chọn rõ ràng (vd "duyệt plan as-is / chỉnh sửa / huỷ") →
       dùng tool `AskUserQuestion`.
     - Câu hỏi mở (vd duyệt danh sách N feature đề xuất, cách gom nhóm tuỳ ý) → trình
       bày `QUESTION` rõ ràng bằng text cho user đọc, chờ câu trả lời tự nhiên.
     Sau khi có quyết định của user → **dispatch LẠI `Agent(kb-generate)`** với prompt:
     `"Resume from checkpoint <CHECKPOINT>, user decision: <câu trả lời của user>"`.
     Quay lại bước 3.
   - **`STATUS: CONTINUE`** → đây là interrupt kỹ thuật giữa chừng (không phải approval
     gate — vd hết turn giữa 1 phase dài). Dispatch lại ngay, KHÔNG cần hỏi user:
     `"Resume from checkpoint <NEXT_CHECKPOINT>, no user input needed"`. Quay lại bước 3.
4. **Lặp lại bước 2-3** cho tới khi nhận được `STATUS: DONE`.

## Vì sao kiến trúc này (đọc nếu cần biết lý do)

`Agent(kb-generate)` chạy trong context cô lập riêng để tận dụng isolation + có thể
dispatch `Skill`/`Agent(...)` khác tự do (kb-scan, kb-synthesize, kb-wire-agent-context,
kb-audit, kb-explore, kb-benchmark-judge, kb-adr-author, kb-runbook-author) mà không
làm phình context chính. Nhưng nền tảng Claude Code **chặn cứng `AskUserQuestion`** bên
trong mọi subagent — không có cách nào agent con dừng giữa chừng để hỏi thật. Do đó mọi
gate duyệt-thật của người dùng chỉ có thể xảy ra **TRƯỚC khi dispatch** hoặc **SAU khi
agent trả báo cáo cuối** — không bao giờ ở GIỮA một lần dispatch. Skill stub này (chạy
inline, giữ đủ quyền hỏi user) là tầng DUY NHẤT đảm nhiệm việc đó; agent con chỉ báo cáo
qua giao thức `STATUS:`.

## Hard rules

- KHÔNG tự quyết thay user ở bất kỳ `NEEDS_APPROVAL` nào — luôn hỏi thật.
- KHÔNG chỉnh sửa `QUESTION`/`SUMMARY` agent trả về theo ý riêng khi relay cho user —
  giữ đủ thông tin để user quyết định đúng.
- Nếu agent trả về format không đúng giao thức `STATUS:` → báo lỗi cho user, không đoán
  mò trạng thái tiếp theo.
