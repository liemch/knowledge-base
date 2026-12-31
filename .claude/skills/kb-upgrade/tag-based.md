# kb-upgrade — Biến thể tag-based

> Đọc từ [`SKILL.md`](./SKILL.md). **SAFETY CONTRACT** ở đó áp dụng cho mọi lệnh phá huỷ trong file này.

## [PHỤ LỤC] Tag-based stepwise upgrade — chi tiết (chỉ khi base đánh tag SemVer)

> Giữ lại nguyên cơ chế đã verify (commit-per-bậc + rollback từng bậc) cho trường hợp base
> phát hành theo tag. KHÔNG phải đường chính của hệ thống hiện tại (merge-main trong `SKILL.md`).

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
