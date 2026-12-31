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
  short-description: Orchestrate init / resume / sync scan → docs → audit toàn bộ KB
---

# kb-generate — Orchestrator init · resume · sync (scan → docs → audit)

Skill này **đóng gói quy trình E2E** biến một workspace (KB nằm cạnh các repo code)
thành một Knowledge Base có tài liệu + verdict audit, **và giữ nó đồng bộ qua thời gian**.
Nó **gọi lại tài nguyên sẵn có** (script + agent), KHÔNG nhồi logic mới.

> **Read/write scope:** skill này (pipeline scan/docs/audit) **chỉ GHI trong
> `knowledge-base/`**. TUYỆT ĐỐI không sửa source code của repo nào (đó là việc của
> `/kb-feature-task`). KHÔNG commit/push trừ khi user yêu cầu.
>
> **Ngoại lệ cho cấu hình agent khi được phép ghi ở repo đích.** Bước 5.8 tạo
> `.claude/` và `CLAUDE.md`. Bước 5.9 sinh skill dev theo phạm vi bên dưới.
> Không sửa code, commit hay push repo nguồn.

## Nguyên tắc xuyên suốt
- **Code là source of truth** — đi ngược từ code ra tài liệu. Mục nào KHÔNG suy được
  từ code (business intent, business rule policy) → ghi `> TODO (cần Core/BA): …`,
  **tuyệt đối không bịa**.
- **Không tự append feature vào manifest** — phải để user duyệt (CLAUDE.md §6).
- **Permission=0 ở .NET là bình thường** nếu service dùng permission runtime
  (middleware) thay vì hằng số `*Permissions.cs` — KHÔNG coi là lỗi.
- **Song song hóa an toàn (đọc kỹ — quy tắc xuyên suốt skill này):** phần CHẬM là *đọc/mine
  code*, *viết doc* và *chấm doc*. Song song hóa được CẢ đọc LẪN ghi — miễn giữ đúng **bất biến
  sở-hữu-file: hai tiến trình KHÔNG bao giờ cùng ghi một file.** Cụ thể:
  - **ĐỌC/mine/chấm → fan-out read-only:** `kb-explore`/Explore chạy SONG SONG **≤4 bản**
    một đợt (cap để khỏi nổ token/tiến trình), mỗi bản trả một **"evidence pack"** có `path:line`.
  - **GHI file ĐỘC LẬP → fan-out writer-subagent (≤4, loại có quyền Write):** mỗi writer SỞ HỮU
    **đúng MỘT** file output không-dùng-chung và chỉ ghi file đó — một `docs/features/<slug>.md`
    (Bước 5), một file taxonomy `NN-*.md` (Bước 5.5), hoặc một `../<repo>/CLAUDE.md` (Bước 5.8).
    Writer tự mine + tự viết + tự thêm anchor TRONG-FILE của nó (vd `<!-- BEGIN: feature-<slug> -->`).
    Hai writer KHÔNG bao giờ trỏ cùng một path; prompt mỗi writer phải chốt rõ ranh giới file đó.
  - **GHI file DÙNG CHUNG → chỉ MAIN, TUẦN TỰ:** `_meta/manifest.yml`, `CHANGELOG.md`,
    `_meta/state/kb-sync-state.yml`, và anchor `scan-*` (do `gen-knowledge.py` ghi) là tài nguyên chung
    → **chỉ main** đụng, lần lượt; writer-subagent TUYỆT ĐỐI không chạm. Sau khi các writer xong,
    main mới wire phần dùng chung (trỏ `knowledge_anchors` của manifest vào doc, 1 dòng CHANGELOG).
  - Mẫu chuẩn lặp ở Bước 1/5/5.5/6: **fan-out (mine và/hoặc viết file-độc-lập, ≤4) → main serialize
    phần file-dùng-chung**.
- **Mọi lần chạy đều bắt đầu bằng STATUS** (Bước S) để biết đang ở mode nào — không
  bao giờ scan mù.

---

## Bước S — STATUS trước tiên (chọn mode init / resume / sync)

Luôn chạy đầu tiên — nó đọc 3 nguồn sự thật (checkpoint, snapshot, git HEAD live) và
nói cho bạn biết phải làm gì:

```bash
python3 _meta/scripts/kb-sync-status.py
```

Đọc dòng `KB-SYNC VERDICT` rồi rẽ nhánh:

| VERDICT | Nghĩa | Mode → vào Bước |
|---------|-------|-----------------|
| `INIT_NEEDED` | scan-config còn seed / chưa có snapshot | **INIT** → Bước 0 |
| `RESUME_NEEDED` | checkpoint dở dang (mất điện/đổi session) | **RESUME** → phase `phases_pending[0]` |
| `ENGINE_CHANGED` | engine đã `/kb-upgrade` khác `scan_engine_version` → scanner có thể đổi, scan cũ STALE dù source không đổi | **SYNC BẮT BUỘC re-scan** → bỏ `scan-pipeline` khỏi `phases_done` rồi vào Bước 3 (KHÔNG skip vì "source chưa đổi") |
| `CODE_AHEAD` | ≥1 service có HEAD mới hơn lần scan, hoặc drift có undocumented | **SYNC** → Bước 3 (re-scan service đổi) |
| `DOCS_AHEAD` | manifest có endpoint KHÔNG còn trong code (stale) | **SYNC-DOCS** → Bước 4 (cảnh báo + xử lý) |
| `CHECKPOINT_STALE` | code khớp scan nhưng chưa chốt checkpoint | chạy Bước 6 (audit) + emit checkpoint |
| `DOC_LINK_BROKEN` | feature có `knowledge_anchor` treo | sửa anchor/doc (Bước 5) |
| `UP_TO_DATE` | KB khớp code tại HEAD | kiểm agent-context và drift bộ skill đã chọn trước khi dừng |

`--json` để máy đọc; `--no-drift` cho nhanh khi chỉ cần xem checkpoint.

**Phạm vi bộ skill dev.** Giữ cùng lựa chọn cho mọi lệnh sinh và kiểm tra drift ở Bước S, 5.9, 6 và SYNC.
Nếu người dùng chỉ yêu cầu một repo, dùng `--service <id>` và chỉ xử lý repo đó trong phần kiểm tra bên dưới.
Chỉ thêm `--codex` khi người dùng yêu cầu skill Codex cho repo đích.

> **Kiểm agent-context kể cả khi `UP_TO_DATE` (đừng thoát sớm).** Verdict chỉ đo drift
> code↔doc — nó KHÔNG biết `.claude/`+`CLAUDE.md` ở workspace root / các repo có còn không
> (user có thể đã xoá để test, hoặc KB scaffold từ engine trước khi có Bước 5.8, hoặc checkpoint
> đánh dấu `agent-context` done nhưng file đã bị xoá). Trước khi báo "không có gì để làm", verify:
> ```bash
> { test -f ../CLAUDE.md && test -d ../.claude; } || echo "ROOT: thiếu agent-context → Bước 5.8"
> # Drift: KB sinh TRƯỚC bản có cặp hook KB-first → .claude tồn tại nhưng thiếu hook (agent
> # sẽ bỏ qua KB, nhảy sang grep source). Sentinel = inject-kb-nudge (hook MỚI nhất; có nó ⇒ đã
> # wire đủ cả SessionStart inject-kb-routing lẫn UserPromptSubmit inject-kb-nudge). Re-wire Bước 5.8.
> grep -q inject-kb-nudge ../.claude/settings.json 2>/dev/null \
>   || { test -d ../.claude && echo "ROOT: .claude CŨ thiếu cặp hook KB-first → re-wire Bước 5.8 (mục 2)"; }
> ```
> Với mỗi service trong phạm vi đã chọn, đặt `p` theo `path` của ID đó trong `_meta/config/scan-config.yml`.
> Ví dụ cho `api-service`
> ```bash
> p=my-service-api
> test -f "../$p/CLAUDE.md" || echo "$p: thiếu agent-context → Bước 5.8"
> grep -q inject-kb-nudge "../$p/.claude/settings.json" 2>/dev/null \
>   || { test -d "../$p/.claude" && echo "$p: .claude CŨ thiếu cặp hook KB-first → re-wire Bước 5.8 (mục 3)"; }
> ```
> Thiếu **hoặc** drift agent-context (5.8) → **chạy Bước 5.8** (re-wire: rel_link 2 hook + mk_settings ghi đè
> settings.json để thêm SessionStart + UserPromptSubmit — an toàn vì chỉ đụng `.claude/settings.json` +
> symlink, không đụng CLAUDE.md team viết tay).
>
> Trước khi dừng với `UP_TO_DATE`, chạy `python3 _meta/scripts/gen-repo-skills.py --drift` theo phạm vi đã chọn.
> Ví dụ, nếu cần Codex riêng cho API, chạy `python3 _meta/scripts/gen-repo-skills.py --codex --service api-service --drift`.
> Nếu bộ skill thiếu hoặc cũ, sang Bước 5.9 rồi chạy lại đúng lệnh kiểm tra. Nếu gặp symlink, giữ nguyên và báo đường dẫn bị chặn.
> Chỉ báo hoàn tất khi đủ agent-context và lệnh trả mã 0.
> Nếu mã 2, kiểm tra lại cấu hình và ID service. Không tự chuyển sang toàn bộ repo.

> **Checkpoint là file `_meta/state/kb-sync-state.yml`** — ghi commit nguồn mỗi service tại lần
> scan đã "chốt" + phase đã xong + verdict audit gần nhất. Đây là thứ cho phép RESUME
> qua session khác / sau khi mất điện. Script status read-only; **skill này ghi nó**
> (xem Bước CP).

**Mở nhật ký lần chạy (run-log) — ngay khi vào skill, TRƯỚC khi rẽ nhánh mode:**

```bash
python3 _meta/scripts/gen-run-log.py start --mode <INIT|RESUME|SYNC|SYNC-DOCS>
```

Ghi ngày + giờ bắt đầu + HEAD của KB vào `_meta/state/gen-run.current.json`. Cuối lần
chạy sẽ `end` để chốt duration + tokens + cost (Bước CP). Nếu `start` báo "đã có bản ghi
đang mở" ⇒ lần trước quên `end` → chạy `end` chốt nốt rồi `start` lại. Với mode chỉ-kiểm
(verdict `UP_TO_DATE` và không phải làm gì) có thể bỏ qua run-log — nó dành cho lần chạy
THỰC SỰ gen/sync.

---

## MODE INIT — lần đầu onboard codebase (verdict INIT_NEEDED)

### Bước 0 — Pre-flight

```bash
python3 -c "import yaml; print('pyyaml OK')" || echo "THIẾU → pip install pyyaml"
command -v yq || echo "THIẾU yq (non-fatal — vài cross-check audit giảm độ chặt)"
git --version
ls -1 ..        # KB phải nằm CẠNH các repo code (code_root sẽ là '..')
```

**Đảm bảo mốc PIN ENGINE VERSION tồn tại (cho /kb-upgrade sau này).** KB cần biết
nó đang ở engine version nào để sau này `/kb-upgrade` tính được delta cần nâng. Nếu
`_meta/versions/kb-version.yml` chưa có (hoặc đang là bản copy thừa kế history của upstream),
khởi tạo lại mốc init của CHÍNH project này:

```bash
# Nếu chưa có kb-version.yml → tạo từ mẫu; engine_version = suite_version hiện tại;
# history bắt đầu bằng 1 mục action: init, date = hôm nay.
test -f _meta/versions/kb-version.yml || cp _meta/versions/kb-version.example.yml _meta/versions/kb-version.yml
SUITE=$(grep -E '^suite_version:' _meta/benchmark/kb-expectations.yml | sed 's/.*"\(.*\)".*/\1/')
echo "engine_version hiện tại nên = suite_version = $SUITE — sửa _meta/versions/kb-version.yml cho khớp,"
echo "và đảm bảo history[0] = { date: <hôm nay>, version: $SUITE, action: init, audit_verdict: <verdict Bước 6> }."
```

> **Vì sao ở đây:** `kb-version.yml` thuộc DATA (team sở hữu) và là **mốc duy nhất**
> để `/kb-upgrade` biết "đang ở đâu, nâng từ đâu". Khâu gen-KB phải đặt mốc này ngay
> từ đầu — nếu không, lần upgrade đầu tiên sẽ phải đoán version. KHÔNG trộn với
> `kb-sync-state.yml` (file đó lo tiến độ gen/sync docs, không phải engine version).
> Cập nhật `audit_verdict` của mục `init` bằng verdict thật sau khi chạy audit ở Bước 6.

### Bước 1 — Khám phá codebase (Explore subagent SONG SONG)

Fan-out **≤4 Explore subagent song song** (read-only) khảo sát các repo cạnh `knowledge-base/`.
Mỗi agent trả về: tên repo, stack (`.sln`/`package.json`/`pubspec.yaml`…), vị trí
controller/route, ước lượng số file. Mục tiêu: biết mỗi repo khai `language` gì.

Scanner hỗ trợ: `dotnet`, `angular`, `flutter`, `python`, `go`, `typescript-react`.
Stack ngoài danh sách → ghi chú tài liệu hoá tay, KHÔNG ép vào detector sai.

> Tham chiếu nhận diện stack: `_meta/config/scan-config.example.yml`.

**→ Chốt checkpoint phase `explore` (Bước CP).**

### Bước 2 — Wire `_meta/config/scan-config.yml` + dọn seed manifest

1. `code_root: ".."` (KB nhìn sang repo anh em).
2. Thay block `services:` bằng service thật. Mỗi entry: `id` (kebab-case),
   `path` (thư mục repo, thường = repo root cho .NET đa-project), `language` đúng.
   - .NET: thường KHÔNG set `route_prefix` (controller tự mang `[Route("api/v1/...")]`).
   - Angular: `routing_glob`/`service_glob` nếu khác mặc định.
   - Flutter: `route_file` (mặc định `lib/route/page_routes.dart`).
3. Dọn seed `_meta/manifest.yml`: đổi `project:` sang dự án thật, xoá service/
   bounded_context/feature seed (vd "ticket"), `bounded_contexts: []` + `features: []`
   để TRỐNG (điền ở Bước 4). Giữ ADR/runbook nếu file tồn tại thật.
   **Cảnh báo:** khi để mảng rỗng, đừng dùng `replace("features: []", …)` mù — nó
   trùng `related_features: []` trong ADR. Sửa đúng block top-level.
4. **PURGE seed DOC files (bắt buộc, chống leak).** Dọn manifest thôi CHƯA đủ: template
   ship kèm doc seed mồ côi. Nếu không xoá → chúng leak vào KB dự án thật (REQ/BR/service
   giả trỏ domain `ticket` không tồn tại). Danh sách seed = giống `/kb-upgrade` M2.0:
   ```bash
   rm -f services/ticket.md docs/features/ticket-comment.md
   rm -f 09-requirements/backlog/REQ-0001-*.md 09-requirements/business-rules/BR-001-*.md
   # traceability-matrix.md: reset các hàng seed về khung rỗng (giữ heading + format tham khảo)
   ```
   Nhận diện seed (đừng xoá nhầm DATA thật): marker `seed-data` / `sprint: seed` trong
   file, hoặc id trỏ domain mẫu `ticket`/`REQ-0001`/`BR-001`. KHÔNG đụng `_templates/`.
   **Assert sạch seed (scope đúng thư mục DATA — tránh false-positive trên `.claude/`):**
   ```bash
   grep -rilE 'seed-data|sprint: *seed' services docs/features 09-requirements --include='*.md' 2>/dev/null \
     && echo "✗ CÒN SEED LEAK — dọn nốt" || echo "✓ sạch seed"
   grep -qi '\bticket\b' 09-requirements/traceability-matrix.md && echo "✗ traceability còn hàng ticket seed" || echo "✓ matrix sạch"
   ```
5. **RESET CHANGELOG.md về log của DỰ ÁN (chỉ INIT, chống trộn engine↔project).** `CHANGELOG.md`
   clone verbatim nên vẫn mang **lịch sử phát triển ENGINE** (kb_tools, pipeline, version 1.x —
   log của upstream, KHÔNG phải của dự án). Nếu để nguyên, các bước sau (4/5/5.5/5.8) append entry
   tài liệu dự án LÊN TRÊN lịch sử engine → hai log trộn vĩnh viễn. `init-knowledge.sh` đã reset việc
   này khi scaffold; đây là **lưới an toàn** cho luồng bỏ qua initializer (vd migrate). **Marker-gated
   → idempotent, KHÔNG bao giờ xoá entry dự án đã có.** Engine history KHÔNG mất — `/kb-upgrade` đọc
   nó từ upstream git (`origin/main`), không từ file local.
   ```bash
   MK='<!-- project-changelog: reset at scaffold — engine dev history lives upstream (origin/main), not here -->'
   if grep -qF "$MK" CHANGELOG.md 2>/dev/null; then
     echo "✓ CHANGELOG.md đã là log dự án (marker có) — giữ nguyên, chỉ append"
   else
     python3 - CHANGELOG.md "<TÊN DỰ ÁN>" "$MK" <<'PY'
import sys, pathlib, re
path, project, marker = pathlib.Path(sys.argv[1]), sys.argv[2], sys.argv[3]
text = path.read_text(encoding="utf-8")
m = re.search(r'(?m)^## \[', text)          # preamble = phần trước heading version đầu tiên
preamble = text[:m.start()].rstrip() if m else "# Changelog"
path.write_text(
    f"{preamble}\n\n{marker}\n\n## [Unreleased]\n\n### Added\n"
    f"- Khởi tạo knowledge base cho {project} (scaffold từ KB-template engine). "
    "Lịch sử phát triển engine nằm ở upstream git (`origin/main`), KHÔNG trộn vào changelog dự án này.\n",
    encoding="utf-8")
print(f"✓ CHANGELOG.md reset → log dự án {project} (engine history giữ ở upstream)")
PY
   fi
   ```

**Verify:** `grep '^code_root:' _meta/config/scan-config.yml` = `".."`; mỗi `path` `ls ../<path>` tồn tại; assert seed ở bước 4 in `✓`; `grep -c '^## \[' CHANGELOG.md` = 1 (chỉ còn `[Unreleased]`, không còn heading version engine `## [1.x]`).
**→ Chốt checkpoint phase `wire-config`.**

### Bước 3 — Pipeline scan (5 mắt xích)

> **Nguồn pipeline (single-source): [`agents/kb-scan.md`](../../../agents/kb-scan.md) §2–5.**
> Trình tự đúng + cờ từng script (`scan-code` → `add-anchors` → `gen-knowledge` →
> `diff-manifest` → `validate-manifest.sh`) được đặc tả MỘT chỗ ở đó để khỏi drift —
> KHÔNG chép lại cả block lệnh ở đây. Skill này chỉ là **orchestrator**: chạy đúng trình
> tự ấy rồi bọc thêm phần checkpoint/stop-on-empty/no-touch-source dưới đây.

Chạy pipeline theo agent ở trên, kèm các ràng buộc riêng của orchestrator:

- Mỗi service: tạo `services/<id>.md` từ `services/_template.md` nếu chưa có (sed
  thay placeholder SERVICE_ID), rồi add-anchors + gen-knowledge điền block `scan-*`.
- **DỪNG & báo user** nếu một service ra `endpoints=0 + routes=0 + state=0` → sai
  `path`/`language`/detector. Quay lại Bước 2.
- Frontend/mobile: anchor `scan-routes-<id>` / `scan-state-<id>` chỉ mọc khi có dữ liệu.
- KHÔNG đụng source: `cd .. && for r in */; do (cd "$r" && git status --short); done`
  → chỉ `knowledge-base/` được phép thay đổi.

**→ Chốt checkpoint phase `scan-pipeline`.**

### Bước 4 — Review & duyệt manifest feature (DỪNG HỎI user)

Từ `diff-manifest.py`: gom endpoint/permission theo **resource-group** (service +
segment tài nguyên), đề xuất feature (id, bounded_context, owner_service, endpoints
khớp byte-chính-xác chuỗi `"METHOD path"`, permissions). **Hỏi user duyệt** cách gom
(1 feature/resource? gom nhỏ? feature nào bỏ?). Sau duyệt → cập nhật manifest,
`validate-manifest.sh` tới `exit 0`, mỗi thay đổi 1 dòng CHANGELOG.

> Drift mục tiêu sau khi duyệt: `0 undocumented / 0 stale`, matches cao → check
> Critical `manifest-code-drift` = 10 (không FAIL/UNVERIFIED).

**→ Chốt checkpoint phase `manifest-review`.**

### Bước 5 — Sinh `docs/features/` từ code (code→doc reverse)

Cho feature CHƯA có tài liệu Core/BA: sinh `docs/features/<slug>.md` theo rubric
`docs/benchmark.md` (10 tiêu chí + Sync Gate).

**Protocol fan-out writer (BẮT BUỘC khi ≥2 feature — đây là phần nặng-token nhất của cả luồng):**

1. **Fan-out writer-subagent SONG SONG (≤4/đợt, loại có quyền Write):** chia các feature cần doc
   thành batch ≤4. **Mỗi writer SỞ HỮU đúng MỘT `docs/features/<slug>.md`** và tự làm trọn gói cho
   feature đó: (a) mine code — Main Flow (các bước + nhánh), APIs/Events/Jobs, Data Schema
   (entity/field), Dependencies (service/queue/DB), Edge Cases, Code Map, Business Rules
   đọc-được-từ-code, **mọi mục kèm `path:line`**; (b) viết `docs/features/<slug>.md` theo rubric
   `docs/benchmark.md`; (c) thêm anchor TRONG-FILE `<!-- BEGIN: feature-<slug> -->…<!-- END -->`.
   Prompt mỗi writer phải chốt: "**chỉ ghi đúng file `docs/features/<slug>.md` của ngươi; TUYỆT ĐỐI
   không chạm `_meta/manifest.yml`, `CHANGELOG.md`, service docs, hay file của writer khác**." Hai
   writer không bao giờ cùng một slug.
2. **Main WIRE phần dùng chung, TUẦN TỰ (sau khi các writer trả về):** với mỗi doc vừa sinh, main
   trỏ `knowledge_anchors` của feature trong `_meta/manifest.yml` vào doc + ghi 1 dòng `CHANGELOG.md`.
   Đụng `manifest.yml`/`CHANGELOG.md`/anchor `scan-*` **chỉ main làm, lần lượt** (bất biến
   "Song song hóa an toàn" ở đầu skill). Cuối đợt chạy `validate-manifest.sh` tới `exit 0`.

> Vì sao tách kiểu này: viết N feature doc là phần nặng-token nhất của cả luồng. Mỗi doc là một
> file ĐỘC LẬP nên fan-out writer ghi song song an toàn (không hai tay cùng file). Chỉ phần wiring
> vào file dùng chung (manifest/CHANGELOG) là serialize ở main — phần này nhẹ và nhanh.

- Điền thật từ code: Main Flow (Mermaid), APIs/Events, Data Schema, Dependencies,
  Edge Cases, Code Map, Business Rules (validation/state-transition đọc được từ code).
- KHÔNG suy được → `> TODO (cần Core/BA): …` + nêu evidence còn thiếu.
- Metadata header bắt buộc: `Source Commit` (= `git rev-parse HEAD` repo nguồn),
  `Scan Coverage`, `Evidence`, `Last Audited`.
- Anchor TRONG-FILE `<!-- BEGIN: feature-<slug> -->…<!-- END -->` do **writer** thêm vào doc của nó;
  còn trỏ `knowledge_anchors` từ feature manifest vào doc là việc **main** (bước wire tuần tự).
- Pilot 3 stack trước (1 .NET + 1 Angular + 1 Flutter) = batch đầu (3 writer song song), verify đạt chuẩn (Bước 6
  Panel B), **báo user xin go-ahead** rồi mở rộng theo batch — KHÔNG cố sinh tất cả 1 lần.

**→ Chốt checkpoint phase `docs-features`.**

### Bước 5.5 — Điền taxonomy 00-14 mức CODE-suy-được (đừng bỏ trống)

> **Vì sao bước này (đừng bỏ qua):** onboard chỉ sinh `services/` + `docs/features/` rồi dừng
> sẽ để 00-14 (architecture, tech-stack, conventions…) NGUYÊN placeholder `{{...}}` — KB "có
> feature nhưng rỗng kiến thức nền". Đây là gap phổ biến nhất. Điền những gì code nói được NGAY.

**Fan-out writer SONG SONG (≤4, loại có quyền Write) — mỗi writer SỞ HỮU đúng MỘT file `NN-*.md`:**
mỗi 00-14 là một file ĐỘC LẬP nên chia theo FILE, không phải theo "nhóm" chồng lấn — vd 1 writer lo
`02-tech-stack.md` (mine `.csproj`/`package.json`/`pubspec.yaml` mỗi repo → viết), 1 writer lo
`01-architecture.md` (service map + inter-service contract từ `scan-config.yml` + manifest), 1 writer
lo `03-conventions.md` (layering/route-prefix/naming), 1 writer lo `12-api-catalog.md` (tổng hợp từ
anchor `scan-endpoints-*` đã sinh). Mỗi writer tự mine (`path:line`) + tự viết đúng file của nó +
giữ frontmatter OKF-style; **không chạm file 00-14 khác, không chạm manifest/CHANGELOG**. Main chỉ
ghi 1 dòng CHANGELOG sau cùng (file dùng chung).

> **⚠️ Anchor discipline cho file có `scan-*` (đặc biệt `12-api-catalog.md`):** file này chứa khối
> auto-managed `<!-- BEGIN: scan-catalog-* -->` + `scan-endpoints-*` do `gen-knowledge.py` sinh ở
> **Bước 3** — writer sở hữu `12-api-catalog.md` **chỉ viết phần free-form quanh chúng** (tổng hợp /
> diễn giải / index) và **TUYỆT ĐỐI không sửa nội dung BÊN TRONG khối `scan-*`** (Hard Rule anchor).
> Các file 00-14 còn lại (`01`/`02`/`03`/`13`/`14`…) hiện không có khối `scan-*` nên viết tự do toàn file.

Đi từng file taxonomy theo `docs/completeness-checklist.md`, điền phần **suy được từ scan +
manifest đã có** (KHÔNG bịa nghiệp vụ):
- `02-tech-stack.md` — runtime/framework/datastore từ `.csproj` / `package.json` / `pubspec.yaml` đã scan.
- `01-architecture.md` — service map + inter-service contract từ `scan-config.yml` + manifest `services[]`/`bounded_contexts[]`.
- `03-conventions.md` — layering/route-prefix/naming đọc được từ cấu trúc code.
- `12-api-catalog.md` — tổng hợp endpoint từ các anchor `scan-endpoints-*` đã sinh.
- `13-data-dictionary.md` / `14-events.md` — entity/event nếu scan ra; chưa có thì để ngưỡng tối thiểu.
- Phần CẦN người/BA quyết (business-domain, security threat-model, SLO…) → để `> TODO (cần BA)`,
  KHÔNG bịa. Báo user rõ file nào mới ở mức code-derivable, file nào chờ BA.

> Không cố điền hết hoàn hảo — điền mức code-derivable để `placeholder-hygiene` + Pass G
> completeness không còn báo "rỗng", phần nghiệp vụ điền dần khi có BA. Audit Bước 6 (Pass G)
> sẽ liệt kê chính xác file nào còn thiếu gì.

**→ Chốt checkpoint phase `taxonomy-fill`.**

### Bước 5.8 — Gen agent-context (`.claude/` + `CLAUDE.md`) cho workspace root + mỗi repo

> **Vì sao bước này:** KB chỉ là tài liệu — agent thực sự làm việc TRONG từng repo code
> (và ở workspace root khi cần nhìn cả hệ thống), KHÔNG ở trong KB. Nếu workspace root +
> các repo chưa có `.claude/` + `CLAUDE.md`, agent vào đó sẽ "mù": không biết repo này là gì,
> tài liệu canonical nằm ở đâu, hard-rule chung ra sao. Bước này sinh "operating manual"
> cho từng nơi, **trỏ ngược về KB** làm nguồn tri thức.

> **Điều kiện chạy (idempotent — chỉ gen khi THIẾU):** chỉ tạo ở nơi CHƯA có `.claude/` /
> `CLAUDE.md`. Nơi đã có (team đã viết tay) → **KHÔNG đè**; hỏi user nếu muốn refresh.
> **Scope:** đây là ngoại lệ write-scope đã nêu ở đầu skill — ghi ra ngoài KB nhưng **chỉ**
> file agent-context, **không** sửa source, **không** commit/push repo nguồn.
> Hook `block-write-outside-kb.sh` cho phép đúng các file này (`CLAUDE.md`/`AGENTS.md`/`.claude/**`
> trong workspace subtree = thư mục cha của KB), nên phase này không bị guard chặn. KB cũ scaffold
> từ engine trước bản fix mang hook cũ → cần `/kb-upgrade` để nhận ngoại lệ này.

**Phát hiện thiếu** (workspace root = `code_root` = thư mục cha của KB; danh sách repo lấy từ
`_meta/config/scan-config.yml#services[].path` + `_meta/manifest.yml#services`):

```bash
KBDIR=$(basename "$PWD")                       # vd "du-doan-nha-knowledge"
test -f ../CLAUDE.md  || echo "ROOT: thiếu CLAUDE.md → gen"
test -d ../.claude    || echo "ROOT: thiếu .claude/ → gen"
# mỗi repo:
for p in $(yq -r '.services[].path' _meta/config/scan-config.yml 2>/dev/null); do
  test -f "../$p/CLAUDE.md" || echo "$p: thiếu CLAUDE.md → gen"
done
```

**Nguyên tắc CURATE (đọc trước — đây là điểm sửa: gen có ÍCH, không gen "1 nùi"):**
KB có 10 skills + 9 agents + 4 hooks, nhưng **đa số là KB-authoring chỉ chạy được khi cwd nằm
TRONG KB** (skills phân giải KB root bằng cách đi ngược tìm `CLAUDE.md`+`_meta/manifest.yml` —
đứng ở repo/workspace-root *sibling* sẽ KHÔNG thấy KB → chạy là fail). Symlink cả thư mục ra ngoài
= phơi một đống lệnh không xài được, làm rối `/menu`. Vì vậy **chỉ symlink TỪNG MỤC trong allow-list
dưới đây**, phần còn lại để nguyên trong KB:

| Tài nguyên | Workspace root `../` | Mỗi repo `../<path>/` | Vì sao |
|---|:--:|:--:|---|
| agent `kb-explore` | ✅ | ✅ | read-only, đọc code theo path — chạy bất kể cwd |
| agent `kb-navigator` | ✅ | ✅ | read-only, trỏ vào KB theo relative path |
| agents còn lại (`kb-adr-author`, `kb-runbook-author`, `kb-init`, `kb-scan`, `kb-benchmark-judge`, `kb-auditor`, `kb-traceability-auditor`) | ❌ | ❌ | ghi vào KB / chỉ có nghĩa khi cwd trong KB |
| **mọi skill** (`kb-generate`, `kb-audit`, `kb-upgrade`, `kb-review`, `kb-feature-task`, `kb-implement-from-req`, `kb-which-service`, `kb-sync-*`, `kb-commit`) | ❌ | ❌ | cần cwd trong KB → liệt kê trong `CLAUDE.md` routing + dặn `cd <KBDIR>`, KHÔNG symlink |
| hook `inject-kb-routing.sh` (SessionStart) | ✅ | ✅ | orientation GIÀU 1 lần/phiên: "đọc KB trước, đừng grep cái KB đã có" + map service→doc (đọc manifest) |
| hook `inject-kb-nudge.sh` (UserPromptSubmit) | ✅ | ✅ | nhắc NGẮN mỗi prompt (đúng lúc reflex "nhảy sang grep") — siêu nhẹ, không yq; cặp với SessionStart |
| hook `block-secret-read.sh` | ✅ | ✅ | chặn đọc secret — hữu ích ở mọi repo |
| hook `block-git-at-root.sh` | ✅ | ❌ | chỉ cho root không-có-`.git`; repo có `.git` riêng |
| hook `block-write-outside-kb.sh` | ❌ | ❌ | sẽ chặn sửa source ở repo — **chỉ đúng trong KB** |
| hook `block-drive-out-of-scope.sh` | ❌ | ❌ | Drive sync — KB-only |

> **Vì sao không symlink skill ra ngoài:** skills cần cwd trong KB; phơi ra root/repo chỉ tổ fail +
> rối menu. Thay vào đó `CLAUDE.md` (mục 1/3) liệt kê skills dùng được + dặn `cd <KBDIR>` để chạy —
> đó là cách "discover" đúng mà không gen rác.

**Helper (depth-agnostic — dùng cho cả root lẫn repo nested):**
```bash
KB="$PWD"                 # cwd đang trong KB
WS="$(dirname "$KB")"     # workspace root = code_root ('..')
# Lưu ý: shell mặc định macOS là ZSH — zsh KHÔNG word-split `$var`. Vì vậy mọi vòng dưới
# lặp trên DANH SÁCH LITERAL `kb-explore kb-navigator` (an toàn cả bash/zsh/sh),
# TUYỆT ĐỐI không dùng `for a in $CURATED_AGENTS` (zsh sẽ chạy 1 lần, tạo 1 file dính tên).
rel_link() {  # rel_link <target-abs> <linkpath-abs> — symlink tương đối, KHÔNG đè file thật
  local tgt="$1" lnk="$2"
  if [ -e "$lnk" ] && [ ! -L "$lnk" ]; then echo "skip (team file): $lnk"; return; fi
  mkdir -p "$(dirname "$lnk")"
  ln -sfn "$(python3 -c 'import os,sys;print(os.path.relpath(sys.argv[1],os.path.dirname(sys.argv[2])))' "$tgt" "$lnk")" "$lnk"
}
mk_settings() {  # mk_settings <out-abs> <PreToolUse-Bash-hook.sh>...  — settings.json tối thiểu, an toàn
  local out="$1"; shift                          # args còn lại = hook PreToolUse/Bash (guard)
  # QUAN TRỌNG: command hook dùng $CLAUDE_PROJECT_DIR (tuyệt đối), KHÔNG đường-dẫn-tương-đối.
  # Claude Code chạy hook với cwd có thể KHÁC project root → path tương đối "hooks/<name>.sh"
  # sẽ "No such file or directory". Kit engine cũng dùng $CLAUDE_PROJECT_DIR vì lý do này.
  # Bọc "$CLAUDE_PROJECT_DIR" trong ngoặc kép: hook chạy qua /bin/sh, workspace có dấu cách
  # (vd. ".../Source code") sẽ bị tách thành ".../Source" → 127 "not found", hook im lặng không chạy.
  # Trong printf, \\" in ra \" → JSON hợp lệ: "command":"\"$CLAUDE_PROJECT_DIR\"/.claude/hooks/<tên-hook>".
  local hk; hk=$(printf '{"type":"command","command":"\\"$CLAUDE_PROJECT_DIR\\"/.claude/hooks/%s","timeout":10}\n' "$@" | jq -s .)
  # KB-first dùng HAI hook tách vai trò (LUÔN có, không phụ thuộc tham số):
  #  - SessionStart inject-kb-routing.sh : orientation GIÀU 1 lần/phiên (map service->doc, đọc manifest).
  #  - UserPromptSubmit inject-kb-nudge.sh: nhắc NGẮN mỗi prompt (đúng lúc reflex "nhảy sang grep"),
  #    siêu nhẹ (không yq) — timeout thấp vì chạy mỗi lượt.
  local ss='[{"type":"command","command":"\"$CLAUDE_PROJECT_DIR\"/.claude/hooks/inject-kb-routing.sh","timeout":10}]'
  local up='[{"type":"command","command":"\"$CLAUDE_PROJECT_DIR\"/.claude/hooks/inject-kb-nudge.sh","timeout":5}]'
  jq --argjson hk "$hk" --argjson ss "$ss" --argjson up "$up" '{"$schema":."$schema",
     permissions:{deny:[.permissions.deny[]|select(test("^Read|rm -rf|push --force|push -f"))]},
     hooks:{SessionStart:[{hooks:$ss}],UserPromptSubmit:[{hooks:$up}],PreToolUse:[{matcher:"Bash",hooks:$hk}]}}' .claude/settings.json > "$out"
}   # jq vắng mặt → viết tay: giữ deny baseline + register SessionStart inject-kb-routing.sh + UserPromptSubmit inject-kb-nudge.sh + PreToolUse curated
```

**Sinh gì (điền THẬT từ scan-config + manifest đã có, KHÔNG bịa nghiệp vụ; phần chưa rõ → `> TODO (cần BA)`):**

1. **Workspace-root `../CLAUDE.md` — 1 bản bao quát cả N repo, trỏ về KB.** Là operating
   manual cấp workspace cho agent:
   - *What this workspace is* — liệt kê N repo (id · stack · 1 dòng "owns") từ manifest `services[]`.
   - *Routing rule (read first)* — câu chốt MỆNH LỆNH, không phải gợi ý: mọi câu hỏi "X là gì /
     hệ thống nối thế nào / service nào sở hữu Y / API-DB-flow" → **ĐỌC KB `./<KBDIR>/` TRƯỚC**,
     **bắt đầu từ `_meta/manifest.yml`**; **KHÔNG grep/search source cho thứ KB đã ghi** (làm vậy
     là phí knowledge đã biên soạn). Chỉ đọc source khi KB im lặng, hoặc để verify code (source of
     truth) còn khớp doc. Kèm bảng ngắn *repo → KB doc* (`<KBDIR>/services/<id>.md`). (Khối nhắc này
     cũng được bơm tự động: `inject-kb-routing.sh` ở đầu mỗi phiên + `inject-kb-nudge.sh` mỗi prompt —
     CLAUDE.md là bản chính thức.)
   - *Service / repo map* — bảng `repo | stack | path | KB doc`.
   - *Subagents & skills (router)* — phân biệt rõ HAI nhóm:
     - **Dùng được ngay tại root** (đã symlink): agents `kb-explore`, `kb-navigator`.
     - **KB skills — phải `cd <KBDIR>` rồi mới chạy** (KHÔNG symlink ra root): liệt kê tên + 1 dòng
       mục đích từ `<KBDIR>/CLAUDE.md §5` (`/kb-which-service`, `/kb-feature-task`, `/kb-generate`,
       `/kb-audit`, `/kb-upgrade`, `/kb-review`, …). Ghi đúng câu: *"các skill này phân giải
       KB root bằng cách đi ngược tìm `CLAUDE.md`+`_meta/manifest.yml` → phải chạy với cwd trong `./<KBDIR>/`."*
   - *Hard rules chung* — code là source of truth; đổi behavior → cập nhật KB qua `/kb-feature-task`;
     không commit secrets.
2. **Workspace-root `../.claude/` — chỉ các mục curated (KHÔNG symlink cả `skills/`).** Symlink tương
   đối về kho THẬT trong KB (pattern KB tự symlink `agents/`, không bản sao để drift):
   ```bash
   for a in kb-explore kb-navigator; do rel_link "$KB/agents/$a.md" "$WS/.claude/agents/$a.md"; done
   for h in inject-kb-routing.sh inject-kb-nudge.sh block-git-at-root.sh block-secret-read.sh; do
     rel_link "$KB/.claude/hooks/$h" "$WS/.claude/hooks/$h"; done
   mk_settings "$WS/.claude/settings.json" block-git-at-root.sh block-secret-read.sh
   ```
   Thêm `../.claude/README.md` (1 đoạn: "đây là agent-context curated cho workspace root; nguồn skill
   đầy đủ ở `<KBDIR>/.claude/` — `cd` vào đó để chạy"). **Lưu ý kb_root:** symlink chỉ phơi 2 agent
   read-only; mọi KB skill vẫn cần cwd trong `./<KBDIR>/` — *Routing rule* trong `../CLAUDE.md` đã dặn `cd`.
3. **Mỗi repo `../<path>/CLAUDE.md` + `../<path>/.claude/`** — operating manual cấp service (TỐI GIẢN):
   - Repo này là gì (`domain`/`owns` từ manifest service), stack, layout (controller/route từ
     `scan-config.yml`). **GIỮ NGẮN — chỉ định-hướng + routing, đừng nhồi convention prose:**
     CLAUDE.md nạp MỌI session (tốn token mỗi lần), nên convention "đụng file X thì làm Y" thuộc về
     **rule path-scoped** (Bước 5.9 sinh `../<path>/.claude/rules/*.md`, nạp đúng-lúc) và thủ tục
     build/test thuộc về **stack-profile.md** — CLAUDE.md chỉ trỏ tới chúng, không lặp lại.
   - **Trỏ canonical:** "Tài liệu chuẩn của service này ở `../<KBDIR>/services/<id>.md`,
     feature ở `../<KBDIR>/docs/features/`. Code là source of truth — đổi behavior thì cập nhật
     KB qua `/kb-feature-task` (chạy từ trong `../<KBDIR>/`)."
   - `.claude/` per-repo — **chỉ 2 agent read-only + hook secret + settings tối thiểu, KHÔNG skill,
     KHÔNG `block-git-at-root`/`block-write-outside-kb`:**
     ```bash
     for a in kb-explore kb-navigator; do rel_link "$KB/agents/$a.md" "$WS/$p/.claude/agents/$a.md"; done
     for h in inject-kb-routing.sh inject-kb-nudge.sh block-secret-read.sh; do
       rel_link "$KB/.claude/hooks/$h" "$WS/$p/.claude/hooks/$h"; done
     mk_settings "$WS/$p/.claude/settings.json" block-secret-read.sh
     ```
     **Idempotent:** repo đã có `.claude/`/`CLAUDE.md` team viết tay → `rel_link` tự `skip` file thật;
     chỉ tạo nơi CÒN THIẾU, KHÔNG đè.

> **Song song:** root `../CLAUDE.md` + `../.claude/` là MỘT nơi → **main** ghi (mục 1+2). Còn mỗi
> `../<repo>/CLAUDE.md` + `../<repo>/.claude/` (mục 3) là độc lập theo repo → **fan-out writer ≤4,
> mỗi writer SỞ HỮU đúng MỘT repo** (chỉ ghi `../<path>/…` của nó: CLAUDE.md + curated symlink/settings;
> không chạm repo khác, không chạm source, không chạm file KB-shared). Idempotent: chỉ dispatch writer
> cho repo đang THIẾU agent-context.

**Verify (bắt buộc — curated-only + không đụng source):**
```bash
ls -R ../.claude                              # chỉ agents/{2 file} + hooks/ + settings.json + README
test ! -e ../.claude/skills || echo "LỖI: rò skill ra root — gỡ symlink này"
for p in <các path repo>; do
  test ! -e "../$p/.claude/skills" || echo "LỖI: rò skill vào $p"
  test ! -e "../$p/.claude/hooks/block-git-at-root.sh" || echo "LỖI: hook root-only lọt vào repo $p"
done
cd .. && for p in <các path repo>; do (cd "$p" && git status --short); done; cd "$OLDPWD"
# chỉ được thấy CLAUDE.md / .claude/ là file/symlink MỚI (untracked). KHÔNG có file source nào đổi.
```
Báo user danh sách file agent-context vừa tạo NGOÀI KB và để **user tự quyết commit ở repo nào**
(skill không commit repo nguồn). Trong KB → 1 dòng `CHANGELOG.md [Unreleased]`
("sinh agent-context CURATED cho workspace root + N repo, trỏ về KB").

**→ Chốt checkpoint phase `agent-context`.**

### Bước 5.9 — Gen dev-skills TỐI ƯU THEO STACK cho mỗi repo (`gen-repo-skills.py`)

> **Vì sao bước này (khác Bước 5.8):** 5.8 cho mỗi repo bộ agent-context *chung* (2 agent read-only +
> hook secret). Nhưng dev thực sự làm việc TRONG repo cần lệnh **đúng stack**: thêm/sửa feature,
> implement REQ, build+test — theo convention .NET / React / Angular / Flutter / Python / Go. Bước này
> sinh **dev-skills repo-native** (chạy với cwd=repo → sửa source trực tiếp) + **stack-profile** auto-dò
> từ chính repo (sln / package.json / go.mod…). Đây KHÔNG mâu thuẫn với "repo không symlink skill" ở 5.8:
> 5.8 nói không symlink *KB-authoring skill* (cần cwd trong KB); 5.9 sinh *skill mới khác*, chạy được từ repo.

> **Anti-pile (điểm cốt lõi): bộ skill là ADAPTIVE, không rập khuôn.** Script tự đánh giá repo + KB rồi
> chọn bộ tối ưu: `verify` + `add-feature` + `update-feature` luôn hữu ích cho repo code; `implement-req`
> **chỉ sinh khi KB thực sự dùng REQ-workflow** (`09-requirements/` có REQ hoặc manifest feature có
> `requirement_ids`) — nếu không thì bỏ, để khỏi là lệnh chết. Logic flow nằm 1 chỗ trong KB
> (`_templates/repo-skills/<name>.md`); repo chỉ nhận **wrapper mỏng** trỏ về flow + stack-profile.

**Chạy thử trước khi sinh skill.** Mặc định chỉ ghi vào `.claude/`.
Áp dụng các cờ đã chọn ở Bước S cho lệnh chạy thử, sinh và kiểm tra drift. Cờ `--codex` chỉ thêm
`.agents/skills/<name>/SKILL.md` cho các skill được chọn. Giữ profile và rules trong
`.claude/`. Không liên kết cả thư mục skill của KB sang repo nguồn.

```bash
python3 _meta/scripts/gen-repo-skills.py --check        # xác nhận thư viện profile/template lành
python3 _meta/scripts/gen-repo-skills.py --dry-run      # IN PLAN: mỗi repo nhận skill nào + vì sao
python3 _meta/scripts/gen-repo-skills.py                # gen thật (hoặc --service <id> cho 1 repo)
```

- Mỗi repo nhận: `../<path>/.claude/stack-profile.md` (profile đã auto-điền build/test/lint thật của repo)
  + `../<path>/.claude/skills/<name>/SKILL.md` cho từng skill được chọn
  + `../<path>/.claude/rules/<name>.md` — **convention rule path-scoped** (frontmatter `paths:` glob),
    sinh từ `_meta/stack-profiles/<stack>.rules.yml`. Khác skill (thủ tục, gọi mới chạy) và CLAUDE.md
    (luôn nạp): rule chỉ nạp KHI agent chạm file khớp glob → đúng-lúc, rẻ token. Vì vậy convention "đụng
    file X thì phải làm Y" thuộc về rule, KHÔNG nhồi vào CLAUDE.md repo (xem Bước 5.8). `_generic` không
    có rules (cố ý); thiếu sidecar không phải lỗi.
    **`paths:` bám layout THẬT của repo, không hard-cứng:** rule có `derive_from: <scanner category>`
    (controllers/api/handlers → `endpoints`) tự rebind glob theo đúng thư mục scanner đã tìm thấy
    artifact trong repo này (vd endpoint nằm `src/Modules/Pay/` → `src/Modules/Pay/**`, không phải
    `**/Controllers/**`); rồi mọi glob được **prune theo cây thật** — base-dir không tồn tại thì bỏ,
    rule không còn glob nào thì **không sinh** (không tạo rule chết). Nhờ vậy repo có cấu trúc khác
    quy ước vẫn dùng được. (Generator phải chạy SAU Bước 3 scan để có inventory; không có scan → fallback
    glob quy ước.)
- Chỉ tạo file còn thiếu hoặc cập nhật file do script sinh. Với skill và rule, trường
  `metadata.generated-by` trong YAML frontmatter phải bằng `gen-repo-skills.py`. Giữ nguyên file của team
  kể cả khi nội dung có ví dụ chứa marker. Stack profile dùng marker riêng.
  Ghép chung `.claude/` với output Bước 5.8 (agents/hooks/settings) — không phá nhau.
- **Stack chưa có profile** (ngoài 6 stack) → dùng `_generic.md` (flow vẫn chạy, lệnh để `> TODO` +
  nhắc đọc CI config). Muốn first-class: thêm `_meta/stack-profiles/<stack>.md` rồi chạy lại — cơ chế
  đã sẵn cho mọi stack, chỉ thiếu file profile.

#### Bước 5.9b — Tinh chỉnh kit bằng coding agent (refine cho ĐÚNG codebase)

> **Vì sao:** generator (5.9) là **sàn deterministic** — nó chỉnh ĐÚNG *đường dẫn* (`paths:` scanner-derived)
> + structure + idempotent + drift, nhưng **body rule** vẫn là bản generic theo stack (naming/lint/pattern
> chung), chưa phản ánh convention THẬT của repo. Tầng này để **coding agent đọc code thật rồi tinh chỉnh**
> — *hai tầng*: generator lo cấu trúc tái-lập-được, agent lo độ-đúng-theo-repo.

**Mô hình (đúng pattern fan-out writer của Bước 5/5.8):** sau khi 5.9 sinh sàn, **fan-out coding
subagent ≤4 (loại có quyền Write), MỖI subagent SỞ HỮU đúng MỘT repo**. Mỗi subagent:

1. **Đọc code thật của repo mình** (qua `kb-explore` hoặc grep/read trực tiếp) + đọc sàn vừa sinh
   (`../<path>/.claude/stack-profile.md`, `rules/*.md`, `skills/*/SKILL.md`).
2. **Refine, ghi CHỈ trong `../<path>/.claude/**` của repo mình:**
   - **body rule** → sửa theo convention THẬT quan sát được (vd lint rule thật trong `.editorconfig`/
     `.golangci.yml`, naming thật, layering thật). Giữ ngắn gọn (rule là path-scoped, đừng phình).
   - **GIỮ NGUYÊN `paths:` đã scanner-derive** (đừng phá glob thật); được THÊM glob nếu phát hiện thư mục
     khác cũng chứa artifact đó.
   - **thêm rule riêng repo** thư viện chung chưa có (file `rules/<name>.md` mới, `paths:` từ thư mục thật).
   - **chỉnh `stack-profile.md`** (Layout/Conventions) nếu lệch thực tế. Code là source of truth.
3. **Marker handoff (then chốt — để regen KHÔNG đè công sức agent):** file nào đã refine thì **đổi
   `generated-by: gen-repo-skills.py` → `refined-by: agent (scaffold: gen-repo-skills.py)`**. Mất marker
   `generated-by` ⇒ `_should_write` coi như file team ⇒ lần chạy `gen-repo-skills.py` sau **skip**, không đè.
   File mới do agent thêm: KHÔNG đặt marker `generated-by` (để nó là file team luôn).

**Ràng buộc (như Bước 5.8):** subagent **chỉ** ghi `../<path>/.claude/**` của repo mình — KHÔNG chạm
source, KHÔNG chạm repo khác, KHÔNG chạm file KB-shared. Hook `block-write-outside-kb.sh` cho phép đúng
`.claude/**` trong workspace subtree. **Idempotent:** chỉ dispatch cho repo mà sàn ĐÃ sinh nhưng CHƯA refine
(rule/profile còn marker `generated-by`, chưa có `refined-by`).

**Verify (bắt buộc — sàn + refine, không đụng source):**
```bash
python3 _meta/scripts/gen-repo-skills.py --check            # thư viện sidecar/profile/template lành
python3 _meta/scripts/gen-repo-skills.py --drift            # sàn không drift (rule refined vẫn tồn tại)
cd .. && for p in <các path repo>; do (cd "$p" && git status --short); done; cd "$OLDPWD"
# Chỉ có thay đổi trong .claude/ và, nếu dùng --codex, .agents/skills/. Không có file source nào đổi.
# rule đã refine phải có frontmatter `paths:` hợp lệ + marker `refined-by`.
```
Trong KB → 1 dòng `CHANGELOG.md [Unreleased]` ("sinh dev-skills + rules path-scoped (scanner-derived) +
stack-profile cho N repo; tinh chỉnh body/convention theo code thật qua coding subagent").

**→ Chốt checkpoint phase `repo-skills`.**

### Bước 6 — Audit `/kb-audit` (Panel A + Panel B + Pass G completeness — CẢ HAI luôn chạy)

- Panel A: `python3 _meta/scripts/kb-benchmark.py` (chạy 2 lần xác nhận deterministic).
- **Panel B + Pass G (BẮT BUỘC, không opt-in):** dispatch `agents/kb-benchmark-judge.md` →
  chấm `docs/features/*.md` + `services/*.md` 10/10 kèm `file:line`, VÀ chạy **Pass G KB-wide
  completeness** (đi từng file 00-14 + đối chiếu manifest features ↔ `docs/features/` thật +
  **agent-context Bước 5.8** ở workspace root/repos → liệt kê "còn thiếu gì + REQUIRED FIXES").
  Đây là phần trả lời "KB cần làm gì thêm để hoàn thiện".
  - **Drift của dev-kit (Bước 5.9):** chạy lại lệnh `--drift` với đúng các cờ đã chọn ở Bước S. Lệnh báo
    repo nào có `stack-profile.md` đã CŨ (lệnh build/test/layout của repo đổi), THIẾU skill nay đã
    tối ưu (vd dự án mới bắt đầu dùng REQ-workflow → cần `implement-req`), hoặc THIẾU rule path-scoped
    nay đã ship cho stack đó. Có drift → đưa vào REQUIRED
    FIXES, fix bằng cách chạy lại `gen-repo-skills.py` (idempotent). Profile team tự viết (không marker)
    được bỏ qua. Với `--codex`, vẫn kiểm tra skill Codex khi team tự viết profile.
    Nếu đường dẫn skill Codex có symlink, báo lại đường dẫn và giữ nguyên liên kết.
  - **Nhiều doc (>8) → chấm Panel B SONG SONG** theo đúng Shard mode của `/kb-audit` Step 2
    (K bản SHARD chia doc rời nhau + 1 bản AGGREGATE lo Pass G + Task 5; main gộp histogram).
    Chi tiết: `agents/kb-benchmark-judge.md` §1b.
- Giải thích verdict: scan code thật → `manifest-code-drift` không N/A → verdict vượt
  UNVERIFIED. `requirement-traceability`/`placeholder-hygiene` = 0 là `missing_info`
  dự kiến (chưa có REQ thật / scaffold còn placeholder), không phải lỗi.
- **Nếu Pass G nêu gap** (00-14 còn placeholder, feature thiếu doc) → báo user danh sách
  REQUIRED FIXES, hỏi có hoàn thiện tiếp không (quay lại Bước 5/5.5 cho phần user duyệt).

- **Cập nhật mốc pin engine version:** ghi `audit_verdict` thật (verdict Panel A) vào mục
  `history[0]` (`action: init`) trong `_meta/versions/kb-version.yml`. Đây là mốc khởi điểm cho
  `/kb-upgrade` sau này biết "KB này gen ở engine version nào, audit ra sao".

- **Offer backfill ADR/runbook (không tự tạo):** nếu Bước 1 (explore) lộ quyết định kiến trúc
  chưa có ADR, hoặc service có alert/SLO chưa có runbook → **đề nghị user** dispatch
  `agents/kb-adr-author.md` / `agents/kb-runbook-author.md`. Chỉ offer; user duyệt mới chạy
  (đừng bịa quyết định/alert — thiếu thì để trống).

**→ Chốt checkpoint phase `audit` + ghi `last_audit` + `status: done` (Bước CP).**

---

## MODE RESUME — tiếp tục checkpoint dở dang (verdict RESUME_NEEDED)

Mất điện / đổi session giữa chừng → checkpoint còn `status: in-progress` và thiếu phase.

1. Chạy Bước S → đọc `phases_pending`.
2. **Nhảy thẳng vào phase đầu tiên trong `phases_pending`** (theo thứ tự
   explore → wire-config → scan-pipeline → manifest-review → docs-features → taxonomy-fill → agent-context → repo-skills → audit).
   Các phase trong `phases_done` đã xong — KHÔNG làm lại.
3. Trước khi tiếp, verify nhanh phase trước đó còn hợp lệ (vd `scan-config.yml` đã
   wire, `latest.json` tồn tại) — nếu artifact mất thì làm lại phase đó.
4. Chạy tiếp tới `audit`, chốt checkpoint dần (Bước CP).

---

## MODE SYNC — code đã đổi sau lần scan (verdict CODE_AHEAD / DOCS_AHEAD)

Đây là tính năng giữ KB sống theo code. Bước S đã chỉ rõ service nào lệch.

### SYNC khi CODE_AHEAD (code mới hơn docs — phải sync lại)
1. Xác định service `CODE_AHEAD`/`NEVER_SCANNED` từ bảng STATUS.
2. **Xem code đã đổi gì** kể từ commit đã scan (giúp khoanh vùng doc cần cập nhật):
   ```bash
   git -C ../<repo> log --oneline <scanned_at_commit>..HEAD
   git -C ../<repo> diff --stat <scanned_at_commit>..HEAD
   ```
   Sau khi re-scan (mục 3), **chỉ mở các doc mà lệnh sau liệt kê** — không đọc lại toàn bộ KB:
   ```bash
   ./_meta/scripts/citations.py impact          # doc bị ảnh hưởng + file code chưa doc nào nhắc
   ./_meta/scripts/citations.py check <doc>     # đúng dòng nào: moved (sửa số dòng) / changed (đọc lại) / missing
   ```
   Chạy trước khi ghi `scanned_at_commit` mới (đó là mốc so sánh).
   Doc đã xem lại xong thì cập nhật commit ở header (chỉ liệt kê doc **đã thật sự đối chiếu**):
   ```bash
   ./_meta/scripts/citations.py stamp <doc> [<doc> ...]
   ```
3. Re-scan (có thể chỉ 1 service cho nhanh): `scan-code.py --service <id> ...` rồi
   chạy lại add-anchors + gen-knowledge + diff-manifest (Bước 3).
4. Drift mới có `undocumented` → review feature như Bước 4 (hỏi user).
5. Feature có doc trong `docs/features/` mà code vừa đổi → cập nhật doc + bump
   `Source Commit` + thêm dòng `## Changelog` trong doc trỏ commit mới (Bước 5).
6. **Refresh dev-kit của repo đó (Bước 5.9 — giữ kit honest theo code):**
   ```bash
   python3 _meta/scripts/gen-repo-skills.py --service <id>   # idempotent refresh
   ```
   Việc này (a) cập nhật `stack-profile.md` nếu lệnh build/test/layout của repo đã đổi, và
   (b) **đánh giá lại bộ skill** — nếu dự án nay mới dùng REQ-workflow thì `implement-req`
   sẽ được thêm vào. Kiểm tra lại bằng `gen-repo-skills.py --service <id> --drift` với cùng lựa chọn `--codex` ở Bước S.
7. Audit lại (Bước 6), chốt checkpoint mới.

### SYNC-DOCS khi DOCS_AHEAD (manifest nói về code không tồn tại — cảnh báo)
`stale > 0` nghĩa là manifest/doc khai endpoint mà scan KHÔNG thấy. Hai khả năng —
**hỏi user để phân biệt, KHÔNG tự xoá**:
- **Spec-trước-code** (tài liệu/feature viết trước khi code có): hợp lệ — đánh dấu
  feature đó `status: planned` (hoặc note trong doc "chưa implement"), giữ lại.
- **Code đã xoá mà quên dọn doc**: cập nhật — gỡ endpoint khỏi manifest feature +
  ghi CHANGELOG, hoặc đánh dấu deprecated.

> Quy tắc: code là source of truth cho cái ĐANG TỒN TẠI; nhưng "doc có mà code chưa có"
> có thể là chủ ý (spec sớm) → luôn hỏi, chỉ cảnh báo, không tự sửa code/manifest mù.

---

## Bước CP — Chốt checkpoint (skill ghi `_meta/state/kb-sync-state.yml`)

Sau khi hoàn tất MỖI phase, cập nhật checkpoint để RESUME được nếu phiên sau bị ngắt.

- Lần đầu chưa có file: lấy mẫu `python3 _meta/scripts/kb-sync-status.py --emit-template`
  rồi ghi `_meta/state/kb-sync-state.yml` (dùng Write).
- Cập nhật dần:
  - thêm tên phase vừa xong vào `phases_done`;
  - sau `scan-pipeline`/SYNC: ghi `scanned_at_commit` mỗi service = `git -C ../<repo> rev-parse HEAD`
    (chính là `source_commit` trong `latest.json` — copy từ đó cho khớp);
  - sau `scan-pipeline`/SYNC: ghi `scan_engine_version` = `_meta/versions/kb-version.yml#engine_version`
    hiện tại (đánh dấu scan này chạy bằng engine nào — để lần `/kb-upgrade` sau phát hiện engine đổi
    và BẮT BUỘC re-scan qua verdict `ENGINE_CHANGED`, không skip vì "source chưa đổi");
  - `updated_at` = giờ UTC hiện tại; `status: in-progress` khi còn phase chưa xong.
- Sau `audit` (phase cuối): `status: done`, điền `last_audit` (verdict + aggregate +
  `at_commit_kb` = HEAD của KB repo + date).
- **Chốt run-log (đối xứng với `start` ở Bước S):** sau khi audit xong, đóng bản ghi lần chạy:
  ```bash
  python3 _meta/scripts/gen-run-log.py end \
    --verdict "<verdict audit Bước 6>" \
    [--tokens <N> --cost <USD>]
  ```
  Nó tự tính duration từ giờ `start` và append 1 dòng vào `_meta/state/gen-runs.jsonl`
  (ngày, giờ bắt đầu/kết thúc, thời gian tốn, tokens, cost, verdict). **`--tokens`/`--cost`
  chỉ có từ lệnh `/cost` của Claude Code** — model KHÔNG tự đo được; nếu chưa có số thật thì
  BỎ hai cờ này (script ghi `null`), **tuyệt đối không bịa số**. Xem lại lịch sử:
  `python3 _meta/scripts/gen-run-log.py log`.
- **Verify:** chạy lại `kb-sync-status.py` → verdict phải về `UP_TO_DATE` (hoặc
  `CODE_AHEAD` nếu còn service chưa sync). Mỗi lần đụng knowledge → 1 dòng CHANGELOG.

> Checkpoint là DỮ LIỆU trạng thái, không phải code. Commit cùng KB để session/máy khác
> đọc được "đã làm tới đâu, đã scan ở commit nào".

---

## Bản đồ tài nguyên skill gọi lại

| Bước | Tài nguyên |
|------|-----------|
| Status / resume / sync | `_meta/scripts/kb-sync-status.py`, `_meta/state/kb-sync-state.yml` (checkpoint) |
| Nhật ký lần chạy (start/end/log) | `_meta/scripts/gen-run-log.py` → `_meta/state/gen-runs.jsonl` (ngày, giờ bắt đầu/kết thúc, duration, tokens, cost, verdict) |
| Pre-flight / wire | `_meta/config/scan-config.example.yml`, `_meta/config/scan-config.yml` |
| Pipeline | `_meta/scripts/{scan-code,add-anchors,gen-knowledge,diff-manifest}.py`, `validate-manifest.sh`, `agents/kb-scan.md` |
| Khám phá / mine code (read-only) | Explore subagent · `agents/kb-explore.md` (grep/Glob/Read/git, không MCP) |
| Viết file độc lập SONG SONG | writer-subagent có quyền Write — mỗi bản sở hữu đúng 1 `docs/features/<slug>.md` / `NN-*.md` / `../<repo>/CLAUDE.md` (Bước 5 / 5.5 / 5.8) |
| docs/features | `docs/benchmark.md` (rubric), `playbooks/add-feature.md` |
| Agent-context (5.8) | repo này `CLAUDE.md` (mẫu operating-manual), `_meta/config/scan-config.yml` + `_meta/manifest.yml` (nguồn repo/stack/owns); **allow-list CURATED** symlink: agents `kb-explore`+`kb-navigator`, hooks `block-secret-read.sh` (+`block-git-at-root.sh` chỉ root) — KHÔNG symlink skill/agent KB-only |
| Dev-skills theo stack (5.9) | `_meta/scripts/gen-repo-skills.py` (generator) · `_meta/stack-profiles/<stack>.md` (6 stack + `_generic`) · `_templates/repo-skills/{add-feature,update-feature,implement-req,verify}.md` (flow chuẩn) + `_wrapper.SKILL.md.template`. Test: `tests/test_repo_skill_generation.py` |
| Audit | `.claude/skills/kb-audit/SKILL.md`, `_meta/scripts/kb-benchmark.py`, `agents/kb-benchmark-judge.md`, `_meta/benchmark/kb-expectations.yml` |
| Backfill tuỳ chọn (offer, user duyệt) | `agents/kb-adr-author.md` (ADR), `agents/kb-runbook-author.md` (runbook) |

## Hard rules
- **Luôn chạy Bước S (status) trước** — không scan mù; để script chọn mode.
- Pipeline scan/docs/audit **chỉ ghi trong `knowledge-base/`** — không đụng source repo.
  Khi được phép tạo cấu hình bên ngoài KB, chỉ ghi các file đã liệt kê ở Bước 5.8 và 5.9.
  Không commit repo nguồn.
- Bước 5.8 idempotent: chỉ gen nơi THIẾU, **không đè** `.claude/`/`CLAUDE.md` team đã viết tay.
- Bước 5.8 **CURATED**: chỉ symlink TỪNG MỤC trong allow-list (2 agent read-only + hook secret; root
  thêm `block-git-at-root`). **KHÔNG symlink cả `skills/`/`agents/`** — skills cần cwd trong KB, phơi
  ra ngoài chỉ tổ fail + rối menu; chúng được liệt kê trong `CLAUDE.md` routing + dặn `cd <KBDIR>`.
  KHÔNG bao giờ phơi `block-write-outside-kb.sh`/`block-drive-out-of-scope.sh` ra ngoài KB.
- Bước 5.9 **ADAPTIVE, không rập khuôn**: dùng `gen-repo-skills.py` (deterministic, có `--check`/`--dry-run`),
  KHÔNG tự tay viết skill. Bộ skill mỗi repo do script chọn theo stack + KB (vd `implement-req` chỉ khi có
  REQ-workflow). Flow logic ở 1 chỗ (`_templates/repo-skills/`), repo chỉ nhận wrapper mỏng + stack-profile.
  Giữ file team viết tay. Chỉ generator được ghi thêm skill Codex khi có `--codex`. Thêm stack mới = thêm 1 file
  `_meta/stack-profiles/<stack>.md` (đừng sửa generator).
- **Fan-out an toàn bằng sở-hữu-file:** writer-subagent chỉ ghi đúng MỘT file độc lập của nó
  (1 feature doc / 1 taxonomy `NN-*.md` / 1 repo `CLAUDE.md`); file dùng chung (`manifest.yml`,
  `CHANGELOG.md`, `kb-sync-state.yml`, anchor `scan-*`) chỉ MAIN ghi, tuần tự. Hai tiến trình
  KHÔNG bao giờ cùng ghi một file; cap ≤4 bản/đợt (đọc lẫn ghi).
- KHÔNG tự append manifest feature (Bước 4 phải hỏi user).
- `DOCS_AHEAD` (stale) → **hỏi user**, không tự xoá endpoint/feature.
- KHÔNG bịa business intent/rule — thiếu thì `TODO (Core/BA)`.
- KHÔNG commit/push trừ khi user yêu cầu.
- Chốt checkpoint sau mỗi phase (Bước CP) để RESUME được. Mỗi thay đổi knowledge →
  1 dòng `CHANGELOG.md [Unreleased]`.
- **Mỗi lần chạy gen/sync thật: `gen-run-log.py start` ở Bước S + `end` ở Bước CP** (cặp
  đối xứng). tokens/cost chỉ lấy từ `/cost` — không tự đo được, thiếu thì để `null`, KHÔNG bịa.
