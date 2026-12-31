---
name: kb-sync-knowledge
description: Inbound sync — fetch docx/xlsx files PM/BA write in Drive {{DRIVE_PARENT_FOLDER}}/requirements-from-ba/ then convert to markdown and import into {{KNOWLEDGE_REPO}}/09-requirements/. Creates an MR draft (never auto-merges). Use when user says "sync requirements", "import REQ from Drive", "PM vừa viết spec mới", "update knowledge from BA".
---

## Sync Knowledge — Inbound (Drive → 09-requirements/)

> Skill này fetch tài liệu PM/BA viết trên Drive (.docx/.xlsx) → convert markdown → import vào `{{KNOWLEDGE_REPO}}/09-requirements/backlog/` hoặc `business-rules/` → **tạo MR draft** cho human review.
>
> Ngược chiều (knowledge → Drive cho PM/BA đọc): dùng skill `kb-sync-drive`.

## Khi nào dùng

✅ **Đúng case:**
- PM/BA vừa viết REQ-NNNN trên Drive, dev cần fetch để implement.
- PM update BR-NNN có thay đổi rule.
- Định kỳ (vd mỗi sáng workday) sync inbound.
- Sync 1 file cụ thể (vd "sync REQ-0042 thôi").

❌ **KHÔNG dùng skill này khi:**
- Push knowledge lên Drive cho PM đọc → `kb-sync-drive` (outbound).
- URD/PRD lớn chứa nhiều yêu cầu → `/kb-analyze-req`.
- File không match pattern `REQ-NNNN-*.docx` hoặc `BR-NNN-*.docx` → bỏ qua.
- File trong subfolder `02-archived/` hoặc `99-drafts/` → skip per config.

## Ràng buộc tuyệt đối — Drive scope guard

Tuân thủ **Drive scope guard canonical** ở [`_sync/drive/README.md` §3](../../../_sync/drive/README.md) (single-source
cho cả 2 chiều). Claude Code dùng `.claude/hooks/block-drive-out-of-scope.sh`. Trên Codex,
dừng trước khi gọi Drive nếu connector không có cơ chế giới hạn thư mục tương đương.
`ALLOWED_ROOT` = `{{DRIVE_PARENT_FOLDER_ID}}`; KHÔNG `list_recent_files`; KHÔNG `search_files` thiếu
`parentId`; tuyên bố trước mỗi tool call.

- **Chiều này (inbound):** **CHỈ** đọc subfolder `requirements-from-ba/` (ID trong `_sync/drive/inbound/inbound-map.yml`) —
  KHÔNG lan sang `knowledge-from-code/` hay subfolder {{DRIVE_PARENT_FOLDER}} khác.

## Dependencies cần verify trước

```bash
which pandoc || echo "WARN: không có pandoc — vẫn đọc được docx, chỉ không tách ảnh"
python3 -c "import openpyxl, yaml" || echo "ERROR: pip3 install openpyxl pyyaml"
```

Nếu thiếu → DỪNG, báo user cài.

## Quy trình

### Phase 1 — Pre-flight

1. **Đọc `{{KNOWLEDGE_REPO}}/_sync/drive/inbound/RUNBOOK.md`** § 1.
2. **Validate config:**
   ```bash
   cd {{KNOWLEDGE_REPO}}
   ./_sync/drive/inbound/scripts/validate-inbound-config.sh
   ```
   Nếu fail → DỪNG, báo lỗi.

3. **Read sync plan:**
   ```bash
   python3 _sync/drive/inbound/scripts/scan-drive.py --json > /tmp/inbound-plan.json
   ```
   Output cho biết: setup actions còn cần + subfolder cần scan + files đã track.

### Phase 2 — Setup lần đầu (nếu state chưa có folder ID)

4. **Nếu `state.inbound_folder_id == null`:**
   - Tuyên bố: "Sẽ gọi `search_files` để tìm folder `requirements-from-ba` trong {{DRIVE_PARENT_FOLDER}}."
   - Gọi:
     ```
     mcp__claude_ai_Google_Drive__search_files
     query: "name = 'requirements-from-ba' and 'application/vnd.google-apps.folder' = mimeType and '{{DRIVE_PARENT_FOLDER_ID}}' in parents and trashed = false"
     ```
   - **0 kết quả:** báo user: "Folder `requirements-from-ba/` chưa tồn tại trong {{DRIVE_PARENT_FOLDER}}. PM/BA cần tạo trước. Xem `_sync/drive/inbound/README.md §4 Folder Drive convention`."
   - **1 kết quả:** lưu `id` vào `state.inbound_folder_id` + commit vào `inbound-map.yml drive_root.inbound_folder_id`.

5. **Loop qua `inbound-map.yml drive_root.subfolders[]`** (trừ `skip_sync: true`):
   - Mỗi subfolder verify ID:
     ```
     mcp__claude_ai_Google_Drive__search_files
     query: "name = '{subfolder.name}' and 'application/vnd.google-apps.folder' = mimeType and '{state.inbound_folder_id}' in parents and trashed = false"
     ```
   - Lưu mỗi `id` vào `state.subfolders[name].drive_folder_id`.
   - Nếu subfolder thiếu → cảnh báo (KHÔNG tự tạo — đây là folder PM/BA quản lý).

### Phase 3 — Scan + fetch

6. **Loop qua mỗi `state.subfolders[name]`** (có `drive_folder_id != null` và `skip_sync != true`):

   a. **Tuyên bố trước:** "Sẽ gọi `search_files` cho folder `{name}`."

   b. **Gọi:**
      ```
      mcp__claude_ai_Google_Drive__search_files
      query: "'{state.subfolders[name].drive_folder_id}' in parents and trashed = false and (mimeType = 'application/vnd.openxmlformats-officedocument.wordprocessingml.document' or mimeType = 'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet')"
      ```

   c. **Filter response** theo regex `inbound-map.yml file_patterns[].pattern`:
      - Match `REQ-NNNN-*.docx` / `REQ-NNNN-*.xlsx` / `BR-NNN-*.docx` / `US-NNNN-*.docx` / `UC-NNNN-*.docx`.
      - Không match → bỏ qua, log warning.

   d. **Compare `modifiedTime` với `state.files[id].drive_modified_time`:**
      - File chưa có trong state → action: `create`.
      - `modifiedTime > state.files[id].drive_modified_time` → action: `update`.
      - Bằng → skip.

7. **Loop qua mỗi file cần sync:**

   ### 7a. Download

   Tuyên bố: "Sẽ gọi `download_file_content` cho `{name}` (id={id})."

   ```
   mcp__claude_ai_Google_Drive__download_file_content
   fileId: "{drive_file_id}"
   ```

   → Save bytes vào `/tmp/inbound/{drive_file_id}.docx` (hoặc `.xlsx`).

   ### 7b. Convert sang markdown

   **DOCX:**
   ```bash
   cd {{KNOWLEDGE_REPO}}
   ./_sync/drive/inbound/scripts/docx-to-md.sh \
     /tmp/inbound/{drive_file_id}.docx \
     /tmp/inbound/{drive_file_id}.md
   ```

   **XLSX:**
   ```bash
   python3 _sync/drive/inbound/scripts/xlsx-to-md.py \
     /tmp/inbound/{drive_file_id}.xlsx \
     -o /tmp/inbound/{drive_file_id}.md
   ```

   ### 7c. Detect template + extract frontmatter

   ```bash
   python3 _sync/drive/inbound/scripts/extract-frontmatter.py \
     --input /tmp/inbound/{drive_file_id}.md \
     --filename "{drive_file_name}" \
     --drive-owner "{owner_email_if_known}" \
     --output /tmp/inbound/{drive_file_id}.final.md
   ```

   Script tự detect:
   - Template type (srs / user-story / use-case / business-rule).
   - Parse H1 → `title`.
   - Parse section heading "Status: ..." → `status`.
   - Generate target path → comment đầu file: `<!-- _target_path: 09-requirements/backlog/REQ-NNNN-slug.md -->`.
   - Warnings nếu thiếu AC / target_service.

   ### 7d. Determine target path + read repo state

   Đọc `<!-- _target_path: ... -->` từ output. Extract `TARGET_PATH`.

   - **Nếu `TARGET_PATH` chưa tồn tại trong repo** → Scenario A (file mới): copy `.final.md` → `TARGET_PATH`.
   - **Nếu đã tồn tại** → đọc hiện tại + compute sha256 + so với `state.files[id].repo_hash_at_last_sync`:
     - **Scenario B (Drive mới, repo unchanged):** overwrite `TARGET_PATH`.
     - **Scenario C (cả 2 đều đổi):** save Drive version vào `09-requirements/backlog/.pending-conflicts/REQ-NNNN-FROM-DRIVE.md` + mark `state.files[id].conflict = true`. KHÔNG overwrite repo.
     - **Scenario E (REQ status ∈ approved/in-development/done/verified):** force vào `.pending-conflicts/` (theo `conflict_policy.on_implementation_locked`). Đọc frontmatter `09-requirements/backlog/REQ-NNNN-*.md` để check status hiện tại.

   ### 7e. Update state ngay sau mỗi file

   > Shape chuẩn của `inbound-state.json` là `_sync/drive/inbound/state/inbound-state.schema.json`
   > (envelope dùng chung với outbound ở `_sync/sync-state-base.schema.json`) — block dưới chỉ
   > minh hoạ; thêm/đổi field thì sửa schema, đừng để prose lệch schema.
   ```json
   state.files[drive_file_id] = {
     "drive_file_name": "REQ-0042 - Bulk evaluate.docx",
     "drive_modified_time": "<from Drive metadata>",
     "drive_owner_email": "<from Drive>",
     "repo_target_path": "09-requirements/backlog/REQ-0042-bulk-evaluate.md",
     "repo_hash_at_last_sync": "<sha256 của file repo NGAY SAU import>",
     "last_synced_at": "<ISO now>",
     "last_sync_status": "success" | "conflict",
     "last_sync_error": null,
     "conflict": false | true,
     "template_detected": "srs" | "user-story" | "use-case" | "business-rule",
     "warnings": [...]
   }
   ```

   Ghi `_sync/drive/inbound/state/inbound-state.json` ngay (incremental).

### Phase 4 — Create branch + MR

8. **Tạo branch:**
   ```bash
   cd {{KNOWLEDGE_REPO}}
   git checkout -b inbound-sync/$(date +%Y%m%d-%H%M)
   ```

9. **Stage:**
   ```bash
   git add 09-requirements/backlog/ \
           09-requirements/business-rules/ \
           09-requirements/backlog/.pending-conflicts/ \
           _sync/drive/inbound/state/inbound-state.json \
           _sync/drive/inbound/inbound-map.yml \
           CHANGELOG.md
   ```

10. **Append CHANGELOG entry vào `[Unreleased] ### Inbound synced`:**

    ```markdown
    ### Inbound synced — Drive → knowledge (YYYY-MM-DD)

    Imported từ `{{DRIVE_PARENT_FOLDER}}/requirements-from-ba/`:
    - **Created:** {list của REQ/BR mới}
    - **Updated:** {list updated}
    - **Conflicts (pending human merge):** {list trong .pending-conflicts/}
    - **Failed parse:** {list, kèm lý do}
    ```

11. **Commit:**
    ```
    inbound(drive): sync N requirement(s) từ Drive

    - Created: <list filename>
    - Updated: <list filename>
    - Conflicts: <list filename> (cần human merge tại .pending-conflicts/)

    Source: {{DRIVE_PARENT_FOLDER}}/requirements-from-ba/
    ```

12. **Push + create MR:**
    - `git push -u origin HEAD` → user tự tạo MR trên UI hoặc dùng `glab mr create`.
    - Thêm reviewers từ `inbound-map.yml pr_policy.add_reviewers`.
    - Label `docs/requirements` + `inbound-sync`.

13. ⚠ **TUYỆT ĐỐI KHÔNG auto-merge.** MR phải có human reviewer.

### Phase 5 — Report

```
✓ Inbound sync hoàn tất
  • Files Drive scanned: N
  • New REQ/BR created:  X (list)
  • REQ/BR updated:      Y (list)
  • Conflicts (pending): Z (list, cần merge thủ công)
  • Failed parse:        F (list, kèm lý do)
  • Skipped (unchanged): U

Branch: inbound-sync/YYYYMMDD-HHMM
MR: <URL>

Files cần human action:
  - 09-requirements/backlog/.pending-conflicts/REQ-0042-FROM-DRIVE.md
    (Drive version, conflict với repo file ./REQ-0042-bulk-evaluate.md.
     PM cần quyết định merge hoặc tạo REQ supersede.)

Warnings:
  - REQ-0089: thiếu `target_service` trong frontmatter — cần PM/BA bổ sung.
  - BR-014: section "Logic chi tiết" rỗng — placeholder chưa fill.
```

## Hard rules

- ❌ TUYỆT ĐỐI không `list_recent_files` / `search_files` thiếu parentId.
- ❌ TUYỆT ĐỐI không auto-merge MR — luôn human review.
- ❌ KHÔNG đọc file ngoài subfolder `requirements-from-ba/` (kể cả trong {{DRIVE_PARENT_FOLDER}}).
- ❌ KHÔNG retry khi MCP throw error — dừng, báo user.
- ❌ KHÔNG force overwrite repo file ở Scenario C/E — luôn `.pending-conflicts/`.
- ❌ KHÔNG xóa repo file khi Drive xóa — chỉ cảnh báo.
- ❌ KHÔNG import file không match filename pattern — log warning, skip.
- ✅ Mỗi tool call: tuyên bố trước.
- ✅ Mỗi file xong: write state ngay (incremental).
- ✅ REQ status đã `approved+` → bắt change request workflow (Scenario E), không tự sửa.

## Idempotency

- Re-run khi Drive không đổi → `scan-drive.py` báo 0 file cần sync → no-op (chỉ verify state).
- Re-run sau khi sửa 1 file Drive → chỉ file đó re-import.
- Re-run khi state corrupt → `git checkout _sync/drive/inbound/state/inbound-state.json`, sync lại từ đầu.

## Rollback

- Branch chưa merge: `git checkout main && git branch -D inbound-sync/YYYYMMDD-HHMM`.
- MR đã merge: cherry-pick revert + tạo REQ mới supersede (KHÔNG sửa REQ cũ).

## Schedule (Phase I6 — chưa bật)

Phase 1 hiện tại: **manual**.

Phase I6 bật cron:
```
/schedule create
  name: {{KNOWLEDGE_REPO}}-inbound-sync
  cron: "0 8 * * 1-5"
  prompt: "Đọc {{KNOWLEDGE_REPO}}/_sync/drive/inbound/RUNBOOK.md và sync requirements mới từ Drive."
```

## Related skills

- Outbound counterpart (knowledge → Drive): `kb-sync-drive`.
- Sau khi REQ imported và approved: dùng `kb-implement-from-req` skill với REQ-ID để implement.
- Khi conflict scenario C/E cần resolve: dev đọc `.pending-conflicts/REQ-XXX-FROM-DRIVE.md` + REQ repo gốc, quyết định merge thủ công hoặc tạo REQ supersede.

## Anti-patterns

- ❌ "PM nhờ sửa nhanh 1 chỗ trong REQ approved" → KHÔNG. PM phải tạo REQ supersede mới.
- ❌ "Skip conflict, force overwrite cho đỡ phiền" → KHÔNG. Phá audit + lost work.
- ❌ "Đặt tên file Drive linh hoạt vd `Requirement đánh giá ticket.docx`" → parser skip. Phải `REQ-NNNN - title.docx`.
- ❌ "Sync luôn cả 99-drafts/" → vi phạm config `skip_sync: true`, PM/BA chưa muốn share.
