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
| `.claude/skills/*/SKILL.md` | Tất cả skill: kb-audit, kb-upgrade, kb-generate, kb-feature-task, kb-review, kb-implement-from-req, kb-which-service, kb-commit, kb-push-to-drive, kb-pull-from-drive |
| `.claude/agents/*` + `agents/*.md` `*.sh` | Tất cả subagent + orchestrator |
| `.claude/hooks/*` | Hook (vd block-git-at-root.sh, check-cross-file-sync.sh) |
| `_templates/**` | Mọi template fill-in-the-blank |
| `playbooks/*` | add-feature, add-migration, add-rpc-method |
| `docs/benchmark.md` | Rubric 10 tiêu chí |
| `docs/engine/*` | Doc ENGINE-meta (vd `docs/engine/README.md` = System Overview trực quan — sơ đồ folder/skill/dev-flow của chính engine; upstream sở hữu, upgrade lấy bản mới) |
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

## 4. Tag-based stepwise upgrade — chi tiết (chỉ khi base đánh tag SemVer)

> Giữ lại nguyên cơ chế đã verify (commit-per-bậc + rollback từng bậc) cho trường hợp base
> phát hành theo tag. KHÔNG phải đường chính của hệ thống hiện tại (merge-main ở trên).

### Bước 0 — (1 LẦN) Pre-flight & xác định CHUỖI version phải đi qua

1. Đọc `engine_version` hiện tại trong `_meta/versions/kb-version.yml` (vd `1.0.0`); xem
   `history[]` để biết "đã init / nâng tới đâu rồi" (vết các lần trước).
   - **Nếu `_meta/versions/kb-version.yml` KHÔNG tồn tại** (KB cũ kéo về trước khi có cơ chế pin):
     khởi tạo từ `_meta/versions/kb-version.example.yml`, đặt `engine_version` = `suite_version` hiện
     tại trong `_meta/benchmark/kb-expectations.yml`, `history` = 1 mục `action: init` date hôm nay.
     Báo user "KB này chưa pin version — đã khởi tạo mốc tại `<suite_version>`" rồi tiếp tục.
2. Xác định version đích: user nêu (vd `1.2.0`) hoặc tag mới nhất của upstream remote.
3. `git fetch upstream --tags`; liệt kê MỌI tag trung gian giữa current và target theo
   SemVer tăng dần → **CHUỖI BẬC** (vd `1.0.0` → `[1.0.0→1.1.0, 1.1.0→1.2.0]`). BẮT BUỘC
   nâng **tuần tự từng bậc liền kề** theo đúng cách đánh version trên main — **KHÔNG nhảy
   thẳng 1.0→1.2** (giữa chừng có thể có breaking change + migration note riêng).
4. **Guard các trường hợp biên (DỪNG sạch, KHÔNG đoán):**
   - **Đã ở version mới nhất** (`engine_version` == target, hoặc không có tag nào mới hơn):
     **no-op** — báo "KB đã ở `<version>`, không cần nâng", thoát 0. KHÔNG tạo evidence/commit.
   - **Target tag không tồn tại** (`git rev-parse <target>` fail): DỪNG, liệt kê các tag có thật.
   - **Downgrade** (target < current theo SemVer): DỪNG, từ chối — skill chỉ nâng tiến, không hạ.
     (Muốn hạ thì dùng git/rollback thủ công, không qua `/kb-upgrade`.)
5. Nếu working tree bẩn (`git status --short` còn output) → **DỪNG**, yêu cầu commit/stash
   trước (cần điểm rollback sạch).
6. **Baseline audit-before có thể đã xấu sẵn** (vd verdict UNVERIFIED do manifest seed / chưa
   scan). Điều đó BÌNH THƯỜNG — gate so **before↔after từng check**, không đòi baseline phải
   đẹp. Chỉ chặn khi after **tụt so với before**; baseline xấu giữ nguyên độ xấu = không regress.

### Bước 1 — (1 LẦN) LẬP PLAN cả chuỗi → 1 CỔNG APPROVE DUY NHẤT

1. Đọc CHANGELOG + commit message + `git diff <tagA>..<tagB>` của **TỪNG bậc** trong chuỗi,
   gồm cả thay đổi engine có ý định chạm MIXED/DATA — Opus tự đọc hết, không tự giới hạn vùng.
2. Opus tự phân loại & lập kế hoạch cho từng bậc: file nào ENGINE (đổi thẳng), file nào
   MIXED/DATA cần **MERGE THÔNG MINH** (giữ tri thức team + áp cải tiến cấu trúc upstream —
   việc của AI, không đẩy về người làm tay), migration note từng bậc nếu upstream có.
3. Trình **plan TỔNG** (cả chuỗi, tách rõ từng bậc, nêu riêng phần đụng DATA/MIXED + rủi ro)
   cho user → user **APPROVE 1 LẦN** ở đây (điểm con người tham gia DUY NHẤT; chỉ duyệt/từ
   chối plan, KHÔNG soi từng file). Approve xong → Opus tự chạy hết cả chuỗi (vòng lặp dưới),
   dừng chỉ khi một bậc fail audit-sau.

---

### ━━━ VÒNG LẶP cho TỪNG bậc liền kề `<current>→<target>` (vd 1.0.0→1.1.0) ━━━

### Bước 2a — (MỖI BẬC) AUDIT TRƯỚC (baseline, 2 lớp) → LƯU EVIDENCE

1. Tạo thư mục evidence RIÊNG cho bậc này (mỗi bậc 1 folder — upgrade nhiều bậc/nhiều lần):
   ```
   _meta/upgrade-evidence/<YYYY-MM-DD>-v<current>-to-v<target>/
   ```
   (vd `_meta/upgrade-evidence/2026-06-15-v1.0.0-to-v1.1.0/`). Folder này **NÊN commit** —
   là audit trail có giá trị (khác `snapshots/` runtime vốn gitignore): truy lại "lần đó nâng
   từ đâu, audit trước/sau ra sao, chạm file nào".
2. **Lớp máy:** `python3 _meta/scripts/kb-benchmark.py` (chạy để sinh snapshot).
   > ⚠️ KHÔNG redirect `--json > audit-before.json`: `kb-benchmark.py` in **bảng người-đọc
   > TRƯỚC** rồi mới append JSON vào cùng stdout → file dính text + JSON ⇒ JSON KHÔNG hợp lệ ⇒
   > `kb-upgrade-diff.py` exit 2. **Nguồn JSON sạch** là file snapshot mà script tự ghi:
   > `_meta/snapshots/kb-benchmark-<YYYY-MM-DD>.json` (shape `{envelope, report}` — diff script
   > tự unwrap). Copy NGAY file đó vào evidence-dir (vì cùng-ngày chạy lại sẽ ghi đè):
   > ```bash
   > cp _meta/snapshots/kb-benchmark-$(date +%F).json <evidence-dir>/audit-before.json
   > ```
3. **Lớp AI:** dispatch `agents/kb-benchmark-judge.md` → Panel B "before" (ghi kèm vào report.md).
   Nhiều doc (>8) → chấm Panel B SONG SONG theo Shard mode (`/kb-audit` Step 2 + judge §1b):
   K bản SHARD chia doc rời nhau + 1 bản AGGREGATE lo Pass G/Task 5; main gộp rồi ghi report.md.
   Bước "after" (2d) dùng lại đúng cách này.
4. `<evidence-dir>/audit-before.json` (**có per-check score** để so TỪNG DÒNG, không chỉ điểm
   tổng) là MỐC SO SÁNH bắt buộc — còn nguyên kể cả khi rollback / đổi phiên.

### Bước 2b — (MỖI BẬC) TẠO ĐIỂM ROLLBACK rồi UPGRADE (Opus tự chủ toàn bộ)

> **CƠ CHẾ ROLLBACK = COMMIT-PER-BẬC (đọc kỹ — đây là điểm dễ sai nhất).**
> Mỗi bậc PASS sẽ được **commit local** ở Bước 2c. Nhờ vậy điểm rollback của bậc N
> chính là **commit của bậc N-1 đã pass** (`HEAD`), KHÔNG phải baseline đầu chuỗi.
> Nếu KHÔNG commit từng bậc thì mọi điểm backup đều trỏ về baseline → rollback bậc N
> sẽ xoá luôn công của bậc N-1 đã pass (vi phạm "các bậc trước vẫn giữ"). Commit local
> ở đây là **checkpoint kỹ thuật của cơ chế upgrade**, KHÔNG phải commit bàn giao —
> KHÔNG push; cuối chuỗi user có thể squash/review/bỏ tuỳ ý.

1. **Trước bậc ĐẦU chuỗi (1 lần): BACKUP-TAG (Lớp 2, BẮT BUỘC)** + mốc nhánh, để user khôi
   phục tuyệt đối nếu muốn:
   ```bash
   TS=$(date +%Y%m%d-%H%M%S); BACKUP_TAG="backup-pre-upgrade-$TS"
   git tag -a "$BACKUP_TAG" -m "kb-upgrade backup before stepwise upgrade ($TS)"
   git stash push -u -m "$BACKUP_TAG" || echo "(working tree sạch)"
   git branch backup-pre-upgrade-v<start>     # <start> = engine_version trước khi nâng
   echo "RECOVERY: git reset --hard $BACKUP_TAG && git stash list"
   ```
   `HEAD` lúc này = baseline (trạng thái team trước upgrade) và là điểm rollback của bậc đầu.
   `--dry-run` (Lớp 1): CHỈ in các lệnh này, KHÔNG tạo tag/stash.
2. **Apply ENGINE thẳng** (rủi ro thấp).
3. **MIXED/DATA mà upstream có cải tiến:** Opus **MERGE THÔNG MINH** — giữ nội dung team, áp
   phần cấu trúc/cải tiến upstream. Được phép đụng, nhưng phải cẩn trọng và **nêu rõ đã làm
   gì** trong report. Conflict thật sự không quyết được → đánh dấu rõ (marker / `.rej`), KHÔNG
   nuốt im.
   > Điểm rollback của bậc này = `HEAD` hiện tại (= commit của bậc trước đã pass, hoặc baseline
   > nếu là bậc đầu). KHÔNG tạo thêm backup branch mỗi bậc — `HEAD` đã là mốc đúng.
4. **Bậc MAJOR (breaking — vd đổi `manifest.schema.json`) buộc DATA migrate:** đây là vùng
   RỦI RO CAO NHẤT. Nếu schema mới đòi DATA team đổi theo (thêm field bắt buộc, đổi cấu trúc
   manifest/feature) → Opus **tự migrate DATA** cho khớp schema mới, nhưng:
   - đọc kỹ migration note của bậc đó (upstream nên kèm); nếu **không có note mà schema đổi
     breaking** → ghi rõ trong report là "migrate suy luận, rủi ro cao" để cổng audit + người soi.
   - migrate phải **bảo toàn ngữ nghĩa** (không mất feature/service/REQ; chỉ đổi *hình thức* cho
     hợp schema). Sau migrate, `kb-sync-status.py` (Bước 2c) phải xác nhận DATA còn validate.
   - nếu không thể migrate an toàn (mơ hồ, mất dữ liệu) → coi như bậc fail → rollback + dừng chuỗi,
     báo user cần can thiệp tay. KHÔNG đoán bừa rồi để audit-sau bắt.

### Bước 2c — (MỖI BẬC) AUDIT SAU (GÁC CỔNG TỰ ĐỘNG, 2 lớp) + QUYẾT ĐỊNH (máy quyết)

1. Chạy lại Lớp máy + Lớp AI y như 2a. Lấy JSON sạch từ snapshot (KHÔNG redirect `--json`):
   ```bash
   python3 _meta/scripts/kb-benchmark.py
   cp _meta/snapshots/kb-benchmark-$(date +%F).json <evidence-dir>/audit-after.json
   ```
2. **So before↔after bằng `kb-upgrade-diff.py`** (gác cổng deterministic theo TỪNG check, không
   chỉ điểm tổng) + kiểm DATA còn validate schema mới không:
   ```bash
   python3 .claude/skills/kb-upgrade/scripts/kb-upgrade-diff.py \
       <evidence-dir>/audit-before.json <evidence-dir>/audit-after.json
   python3 _meta/scripts/kb-sync-status.py     # DATA team còn validate với schema mới không
   ```
   Lấy **exit code** của `kb-upgrade-diff.py` làm gác cổng:
   - **exit 0** (giữ/tăng mọi check, không lỗi/na mới, verdict không tụt) → bậc **LÀNH TÍNH**:
     - bump `engine_version` lên `<target>` trong `_meta/versions/kb-version.yml`;
     - append `history`: `{ date, version: <target>, action: upgrade, audit_verdict: <PASS...> }`;
     - ghi 1 dòng `CHANGELOG.md` `[Unreleased]`;
     - **COMMIT LOCAL bậc này** (checkpoint kỹ thuật, KHÔNG push) để cố định điểm rollback cho
       bậc kế:
       ```bash
       git add -A && git commit -m "chore(kb-upgrade): bump engine v<current> -> v<target> (audit PASS)"
       ```
       Sau commit, `HEAD` = bậc vừa pass → trở thành điểm rollback an toàn của bậc kế tiếp.
     - **sang bậc kế tiếp.**
   - **exit 1** (BẤT KỲ check tụt / verdict xấu đi / DATA vỡ schema) → **TỰ CHẶN**:
     - **TỰ rollback** chỉ working-tree của bậc ĐANG fail (các bậc trước đã commit vẫn nguyên).
       **STOP-CONFIRM gate (Lớp 3) TRƯỚC khi `reset --hard` + `clean -fd`** — tự kiểm 4 ô:
       backup-tag `$BACKUP_TAG` tồn tại; target = `HEAD` (bậc trước đã pass, đối chiếu
       `git rev-parse HEAD`); đã in recovery; không nhầm target. Tick đủ rồi mới chạy:
       ```bash
       # STOP — CONFIRM (Lớp 3): backup-tag OK? target=HEAD đúng? recovery đã in?
       git reset --hard HEAD && git clean -fd     # HEAD = bậc trước đã pass (hoặc baseline)
       ```
       Đây là rollback TỰ ĐỘNG (không hỏi lại người) NHƯNG vẫn phải qua precondition-check trên —
       tiền-điều-kiện sai (không có backup-tag / target lệch) → DỪNG, báo user. KHÔNG `reset --hard`
       về `backup-pre-upgrade-v<start>` (sẽ xoá luôn các bậc đã pass) — chỉ về `HEAD`. `--dry-run`
       (Lớp 1): in checklist + "WOULD RUN", KHÔNG thực thi.
     - **DỪNG CẢ CHUỖI** tại bậc này (các bậc trước đã pass + đã commit vẫn giữ);
     - báo user chính xác cái gì regress (check nào, điểm before→after, file nào).
3. Ghi `<evidence-dir>/report.md`: bảng so sánh before↔after từng check (lấy từ output
   `kb-upgrade-diff.py`), file đã chạm (ENGINE/MIXED/DATA), verdict cuối, đã rollback hay chưa.
   Đây là rào chắn cuối THAY cho việc người soi tay.

### ━━━ HẾT VÒNG LẶP ━━━

engine_version đang-dùng giờ = target (hoặc bậc cuối pass được). Nếu user yêu cầu → commit
cả evidence-dir + `kb-version.yml` + CHANGELOG. **Không push trừ khi user bảo.**

---

## Liên quan
- `.claude/skills/kb-upgrade/SKILL.md` — skill đọc file này để phân loại thay đổi.
- `_meta/versions/kb-version.yml` — pin engine version + lịch sử (trục version upgrade).
- `_meta/state/kb-sync-state.yml` — checkpoint gen/sync docs (trục KHÁC — đừng lẫn).
