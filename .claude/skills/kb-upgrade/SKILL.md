---
name: kb-upgrade
description: >
  Đưa Knowledge Base của team LÊN bản KB-template mới nhất — TỰ ĐỘNG nhận biết 2
  tình huống: (1) MIGRATE — KB cũ team nhận qua ZIP/bản cũ chưa pin version, mang
  DATA (services/docs/features/manifest đã gen) sang chuẩn engine + benchmark mới,
  TÁI DÙNG docs cũ + sửa cho đạt chuẩn (không gen lại từ đầu), tự vá phần thiếu;
  (2) UPGRADE — KB đã pin version + có lineage tới `main`, merge ENGINE mới từ
  `main` về nhánh team, resolve conflict theo ranh giới ENGINE/DATA/MIXED, audit
  gác cổng + vá DATA nếu chuẩn mới khắt khe hơn. Cả 2 chỉ chốt khi audit cuối đạt.
  Dùng khi user nói: "/kb-upgrade", "dùng skill kb-upgrade", "nâng cấp KB",
  "migrate KB", "upgrade KB lên version", "cập nhật KB template", "KB cũ pull bản
  mới về", "đưa KB theo kịp version mới", "pull tính năng KB mới".
  KHÔNG dùng cho: sinh/đồng bộ docs từ code lần đầu (dùng `/kb-generate`),
  implement 1 feature/task/bug (dùng `/kb-feature-task`), chỉ chấm điểm KB hiện tại
  (dùng `/kb-audit`).
metadata:
  short-description: Migrate KB cũ HOẶC upgrade engine theo version — tự detect, audit gác cổng + rollback
---

# kb-upgrade — Đưa KB theo kịp bản template mới (MIGRATE | UPGRADE, tự detect)

Skill này đưa KB của team lên **bản KB-template mới nhất**. Người dùng chỉ cần gõ
**"dùng skill kb-upgrade"** — skill **tự nhận biết** đang ở tình huống nào rồi xử
lý trọn gói, con người **chỉ approve plan** một lần.

| MODE | Khi nào | Engine mới về bằng | Gác cổng | Vá DATA cũ |
|------|---------|--------------------|----------|------------|
| **MIGRATE** | KB cũ (nhận ZIP / bản cũ), **không chung gốc git với `main`** (merge-base rỗng) hoặc chưa pin version; chưa từng audit theo chuẩn mới | **Clone `main` mới** (đã có engine mới nhất + lineage) rồi **bê DATA cũ sang** | **audit-after tuyệt đối** (đạt chuẩn mới chưa) — KHÔNG cần before | **CÓ** — tự vá: tái dùng docs cũ + sửa cho đạt chuẩn, sinh phần còn thiếu |
| **UPGRADE** | KB đã pin version + **chung gốc git với `main`** (clone-rồi-đi-nhánh) | **`git merge origin/main`** vào nhánh team, resolve theo ranh giới | **before↔after** (không regression) + vá DATA nếu engine nâng chuẩn | **CÓ khi cần** — engine mới nâng chuẩn → vá DATA theo REQUIRED FIXES |

> **Read/write scope:** skill ghi trong `knowledge-base/` (merge/bê engine mới, vá/migrate
> DATA, ghi evidence, bump `kb-version.yml`). KHÔNG đụng source code repo nào (việc của
> `/kb-feature-task`). **KHÔNG commit/push trừ khi user yêu cầu.**
>
> **"Tự vá DATA" = orchestrate, KHÔNG viết lại logic:** khi cần đưa DATA cũ lên chuẩn
> mới, skill GỌI LẠI `/kb-generate` (mode SYNC — tái dùng docs cũ) + `/kb-audit`
> (completeness). Không nhồi logic scan/sinh-doc mới vào đây (tránh trùng lặp + lệch
> chuẩn với kb-generate).

## Ba trục version — ĐỪNG LẪN (đọc trước khi làm)

| File | Trục | Ai đọc/ghi | Việc gì |
|------|------|-----------|---------|
| `_meta/versions/kb-version.yml` | **engine_version** + `history[]` | **skill NÀY** đọc & bump | team đang xài ENGINE version nào của KB-template + audit trail upgrade (team ↔ upstream) |
| `_meta/state/kb-sync-state.yml` | checkpoint scan/sync docs | `/kb-generate` đọc & ghi | team gen/sync DOCS tới commit nào (team ↔ codebase của họ) |
| `_meta/manifest.yml#version` | version nội dung manifest | — | version nội dung của team — **skill này KHÔNG đụng** |

> `kb-version.yml` thuộc **DATA** (team sở hữu, commit vào git) nên upgrade KHÔNG
> ghi đè mù → mốc version + lịch sử sống sót qua mọi lần nâng/rollback. `engine_version`
> lấy `suite_version` trong `_meta/benchmark/kb-expectations.yml` (file ENGINE upstream bump) làm
> **nguồn chính thức**. SemVer: MAJOR = đổi schema/bỏ check (breaking) · MINOR = thêm
> tính năng · PATCH = fix bug.

## Ranh giới ENGINE / DATA / MIXED (thang độ rủi ro, KHÔNG phải tường cấm)

Tham chiếu đầy đủ: `reference.md` (cùng folder skill). Opus tự chủ apply CẢ 3 nhóm; ranh
giới chỉ là **bản đồ rủi ro** để biết phần nào áp thẳng, phần nào cần phán đoán + nêu rõ.

- **ENGINE** (upstream sở hữu, rủi ro thấp → **apply thẳng**): `_meta/scripts/*`,
  `_meta/manifest.schema.json`, `_meta/benchmark/kb-expectations.yml`, `_meta/kb-capability-map.yml`,
  `_meta/*.example.yml`, `.claude/skills/*/SKILL.md`, `.claude/agents/*`, `agents/*`,
  `.claude/hooks/*`, `.agents/skills`, `.codex/agents/kb-*.toml`,
  `_templates/**`, `playbooks/*`, `docs/benchmark.md`,
  `scripts/init-knowledge.sh`, `_sync/drive/outbound/scripts/*`.
- **DATA** (team sở hữu, rủi ro cao → Opus ĐƯỢC sửa nhưng **cẩn trọng + nêu rõ trong
  plan**): `_meta/manifest.yml`, `_meta/config/scan-config.yml`, `_meta/state/kb-sync-state.yml`,
  `_meta/versions/kb-version.yml`, `_meta/snapshots/*`, `services/<id>.md` (trừ template/README),
  `docs/features/*.md`, `09-requirements/**`, `10-adr/ADR-*.md`, `runbooks/RB-*.md`,
  `diagrams/*.md`, `workdocs/**`.
- **MIXED** (vừa engine vừa team → **merge thông minh, nêu rõ phần nào của ai**):
  `00-14*.md` (taxonomy team đã điền), `CLAUDE.md`/`AGENTS.md`, `README.md` (root),
  `_sync/drive/outbound/drive-sync.yml`.

> Khi engine mới ĐÒI DATA đổi theo (vd schema mới thêm field vào manifest, rubric mới
> cần section mới trong doc) → Opus tự migrate, GIỮ NGUYÊN tri thức team (không mất nội
> dung), và **liệt kê tách bạch trong plan** "đụng DATA gì, vì sao, rủi ro". Rào chắn
> thật = audit 2 lớp + rollback, không phải mắt người.

---

## ⛔ SAFETY CONTRACT — đọc TRƯỚC khi chạy bất kỳ lệnh phá huỷ nào

> Đây là skill **DUY NHẤT** chạy git phá huỷ (`git reset --hard`, `git clean -fd`). Một sai
> lầm có thể **xoá trắng công chưa-commit của đồng đội**. MỌI thao tác phá huỷ trong skill này
> BẮT BUỘC đi qua 3 lớp dưới đây — KHÔNG có ngoại lệ, KHÔNG đường tắt. Các Bước (D, U0–U2, M0–M4,
> phụ lục tag-based) đều tham chiếu hợp đồng này; ở đâu có `reset --hard` / `clean -fd` là ở đó
> phải thấy đủ **BACKUP-TAG → STOP-CONFIRM**, và `--dry-run` phải bỏ qua chúng.

### Lớp 1 — `--dry-run` (chạy khô, KHÔNG thực thi gì phá huỷ)

Nếu user gọi `/kb-upgrade --dry-run` (hoặc nói "dry run" / "chạy thử" / "xem trước"):
- Vẫn chạy **read-only**: Bước D detect mode, đọc `git diff HEAD...origin/main`, audit-before, lập plan.
- Với MỌI lệnh phá huỷ hoặc ghi-trạng-thái (`git merge`, `git reset --hard`, `git clean -fd`,
  `git tag`, `git stash`, `git commit`, `rm -f`, bump `kb-version.yml`) → **CHỈ IN ra** lệnh sẽ
  chạy kèm context ("WOULD RUN: `git reset --hard backup-pre-upgrade-…`"), **KHÔNG thực thi**.
- Kết thúc bằng bảng tổng "các thao tác phá huỷ sẽ chạy ở lần thật" + điểm rollback tương ứng.
- `--dry-run` KHÔNG tạo backup-tag, KHÔNG commit, KHÔNG đụng working tree. Thoát 0.

### Lớp 2 — BACKUP-TAG bắt buộc TRƯỚC mọi thao tác phá huỷ (BT)

Trước **bất kỳ** `git merge` / `git reset --hard` / `git clean -fd` đầu tiên của một lần chạy,
TẠO MỐC KHÔI PHỤC đầy đủ (tag annotated chốt HEAD + stash chốt việc chưa-commit):

```bash
TS=$(date +%Y%m%d-%H%M%S)
BACKUP_TAG="backup-pre-upgrade-$TS"
# 1) Chốt HEAD bằng tag annotated (không di chuyển, sống sót qua reset --hard):
git tag -a "$BACKUP_TAG" -m "kb-upgrade backup before destructive ops ($TS)"
# 2) Chốt mọi thay đổi chưa-commit (kể cả untracked) — KHÔNG để mất việc của đồng đội:
git stash push -u -m "$BACKUP_TAG" || echo "(working tree sạch — không cần stash)"
echo "RECOVERY: git reset --hard $BACKUP_TAG  && git stash list   # rồi git stash apply nếu cần"
```

- Tag là **annotated** (`-a`) nên không bị `git clean`/`reset` xoá; là điểm khôi phục tuyệt đối.
- In **RECOVERY INSTRUCTIONS** rõ ràng cho user ngay sau khi tạo (lệnh khôi phục HEAD + cách lấy
  lại stash). Ghi cả `BACKUP_TAG` vào `report.md`/evidence.
- Backup-tag là **bổ sung**, KHÔNG thay cho backup-branch các Bước đã có — cả hai cùng tồn tại.

### Lớp 3 — STOP-CONFIRM gate TRƯỚC từng `reset --hard` / `clean -fd` (CG)

Ngay TRƯỚC mỗi lệnh phá huỷ riêng lẻ, dừng lại và xác nhận tiền-điều-kiện:

```
🛑 STOP — CONFIRM trước khi chạy <lệnh phá huỷ>
  [ ] backup-tag `$BACKUP_TAG` ĐÃ tạo (Lớp 2) — KHÔNG có → DỪNG, tạo trước.
  [ ] working tree đã clean HOẶC đã stash (git status --short rỗng / đã `stash push -u`).
  [ ] target reset đúng (HEAD bậc-trước-pass / backup-branch) — in `git rev-parse <target>` để đối chiếu.
  [ ] đã in RECOVERY instructions cho user.
→ Chỉ khi CẢ 4 ô tick mới chạy lệnh. Thiếu bất kỳ ô → DỪNG, báo user.
```

`--dry-run` đi tới gate này thì IN checklist + "WOULD RUN", KHÔNG thực thi.

> **Bất biến (regression test ở `tests/test_kb_upgrade_safety.py` enforce):** mỗi `git reset --hard`
> / `git clean -fd` trong SKILL.md phải có một bước **backup-tag** (`git tag -a … backup-pre-upgrade`)
> và một **STOP-CONFIRM** gate đứng trước nó trong tài liệu; và các mục `--dry-run` + backup-tag +
> STOP-CONFIRM phải tồn tại. Gỡ guard ra sẽ làm test đỏ.

---

## Bước D — (LUÔN CHẠY ĐẦU TIÊN) TỰ DETECT mode: MIGRATE hay UPGRADE

> Người dùng chỉ gõ "tôi cần upgrade KB" / "dùng skill kb-upgrade" — skill TỰ kiểm tra, TỰ
> phân loại, TỰ xử. KHÔNG bắt user chọn mode, KHÔNG bắt user chạy lệnh git trước.

**Mô hình phân phối (đọc để hiểu vì sao có 2 mode):** Base KB chuẩn nằm ở **`main`** của repo
KB-template (chứa ENGINE + mọi nâng cấp, KHÔNG chứa DATA dự án nào). Team dự án **clone `main`
→ tạo nhánh riêng** (vd `feat/platform-<project>`) rồi gen DATA của họ trên nhánh đó. Khi cần
nâng cấp, họ **`git merge origin/main`** về nhánh của họ → ENGINE mới về qua git. Nên cả 2 mode
đều **branch-based (merge từ `origin/main`)**, KHÔNG dựa tag SemVer.

Chạy các kiểm tra sau rồi quyết (skill tự chạy, không cần user gõ):

```bash
# 0) KB hiện tại CÓ PHẢI là một git repo không? (phân biệt ZIP-rời vs clone-có-lineage)
git rev-parse --is-inside-work-tree 2>/dev/null && echo "GITREPO=yes" || echo "GITREPO=no"
# 1) KB có pin version chưa? (đã từng migrate/onboard theo chuẩn mới)
test -f _meta/versions/kb-version.yml && echo "PIN=yes" || echo "PIN=no"
# 2) Có nhánh main để merge ENGINE mới về không? (local hoặc origin) — fetch TRƯỚC khi kết luận
git fetch origin main 2>/dev/null
git rev-parse --verify origin/main 2>/dev/null && echo "MAIN=origin" \
  || { git rev-parse --verify main 2>/dev/null && echo "MAIN=local" || echo "MAIN=no"; }
# 3) Nhánh hiện tại có CHUNG lineage với main không? (merge-base tồn tại = cùng cây git)
#    DÙNG ĐÚNG ref đã resolve ở bước 2 (origin/main HOẶC main), KHÔNG hardcode origin/main.
MAINREF=$(git rev-parse --verify origin/main >/dev/null 2>&1 && echo origin/main || echo main)
git merge-base HEAD "$MAINREF" 2>/dev/null && echo "LINEAGE=yes" || echo "LINEAGE=no"
# 4) repo này có lịch sử commit riêng không? (>0 = team đã làm việc trên git, KHÔNG phải ZIP mới giải nén)
git rev-list --count HEAD 2>/dev/null
# 5) main có gì mới chưa merge về nhánh này không?
git rev-list --count "HEAD..$MAINREF" 2>/dev/null
```

**Cây quyết định (xét theo thứ tự — gặp nhánh đúng TRƯỚC thì dừng):**
- **→ MODE UPGRADE** nếu: `GITREPO=yes` **và** `kb-version.yml` TỒN TẠI **và** `main` reachable
  **và** `merge-base` tồn tại (nhánh team chung cây git với main — họ clone main rồi đi nhánh).
  Đây là team đã onboard chuẩn mới, giờ chỉ kéo ENGINE mới từ main về bằng `git merge`.
  → phần **MODE UPGRADE** bên dưới.
- **→ MODE MIGRATE** CHỈ khi KB thật sự là bản rời khỏi git lineage:
  `GITREPO=no` (ZIP giải nén, không có `.git`); **HOẶC** `GITREPO=yes` nhưng `git rev-list --count
  HEAD` = 0 / `merge-base` rỗng *sau khi đã fetch thành công* (cây git khác gốc, không chung lineage
  với main). → phần **MODE MIGRATE** bên dưới.
- **⚠ DỪNG — KHÔNG tự đoán** (đây là sửa lỗi NẶNG: tránh re-migrate phá lineage team) nếu:
  `GITREPO=yes` **và** `git rev-list --count HEAD` > 0 (repo có lịch sử commit của team) **nhưng**
  `MAIN=no` (không fetch được `origin/main`). Đây RẤT CÓ THỂ chỉ là **origin tạm unreachable**
  (mạng đứt / chưa add remote), KHÔNG phải KB-ZIP. Re-migrate ở đây sẽ **vứt lineage + history git
  của team** → tai hại hơn nhiều so với chờ. → Báo user: "Không tới được `origin/main` để kiểm tra
  nâng cấp. Kiểm mạng/remote rồi chạy lại; hoặc xác nhận đây là KB rời (chưa từng có remote) để tôi
  MIGRATE." Chờ user, KHÔNG mặc định MIGRATE.

> **Diễn tiến thực tế:** thời gian ĐẦU phần lớn là **MIGRATE** (team đang dùng bản ZIP cũ, chưa
> có lineage). Sau lần migrate đầu (clone main mới → mang DATA cũ sang → từ đó có lineage + pin),
> các lần SAU đều là **UPGRADE** (chỉ `git merge origin/main`). Skill cùng một entry, tự rẽ.

> **Nguồn ENGINE mới:** luôn là nhánh `main` của repo KB-template.
> - UPGRADE: đã có lineage → `git fetch origin main` rồi merge.
> - MIGRATE: chưa có lineage → cần một bản clone `main` mới nhất. Thứ tự tìm: (a) `origin`
>   trỏ về repo KB-template → `git fetch origin`; (b) user chỉ đường dẫn bản clone main mới;
>   (c) hỏi user "bản KB-template (main) mới nằm ở đâu?". KHÔNG đoán bừa.

Sau khi xác định mode → **lập PLAN TỔNG cho mode đó → 1 CỔNG APPROVE** → tự chạy.

---

## MODE UPGRADE — KB đã pin version, merge ENGINE mới từ `main`

> **Bối cảnh:** KB clone từ `main` rồi đi nhánh team (`feat/<project>`); đã pin version + đã
> từng audit theo rubric mới. Upgrade = **kéo ENGINE mới từ `main`** (git merge), resolve
> conflict theo ranh giới ENGINE/DATA/MIXED, rồi audit gác cổng. KHÔNG fetch tag tuần tự —
> `main` là dòng tiến hoá liên tục; merge `origin/main` vào nhánh team là nhận hết.
>
> **U0→U2 chạy MỘT LẦN, 1 cổng người-approve plan.** Sau approve, Opus tự chạy.

### [BIẾN THỂ tag-based — chỉ khi base có đánh tag SemVer]

Nếu base KB-template phát hành theo **tag SemVer** (vd `v1.0.0`, `v1.1.0`) thay vì merge
`main` liên tục, dùng biến thể nâng **tuần tự từng bậc** (audit-trước/sau + commit-per-bậc +
rollback từng bậc). Chi tiết đầy đủ ở `reference.md` mục "Tag-based stepwise upgrade". Mặc
định của hệ thống hiện tại là **merge từ `main`** (bên dưới), không phải tag.

### Bước U0 — (1 LẦN) Pre-flight (merge-based)

1. Đọc `engine_version` + `history[]` trong `_meta/versions/kb-version.yml` (mốc đang dùng).
2. `git fetch origin main`; so nhánh team với `origin/main`:
   ```bash
   git fetch origin main
   git rev-list --left-right --count HEAD...origin/main   # trái=ta riêng, phải=main mới
   git diff --stat HEAD...origin/main                     # main mới đụng file nào
   ```
3. **Guard biên (DỪNG sạch):**
   - **Đã bằng `origin/main`** (main không có commit mới) → **no-op**, báo "KB đã mới nhất".
   - **`main` không reachable** → DỪNG, hỏi user nguồn KB-template.
   - **`git merge-base HEAD origin/main` rỗng** (không chung gốc — KB nhận qua ZIP) → đây là
     **MIGRATE**, không phải upgrade → quay lại Bước D.
4. Working tree bẩn → **DỪNG**, yêu cầu commit/stash (cần điểm rollback sạch).

### Bước U1 — (1 LẦN) AUDIT-BEFORE + LẬP PLAN → 1 CỔNG APPROVE

1. **Audit-before** (KB này đã audit kiểu mới nên before↔after CÓ nghĩa): chạy `/kb-audit`,
   lưu `_meta/upgrade-evidence/<YYYY-MM-DD>-upgrade/audit-before.json` (nguồn JSON sạch =
   snapshot `_meta/snapshots/kb-benchmark-<date>.json`, KHÔNG redirect `--json`).
2. Đọc `git log/diff HEAD...origin/main` + CHANGELOG main: ENGINE mới gì, có đụng MIXED/DATA
   không, có migration note không.
3. Trình **plan**: merge gì, conflict dự kiến ở đâu, file nào theo phía nào (ENGINE→main,
   DATA→giữ team, MIXED→merge tay), rủi ro. User **APPROVE 1 LẦN** → Opus tự chạy.

### Bước U2 — MERGE `origin/main` + resolve theo ranh giới + audit-after gác cổng

> **Mọi thao tác phá huỷ dưới đây tuân theo SAFETY CONTRACT (Lớp 2 BACKUP-TAG, Lớp 3 STOP-CONFIRM).
> `--dry-run` (Lớp 1) chỉ IN các lệnh này, KHÔNG thực thi.**

1. **BACKUP-TAG (Lớp 2) — BẮT BUỘC trước merge:** tạo `backup-pre-upgrade-<TS>` (tag annotated
   chốt HEAD) + `git stash push -u` việc chưa-commit + IN RECOVERY instructions. NGOÀI RA giữ mốc
   nhánh cũ: `git branch backup-pre-upgrade-<YYYY-MM-DD>` (HEAD = điểm rollback).
2. **Merge:** `git merge --no-ff origin/main` (ở `--dry-run` chỉ in "WOULD RUN").
3. **Resolve conflict theo ranh giới** (xem `reference.md`):
   - **ENGINE** (`_meta/scripts/*`, `.claude/skills/*`, `agents/*`, rubric, schema, template…)
     → lấy **bản main** (`git checkout --theirs <path>`, xem lại): team không sở hữu engine.
   - **DATA** (`manifest.yml`, `services/*`, `docs/features/*`, `09-requirements/**`…) → **giữ
     bản team** (`--ours`): tri thức team, main không đụng.
   - **MIXED** (`00-14*.md`, `CLAUDE.md`, `AGENTS.md`, `README.md`) → **merge tay**: giữ nội
     dung team + áp cấu trúc/heading mới của main. Conflict không quyết được → để marker, nêu rõ.
4. **Engine mới có thể NÂNG CHUẨN** (rubric khắt khe hơn, schema thêm field) → DATA cũ có thể
   tụt. Khi đó **vá DATA** (giống MIGRATE Bước M3): `/kb-audit` → theo REQUIRED FIXES, vá bằng
   `/kb-generate` SYNC (tái dùng, KHÔNG gen lại). Bảo toàn ngữ nghĩa team.
5. **Audit-after gác cổng:**
   ```bash
   python3 .claude/skills/kb-upgrade/scripts/kb-upgrade-diff.py \
       <evidence>/audit-before.json <evidence>/audit-after.json
   python3 _meta/scripts/kb-sync-status.py
   ```
   - **exit 0** (không check nào tụt sau khi vá) → bump `engine_version` = suite mới, append
     `history` `{date, version, action: upgrade, audit_verdict}`, 1 dòng CHANGELOG, **commit
     local** `chore(kb-upgrade): merge engine from main -> v<new> (audit PASS)`. KHÔNG push.
   - **exit 1** (còn check tụt không vá được) → **rollback**: `git merge --abort` (nếu còn dở);
     nếu phải `git reset --hard` → **trước tiên qua STOP-CONFIRM gate (Lớp 3)**: xác nhận
     backup-tag tồn tại + target đúng + đã in recovery, RỒI mới `git reset --hard backup-pre-upgrade-<date>`.
     Báo user chính xác cái gì regress + điểm khôi phục (`backup-pre-upgrade-<TS>` tag + stash) +
     cần can thiệp tay. KHÔNG để trạng thái nửa vời.
6. Ghi `<evidence>/report.md`: merge gì, resolve theo phía nào, before↔after từng check, DATA
   đã vá gì, verdict cuối.

> **Sau upgrade:** skill DỪNG ở commit local. User tự `git push` + mở PR cho Lead duyệt (Hard
> Rule: không auto-merge). `main` tiến tiếp → gõ lại "/kb-upgrade" lặp đúng luồng này.

---

## [PHỤ LỤC] Tag-based stepwise upgrade — chi tiết (chỉ khi base đánh tag SemVer)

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

---

## Tài nguyên gọi lại (TÁI DÙNG — đừng viết lại)

| Bước | Tài nguyên | Vai trò |
|------|-----------|---------|
| 0 | `_meta/versions/kb-version.yml` | đọc `engine_version` + `history` (mốc + vết); BUMP ở 2c |
| 0 | `_meta/benchmark/kb-expectations.yml` (`suite_version`) | nguồn engine version chính thức của upstream |
| U0 | `git fetch origin main` + `git diff HEAD...origin/main` | đọc ENGINE mới trên `main` + delta |
| U1/U2/M3/M4 | `_meta/scripts/kb-benchmark.py` | **Lớp audit 1 (MÁY)** — 9 check deterministic |
| U1/U2/M3/M4 | `agents/kb-benchmark-judge.md` | **Lớp audit 2 (AI)** — Panel B nội dung + Pass G completeness, citation `file:line` |
| U/M cuối | `.claude/skills/kb-audit/SKILL.md` | entry gọi cả 2 lớp audit + **VERDICT TỔNG (Definition of Done)** |
| U2 | `.claude/skills/kb-upgrade/scripts/kb-upgrade-diff.py` | **GÁC CỔNG upgrade** — so before/after từng check; exit 0=OK, 1=regression |
| M3 | `.claude/skills/kb-generate/SKILL.md` (MODE SYNC) | **vá DATA** đạt chuẩn mới (tái dùng, không gen lại) |
| U2/M | `_meta/scripts/kb-sync-status.py` | kiểm DATA team còn validate với schema mới không |
| mọi mode | `reference.md` (cùng folder skill) | nguồn ENGINE/DATA/MIXED path list + biến thể tag-based |

## Hard rules (đừng vi phạm)

- **Tự detect mode (Bước D), KHÔNG bắt user chọn.** User chỉ gõ "dùng skill kb-upgrade" /
  "tôi cần upgrade KB" → skill tự phân MIGRATE (chưa lineage/chưa pin) hay UPGRADE (đã pin +
  chung gốc `main`), tự kiểm `origin/main`, tự xử.
- **Nguồn ENGINE = `main`** của repo KB-template (merge-based). UPGRADE = `git merge origin/main`;
  MIGRATE = clone `main` mới rồi bê DATA cũ sang. Tag-based tuần tự chỉ là **biến thể phụ** (phụ lục) khi base đánh tag.
- **Ranh giới khi resolve:** ENGINE → lấy `main`; DATA → giữ team; MIXED → merge tay (giữ nội
  dung team + áp khung mới). Conflict không quyết được → để marker, nêu rõ, KHÔNG nuốt im.
- **Gác cổng cuối = `/kb-audit` VERDICT TỔNG (Definition of Done):** Panel A không Critical FAIL
  **VÀ** Pass G hết gap-bắt-buộc (mọi feature manifest có doc + 00-14 code-derivable đã điền +
  service doc đạt benchmark). UPGRADE thêm: không check nào tụt so với before. `TODO (cần BA)`
  KHÔNG chặn READY. Chưa READY → vá tiếp (kb-generate SYNC) hoặc báo user, KHÔNG bump mù.
- **Tự vá DATA = tái dùng kb-generate SYNC + kb-audit**, KHÔNG nhồi logic scan/sinh-doc
  mới vào skill này. Tái dùng docs cũ, sửa ít cho đạt chuẩn — KHÔNG gen lại từ đầu.
- **Opus hành động như kỹ sư thật:** chạy mọi lệnh shell/git, gọi skill khác, dựng/dọn sandbox.
  **Đúng MỘT cổng người-approve** (duyệt plan ở U1/M1). Ngoài đó tự chạy.
- **Luôn có điểm rollback trước khi apply** (`backup-pre-*` branch / clone riêng). Audit-after
  không đạt mà không vá được → rollback sạch, báo user. KHÔNG để trạng thái nửa vời.
- **SAFETY CONTRACT (mục ⛔ đầu file) là BẮT BUỘC cho mọi lệnh phá huỷ.** Mỗi `git reset --hard`
  / `git clean -fd` phải có (Lớp 2) backup-tag annotated `backup-pre-upgrade-*` + stash + recovery
  instructions TRƯỚC, và (Lớp 3) STOP-CONFIRM precondition-check ngay trước lệnh. `/kb-upgrade
  --dry-run` (Lớp 1) chỉ IN các thao tác phá huỷ, KHÔNG thực thi. KHÔNG gỡ các guard này —
  `tests/test_kb_upgrade_safety.py` sẽ đỏ.
- **`engine_version` CHỈ bump khi audit-after đạt VERDICT TỔNG.** `history` append-only
  (`action: migrate|upgrade`, kèm `audit_verdict` thật).
- **KHÔNG commit/push trừ khi user yêu cầu.** Commit thì kèm evidence-dir. Mỗi thay đổi → 1 dòng
  `CHANGELOG.md [Unreleased]`. Skill dừng ở commit local; user tự push + mở PR (Hard Rule: không auto-merge).

> **Phân biệt với skill khác:** đây là việc **engine ↔ upstream** (đọc/bump `kb-version.yml`).
> Sinh/đồng bộ docs từ codebase team là việc của `/kb-generate` (đọc/ghi `kb-sync-state.yml`).
> Ba trục chạy độc lập (xem bảng đầu file) — đừng nhầm `kb-version.yml` với `kb-sync-state.yml`
> hay `manifest.yml#version`.
