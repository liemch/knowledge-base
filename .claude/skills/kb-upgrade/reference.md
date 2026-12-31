# Ranh giới ENGINE / DATA / MIXED — bản đồ rủi ro cho `/kb-upgrade`

> **Vì sao cần file này:** một KB-template dùng chung được nhiều team clone về điền tri
> thức dự án rồi đi nhánh riêng. Khi upstream nâng cấp engine, `/kb-upgrade` phải biết
> path nào là **của upstream** (áp thẳng được) vs path nào là **tri thức của team** (phải
> giữ). File này là bản đồ đó. `/kb-upgrade` đọc nó để phân loại từng thay đổi trong plan.
>
> **Lưu ý:** đây KHÔNG phải tường cấm. Opus tự chủ apply cả 3 nhóm; ranh giới chỉ là
> **thang độ rủi ro** — ENGINE áp thẳng (rủi ro thấp), DATA/MIXED cần merge thông minh +
> nêu rõ trong plan để con người approve. Rào chắn an toàn thật là audit 2 lớp + rollback.

---

## 1. ENGINE — upstream sở hữu (rủi ro thấp — `/kb-upgrade` áp thẳng)

Đây là "bộ máy" chạy KB. Team chỉ *dùng*, không sửa. Upstream nâng cấp → áp thẳng được.

| Path | Là gì |
|---|---|
| `_meta/scripts/*.py` `*.sh` | Toàn bộ pipeline: scan-code, add-anchors, gen-knowledge, diff-manifest, kb-benchmark, kb-sync-status, kb-upgrade-diff, validate-manifest |
| `_meta/manifest.schema.json` | Schema định nghĩa cấu trúc manifest (đổi = breaking → MAJOR) |
| `_meta/benchmark/kb-expectations.yml` | Chuẩn chấm điểm benchmark (9 check, trọng số) + `suite_version` (nguồn engine version) |
| `_meta/kb-capability-map.yml` | Bản đồ năng lực so base |
| `_meta/*.example.yml` | Mẫu config (scan-config.example, kb-sync-state.example, kb-version.example) |
| `.claude/skills/*/SKILL.md` | Tất cả skill: kb-audit, kb-upgrade, kb-generate, kb-feature-task, kb-review, kb-implement-from-req, kb-which-service, kb-commit, kb-sync-* |
| `.claude/agents/*` + `agents/*.md` `*.sh` | Tất cả subagent + orchestrator |
| `.agents/skills`, `.codex/agents/kb-*.toml` | Liên kết skill và vai trò KB của Codex. Giữ nguyên cấu hình Codex riêng của team. |
| `.claude/hooks/*` | Hook (vd block-git-at-root.sh, check-cross-file-sync.sh) |
| `_templates/**` | Mọi template fill-in-the-blank |
| `playbooks/*` | add-feature, add-migration, add-rpc-method |
| `docs/benchmark.md` | Rubric 10 tiêu chí |
| `scripts/init-knowledge.sh` | Initializer (in-place, personalizes a fresh clone) |
| `_sync/drive/outbound/scripts/*` `*.schema.json` | Engine của Drive sync |
| `.claude/skills/kb-upgrade/reference.md` | Chính file này (bản đồ ranh giới) |

---

## 2. DATA — team sở hữu (upgrade KHÔNG ghi đè mù; phải sống sót upgrade)

Tri thức riêng của từng dự án. `/kb-upgrade` chỉ đụng khi engine mới *bắt buộc* DATA đổi
theo (vd schema mới), và khi đó phải **merge thông minh giữ nội dung team + nêu rõ trong plan**.

| Path | Là gì |
|---|---|
| `_meta/manifest.yml` | Index thật của dự án (services/features/…) |
| `_meta/config/scan-config.yml` | Wire vào codebase thật của team |
| `_meta/state/kb-sync-state.yml` | Checkpoint scan/sync docs của team (init/resume/sync — KHÔNG phải version upgrade) |
| `_meta/versions/kb-version.yml` | **Pin engine version KB + lịch sử upgrade** (file `/kb-upgrade` đọc & bump; tách hẳn khỏi kb-sync-state.yml) |
| `_meta/snapshots/*` | Bản quét code (đã gitignore) |
| `_meta/upgrade-evidence/*` | Audit trail mỗi lần upgrade (before/after/report) |
| `services/<id>.md` | Tài liệu service thật (trừ `_template.md`, `README.md`) |
| `docs/features/*.md` | Feature doc thật |
| `09-requirements/backlog/*` `business-rules/*` `traceability-matrix.md` | REQ/BR thật (trừ `_templates/`, `README.md`) |
| `10-adr/ADR-*.md` | ADR thật của team (trừ `_template.md`, `README.md`) |
| `runbooks/RB-*.md` | Runbook thật (trừ `_template.md`, `README.md`) |
| `diagrams/*.md` | Sơ đồ thật (trừ `_template.md`, `README.md`) |
| `workdocs/**` | Scratchpad per-task |
| `CHANGELOG.md` | **Log thay đổi tài liệu của DỰ ÁN** (reset khỏi engine history lúc scaffold). Lịch sử phát triển ENGINE nằm ở `origin/main` (git) — `/kb-upgrade` chỉ **append 1 dòng `[Unreleased]`** cho lần upgrade, TUYỆT ĐỐI không đè lại bằng CHANGELOG engine của upstream (sẽ trộn 2 log — chính bug này) |
| `CLAUDE.local.md` | Override cá nhân (đã gitignore) |
| `_sync/drive/outbound/state/*` `inbound/*` | State sync runtime của team |

> Quy tắc tách: trong các thư mục trên, file `_template.md` / `README.md` thuộc **ENGINE**
> (upstream ship khung), còn file nội dung thật (`<id>.md`, `ADR-*.md`, `RB-*.md`) thuộc DATA.

---

## 3. MIXED — vừa engine vừa team (merge thông minh, nêu rõ phần nào của ai)

Upstream ship **khung scaffold**, team **điền nội dung thật vào**. Đè thẳng sẽ mất nội
dung team; bỏ qua thì team không nhận cải tiến cấu trúc. → Opus merge thông minh: giữ phần
team, áp phần cấu trúc/heading mới của upstream, **nêu tách bạch trong plan + report**.

| Path | Vấn đề | Quy tắc |
|---|---|---|
| `00-14*.md` (taxonomy) | Upstream ship khung + heading chuẩn; team điền nội dung kiến trúc/flow/permission thật | Giữ nội dung team; chỉ áp heading/cấu trúc mới của upstream (append, không xoá) |
| `CLAUDE.md` / `AGENTS.md` | Rule vận hành chung (engine) + vài bảng team tự thêm (service map, ownership) | Áp phần rule chung của upstream; giữ bảng team điền |
| `README.md` (root) | Vừa hướng dẫn dùng engine, vừa mô tả dự án | Giữ phần mô tả dự án; áp phần hướng dẫn engine |
| `AUTOMATION.md` | Mô tả flow engine (phần lớn) | Engine-owned phần lớn — áp thẳng, giữ ghi chú team nếu có |
| `_sync/drive/outbound/drive-sync.yml` | Config sync — field engine + field team (folder ID) | Giữ folder ID của team; áp field cấu trúc mới |

**Nguyên tắc:** thứ gì upstream đổi *cấu trúc* (heading, schema, format) → áp dạng additive,
KHÔNG xoá nội dung team. Conflict thật sự không quyết được → đánh dấu rõ cho người, không nuốt im.

---

## Liên quan
- `.claude/skills/kb-upgrade/SKILL.md` — skill đọc file này để phân loại thay đổi.
- `_meta/versions/kb-version.yml` — pin engine version + lịch sử (trục version upgrade).
- `_meta/state/kb-sync-state.yml` — checkpoint gen/sync docs (trục KHÁC — đừng lẫn).
