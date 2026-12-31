# Drive Inbound Sync — Google Drive → Knowledge

> Module sync **một chiều ngược** (đối xứng với `../outbound/`): fetch `.docx`/`.xlsx` PM/BA viết trên Drive → convert markdown → tạo PR draft vào `09-requirements/`.
>
> **Audience của README này:** Con người (dev / team lead). Agent đọc [`RUNBOOK.md`](./RUNBOOK.md).

## 1. Tổng quan

```
Google Drive: {{DRIVE_PARENT_FOLDER}}/requirements-from-ba/                (PM/BA viết)
        │
        │ One-way sync inbound (agent execute)
        │   1. fetch docx/xlsx
        │   2. convert → markdown
        │   3. extract frontmatter từ doc structure
        │   4. diff vs 09-requirements/backlog/
        │   5. PR draft (KHÔNG auto-merge)
        ▼
{{KNOWLEDGE_REPO}}/09-requirements/backlog/REQ-NNNN-<slug>.md   (dev/agent đọc)
{{KNOWLEDGE_REPO}}/09-requirements/business-rules/BR-NNN-*.md
```

## 2. Files trong module

| File | Mục đích |
|------|---------|
| [`inbound-map.yml`](./inbound-map.yml) | Config: Drive file/folder pattern nào → knowledge target nào |
| [`inbound-map.schema.json`](./inbound-map.schema.json) | JSON Schema validate |
| [`state/inbound-state.json`](./state/inbound-state.json) | Runtime state — drive_file_id + modifiedTime + content_hash |
| [`state/inbound-state.schema.json`](./state/inbound-state.schema.json) | Schema cho state (field inbound-riêng; envelope dùng chung qua `allOf` → base) |
| [`../sync-state-base.schema.json`](../../sync-state-base.schema.json) | **Shared** state envelope dùng chung với outbound — single-source để 2 schema không drift |
| [`scripts/validate-inbound-config.sh`](./scripts/validate-inbound-config.sh) | Bash validator |
| [`scripts/scan-drive.py`](./scripts/scan-drive.py) | List Drive folder + diff với state → produce sync plan |
| [`scripts/docx-to-md.sh`](./scripts/docx-to-md.sh) | Pandoc wrapper convert docx → markdown |
| [`scripts/xlsx-to-md.py`](./scripts/xlsx-to-md.py) | openpyxl: xlsx → markdown table |
| [`scripts/extract-frontmatter.py`](./scripts/extract-frontmatter.py) | Parse heading/section → YAML frontmatter |
| [`RUNBOOK.md`](./RUNBOOK.md) | Step-by-step cho agent thực thi |

## 3. Quan hệ với outbound `_sync/drive/outbound/`

| | Outbound (`_sync/drive/outbound/`) | Inbound (`_sync/drive/inbound/`) |
|---|---------------------|---------------------------|
| Hướng | knowledge → Drive | Drive → knowledge |
| Audience đọc Drive | PM/BA (read-only sản phẩm dev) | PM/BA (write yêu cầu) |
| Format | markdown raw | docx/xlsx → markdown |
| Folder Drive | `{{DRIVE_PARENT_FOLDER}}/knowledge-from-code/` | `{{DRIVE_PARENT_FOLDER}}/requirements-from-ba/` |
| Conflict policy | knowledge-wins | drive-wins (Drive là source of truth cho REQ) |
| Merge | auto (overwrite Drive file) | manual (PR review) |
| Trigger | hash change | Drive `modifiedTime` change |

**Hai folder Drive tách biệt** — KHÔNG mix. Nếu PM/BA viết requirement nhầm vào `knowledge-from-code/`, sẽ bị overwrite lần sync outbound kế.

## 4. Folder Drive convention

```
{{DRIVE_PARENT_FOLDER}}/                                       (ALLOWED_ROOT)
├── knowledge-from-code/                       (outbound — read-only cho PM/BA)
│   └── ... (auto-managed)
└── requirements-from-ba/                      (inbound — PM/BA writable)
    ├── 00-backlog/
    │   ├── REQ-0042 - Bulk evaluate ticket.docx
    │   ├── REQ-0043 - Notification batching.docx
    │   └── ...
    ├── 01-business-rules/
    │   ├── BR-014 - Effort calculation.docx
    │   └── ...
    ├── 02-archived/                           (PM move file đã supersede vào đây)
    └── 99-drafts/                             (PM viết nháp, không sync)
```

**File naming convention** (bắt buộc để parser detect được):
- `REQ-NNNN - <Title>.docx` hoặc `REQ-NNNN_<slug>.docx`
- `BR-NNN - <Title>.docx`
- File không match pattern → bỏ qua (cảnh báo trong log).

## 5. Khi nào dùng

### Use case 1 — Sync lần đầu (initial intake)

User: "Sync tất cả requirement PM/BA đã viết trên Drive về repo."

→ Agent đọc `RUNBOOK.md` §1 → §3. List folder `requirements-from-ba/` → fetch tất cả → convert → tạo 1 PR chứa N file mới.

### Use case 2 — Sync incremental (định kỳ)

User: "PM vừa update vài file, sync về."

→ Agent đọc `RUNBOOK.md` §1 (pre-flight) → so sánh `modifiedTime` với state → chỉ fetch file đã đổi → tạo PR với diff.

### Use case 3 — Sync 1 file cụ thể

User: "Sync REQ-0042 thôi, mới update."

→ Agent fetch metadata của REQ-0042 → convert → diff → PR.

## 6. Convert logic

### 6.1 DOCX → Markdown

- Tool: **Pandoc** (`brew install pandoc`).
- Lossy elements:
  - Inline image → upload Drive image link giữ nguyên (Phase 2: download + embed local).
  - Comment Track changes → ignore (Phase 2: import vào Q&A section).
  - Color/highlight → bị mất.
- Heading hierarchy → preserve:
  - H1 → Title chính (vào frontmatter `title`).
  - H2 = section structure của template (`## 1. Summary`, `## 5. Acceptance Criteria`, ...).
- Frontmatter generated từ:
  - Filename → `id`, `slug`.
  - Header section "Status: approved" → `status`.
  - Header section "Priority: high" → `priority`.
  - Field không xác định → để placeholder, agent log warning.

### 6.2 XLSX → Markdown

- Tool: **openpyxl** (Python).
- Convention:
  - Sheet 1 = main spec (mỗi row = 1 AC, hoặc 1 BR).
  - Sheet "Frontmatter" (nếu có) = key-value pairs cho YAML frontmatter.
- Convert mỗi sheet → 1 markdown table.
- Merge cell → split + duplicate giá trị.

### 6.3 Detect template type

Agent dựa filename + heading H1 + structure:

| Pattern | Template guess |
|---------|----------------|
| `REQ-NNNN` + heading "User Story" | `user-story` |
| `REQ-NNNN` + heading "Use Case" / "Actor" | `use-case` |
| `REQ-NNNN` + section "Acceptance Criteria" + nhiều section | `srs` (mặc định) |
| `BR-NNN` | `business-rule` |

## 7. Conflict policy

### Scenario A — File mới hoàn toàn (chưa có trong repo)

→ Tạo file mới → PR draft.

### Scenario B — Drive mới hơn repo

- `drive.modifiedTime > state.last_synced_at` **AND** `repo file content_hash == state.repo_hash_at_last_sync`
→ Agent overwrite repo file → PR.

### Scenario C — Repo đã sửa độc lập (post-implementation)

- `drive.modifiedTime > state.last_synced_at` **AND** `repo file hash != state.repo_hash_at_last_sync`
→ **Conflict.** Agent KHÔNG auto-merge:
  1. Lưu Drive version vào `09-requirements/backlog/.pending-conflicts/REQ-NNNN-FROM-DRIVE.md`
  2. Tạo PR comment trỏ tới conflict, request human merge
  3. Mark state.conflict = true

### Scenario D — Repo có, Drive bị xóa

→ Cảnh báo, **không xóa** repo file. PM/BA muốn retire → set status `archived` trong file repo.

### Scenario E — REQ status = `approved` / `in-development` đã link vào manifest

→ Cấm overwrite tự động. Drive version đi vào `.pending-conflicts/`, PM phải tạo REQ mới supersede REQ cũ (đúng workflow change request).

## 8. Security & scope

Tuân thủ tuyệt đối `CLAUDE.local.md § Google Drive MCP`:

- **ALLOWED_ROOT:** `{{DRIVE_PARENT_FOLDER_ID}}` ({{DRIVE_PARENT_FOLDER}}).
- **Subfolder inbound:** `requirements-from-ba/` (parentId chain phải truy về ALLOWED_ROOT).
- **KHÔNG dùng:** `list_recent_files`, `search_files` thiếu `parentId`.
- **Tuyên bố trước** mỗi tool call (theo CLAUDE.local.md `§ Quy trình bắt buộc`).
- **Tuyệt đối không đọc file ngoài subfolder `requirements-from-ba/`** kể cả trong {{DRIVE_PARENT_FOLDER}}.

## 9. Dependencies

| Tool | Mục đích | Cài đặt |
|------|---------|---------|
| `pandoc` | docx → markdown | `brew install pandoc` |
| `python3` ≥ 3.10 | scripts | system |
| `openpyxl` | xlsx parse | `pip3 install openpyxl` |
| `pyyaml` | frontmatter | `pip3 install pyyaml` |
| `python-frontmatter` (optional) | YAML frontmatter parse | `pip3 install python-frontmatter` |
| MCP Google Drive | fetch file | đã có (Claude connector) |

## 10. Status (Phase Inbound)

- [x] Phase I1 — Config + schema + RUNBOOK + script skeleton (file này)
- [ ] Phase I2 — docx-to-md + xlsx-to-md tested với file thật
- [ ] Phase I3 — Conflict detection auto (scenario C/E)
- [ ] Phase I4 — Image attachment download + embed local
- [ ] Phase I5 — Track changes / comment → Q&A section parse
- [ ] Phase I6 — Schedule auto (cron) + Slack/email notification

## 11. Tham chiếu

- Agent execution: [`RUNBOOK.md`](./RUNBOOK.md)
- Outbound counterpart: [`../outbound/README.md`](../outbound/README.md)
- Shared Drive scope guard: [`../README.md` §3](../README.md)
- Requirements destination: [`../../../09-requirements/README.md`](../../../09-requirements/README.md)
- Manifest schema: [`../../../_meta/manifest.schema.json`](../../../_meta/manifest.schema.json)
- Drive constraints: `CLAUDE.local.md § Google Drive MCP`
