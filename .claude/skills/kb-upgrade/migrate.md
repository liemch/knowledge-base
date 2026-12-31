# kb-upgrade — MODE MIGRATE

> Đọc từ [`SKILL.md`](./SKILL.md). **SAFETY CONTRACT** ở đó áp dụng cho mọi lệnh phá huỷ trong file này.

## ══════════ MODE MIGRATE — KB cũ (nhận qua ZIP, không lineage) → bản clone `main` mới ══════════

> **Khi nào vào mode này** (Bước D phát hiện): KB team đang dùng là bản nhận **ngoài git
> lineage** (đóng ZIP từ main 1 thời điểm cũ), `git merge-base` với `origin/main` RỖNG (không
> chung gốc → KHÔNG merge được), ENGINE cũ hơn `main` nhiều, **chưa từng audit theo rubric mới**.
> Đây là **MIGRATE 1 lần**: đưa DATA cũ vào một bản **clone `main` mới (có lineage)** → vá DATA
> đạt chuẩn mới → từ đó về sau nâng cấp = MODE UPGRADE (merge `main`) bình thường.

> **CHIỀU MIGRATE — ĐỌC KỸ (điểm dễ làm sai nhất):**
> Làm việc **TRONG bản clone `main` mới** (đã có `.git` + lineage tới `main`), rồi **mang DATA
> cũ từ KB-ZIP sang**. KHÔNG overlay engine mới vào thư mục ZIP cũ — làm thế bản kết quả VẪN
> không có lineage → lần sau vẫn không merge `main` được. Đích đến phải là một working-copy
> **bắt nguồn từ `main`**, để `/kb-upgrade` lần kế là UPGRADE (Bước D tự nhận ra).

> **Khác MODE UPGRADE ở 3 điểm cốt lõi:**
> 1. ENGINE mới có sẵn (vì ta làm trong clone `main`); việc của migrate là **bê DATA cũ vào**,
>    KHÔNG merge tag/branch.
> 2. Gác cổng = **CHỈ audit-AFTER tuyệt đối** (đạt chuẩn mới chưa) — KHÔNG so before↔after.
>    Vì KB cũ chưa từng audit kiểu mới → không có baseline; before↔after vô nghĩa (cả 2 đều
>    fail chuẩn mới → "không regression" là PASS giả). Coi như audit cái mới từ đầu.
> 3. **Tự vá DATA**: sau khi DATA cũ vào clone mới, orchestrate `/kb-generate` (SYNC) +
>    `/kb-audit` (Pass G completeness) để **tái dùng docs cũ + sửa ít cho đạt chuẩn** —
>    KHÔNG gen lại từ đầu (tốn token; docs cũ phần lớn còn dùng được).

> **═══ HAI SUB-CASE của MIGRATE (M1 tự nhận diện) — nhưng CÙNG MỘT cổng cuối ═══**
>
> | Sub-case | KB nguồn là gì | Cách bê DATA (M2.1) |
> |----------|----------------|---------------------|
> | **SAME-TEMPLATE** | Bản CŨ của CHÍNH template mình (có `_meta/manifest.yml`, `services/*.md`, taxonomy `00-14`, anchor… chỉ engine cũ) | Copy DATA **theo path** (đường dẫn khớp 1-1) |
> | **FOREIGN** | Template/cấu trúc **KHÁC HẲN** (KHÔNG có `_meta/manifest.yml`/anchor/taxonomy; có thể có `service-map.md`, `erd.md`, `docs/features/*` cấu trúc riêng, skill tên khác) | **SALVAGE theo LOẠI tri thức** → map vào đúng chỗ template mình (xem M2.1-B) |
>
> **Nguyên tắc bất biến cho CẢ HAI (đọc kỹ — đây là tinh thần của mode):**
> - **Luôn ÉP về template MÌNH.** Đích đến là clone `main` (cấu trúc + engine + rubric của mình).
>   KB nguồn ra sao không quan trọng — nó chỉ là **kho tri thức để salvage**, KHÔNG phải khuôn.
> - **KHÔNG viết parser riêng cho từng biến thể FOREIGN** (sẽ vỡ với biến thể kế tiếp). Salvage
>   **best-effort** cái gì RÕ RÀNG tái dùng được (feature doc, ERD, service list, REQ…), map vào
>   đúng chỗ template mình; cái gì không chắc → bỏ qua, để bước vá lo.
> - **Cổng cuối luôn là `/kb-audit` VERDICT TỔNG theo template MÌNH** (M4) — bất kể nguồn là
>   SAME-TEMPLATE hay FOREIGN. Audit phát hiện thiếu gì → **vòng lặp `/kb-generate` vá tiếp
>   (M3)** cho tới READY. Đây là "thước đo chân lý" duy nhất; không có đường tắt bỏ qua nó.

### Bước M0 — (1 LẦN) Pre-flight migrate

1. Xác nhận đã ở MODE MIGRATE (Bước D). Báo user rõ: "KB này là bản cũ (engine `<X>`, nhận
   ngoài git lineage) — sẽ MIGRATE DATA cũ vào một bản clone `main` mới (có lineage)."
2. **Dựng đích = clone `main` mới.** Xác định URL repo KB-template (từ `origin` của chính KB cũ
   nếu có, hoặc hỏi user). Clone `main` vào thư mục làm việc mới CẠNH codebase team, rồi tạo
   nhánh team trên đó:
   ```bash
   git clone --branch main <kb-template-url> <workspace>/knowledge-base-new
   cd <workspace>/knowledge-base-new
   git checkout -b feat/<project>          # nhánh team — từ đây về sau merge main = UPGRADE
   ```
   `_meta/benchmark/kb-expectations.yml#suite_version` của bản này = **engine version đích** (đã là mới
   nhất vì clone từ main). KB-ZIP cũ giữ nguyên làm **nguồn DATA** (chỉ đọc, không sửa).
3. **Clone mới** vừa tạo nên đã sạch — xác nhận `git status --short` rỗng. (KB-ZIP cũ là nguồn
   chỉ-đọc nên không cần sạch.) Nếu clone mới mà bẩn (bất thường) → DỪNG, điều tra trước.

### Bước M1 — (1 LẦN) NHẬN DIỆN SUB-CASE + LẬP PLAN migrate → 1 CỔNG APPROVE

1. **Nhận diện sub-case (SAME-TEMPLATE hay FOREIGN):** kiểm KB nguồn có cấu trúc template mình không:
   ```bash
   # nguồn có khung template mình? (manifest máy-đọc + taxonomy + anchor)
   test -f <src>/_meta/manifest.yml && echo "has-manifest" || echo "NO-manifest"
   ls <src>/0?-*.md 2>/dev/null | head -1            # có taxonomy 00-14?
   grep -rl '<!-- BEGIN:' <src>/services 2>/dev/null | head -1   # có anchor scan-* ?
   ```
   - Có `_meta/manifest.yml` + taxonomy + anchor → **SAME-TEMPLATE** (bản cũ template mình) → M2.1-A.
   - Thiếu các thứ đó (nhưng có tri thức ở dạng khác: `service-map.md`, `erd*.md`,
     `docs/features/*` cấu trúc riêng, README/architecture) → **FOREIGN** → M2.1-B.
2. **Khảo DATA cũ trong nguồn** (TÁI DÙNG tối đa):
   - SAME-TEMPLATE: liệt `services/*.md`, `docs/features/*.md`, `00-14`, `manifest.yml`,
     `scan-config.yml`, `09-requirements/**`, `10-adr/*`, `runbooks/*`, `diagrams/*`.
   - FOREIGN: **liệt theo LOẠI tri thức, KHÔNG theo path** — map gì-về-đâu (xem bảng M2.1-B):
     feature doc (dù tên/section khác) → `docs/features/`; service-map → `services/` + `manifest`;
     erd → `13-data-dictionary.md`/`diagrams`; architecture/overview → `01-architecture.md`; v.v.
3. **So chuẩn cũ ↔ mới:** rubric/section của nguồn so `docs/benchmark.md` + `completeness-checklist.md`
   của mình — phần nào tái dùng nguyên, phần nào cần bù để đạt chuẩn mình.
4. Trình **plan TỔNG**: sub-case nào + vì sao; (a) tri thức nào bê/map thẳng; (b) cái nào cần
   dịch hình thức cho khớp template mình + cách làm; (c) phần cần vá bằng kb-generate;
   (d) rủi ro (mất mát khi dịch, ánh xạ mơ hồ). User **APPROVE 1 LẦN**.

> **Bất kể sub-case**, kết quả cuối phải là KB **đúng template mình** và **cổng quyết định DUY
> NHẤT là `/kb-audit` VERDICT TỔNG** (Pass G theo `completeness-checklist.md` + Definition of
> Done). Không cần ánh xạ hoàn hảo từ đầu — salvage tốt nhất có thể, audit verify, thiếu thì
> vòng lặp M3 vá tiếp. **Tin vào template + audit của mình, KHÔNG tin cấu trúc KB nguồn.**

### Bước M2 — Bê DATA cũ vào clone `main` mới (làm việc TRONG clone mới)

> Mọi thao tác từ đây ở **trong `knowledge-base-new`** (clone main). ENGINE đã là mới nhất sẵn —
> KHÔNG copy engine. Chỉ mang **nhóm DATA** từ KB-ZIP cũ sang.

> ⚠️ **CẢNH BÁO QUAN TRỌNG — clone `main` KHÔNG sạch DATA như tưởng.** `main` ship sẵn **seed
> demo** để pipeline chạy được end-to-end: `services/ticket.md`, `docs/features/ticket-comment.md`,
> `09-requirements/backlog/REQ-0001-*.md`, `09-requirements/business-rules/BR-001-*.md`,
> `09-requirements/traceability-matrix.md` (có hàng seed ticket), và `_meta/manifest.yml` mẫu.
> Nếu chỉ "copy DATA team đè lên" mà KHÔNG xoá seed trước → seed của main **LEAK** vào KB team
> (REQ/BR/traceability giả trỏ service `ticket` không tồn tại). Đây là lỗi đã xảy ra thật khi test.

**M2.0 — PURGE seed của clone TRƯỚC khi bê DATA (bắt buộc, chống leak):**

1. Xoá sạch mọi DATA-seed mà clone main ship sẵn (KHÔNG đụng template/README/ví dụ trong `_templates/`):
   ```bash
   rm -f services/ticket.md docs/features/ticket-comment.md
   rm -f 09-requirements/backlog/REQ-0001-*.md 09-requirements/business-rules/BR-001-*.md
   # traceability-matrix: reset về bản rỗng của template (KHÔNG giữ hàng seed ticket)
   ```
   Cách nhận diện seed (đừng xoá nhầm DATA thật): file mang marker `seed-data` (frontmatter
   `author: "seed-data"` hoặc HTML comment `<!-- seed-data: … -->` đầu file) / `sprint: seed`,
   hoặc id trỏ domain mẫu `ticket`/`REQ-0001`/`BR-001`.
2. **Sau khi bê DATA xong (cuối M2), assert KHÔNG còn seed lọt lại:**
   ```bash
   # Scope vào đúng thư mục DATA — KHÔNG grep cả cây (`.claude/skills/*` chứa chuỗi
   # "author: seed-data" như ví dụ → grep toàn cây sẽ false-positive).
   grep -rilE 'seed-data|sprint: *seed' services docs/features 09-requirements --include='*.md' 2>/dev/null \
     && echo "✗ CÒN SEED LEAK — dừng, dọn nốt" || echo "✓ sạch seed"
   grep -qi '\bticket\b' 09-requirements/traceability-matrix.md && echo "✗ traceability còn hàng ticket seed" || echo "✓ matrix sạch"
   ```
   Còn output ✗ → DỪNG, dọn nốt rồi mới sang M3 (seed leak làm tăng coverage GIẢ + trỏ service ma).

**M2.1-A — [SAME-TEMPLATE] Bê DATA team từ KB-ZIP cũ sang (copy theo path):**
   `_meta/manifest.yml`, `_meta/config/scan-config.yml`, `_meta/state/kb-sync-state.yml`, `services/<id>.md`
   (trừ `_template.md`/`README.md`), `docs/features/*.md`, `09-requirements/**` (REQ/BR thật),
   `10-adr/ADR-*.md`, `runbooks/RB-*.md`, `diagrams/*.md` thật.
   - **KHÔNG copy nhóm ENGINE** từ ZIP cũ (scripts/skills/agents/rubric/schema/template) — clone
     mới đã có bản mới nhất; bê bản cũ sang = thụt lùi engine.
   - **MIXED** (`00-14*.md`, `CLAUDE.md`, `AGENTS.md`, `README.md`): KHÔNG đè cả file. Merge tay —
     lấy **nội dung team đã điền** từ ZIP cũ ghép vào **khung/heading mới** của clone. Nêu rõ trong report.
   - **Migrate hình thức DATA cho khớp schema mới** (nếu M1 phát hiện lệch): vd manifest cũ thiếu
     field schema mới → thêm field (giữ nguyên feature/service đã khai). Bảo toàn ngữ nghĩa, không mất dữ liệu.

**M2.1-B — [FOREIGN] SALVAGE theo LOẠI tri thức → map vào đúng chỗ template mình:**

> KB nguồn cấu trúc khác → KHÔNG copy theo path (path không khớp). Thay vào đó **nhận diện
> LOẠI tri thức** trong KB lạ rồi đặt vào đúng artifact template mình. **Nguyên tắc: salvage
> best-effort cái gì RÕ RÀNG tái dùng được; cái gì không chắc → KHÔNG bịa, để `/kb-audit` Pass G
> bắt là gap rồi vòng lặp M3 vá.** Không cần map hoàn hảo từ đầu — audit là cổng quyết định.

| Tri thức trong KB lạ (ví dụ, biến thể khác sẽ khác tên) | → Artifact template mình |
|---|---|
| `docs/features/*.md` (mô tả feature, dù layout khác) | `docs/features/<slug>.md` — giữ nội dung, ép về 11-section của `docs/benchmark.md`; thiếu section → để trống cho M3 vá |
| `service-map.md` / bảng service-repo | `_meta/config/scan-config.yml` (khai repo+stack) + seed `_meta/manifest.yml#services[]` + `01-architecture.md` |
| `erd*.md` / data model | `13-data-dictionary.md` + Data Schema trong service/feature doc |
| `architecture.md` / `overview.md` | `01-architecture.md` (+ `00-glossary.md` nếu có thuật ngữ) |
| `api-guidelines.md` / routing | `03-conventions.md` + `12-api-catalog.md` |
| REQ/BR/business rules (nếu có) | `09-requirements/**` (đúng template srs/BR) |
| feature ↔ service ↔ endpoint (suy từ doc) | **dựng `_meta/manifest.yml`** (artifact CỐT LÕI mình mà KB lạ thường KHÔNG có) |

1. **Đọc hiểu KB lạ trước** (đừng copy mù): liệt mọi file md + suy loại tri thức của từng cái.
   Có thể fan-out Explore subagent đọc song song nếu nhiều.
2. **Tạo `_meta/manifest.yml` từ đầu** (KB lạ thường thiếu) bằng `/kb-generate` MODE INIT
   trên CODE THẬT (nếu source reachable) — manifest phải khớp code, KHÔNG suy từ doc lạ (doc có
   thể stale). Doc lạ chỉ dùng để **làm giàu nội dung** feature/service đã scan ra, không phải
   nguồn chân lý cho manifest.
3. **Ép feature doc lạ về chuẩn mình:** mỗi `docs/features/*` của KB lạ → map sang feature trong
   manifest (theo tên/owner_service), giữ phần nội dung tốt (Business Intent, Flow, Rules), bổ
   anchor + metadata header benchmark còn thiếu. Trùng/không khớp feature nào trong manifest →
   ghi rõ, hỏi user, KHÔNG ép bừa.
4. **Salvage 00-14 / erd / architecture** vào taxonomy tương ứng (bảng trên) — giữ nội dung,
   áp khung template mình.
5. **KHÔNG mang** skill/script/prompt/mcp của KB lạ (đó là ENGINE của họ — mình dùng engine mình).
6. Cái gì mơ hồ không map chắc được → để nguyên trong `docs/_salvage-foreign/` (thư mục tạm) +
   ghi vào plan "chưa map, cần người xem", KHÔNG nhét bừa vào artifact chuẩn.

### Bước M2.5 — Pin version (RESET history, KHÔNG kế thừa của clone)

clone `main` ship sẵn `_meta/versions/kb-version.yml` với `history: [{init, audit_verdict: PASS}]` của
UPSTREAM — đó KHÔNG phải vết của KB team này (team chưa từng audit PASS). **GHI ĐÈ** (không
append) thành đúng 1 mục khởi điểm theo ngày migrate thật:
```yaml
engine_version: "<suite_version clone mới>"
history:
  - { date: <hôm nay>, version: "<suite mới>", action: migrate,
      audit_verdict: <điền ở M4>, status: incomplete }   # status gỡ khi M4 đạt READY
```
Giữ lại mục `init PASS` của clone = **provenance giả** (đọc history tưởng KB từng đạt PASS).
(Lần đầu KB này có pin + lineage — từ giờ nâng cấp kế tiếp là MODE UPGRADE merge `main`.)

> **Cả 2 sub-case (A và B) sau M2 đều hội tụ về M2.5 (pin) → M3 (vòng lặp audit→vá) → M4
> (VERDICT TỔNG).** Dù nguồn khác nhau thế nào, **cổng cuối luôn là `/kb-audit` theo template
> mình** — đó là thước đo "đã đủ chưa" duy nhất, không phụ thuộc KB nguồn.

### Bước M3 — VÁ DATA cho đạt chuẩn mới (VÒNG LẶP audit→vá→audit, tái dùng KHÔNG gen lại)

> Đây là phần "kb-upgrade tự vá DATA" — nhưng **tái dùng** `/kb-generate` + `/kb-audit`,
> KHÔNG nhồi logic scan/sinh-doc mới (việc đó là của kb-generate; viết lại = duplicate).
>
> **Đây là VÒNG LẶP, không phải vá-1-lần.** Audit phát hiện gap → vá → audit lại → … cho tới khi
> **KB READY** (VERDICT TỔNG của `/kb-audit`) hoặc chỉ còn gap không-tự-vá-được (TODO-cần-BA /
> source-unreachable). KHÔNG dừng sau 1 lượt vá khi audit vẫn còn gap bắt buộc.

**Bước M3.0 — GUARD: source code có với tới được không?** (quyết định nhánh vá)
```bash
# scan-config trỏ code_root + repos; kiểm path thật có tồn tại không
python3 _meta/scripts/kb-sync-status.py    # PATH_MISSING = không có source
```
- **Source REACHABLE** (path tồn tại) → vào **vòng lặp vá đầy đủ** (M3.1) — vá được cả docs/features
  thiếu + anchor + 00-14 code-derivable.
- **Source UNREACHABLE** (KB-ZIP tách khỏi máy có code — CA RẤT PHỔ BIẾN của migrate) → **KHÔNG bịa
  doc**. Chỉ vá phần không-cần-source (migrate field manifest cho khớp schema, merge MIXED 00-14
  phần đã-điền-sẵn từ DATA cũ). Phần cần scan (feature-doc thiếu, anchor, 00-14 code-derivable) →
  ghi vào **REQUIRED FIXES = PENDING (cần chạy lại khi có source)**. Migrate vẫn chốt được ở mức
  này (xem M4): DATA cũ đã sang an toàn + engine mới + pin — phần vá còn lại làm sau bằng
  `/kb-generate` khi đặt KB cạnh code. Đây KHÔNG phải lỗi skill, là giới hạn dữ liệu.

**Bước M3.1 — VÒNG LẶP vá (chỉ khi source reachable):**
```
lặp:
  1. /kb-audit (Panel A + Pass G) → lấy VERDICT TỔNG + REQUIRED FIXES
  2. nếu READY (hoặc chỉ còn TODO-cần-BA / PENDING-source) → THOÁT vòng lặp
  3. vá nhóm gap bắt buộc CAO nhất bằng /kb-generate SYNC (tái dùng, không xoá nội dung cũ):
     - manifest thiếu field schema mới → migrate field (giữ nguyên feature/service đã khai)
     - service doc thiếu anchor mới (scan-routes/scan-state…) → add-anchors.py + gen-knowledge.py bù,
       GIỮ phần văn xuôi cũ
     - docs/features thiếu → sinh cho feature chưa có (ưu tiên endpoint nhiều), giữ doc cũ đã đạt
     - 00-14 placeholder code-derivable → điền (phase taxonomy-fill)
  4. quay lại bước 1
giới hạn vòng lặp: nếu sau 1 lượt vá mà KHÔNG check nào của audit tiến lên (kẹt) → DỪNG, báo user
  chính xác gap nào không vá được + vì sao (tránh lặp vô tận).
```
- Nội dung cần người/BA (nghiệp vụ không suy được từ code) → để `TODO (cần BA)`, KHÔNG bịa. Đây là
  gap **không chặn READY** (theo Definition of Done).

### Bước M4 — AUDIT-AFTER tuyệt đối (gác cổng) + chốt

1. Chạy lại `/kb-audit` đầy đủ (Panel A + Panel B + Pass G) → lấy **VERDICT TỔNG (KB READY?)**.
   **Gác cổng = audit-after tuyệt đối** (KHÔNG so before↔after — KB cũ không có baseline kiểu mới):
   - **READY** (Panel A không Critical FAIL + Pass G hết gap bắt buộc + phần còn lại chỉ TODO-cần-BA)
     → migrate **HOÀN TẤT**. Ghi `history` mục `migrate` với `audit_verdict` thật + `status: complete`.
   - **NOT-READY vì source-unreachable** (M3.0 phát hiện thiếu code → còn feature-doc/anchor/00-14
     PENDING) → chốt **TẠM**: ghi `history` mục `migrate` `status: incomplete` + `pending: <tóm tắt
     REQUIRED FIXES cần source>`. DATA cũ đã sang an toàn + engine mới + pin → KHÔNG mất gì; phần
     PENDING làm sau bằng `/kb-generate` khi đặt KB cạnh code. Nói rõ với user "migrate xong
     phần engine + DATA; còn N việc PENDING chờ có source".
   - **NOT-READY vì Critical FAIL không tự vá** → **báo user cần can thiệp tay** (clone mới chưa
     push/commit lên nhánh team nên chưa ảnh hưởng — user quyết sửa tiếp hay bỏ clone làm lại).
     KHÔNG ghi `status: complete`, KHÔNG để trạng thái nửa vời che giấu.
2. Lưu evidence `_meta/upgrade-evidence/<date>-migrate-to-v<suite>/` (chỉ `audit-after.json` +
   `report.md` — không có before). REQUIRED FIXES còn lại ghi vào `report.md`.
3. **Báo user TỔNG KẾT migrate:** engine cũ→mới, DATA nào tái dùng, vá gì, VERDICT TỔNG hiện tại,
   **còn thiếu gì cần làm tiếp** (REQUIRED FIXES / PENDING-source).
4. DỪNG ở commit local trong clone mới (không push). User tự đặt clone vào đúng vị trí workspace
   (cạnh code), tạo nhánh team `feat/<project>`, push + mở PR cho Lead duyệt (Hard Rule 8).

> **`status: incomplete` KHÔNG phải thất bại** — là trạng thái trung thực "engine+DATA đã sang,
> phần cần-source chờ làm tiếp". Lần sau đặt KB cạnh code rồi `/kb-generate` SYNC để hết
> PENDING → `/kb-audit` lại tới READY. Đừng báo "migrate thành công" khi `status` chưa `complete`.

> **Sau migrate:** KB này giờ là clone từ `main` (có lineage) + DATA team + engine mới + pin
> version. Lần nâng cấp kế tiếp (khi `main` tiến tiếp) chạy **MODE UPGRADE** merge `origin/main`
> (Bước D tự nhận ra vì giờ đã có pin + chung gốc với `main`).
