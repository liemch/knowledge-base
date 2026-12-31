# Drive Sync Runbook — Agent Execution Guide

> Step-by-step instructions for an agent (Claude Code) syncing knowledge → Google Drive.
>
> **Audience:** Agent reads + executes. Humans should read `_sync/drive/outbound/README.md` instead.

## 0. Hard scope constraints

Per the developer's `CLAUDE.local.md`:
- **ALLOWED_ROOT:** `{{DRIVE_PARENT_FOLDER_ID}}` (configured per developer)
- **DO NOT** call `list_recent_files` (leaks scope)
- **DO NOT** call `search_files` without `parentId`
- Before every tool call: announce "Calling `<tool>` with `<param>` inside `{{DRIVE_PARENT_FOLDER}}`"

## 1. Pre-flight check

Trước khi sync, agent PHẢI:

```bash
# 1.1. Validate config
./_sync/drive/outbound/scripts/validate-sync-config.sh

# 1.2. Tính hash + xem file nào cần sync
python3 _sync/drive/outbound/scripts/compute-hashes.py --json > /tmp/sync-plan.json

# 1.3. Đọc state
cat _sync/drive/outbound/state/sync-state.json
```

Nếu pending = 0 → "Knowledge đã đồng bộ. Không có gì sync." → exit.
Nếu pending > 0 → tiếp tục bước 2.

## 2. Setup Drive folder structure (chỉ lần đầu)

Đọc `_sync/drive/outbound/state/sync-state.json`:
- Nếu `subfolder_id == null` → cần tạo subfolder gốc.
- Nếu mỗi `folders[name].drive_folder_id == null` → tạo subfolder con.

### 2.1. Tạo subfolder gốc `knowledge-from-code` (nếu chưa)

Tuyên bố: "Tôi sẽ gọi `mcp__claude_ai_Google_Drive__create_file` để tạo folder `knowledge-from-code` trong {{DRIVE_PARENT_FOLDER}}."

```
Call: mcp__claude_ai_Google_Drive__create_file
Args:
  name: "knowledge-from-code"
  mimeType: "application/vnd.google-apps.folder"
  parents: ["{{DRIVE_PARENT_FOLDER_ID}}"]
```

→ Lưu `id` trả về vào `state.subfolder_id`.
→ Cũng lưu vào `drive-sync.yml drive_root.subfolder_id` (commit thay đổi).

### 2.2. Tạo các subfolder con (`00-overview`, `01-flows`, ...)

Với mỗi `folders[i]` trong `drive-sync.yml`:

```
Call: mcp__claude_ai_Google_Drive__create_file
Args:
  name: "{folder.name}"
  mimeType: "application/vnd.google-apps.folder"
  parents: [state.subfolder_id]
```

→ Lưu `id` vào `state.folders[folder.name].drive_folder_id`.

## 3. Sync từng file (loop)

Với mỗi entry trong `/tmp/sync-plan.json.pending`:

### 3.1. Đọc file local

```python
content = Path(entry.source).read_text(encoding="utf-8")
```

### 3.2. Tạo header metadata (prepend)

Trước khi upload, prepend 1 header cho PM/BA biết đây là auto-sync:

```markdown
---
> ⚠ **AUTO-SYNCED từ `{{KNOWLEDGE_REPO}}`** — KHÔNG sửa trực tiếp trên Drive.
> Mọi sửa đổi phải được commit vào repo `{{KNOWLEDGE_REPO}}` rồi sync lại.
>
> **Source:** `{entry.source}` · **Audience:** `{entry.audience}` · **Synced:** `{now}`
---

{original_content}
```

### 3.3. Upload

**Case A — Tạo mới (action=create):**

Tuyên bố: "Tôi sẽ gọi `create_file` cho `{drive_file_name}` trong folder `{drive_folder}` của {{DRIVE_PARENT_FOLDER}}."

```
Call: mcp__claude_ai_Google_Drive__create_file
Args:
  name: "{entry.drive_file_name}"
  mimeType: "text/markdown"
  parents: [state.folders[entry.drive_folder].drive_folder_id]
  content: "{prepended_content}"
```

→ Lưu `id` trả về vào `state.files[entry.source].drive_file_id`.

**Case B — Cập nhật (action=update):**

> ⚠ **Limitation hiện tại:** MCP `claude_ai_Google_Drive` chưa expose tool `update_file_content`.
> Workaround: **delete + recreate** hoặc dùng `copy_file` để tạo version mới rồi đổi tên.
>
> Phase 1 chọn cách thực dụng:
> 1. Tạo file mới với content updated (tên gắn timestamp suffix tạm thời)
> 2. Để file cũ — đánh dấu deprecated trong header
> 3. Trong báo cáo summary, list file cần PM manually delete file cũ trên Drive UI
> 4. Phase 2 sẽ implement đúng khi MCP có `update_file_content`

Cụ thể Case B:

```
1. Gọi create_file với name "{drive_file_name} [v2-{date}]"
2. Lưu new drive_file_id vào state
3. Log warning: "Old file {old_drive_file_id} cần xóa thủ công trên Drive UI"
```

### 3.4. Update state

Sau mỗi file sync thành công:

```json
state.files[entry.source] = {
  "drive_file_id": "<from response>",
  "drive_file_name": entry.drive_file_name,
  "drive_folder": entry.drive_folder,
  "content_hash": entry.current_hash,
  "last_synced_at": "<ISO datetime now>",
  "last_sync_status": "success",
  "last_sync_error": null
}
```

Ghi lại `_sync/drive/outbound/state/sync-state.json` ngay sau mỗi file (incremental, không batch — phòng crash giữa chừng).

### 3.5. Xử lý lỗi

Nếu `create_file` throw exception:
- Log lỗi vào `state.files[source].last_sync_status = "failed"`, `last_sync_error = "<msg>"`
- KHÔNG retry tự động — dừng sync, báo cho user
- Update `last_full_sync_status = "partial"`

## 4. Post-sync

### 4.1. Update summary

```json
state.last_full_sync_at = "<now>"
state.last_full_sync_status = "success" | "partial" | "failed"
```

### 4.2. Report cho user

Hiển thị summary:

```
✓ Sync hoàn tất
  • Folders tạo mới: N
  • Files create: M
  • Files update: K
  • Failed: F (nếu có, list)
  • Skip (unchanged): U

Drive folder: https://drive.google.com/drive/folders/{subfolder_id}
```

### 4.3. Commit changes

Sau khi sync, agent commit các thay đổi local:
- `_sync/drive/outbound/drive-sync.yml` (nếu drive_root.subfolder_id đã được fill)
- `_sync/drive/outbound/state/sync-state.json` (luôn thay đổi)
- `CHANGELOG.md` — thêm entry vào [Unreleased]

Commit message format:
```
chore(sync): drive sync run YYYY-MM-DD

- Synced N files to {{DRIVE_PARENT_FOLDER}}/knowledge-from-code/
- Created M new files, updated K files
- Status: success
```

## 5. Idempotency

Re-run runbook trên cùng knowledge:
- Pre-flight detect 0 pending → no-op
- Hash khác → chỉ re-sync file khác

## 6. Rollback

Nếu sync bị lỗi giữa chừng:
- KHÔNG có "undo" tự động (Drive không support transactional create)
- User phải:
  1. Restore `_sync/drive/outbound/state/sync-state.json` từ commit trước (git checkout)
  2. Xóa file đã tạo trên Drive manually (nếu cần)

## 7. Troubleshooting

| Triệu chứng | Nguyên nhân | Fix |
|------------|-------------|-----|
| `Requested entity was not found` | account `/u/5/` không có quyền với `ALLOWED_ROOT` | Verify account auth qua `/mcp` |
| `create_file` returns 403 | App Claude chưa được share folder | Owner share folder cho app |
| Sync xong mà PM không thấy file | Drive UI cache | Refresh Drive page hoặc check `parentId` |
| `state.json` corrupt | Sync crash giữa chừng | Restore từ git: `git checkout _sync/drive/outbound/state/sync-state.json` |

## 8. Schedule

Phase 1: **Manual** — agent chạy khi user yêu cầu (vd "Sync knowledge lên Drive").

Phase 2: Bật `policy.schedule.enabled = true` trong drive-sync.yml + register routine qua `/schedule`:
```
/schedule create
  name: {{KNOWLEDGE_REPO}}-drive-sync
  cron: "0 9 * * 1"
  prompt: "Đọc _sync/drive/outbound/RUNBOOK.md và thực hiện sync knowledge lên Drive"
```

## 9. Audit log

Mỗi lần sync xong, append vào `_sync/drive/outbound/state/sync-log.jsonl`:

```jsonl
{"timestamp": "2026-05-15T11:00:00Z", "status": "success", "files_synced": 20, "duration_ms": 12500}
{"timestamp": "2026-05-22T09:00:00Z", "status": "partial", "files_synced": 18, "failed": ["..."], "duration_ms": 9300}
```

(File `sync-log.jsonl` auto-created lần đầu sync.)

## 10. Future enhancements (Phase 2+)

- [ ] Markdown → Google Docs conversion (preserves heading nav)
- [ ] Mermaid diagram → PNG embed (mermaid-cli)
- [ ] Two-way sync detection (Phase 3 — DRIVE → knowledge)
- [ ] Email/Slack notification on sync complete
- [ ] Per-PM/BA folder share permission management
- [ ] Delete orphan Drive files (after grace period)
