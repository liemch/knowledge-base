---
name: kb-sync-drive
description: Outbound sync — push knowledge files from {{KNOWLEDGE_REPO}} to Google Drive {{DRIVE_PARENT_FOLDER}}/knowledge-from-code/ for PM/BA. Use when user says "sync drive", "push knowledge to Drive", "đồng bộ knowledge lên Drive", "PM cần đọc tài liệu mới".
---

## Sync Drive — Outbound (knowledge → Drive)

> Skill này push file `.md` trong `{{KNOWLEDGE_REPO}}/` lên Google Drive folder PM/BA đọc. **Chiều một:** local là source of truth, Drive sẽ bị overwrite.
>
> Ngược chiều (Drive → knowledge): dùng skill `kb-sync-knowledge`.

## Khi nào dùng

✅ **Đúng case:**
- User vừa update knowledge, muốn PM/BA review trên Drive.
- Định kỳ (vd thứ 2 hàng tuần) sync.
- Có file mới được add vào `_sync/drive/outbound/drive-sync.yml mappings:` — sync lần đầu.

❌ **KHÔNG dùng skill này khi:**
- User muốn fetch requirement từ Drive về repo → `kb-sync-knowledge` (inbound).
- File chỉ tech detail cho dev (đã ở `excluded:` list) — không cần sync.
- User chỉnh sửa trực tiếp Drive — KHÔNG, knowledge wins (Drive edit sẽ bị overwrite).

## Ràng buộc tuyệt đối — Drive scope guard

Tuân thủ **Drive scope guard canonical** ở [`_sync/drive/README.md` §3](../../../_sync/drive/README.md) (single-source
cho cả 2 chiều). Claude Code dùng `.claude/hooks/block-drive-out-of-scope.sh`. Trên Codex,
dừng trước khi gọi Drive nếu connector không có cơ chế giới hạn thư mục tương đương.
`ALLOWED_ROOT` = `{{DRIVE_PARENT_FOLDER_ID}}`; KHÔNG `list_recent_files`; KHÔNG `search_files` thiếu
`parentId`; tuyên bố trước mỗi tool call.

- **Chiều này (outbound):** ghi vào subfolder `knowledge-from-code/` (ID trong `_sync/drive/outbound/drive-sync.yml drive_root.subfolder_id`).

## Quy trình

### Phase 1 — Pre-flight

1. **Đọc `{{KNOWLEDGE_REPO}}/_sync/drive/outbound/RUNBOOK.md`** § 1 — verify checklist.
2. **Chạy validator:**
   ```bash
   cd {{KNOWLEDGE_REPO}}
   ./_sync/drive/outbound/scripts/validate-sync-config.sh
   ```
   Nếu fail → DỪNG, báo user lỗi cụ thể.

3. **Compute hash + plan:**
   ```bash
   python3 _sync/drive/outbound/scripts/compute-hashes.py --json > /tmp/sync-plan.json
   ```
   Đọc `/tmp/sync-plan.json`:
   - `summary.pending = 0` → "Knowledge đã đồng bộ. Không có gì sync." → EXIT.
   - `summary.missing > 0` → cảnh báo user, hỏi có muốn fix `drive-sync.yml mappings` trước không.
   - `summary.pending > 0` → tiếp Phase 2.

### Phase 2 — Setup Drive folder structure (chỉ lần đầu)

4. **Đọc `_sync/drive/outbound/state/sync-state.json`** — nếu `subfolder_id == null` thì chưa setup:
   - Tuyên bố: "Sẽ gọi `create_file` để tạo folder `knowledge-from-code` trong {{DRIVE_PARENT_FOLDER}}."
   - Gọi `mcp__claude_ai_Google_Drive__create_file` với:
     - `name`: `"knowledge-from-code"`
     - `mimeType`: `"application/vnd.google-apps.folder"`
     - `parents`: `["{{DRIVE_PARENT_FOLDER_ID}}"]`
   - Lưu `id` trả về vào `state.subfolder_id` + commit field vào `_sync/drive/outbound/drive-sync.yml drive_root.subfolder_id`.

5. **Tạo từng subfolder con** (`00-overview`, `01-flows`, `02-permissions`, `03-business-rules`) nếu `state.folders[name].drive_folder_id == null`:
   - Loop qua `folders:` array trong `drive-sync.yml`.
   - Tuyên bố trước mỗi call.
   - Gọi `create_file` với `parents: [state.subfolder_id]`.
   - Lưu mỗi `id` vào `state.folders[name].drive_folder_id`.

### Phase 3 — Sync từng file (loop)

6. **Loop qua `/tmp/sync-plan.json.pending` array.** Với mỗi entry:

   a. **Đọc file local:**
      ```python
      content = Path(entry.source).read_text(encoding="utf-8")
      ```

   b. **Prepend header metadata** (cho PM/BA biết file là auto-sync):
      ```markdown
      ---
      > ⚠ **AUTO-SYNCED từ `{{KNOWLEDGE_REPO}}`** — KHÔNG sửa trực tiếp trên Drive.
      > Mọi sửa đổi phải commit vào repo `{{KNOWLEDGE_REPO}}` rồi sync lại.
      >
      > **Source:** `{entry.source}` · **Audience:** `{entry.audience}` · **Synced:** `{ISO datetime now}`
      ---

      {original_content}
      ```

   c. **Upload:**

      **Case create (`entry.action == "create"`):**

      Tuyên bố: "Sẽ gọi `create_file` cho `{drive_file_name}` trong folder `{drive_folder}` của {{DRIVE_PARENT_FOLDER}}."

      ```
      Call: mcp__claude_ai_Google_Drive__create_file
      Args:
        name: "{entry.drive_file_name}"
        mimeType: "text/markdown"
        parents: [state.folders[entry.drive_folder].drive_folder_id]
        content: "{prepended_content}"
      ```

      → Lưu `id` vào `state.files[entry.source].drive_file_id`.

      **Case update (`entry.action == "update"`):**

      ⚠ MCP `claude_ai_Google_Drive` **chưa có** `update_file_content`. Workaround Phase 1:
      1. Gọi `create_file` với name `"{drive_file_name} [v2-{date}]"`.
      2. Lưu new ID + log warning: "Old file `{old_drive_file_id}` cần xóa thủ công trên Drive UI".
      3. Trong báo cáo summary, list file cần manual cleanup.

   d. **Update state ngay sau mỗi file** (incremental, không batch — phòng crash giữa chừng).
      > Shape chuẩn của `sync-state.json` là `_sync/drive/outbound/state/sync-state.schema.json` (envelope dùng
      > chung với inbound ở `_sync/sync-state-base.schema.json`) — block dưới chỉ minh hoạ; khi
      > thêm/đổi field hãy sửa schema, đừng để prose lệch schema.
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
      Ghi `_sync/drive/outbound/state/sync-state.json`.

   e. **Xử lý lỗi:** nếu `create_file` throw exception:
      - Lưu `state.files[source].last_sync_status = "failed"` + `last_sync_error = "<msg>"`.
      - KHÔNG retry tự động. Dừng sync, báo user. `state.last_full_sync_status = "partial"`.

### Phase 4 — Post-sync

7. **Update summary trong state:**
   ```json
   state.last_full_sync_at = "<ISO now>"
   state.last_full_sync_status = "success" | "partial" | "failed"
   ```

8. **Append audit log** `_sync/drive/outbound/state/sync-log.jsonl`:
   ```jsonl
   {"timestamp": "<now>", "status": "success", "files_synced": N, "duration_ms": ...}
   ```

9. **Commit trong `{{KNOWLEDGE_REPO}}`:**
   - `_sync/drive/outbound/drive-sync.yml` (nếu `drive_root.subfolder_id` mới fill).
   - `_sync/drive/outbound/state/sync-state.json` (luôn changed).
   - `CHANGELOG.md` — thêm entry vào `[Unreleased] ### Synced`.

   Commit message:
   ```
   chore(sync): drive sync run YYYY-MM-DD

   - Synced N files to {{DRIVE_PARENT_FOLDER}}/knowledge-from-code/
   - Created M new files, updated K files
   - Status: success
   ```

### Phase 5 — Report

```
✓ Drive sync hoàn tất
  • Folders created:    N (lần đầu) hoặc 0
  • Files create:       M
  • Files update:       K (⚠ cần xóa file v1 cũ thủ công — xem list bên dưới)
  • Failed:             F (nếu có, list)
  • Skip (unchanged):   U

Drive folder: https://drive.google.com/drive/folders/{subfolder_id}

Files cần xóa thủ công trên Drive UI (Phase 1 workaround):
  - knowledge-from-code/01-flows/02. Notification.md [v1] (id: xxx)
  - ...
```

## Hard rules

- ❌ TUYỆT ĐỐI không dùng `list_recent_files` (vi phạm CLAUDE.local.md).
- ❌ TUYỆT ĐỐI không `search_files` thiếu `parentId`.
- ❌ KHÔNG sync file ngoài `mappings:` list (file phải được declared trong config).
- ❌ KHÔNG retry tự động khi gặp lỗi — dừng, báo user.
- ❌ KHÔNG xóa file cũ trên Drive tự động (`delete_orphan_drive_files: false`) — luôn manual review.
- ✅ Mỗi tool call: tuyên bố trước (CLAUDE.local.md `§ Quy trình bắt buộc`).
- ✅ Mỗi file sync xong, write state ngay (phòng crash mất tracking).
- ✅ Knowledge wins — Drive edits sẽ bị overwrite. Educate PM/BA: comment trên Drive hoặc tạo issue repo, đừng edit.

## Idempotency

- Re-run sau khi knowledge không đổi → `compute-hashes.py` báo `pending: 0` → no-op.
- Re-run sau khi sửa 1 file → chỉ file đó re-upload.

## Rollback

Sync sai giữa chừng:
- KHÔNG có undo tự động (Drive không support transactional create).
- User cần:
  1. `git checkout _sync/drive/outbound/state/sync-state.json` (restore state).
  2. Xóa file đã tạo trên Drive manually.

## Schedule (Phase 2 — chưa bật)

Phase 1 hiện tại: **manual** — user trigger từng lần.

Phase 2 sẽ bật cron qua `/schedule`:
```
/schedule create
  name: {{KNOWLEDGE_REPO}}-drive-sync
  cron: "0 9 * * 1"
  prompt: "Đọc {{KNOWLEDGE_REPO}}/_sync/drive/outbound/RUNBOOK.md và sync knowledge lên Drive."
```

## Related skills

- Inbound counterpart (Drive → knowledge): `kb-sync-knowledge`.
- Khi cần thêm file mới vào sync list: edit `_sync/drive/outbound/drive-sync.yml mappings:` trước → run skill.
