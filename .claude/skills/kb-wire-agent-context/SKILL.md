---
name: kb-wire-agent-context
description: >
  Sinh "operating manual" cho workspace ngoài knowledge-base: `.claude/`+`CLAUDE.md`
  curated cho workspace root và mỗi repo cạnh KB (2 agent read-only + hook KB-first,
  trỏ ngược về KB), rồi sinh dev-skills TỐI ƯU THEO STACK cho mỗi repo
  (`gen-repo-skills.py` — stack-profile + skill add-feature/update-feature/verify/
  implement-req + rule path-scoped), và cuối cùng dispatch coding-subagent (≤4, đọc
  code THẬT bằng grep/read trực tiếp) để tinh chỉnh body rule/stack-profile cho đúng
  convention của từng repo. Dùng khi user nói: "gen agent-context", "wire dev-skills
  cho repo", "/kb-wire-agent-context", "sinh .claude cho workspace", "tạo CLAUDE.md
  cho repo", "refresh dev-kit". Thường chạy SAU `kb-synthesize` (idempotent — chỉ gen
  nơi còn thiếu / còn drift), có thể chạy standalone hoặc được dispatch từ agent
  `kb-generate` (Segment B). KHÔNG dùng cho: chạy pipeline scan (`kb-scan`), duyệt
  feature/sinh docs (`kb-synthesize`), audit cuối cùng (`/kb-audit`).
metadata:
  short-description: Stub — dispatch Agent(kb-generate) (MODE: WIRE-ONLY) 1 lần, relay SUMMARY cuối cùng cho user
---

# kb-wire-agent-context — Entry stub (dispatch 1 lần, không vòng lặp)

Skill này là **stub mỏng chạy INLINE trong session**, cầu nối giữa user và orchestrator
agent. Toàn bộ logic nghiệp vụ (Bước 1 gen agent-context curated cho workspace root + mỗi
repo → Bước 2 gen dev-skills tối ưu theo stack qua `gen-repo-skills.py` → Bước 3 fan-out
coding-subagent tinh chỉnh theo convention thật của từng repo) đã chuyển vào
[`agents/kb-generate.md`](../../../agents/kb-generate.md) (nhánh `MODE: WIRE-ONLY`) —
`kb-generate` giờ tự làm luôn phần wire nội bộ, không còn dispatch 1 agent
`kb-wire-agent-context` riêng nữa. Agent đó chạy trong **context cô lập riêng** (không
phải skill inline), tránh xả toàn bộ tool-call script + fan-out writer/coding-subagent
vào context chung của phiên làm việc.

Luồng này **không có hard approval gate mid-run** (đã xác nhận — gate mềm duy nhất trong
nhánh `MODE: WIRE-ONLY` của `agents/kb-generate.md`, "team đã có file → skip", chỉ được
NÊU trong SUMMARY để user tự quyết refresh ở lượt sau, không chặn turn hiện tại). Vì vậy
skill này **không cần vòng lặp checkpoint** — agent luôn kết thúc bằng `STATUS: DONE`
sau đúng 1 lần dispatch.

## Quy trình

1. **Dispatch `Agent(kb-generate)`** qua tool `Agent`, với prompt bắt đầu bằng dòng
   `MODE: WIRE-ONLY`, theo sau là nguyên request/context của user (gen agent-context +
   dev-skills cho workspace, hoặc context truyền từ `kb-generate` khi được gọi làm bước
   con):
   ```
   MODE: WIRE-ONLY
   <nguyên văn request của user>
   ```
2. **Đọc dòng cuối `STATUS: DONE` + `SUMMARY:`** mà agent trả về → relay `SUMMARY` (agent-
   context đã tạo ở đâu/nơi nào `skip (team file)`, dev-skills đã sinh cho repo nào + bộ
   skill nào được chọn, refine đã chạy cho repo nào — kèm gợi ý chạy `/kb-audit` tiếp)
   cho user, **KẾT THÚC**.

## Vì sao kiến trúc này

`Agent(kb-generate)` chạy trong context cô lập riêng để fan-out writer/coding-subagent
(≤4 bản mỗi đợt, mỗi bản sở hữu đúng 1 repo) mà không làm phình context chính của phiên
làm việc hiện tại. `kb-generate` giờ tự làm luôn phần wire nội bộ (không còn dispatch
agent `kb-wire-agent-context` riêng) vì wire vốn dĩ chỉ là 1 bước con (Segment B) của
cùng pipeline "sinh KB" mà `kb-generate` đã là domain owner — skill
`kb-wire-agent-context` chỉ là cổng vào gọn cho user muốn chạy riêng bước wire (dùng
`MODE: WIRE-ONLY` để chạy đúng phần agent-context+dev-skills+refine rồi kết thúc ngay).
