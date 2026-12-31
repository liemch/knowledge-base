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

Bước 0 → 6 nằm ở [`init.md`](./init.md). Đọc theo mode, đừng nạp cả file khi chỉ cần vài bước:

- **INIT:** đọc cả `init.md` rồi làm lần lượt.
- **RESUME / SYNC:** chỉ lấy đúng bước được nhắc tới:
  ```bash
  ./_meta/scripts/doc-read.py outline .claude/skills/kb-generate/init.md
  ./_meta/scripts/doc-read.py get .claude/skills/kb-generate/init.md "Bước 5.9"
  ```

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
