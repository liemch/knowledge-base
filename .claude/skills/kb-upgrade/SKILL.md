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

> **Trước hết:** chỉ cần lấy cải tiến mới của base (KB có `origin` riêng, hoặc có `_meta/config/kb-base.yml`)
> → dùng [`/kb-update`](../kb-update/SKILL.md). `origin/main` bên dưới phải là repo KB-template, không phải repo của team.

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
rollback từng bậc). Chi tiết đầy đủ ở [`tag-based.md`](./tag-based.md). Mặc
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

## MODE MIGRATE — KB cũ (nhận qua ZIP, không lineage) → bản clone `main` mới

Chỉ khi Bước D chọn MIGRATE: đọc [`migrate.md`](./migrate.md) rồi làm Bước M0 → M4.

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
