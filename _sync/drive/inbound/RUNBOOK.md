# Inbound Sync Runbook — Agent Execution Guide

> Hướng dẫn step-by-step cho agent (Claude Code) fetch Drive `.docx`/`.xlsx` → convert → tạo PR vào `09-requirements/`.
>
> **Audience:** Agent đọc + chạy. Con người đọc [`README.md`](./README.md).

## 0. Ràng buộc tuyệt đối (đọc lại CLAUDE.local.md)

- **ALLOWED_ROOT:** `{{DRIVE_PARENT_FOLDER_ID}}` ({{DRIVE_PARENT_FOLDER}})
- **Inbound subfolder:** `requirements-from-ba` (parentId chain phải về ALLOWED_ROOT)
- **TUYỆT ĐỐI** không dùng `list_recent_files`
- **PHẢI** `search_files` với `parentId` của `requirements-from-ba` (lấy từ `inbound-map.yml` sau khi setup lần đầu)
- **Trước mỗi tool call:** tuyên bố "Sẽ gọi `<tool>` với `<param>` trong subfolder `requirements-from-ba`"

## 1. Pre-flight check

```bash
# 1.1. Validate config
./_sync/drive/inbound/scripts/validate-inbound-config.sh

# 1.2. Verify dependencies
which pandoc || echo "WARN: không có pandoc — vẫn đọc được docx, chỉ không tách ảnh"
python3 -c "import openpyxl, yaml" || echo "ERROR: pip3 install openpyxl pyyaml"

# 1.3. Đọc state
cat _sync/drive/inbound/state/inbound-state.json
```

Nếu state có `inbound_folder_id = null` → bước 2 setup.

## 2. Setup lần đầu (one-time)

### 2.1. Verify `requirements-from-ba` folder tồn tại trên Drive

Tuyên bố: "Tôi sẽ gọi `search_files` với `parentId = '<ALLOWED_ROOT>'` và `q = name = 'requirements-from-ba' and mimeType = 'application/vnd.google-apps.folder'`."

```
Call: mcp__claude_ai_Google_Drive__search_files
Args:
  query: "name = 'requirements-from-ba' and 'application/vnd.google-apps.folder' = mimeType and '{{DRIVE_PARENT_FOLDER_ID}}' in parents and trashed = false"
```

→ Nếu trả về 0 kết quả → báo user: "Folder `requirements-from-ba/` chưa tồn tại trong {{DRIVE_PARENT_FOLDER}}. PM/BA cần tạo trước, hoặc xác nhận tôi tạo giúp."
→ Nếu trả về 1 kết quả → lưu `id` vào `state.inbound_folder_id` + commit `inbound-map.yml drive_root.inbound_folder_id`.

### 2.2. Verify cấu trúc subfolder (00-backlog, 01-business-rules, ...)

Loop qua `inbound-map.yml drive_root.subfolders`:

```
Call: mcp__claude_ai_Google_Drive__search_files
Args:
  query: "name = '{subfolder.name}' and 'application/vnd.google-apps.folder' = mimeType and '{state.inbound_folder_id}' in parents and trashed = false"
```

→ Lưu mỗi `id` vào `state.subfolders[name].drive_folder_id`.
→ Nếu thiếu subfolder → cảnh báo user (KHÔNG tự tạo — đây là folder PM/BA quản lý).

## 3. Scan Drive folder

```bash
python3 _sync/drive/inbound/scripts/scan-drive.py --json > /tmp/inbound-plan.json
```

Script này sẽ (Phase I2 — hiện tại là skeleton):
- Loop qua mỗi `state.subfolders[name].drive_folder_id`
- Gọi `search_files` với `parentId` đó (KHÔNG `list_recent_files`)
- Filter file `.docx` và `.xlsx`
- So sánh `modifiedTime` với `state.files[fileId].last_synced_at`
- Filter filename match pattern `REQ-NNNN` hoặc `BR-NNN`
- Output sync plan: `[{ drive_file_id, name, action: create|update|skip, target_path }]`

**Khi script chưa có** (hoặc đang debug):

```
For mỗi subfolder trong inbound-map.yml drive_root.subfolders:
  Tuyên bố: "Sẽ gọi search_files cho folder '{subfolder.name}'..."

  Call: mcp__claude_ai_Google_Drive__search_files
  Args:
    query: "'{state.subfolders[name].drive_folder_id}' in parents and trashed = false and (mimeType = 'application/vnd.openxmlformats-officedocument.wordprocessingml.document' or mimeType = 'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet')"

For mỗi file trả về:
  - Verify filename match pattern: ^(REQ-\d{4}|BR-\d{3})[ _\-]
  - So sánh modifiedTime với state.files[id].last_synced_at
  - Quyết định action: create | update | skip
```

## 4. Convert + import từng file

Với mỗi entry `action ∈ {create, update}`:

### 4.1. Download Drive file về temp

Tuyên bố: "Sẽ gọi `download_file_content` cho `{drive_file_name}` (id={drive_file_id})."

```
Call: mcp__claude_ai_Google_Drive__download_file_content
Args:
  fileId: "{drive_file_id}"
```

→ Save bytes vào `/tmp/inbound/{drive_file_id}.docx` (hoặc `.xlsx`).

### 4.2. Convert sang markdown

**DOCX:**

```bash
./_sync/drive/inbound/scripts/docx-to-md.sh \
  /tmp/inbound/{drive_file_id}.docx \
  /tmp/inbound/{drive_file_id}.md
```

**XLSX:**

```bash
python3 _sync/drive/inbound/scripts/xlsx-to-md.py \
  /tmp/inbound/{drive_file_id}.xlsx \
  > /tmp/inbound/{drive_file_id}.md
```

### 4.3. Detect template type + extract frontmatter

```bash
python3 _sync/drive/inbound/scripts/extract-frontmatter.py \
  --input /tmp/inbound/{drive_file_id}.md \
  --filename "{drive_file_name}" \
  --output /tmp/inbound/{drive_file_id}.final.md
```

Script này:
- Parse filename → `id`, `slug`, type (REQ | BR).
- Detect H1 + section H2 → match template (srs / user-story / use-case / business-rule).
- Generate YAML frontmatter prepend vào markdown body.
- Field thiếu → placeholder `{{UNFILLED:xxx}}` + log warning.

### 4.4. Diff vs repo target

```bash
TARGET_PATH=$(grep '^_target_path:' /tmp/inbound/{drive_file_id}.final.md | head -1 | sed 's/.*: //')
# vd: TARGET_PATH=09-requirements/backlog/REQ-0042-bulk-evaluate.md

if [ -f "$TARGET_PATH" ]; then
  diff -u "$TARGET_PATH" /tmp/inbound/{drive_file_id}.final.md > /tmp/inbound/{drive_file_id}.diff
fi
```

### 4.5. Apply conflict policy

Theo §7 của `README.md`:

- **Scenario A (file mới):** copy `.final.md` → `TARGET_PATH`.
- **Scenario B (Drive mới, repo unchanged):** overwrite `TARGET_PATH`.
- **Scenario C (cả 2 đều đổi):**
  - Save Drive version vào `09-requirements/backlog/.pending-conflicts/REQ-NNNN-FROM-DRIVE.md`
  - Mark `state.files[id].conflict = true`
  - Liệt kê trong summary để user merge thủ công.
- **Scenario E (REQ đã in-development/done):** force vào `.pending-conflicts/`.

### 4.6. Update state

```json
state.files[drive_file_id] = {
  "drive_file_name": "REQ-0042 - Bulk evaluate.docx",
  "drive_modified_time": "2026-05-14T08:30:00Z",
  "repo_target_path": "09-requirements/backlog/REQ-0042-bulk-evaluate.md",
  "repo_hash_at_last_sync": "<sha256 của file repo sau khi import>",
  "last_synced_at": "<ISO datetime now>",
  "last_sync_status": "success" | "conflict" | "failed",
  "last_sync_error": null,
  "conflict": false
}
```

Ghi lại `_sync/drive/inbound/state/inbound-state.json` ngay sau mỗi file (incremental).

## 5. Tạo PR draft

Sau khi loop hết:

```bash
cd {{KNOWLEDGE_REPO}}

# Branch
git checkout -b inbound-sync/$(date +%Y%m%d-%H%M)

# Stage
git add 09-requirements/backlog/ \
        09-requirements/business-rules/ \
        _sync/drive/inbound/state/inbound-state.json

# Commit
git commit -m "$(cat <<'EOF'
inbound(drive): sync N requirements từ Drive

- Created: <list filename>
- Updated: <list filename>
- Conflicts: <list filename> (cần human merge)

Source: {{DRIVE_PARENT_FOLDER}}/requirements-from-ba/
Co-Authored-By: Claude Opus 4.7 (1M context) <noreply@anthropic.com>
EOF
)"

# Push + tạo MR (gitlab CLI hoặc trên web)
git push -u origin HEAD
```

⚠ **TUYỆT ĐỐI KHÔNG auto-merge.** PR phải có human reviewer.

## 6. Báo cáo cho user

```
✓ Inbound sync hoàn tất
  • Files Drive scanned: N
  • New REQ created:     X (list)
  • REQ updated:         Y (list)
  • Conflicts (pending): Z (list, cần merge thủ công)
  • Failed parse:        F (list, kèm lý do)
  • Skipped (unchanged): U

Branch: inbound-sync/YYYYMMDD-HHMM
PR: <URL hoặc "tạo thủ công">

Files cần human action:
  - 09-requirements/backlog/.pending-conflicts/REQ-0042-FROM-DRIVE.md
    (Drive version, conflict với repo. Merge thủ công.)
```

## 7. Idempotency

Re-run runbook:
- Pre-flight detect 0 pending → no-op.
- File chưa thay đổi → skip (so sánh `modifiedTime`).

## 8. Rollback

Nếu sync sai:
```bash
# Discard branch chưa merge
git checkout main
git branch -D inbound-sync/YYYYMMDD-HHMM

# Reset state
git checkout _sync/drive/inbound/state/inbound-state.json
```

⚠ Nếu PR đã merge → cần cherry-pick revert + tạo REQ mới supersede.

## 9. Troubleshooting

| Triệu chứng | Nguyên nhân | Fix |
|------------|-------------|-----|
| `pandoc: command not found` | Chưa cài | `brew install pandoc` |
| `No module named openpyxl` | Chưa cài | `pip3 install openpyxl pyyaml` |
| `search_files` trả 0 file | Pattern filename sai | PM/BA đặt lại tên đúng `REQ-NNNN - title.docx` |
| Frontmatter `status: null` | Document không có section "Status" | Agent để placeholder, PR comment cảnh báo |
| Conflict scenario C nhiều | Workflow không tốt — repo bị edit ngoài inbound flow | Educate team: edit REQ trên Drive, sync về |
| `Requested entity was not found` | Account `/u/5/` không có quyền | Verify auth `/mcp`, check ALLOWED_ROOT |

## 10. Schedule (Phase I6)

Phase 1 hiện tại: **manual** — user yêu cầu "Sync requirements từ Drive".

Phase I6 sẽ bật cron:
```
/schedule create
  name: {{KNOWLEDGE_REPO}}-inbound-sync
  cron: "0 8 * * 1-5"   # Mỗi sáng workday 8h
  prompt: "Đọc _sync/drive/inbound/RUNBOOK.md và sync requirements mới từ Drive"
```

## 11. Audit log

Mỗi sync xong, append vào `_sync/drive/inbound/state/inbound-log.jsonl`:

```jsonl
{"timestamp": "2026-05-16T09:00:00Z", "status": "success", "files_scanned": 12, "created": 3, "updated": 2, "conflicts": 0, "duration_ms": 18000}
{"timestamp": "2026-05-23T09:00:00Z", "status": "partial", "files_scanned": 15, "created": 5, "updated": 1, "conflicts": 2, "failed": ["BR-007.docx"], "duration_ms": 22000}
```
