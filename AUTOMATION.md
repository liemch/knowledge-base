# Automation Guide — Agent Workflow

> **Reference for agent workflows** (anchor markers, manifest, CHANGELOG, workdocs, REQ lifecycle).
> Start at [`CLAUDE.md`](./CLAUDE.md) (agents) or [`README.md`](./README.md) (humans) before diving into this file.
> Read the section for what you are changing, not the whole file: `./_meta/scripts/doc-read.py outline AUTOMATION.md`.

## 1. Tài nguyên tự động hóa hiện có (Phase 1)

| Resource | Mục đích |
|----------|---------|
| [`_meta/manifest.yml`](_meta/manifest.yml) | Machine-readable index — agent đọc ĐẦU TIÊN |
| [`_meta/manifest.schema.json`](_meta/manifest.schema.json) | JSON Schema validate manifest |
| [`_meta/scripts/validate-manifest.sh`](_meta/scripts/validate-manifest.sh) | Validate trước khi commit |
| [`_meta/scripts/add-anchors.py`](_meta/scripts/add-anchors.py) | Tự động insert anchor markers |
| [`_templates/`](_templates/) | Bộ template fill-in-the-blank (feature, service-section, srs, workdocs/ per-task, …) |
| Anchor markers `<!-- BEGIN: id -->` ... `<!-- END: id -->` | Block boundaries để agent biết chỗ insert/replace |
| [`agents/kb-explore.md`](agents/kb-explore.md) | Khám phá code (định vị symbol, callers, impact, call chain, kiến trúc) bằng grep/Glob/Read/git — định vị trước khi đọc/sửa |
| [`CHANGELOG.md`](CHANGELOG.md) | Lịch sử thay đổi |

## 2. Workflow cho Flow 1 — Agent triển khai feature + update knowledge

### 2.1. Đầu vào

Agent nhận task dạng:
> "Thêm endpoint `POST /tickets/{id}/comments` để cho phép user comment vào ticket"

### 2.2. Quy trình bắt buộc

```mermaid
flowchart TB
    A[Nhận task] --> B[Đọc _meta/manifest.yml]
    B --> C[Tìm bounded_context + owner_service phù hợp]
    C --> D[Đọc services/{owner_service}.md]
    D --> E[Đọc playbooks/add-feature.md]
    E --> F[Đọc convention 03-conventions.md]
    F --> G[Implement code trong repo target]
    G --> H[Test build + endpoint reachable]
    H --> I[Copy templates fill placeholders]
    I --> J[Tạo docs/features/{slug}.md + diagrams/{module}.md nếu cần]
    J --> K[Append feature entry vào _meta/manifest.yml, knowledge_anchors trỏ docs/features/{slug}.md]
    K --> L[Update CHANGELOG.md [Unreleased]]
    L --> M[Run _meta/scripts/validate-manifest.sh]
    M --> N{Valid?}
    N -->|no| O[Fix + re-validate]
    N -->|yes| P[Commit + PR]
    O --> M
```

### 2.3. Feature prose sống ở `docs/features/<slug>.md` (không nhúng vào service doc)

Mỗi feature có **đúng một** file prose riêng: `docs/features/<slug>.md`. File này tự mang anchor
in-file `<!-- BEGIN: feature-<slug> -->…<!-- END -->`, và `_meta/manifest.yml#features[].knowledge_anchors`
trỏ vào file đó. **Service doc (`services/<id>.md`) KHÔNG chứa section feature** — nó chỉ giữ output
auto-scan trong các anchor `scan-*`. Copy từ `_templates/feature-doc-e2e.md.template`:

```markdown
# Tên feature
<!-- BEGIN: feature-ticket-comment -->
## Business Intent
(prose feature — flow, business rules, data schema, edge cases…)
<!-- END: feature-ticket-comment -->
```

Rồi trỏ manifest vào file đó:

```yaml
# _meta/manifest.yml
features:
  - id: "ticket.comment"
    knowledge_anchors:
      - file: docs/features/ticket-comment.md
        anchor: feature-ticket-comment
```

**KHÔNG sửa text ngoài anchor block** trong file có sẵn (đặc biệt các block `scan-*` của service
doc — do scanner ghi đè). Khi thêm vào file đã có anchor, chỉ chèn anchor mới, không động content cũ:

```markdown
<!-- BEGIN: existing-anchor -->
... (content cũ — KHÔNG sửa) ...
<!-- END: existing-anchor -->
```

### 2.4. Hard rules cho agent

> Canonical Hard Rules: **[`CLAUDE.md §6`](./CLAUDE.md#6-hard-rules-dont-violate)**. Quy tắc anchor/manifest/CHANGELOG cụ thể:

1. **KHÔNG bao giờ** sửa code ngoài anchor block của feature khác — chỉ thêm anchor mới.
2. **KHÔNG bao giờ** đổi anchor ID đã có — break manifest reference.
3. **PHẢI** thêm entry vào `_meta/manifest.yml` cho feature mới.
4. **PHẢI** thêm entry vào `CHANGELOG.md [Unreleased]`.
5. **PHẢI** chạy `validate-manifest.sh` trước commit.
6. **KHÔNG** auto-merge — luôn tạo PR cho user review.

## 3. Workflow cho Flow 2 — BA/PM Drive → update knowledge (INBOUND)

> **Status:** Phase 1 scaffold ✅ — config + RUNBOOK + scripts skeleton.
> Phase I2 (test với file thật) pending.

Resource:
- Config: [`_sync/drive/inbound/inbound-map.yml`](_sync/drive/inbound/inbound-map.yml)
- Agent runbook: [`_sync/drive/inbound/RUNBOOK.md`](_sync/drive/inbound/RUNBOOK.md)
- Source Drive folder: `{{DRIVE_PARENT_FOLDER}}/requirements-from-ba/` (PM/BA writable)
- Target repo: [`09-requirements/backlog/`](09-requirements/backlog/) và [`09-requirements/business-rules/`](09-requirements/business-rules/)

Quy trình tóm tắt (chi tiết xem RUNBOOK):
```mermaid
flowchart TB
    A[Trigger: user yêu cầu sync] --> B[Pre-flight: validate config + check deps]
    B --> C[Verify Drive folder requirements-from-ba/ ID]
    C --> D[search_files với parentId = subfolder]
    D --> E{File mới hoặc modifiedTime đổi?}
    E -->|no| F[Skip]
    E -->|yes| G[download_file_content]
    G --> H{File type?}
    H -->|.docx| I[docx-to-md.sh → markdown]
    H -->|.xlsx| J[openpyxl → markdown]
    I --> K[extract-frontmatter: detect template + populate YAML]
    J --> K
    K --> L{Conflict check}
    L -->|new| M[Create file]
    L -->|drive newer, repo clean| N[Overwrite]
    L -->|both modified hoặc REQ locked| O[Save to .pending-conflicts/]
    M --> P[Update inbound-state.json]
    N --> P
    O --> P
    P --> Q[Loop next file]
    Q --> R[git branch + PR draft]
    R --> S[Human review + merge]
```

**Hard rules** (xem đầy đủ tại [`CLAUDE.md §6`](./CLAUDE.md#6-hard-rules-dont-violate)):
- KHÔNG dùng `list_recent_files`, `search_files` thiếu `parentId` (vi phạm CLAUDE.local.md Drive scope guard).
- KHÔNG auto-merge PR — luôn human review.
- Conflict scenario C/E → bắt buộc human merge thủ công, không tự ý overwrite.

### 3.0. Dev gõ yêu cầu trực tiếp (không có REQ)

Agent tự chạy `kb-task.py before` trước khi code và `kb-task.py after` khi xong, theo
[`_templates/source-agents-snippet.md`](_templates/source-agents-snippet.md) trong `AGENTS.md` của repo source.
REQ đã duyệt có liên quan sẽ tự hiện trong kết quả `before`. Tech lead xem `kb-task.py report`.

### 3.1. Tách URD/PRD thành REQ

`/kb-analyze-req`: tài liệu gốc nằm ở `09-requirements/sources/<slug>.md`, mỗi AC trích nguyên văn mục nguồn.
Khi BA sửa tài liệu, chạy `req-check.py diff <cũ> <mới>` trước khi ghi đè; `req-check.py check` báo AC nào
không còn khớp nguồn.

## 3.5. Workflow cho Flow 5 — Agent implement feature từ REQ

> **Status:** Phase R1 templates ready. Skill `/kb-implement-from-req` (`.claude/skills/kb-implement-from-req/SKILL.md`) Phase R2.

Khi user nói "implement REQ-0042":

```mermaid
flowchart TB
    A[Nhận REQ-ID] --> B[Đọc 09-requirements/backlog/REQ-NNNN-*.md]
    B --> C{Status = approved?}
    C -->|no| D[STOP — hỏi user xác nhận]
    C -->|yes| E[Đọc business_rules tham chiếu từ frontmatter]
    E --> F[Đọc target_service từ frontmatter]
    F --> G[Đối chiếu AC với code hiện có]
    G --> H{Conflict?}
    H -->|yes| I[Báo user, suggest change request]
    H -->|no| J[Đọc services/SERVICE.md + playbooks/add-feature.md]
    J --> K[Implement code theo convention 03]
    K --> L[Implement test theo Given/When/Then của AC]
    L --> M[Build pass + test pass]
    M --> N[Update _meta/manifest.yml: requirement_ids: REQ-NNNN]
    N --> O[Update REQ frontmatter: status → done]
    O --> P[Update traceability-matrix.md]
    P --> Q[Append CHANGELOG]
    Q --> R[PR + review]
```

**Hard rules** (xem đầy đủ tại [`CLAUDE.md §6`](./CLAUDE.md#6-hard-rules-dont-violate)):
- KHÔNG implement REQ có status `draft` / `reviewing` / `rejected` / `archived` — yêu cầu user xác nhận hoặc move sang `approved`.
- KHÔNG sửa nội dung REQ để khớp với code — nếu code không match REQ → tạo change request supersede.
- Mỗi AC phải có ≥ 1 test ánh xạ.
- `requirement_ids` trong manifest BẮT BUỘC fill khi feature triển khai từ REQ.

## 3.6. Workdocs — scratchpad per-task (lifecycle + retention)

> **Mục đích:** `workdocs/` là không gian làm việc tạm cho từng task/feature/bug đang chạy. Đây là nơi giữ context "task đang làm" (plan, todo, log, test-guide, handoff) — KHÔNG phải stable docs. Stable docs là taxonomy 00-14 + `services/` + `09-requirements/`.

### 3.6.1. Cấu trúc một workdoc

Mỗi task có 1 thư mục: `workdocs/<YYYY-MM-DD>-<ticket-id>-<feature-slug>/` gồm 5 file (copy từ `_templates/workdocs/YYYY-MM-DD-ticket-feature-slug/`):

| File | Vai trò | Điền khi |
|---|---|---|
| `plan.md` | Context Pack + Freshness (HEAD Commit qua `git rev-parse HEAD`) + Goal/Scope/Acceptance Criteria/Implementation Plan (mỗi bước có `-> verify:`)/Risks/Docs Sync Plan | Trước khi code |
| `todos.md` | Kanban 6 cột; chỉ 1 task IN PROGRESS mỗi task business; timestamp `UTC+07:00` | Cập nhật liên tục |
| `log.md` | Nhật ký theo session — không sync sang stable docs | Trong khi làm |
| `test-guide.md` | Mỗi Acceptance Criteria có ≥ 1 bước kiểm chứng | Sau khi code |
| `handoff.md` | Tóm tắt thay đổi + Review Pack + test đã chạy + rủi ro | Trước khi báo done |

- `feature-slug` lấy theo slug của service/REQ liên quan để dễ tra ngược.
- Freshness trong `plan.md` dựa **hoàn toàn** trên `git rev-parse HEAD` của repo source — KHÔNG dựa vào index/graph tooling của bên ngoài.

### 3.6.2. Lifecycle

```mermaid
flowchart LR
    A[Nhận task] --> B["Tạo workdocs/&lt;date&gt;-&lt;ticket&gt;-&lt;slug&gt;/ từ template"]
    B --> C[Điền plan.md + Freshness HEAD]
    C --> D[Code + cập nhật todos.md / log.md]
    D --> E[Điền test-guide.md + handoff.md]
    E --> F[Sync ngược sang stable docs 00-14 / services / manifest]
    F --> G[Update CHANGELOG]
    G --> H[Retention 2-4 tuần → archive / xóa]
```

### 3.6.3. Retention 2-4 tuần

- Workdoc là **ephemeral**: giữ tối đa **2-4 tuần** sau khi task done (đủ thời gian cho regression + review).
- Sau retention: archive (di chuyển ra ngoài repo hoặc nén) hoặc xóa thư mục workdoc. KHÔNG để workdocs tồn đọng vô thời hạn.
- `workdocs/.gitkeep` giữ thư mục gốc — KHÔNG xóa file này.

### 3.6.4. Checklist sync ngược TRƯỚC khi archive/xóa

Trước khi archive hoặc xóa một workdoc, **PHẢI** xác nhận mọi thông tin lâu dài đã sync sang stable docs (nếu còn `[ ]` thì chưa được xóa):

- [ ] Behavior / business rule mới đã sync vào `09-requirements/` hoặc `services/<id>.md`
- [ ] API / RPC / event contract mới đã vào `12-api-catalog.md` / `14-events.md`
- [ ] Thay đổi schema / PII đã vào `13-data-dictionary.md`
- [ ] Thay đổi wiring / integration / convention đã vào `01-architecture.md` / `06-integrations.md` / `03-conventions.md`
- [ ] Feature mới đã có entry trong `_meta/manifest.yml#features`
- [ ] `CHANGELOG.md [Unreleased]` đã có note
- [ ] `handoff.md` đã ghi rõ stable docs nào đổi (hoặc lý do N/A)

Nguyên tắc: log thực thi / debug detail KHÔNG sync; behavior / contract / business rule / edge case / known limitation PHẢI sync trước khi mất workdoc.

### 3.6.5. Execution-tracking — Kanban WIP per-task

> **Mục đích:** theo dõi tiến độ thực thi (work-in-progress) của một task song song với REQ lifecycle status. Board chuẩn là `workdocs/<task>/todos.md` (copy từ `_templates/workdocs/YYYY-MM-DD-ticket-feature-slug/todos.md`) — Kanban 6 cột. Đặt ở đây (không phải `09-requirements/`) vì WIP là trạng thái thực thi ephemeral thuộc workdoc, còn REQ status là trạng thái nghiệp vụ lâu dài thuộc `09-requirements/`.

**Board chuẩn = `workdocs/<task>/todos.md`** với đúng 6 cột (không tự thêm/đổi tên cột):

| Cột | Ý nghĩa | Khi nào chuyển vào |
|---|---|---|
| `BACKLOG` | Task đã bóc nhưng chưa bắt đầu | Khi lên kế hoạch trong `plan.md` |
| `IN PROGRESS` | Đang code/test — **tối đa 1 dòng / task business** | Khi bắt đầu làm |
| `READY FOR REGRESSION` | Code xong, chờ regression/QA | Khi code finished + self-test pass |
| `BATCH REGRESSION & QA` | Đang chạy regression/QA theo scope/module | Khi gom batch để test |
| `DONE` | Hoàn tất + đã verify | Khi verification pass |
| `CANCELLED` | Hủy (out of scope / thay phương án) | Khi quyết định không làm |

**Rule execution-tracking (bắt buộc):**

1. **Chỉ 1 IN PROGRESS / task business** — KHÔNG để nhiều dòng IN PROGRESS song song trong cùng một workdoc. Muốn làm việc khác → chuyển dòng hiện tại sang `READY FOR REGRESSION` / `BLOCKED` trước.
2. **Timestamp UTC+07:00** — mọi cột `Started At` / `Updated At` / `Completed At` / `Cancelled At` dùng format `YYYY-MM-DD HH:mm:ss UTC+07:00`. Dòng `_Last updated:_` ở đầu `todos.md` cập nhật mỗi lần đổi board.
3. **BLOCKED note** — task bị chặn ghi `BLOCKED: <lý do>` trong cột Notes, KHÔNG để IN PROGRESS vô thời hạn. Khi đã block → không tính vào quota "1 IN PROGRESS".
4. **KHÔNG đổi ID task** sau khi tạo (đồng bộ với rule anchor ID — xem §2.4).
5. Cập nhật `todos.md` **liên tục** trong khi làm; không gộp cập nhật về cuối session.

**Quan hệ Kanban (WIP) ↔ REQ lifecycle status (tránh trùng/chỏi):**

Kanban đo *đang code/test tới đâu* (ephemeral, trong workdoc); REQ status đo *trạng thái nghiệp vụ* (lâu dài, trong frontmatter `09-requirements/backlog/REQ-NNNN-*.md`). Hai trục độc lập nhưng phải nhất quán theo bảng ánh xạ — KHÔNG để Kanban DONE mà REQ vẫn `draft`, hoặc REQ `verified` mà Kanban còn IN PROGRESS:

| Kanban (todos.md) | REQ lifecycle (09-requirements §4) | Ghi chú đồng bộ |
|---|---|---|
| `BACKLOG` | `approved` | Task chỉ được bóc khi REQ đã `approved` (xem §3.5 hard rule: không implement REQ `draft`/`reviewing`) |
| `IN PROGRESS` | `in-development` | Khi kéo task vào IN PROGRESS → set REQ `status: in-development` |
| `READY FOR REGRESSION` / `BATCH REGRESSION & QA` | `in-development` | REQ vẫn `in-development` cho tới khi merge + deploy staging |
| `DONE` | `done` | Code merged + deploy staging → REQ `done` |
| (QA pass + UAT pass) | `verified` | QA/PM chuyển REQ `verified`; lúc này workdoc bước vào retention 2-4 tuần (§3.6.3) |
| `CANCELLED` | `rejected` | Hủy task → REQ `rejected` (kèm lý do) |

> Một task business map 1:1 tới một REQ (hoặc một nhóm REQ của cùng feature). REQ status do người/agent cập nhật trong frontmatter; Kanban do người/agent cập nhật trong `todos.md`. Khi đổi một bên, kiểm tra bên kia theo bảng trên trước khi commit. Liên kết REQ ↔ workdoc cụ thể: xem `09-requirements/README.md §11`.

## 4. Workflow cho Flow 3 — Code scan → update knowledge

> **Status:** Phase 1 chưa implement. Roadmap Phase 4.

Khi triển khai sẽ cần:
- `_meta/snapshots/{service}.endpoints.json` — baseline state
- `scripts/scan-endpoints.sh` per service (extract Controller + AppService + DTO)
- Pre-push hook hoặc GitLab CI step verify "code change → knowledge update có sync"
- Diff classifier: new endpoint / removed / renamed / permission changed / DTO field added

## 5. Cách đọc manifest.yml hiệu quả

### 5.1. Tìm feature theo endpoint

```python
import yaml
with open('_meta/manifest.yml') as f:
    data = yaml.safe_load(f)

# Tìm feature có endpoint POST /tickets/{id}/evaluates
target_endpoint = "PUT /tickets/{id}/evaluates"
for feat in data['features']:
    if target_endpoint in feat.get('endpoints', []):
        print(f"Feature: {feat['id']}, owner: {feat['owner_service']}")
        for a in feat['knowledge_anchors']:
            print(f"  Anchor: {a['file']}#{a['anchor']}")
```

### 5.2. Tìm tất cả file knowledge cần đọc khi sửa service

```python
service_id = "ticket-request"
service = next(s for s in data['services'] if s['id'] == service_id)
print("Files to read:")
for f in service['knowledge_files']:
    print(f"  - {f}")
```

### 5.3. Tìm gRPC consumer của 1 method

```python
method = "Employee.GetByUserName"
# Server: tìm service có method này trong grpc_methods_exposed
# Client: tìm features có endpoint là "gRPC {method}" hoặc loop services có grpc_clients
```

### 5.4. Cách GHI 1 entry vào manifest.yml (đừng Read+Edit cả file)

Mọi thao tác đọc ở §5.1-5.3 lọc đúng 1 phần, không nạp cả `manifest.yml` vào
context. Ghi cũng phải theo nguyên tắc đó. Trước đây các agent write-path
(`kb-feature-task`, `kb-adr-author`, `kb-runbook-author`, `kb-generate`,
`kb-init`) phải `Read` toàn bộ manifest rồi `Edit` — vì tool `Edit` bắt buộc
`Read` trước — chi phí này tăng tuyến tính theo số service/feature/adr/runbook
onboard. `./_meta/scripts/manifest-patch.py` giải quyết bằng text-surgery: chỉ
patch đúng 1 entry, agent chỉ cần truyền JSON, không bao giờ thấy nội dung thô
của file.

```bash
# Thêm 1 feature mới (vd dự án B2B CRM: tạo deal trong sales pipeline)
./_meta/scripts/manifest-patch.py append --section features \
  --json '{"id":"deal.create","bounded_context":"sales-pipeline","owner_service":"crm-service"}'

# Sửa vài field của entry đã có (merge nông). Entry có comment bên trong sẽ bị từ chối:
# update ghi lại cả entry nên comment sẽ mất — dùng Read(offset/limit) + Edit cho entry đó.
./_meta/scripts/manifest-patch.py update --section features --id deal.create \
  --json '{"description":"..."}'

# Xoá 1 entry không cần nữa (vd service cũ bị deprecate, hoặc dọn seed khi onboard)
./_meta/scripts/manifest-patch.py remove --section services --id legacy-billing-svc

# Xem trước, không ghi file
./_meta/scripts/manifest-patch.py append --section adrs --json '{...}' --dry-run
```

`--section` chỉ nhận 1 trong 8 key top-level dạng list-keyed-by-id: `services`,
`bounded_contexts`, `features`, `external_dependencies`, `adrs`, `runbooks`,
`data_entities`, `events`. Script tự validate qua `manifest.schema.json` trước
khi ghi — sai schema hoặc trùng `id` (khi `append`) → abort, KHÔNG ghi gì.
`diagrams` (keyed by `file`, không phải `id`) và `observability.*` (object
lồng, không phải list) nằm ngoài phạm vi tool này — vẫn `Read`+`Edit` thủ công
như cũ (ít rủi ro vì các trường này thường nhỏ, sửa từng field đơn lẻ).

### 5.5. Cách ĐỌC/SỬA stable docs 00-14 + service doc lớn (đừng Read cả file)

`manifest.yml` là YAML có `id` tách bạch từng entry nên patch được bằng script
(§5.4). Các file 00-14 và `services/<id>.md` là **prose Markdown** (bảng +
văn xuôi) — không có "entry" rời để viết script text-surgery tương tự, nhưng
nguyên tắc vẫn giữ: **định vị đúng section trước khi đọc**, giống hệt cách
`kb-explore` làm với code ("đừng `Read` cả file khi chưa biết symbol nằm dòng
nào" — `agents/kb-explore.md`). Ở dự án thật, các file này KHÔNG nhỏ:
`12-api-catalog.md` có thể 800+ dòng (phần lớn là bảng thủ công theo từng
service, chỉ vài dòng anchor `scan-*`), `03-conventions.md` 1000+ dòng,
`services/<id>.md` 700+ dòng (nửa file là section "human" §1/2/9/10 không nằm
trong anchor). Read cả 1 trong các file này chỉ để sửa 1 bảng/1 section là
đúng lỗi "nạp hết index" mà `manifest-patch.py` đã giải quyết ở phía manifest.

Quy trình đúng:
```bash
./_meta/scripts/doc-read.py find <từ khoá> [<từ khoá>]   # mục nào của doc nào, kèm số dòng
./_meta/scripts/doc-read.py outline <doc>                # các mục + số token mỗi mục
./_meta/scripts/doc-read.py get <doc> <tên mục>          # chỉ in mục đó
```

Trước khi Edit, Read đúng đoạn đó (offset/limit theo số dòng `L…` trong outline).
Hard Rule "đọc trước khi sửa" không bắt đọc toàn file.

Chỉ Read cả file khi thật sự cần hiểu toàn bộ ngữ cảnh (vd viết mới 1 service
doc từ đầu, hoặc review tổng thể) — không phải mặc định cho mọi lần sửa 1
phần nhỏ. Áp dụng ở: `.claude/skills/kb-feature-task/SKILL.md` Phase 4,
`.claude/skills/kb-implement-from-req/SKILL.md` bước chuẩn bị context.

## 6. Cách read/write block với anchor markers

### 6.1. Đọc block

```python
import re
with open('diagrams/auth.md') as f:
    text = f.read()
match = re.search(
    r'<!-- BEGIN: diagram-login-password -->(.*?)<!-- END: diagram-login-password -->',
    text, re.DOTALL
)
if match:
    block = match.group(1)
```

### 6.2. Replace block

```python
new_block = "<!-- BEGIN: diagram-login-password -->\n...new content...\n<!-- END: diagram-login-password -->"
text = re.sub(
    r'<!-- BEGIN: diagram-login-password -->.*?<!-- END: diagram-login-password -->',
    new_block, text, flags=re.DOTALL
)
```

### 6.3. Append block

```python
# Insert before "## Cross-reference" section (footer)
text = text.replace('## Cross-reference', new_block + '\n\n## Cross-reference')
```

## 7. Pre-commit checklist cho agent

Trước khi commit knowledge change, agent **PHẢI** verify:

- [ ] Anchor được thêm/sửa: kebab-case, dot-separated nếu nested
- [ ] BEGIN/END marker đúng cặp, anchor ID match
- [ ] `_meta/manifest.yml` có entry feature/service tương ứng
- [ ] `CHANGELOG.md [Unreleased]` có note
- [ ] Run `validate-manifest.sh` pass
- [ ] Run `add-anchors.py` (dry-run) — no warnings
- [ ] Cross-reference link giữa các file vẫn đúng

## 8. Anti-patterns

❌ **Đừng:**
- Sửa file knowledge mà không update manifest
- Đổi anchor ID trên file đã có references trong manifest
- Auto-merge knowledge PR (luôn human review)
- Copy code chunk thay vì dùng template
- Bỏ qua validate script
- Tạo file mới ngoài quy ước folder (root / services/ / diagrams/ / playbooks/ / _meta/ / _templates/)

✅ **Đúng:**
- Đọc manifest trước, code sau
- Dùng template + fill placeholders
- Cập nhật manifest + CHANGELOG cùng commit với knowledge change
- PR description nói rõ file nào sửa + tại sao
- Test build code trước khi update knowledge (verify reality, not aspiration)

## 9. Helpful commands

```bash
# Validate manifest
./_meta/scripts/validate-manifest.sh

# Show all anchors in a file
grep -E '^<!-- (BEGIN|END):' diagrams/auth.md

# Count features per service
python3 -c "
import yaml
data = yaml.safe_load(open('_meta/manifest.yml'))
from collections import Counter
print(Counter(f['owner_service'] for f in data['features']))
"

# List orphan anchors (in files but not in manifest)
python3 -c "
import yaml, re
from pathlib import Path
data = yaml.safe_load(open('_meta/manifest.yml'))
declared = {(a['file'], a['anchor']) for f in data['features'] for a in f.get('knowledge_anchors', [])}
for md in Path('.').rglob('*.md'):
    if any(p.startswith('_') for p in md.parts): continue
    for m in re.finditer(r'<!-- BEGIN: (\S+) -->', md.read_text()):
        if (str(md), m.group(1)) not in declared:
            print(f'orphan: {md}#{m.group(1)}')
"
```

## 10. Tham chiếu

- Phase status từng flow: xem các mục **Status** ở §3 (Flow 2), §3.5 (Flow 5), §4 (Flow 3)
- Templates: `_templates/README.md`
- Manifest schema: `_meta/manifest.schema.json`
