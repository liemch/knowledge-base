---
name: kb-synthesize
description: >
  Biến output của `kb-scan` (diff persist ở `_meta/snapshots/latest-diff.json`) thành
  tài liệu thật: gom endpoint/permission theo resource-group và đề xuất manifest
  feature (DỪNG HỎI user duyệt trước khi ghi), sinh `docs/features/<slug>.md` từ code
  (fan-out writer ≤4), điền taxonomy `00-14` mức code-suy-được (fan-out writer ≤4), rồi
  điền phần *human* của mỗi `services/<id>.md` (§1/§2/§3/§9/§10 — hỏi user, không bịa)
  và draft stub `diagrams/<module>.md`. Dùng khi user nói: "tổng hợp knowledge",
  "/kb-synthesize", "duyệt feature từ scan", "sinh docs/features", "điền taxonomy 00-14",
  "review manifest feature", "điền phần human service doc", "draft diagram" — thường chạy
  NGAY SAU `kb-scan` (đọc `_meta/snapshots/latest-diff.json` do skill đó persist), có
  thể chạy standalone ở session khác miễn file diff còn tồn tại, HOẶC được dispatch từ
  agent `kb-generate` (Segment B của MODE INIT). KHÔNG dùng cho: chạy pipeline scan
  (dùng `kb-scan`), sinh agent-context/dev-skills (dùng `kb-wire-agent-context`), audit
  cuối cùng (dùng `/kb-audit`).
metadata:
  short-description: Duyệt manifest feature từ diff + sinh docs/features + điền taxonomy 00-14 + human parts + diagram stubs
---

# kb-synthesize — Review feature · Sinh docs/features · Điền taxonomy 00-14

> **Read/write scope:** skill này **chỉ GHI trong `knowledge-base/`** (`_meta/manifest.yml`,
> `docs/features/*.md`, `NN-*.md` taxonomy, `CHANGELOG.md`). TUYỆT ĐỐI không sửa source
> code của repo nào. KHÔNG commit/push trừ khi user yêu cầu.

## Input — đọc từ đâu

Đọc diff từ `_meta/snapshots/latest-diff.json` (do `kb-scan` persist ở Bước 3.4) —
**không giả định chung context/stdout** như thiết kế gốc, vì 2 skill này phải độc lập
được với nhau (có thể chạy ở session khác, sau khi `kb-scan` đã xong từ trước):

```bash
test -f _meta/snapshots/latest-diff.json || {
  echo "THIẾU _meta/snapshots/latest-diff.json — chạy skill kb-scan trước (Bước 3.4 persist file này)."
  exit 1
}
```

Nếu file không tồn tại: DỪNG, báo user chạy `kb-scan` trước. Không tự chạy lại pipeline
scan ở đây (đó là việc của `kb-scan`, không phải của skill này).

## Nguyên tắc song song hoá (áp dụng cho cả 2 bước ghi-file dưới đây)

**Song song hóa an toàn:** phần CHẬM là *đọc/mine code* và *viết doc*. Song song hóa
được CẢ đọc LẪN ghi — miễn giữ đúng **bất biến sở-hữu-file: hai tiến trình KHÔNG bao
giờ cùng ghi một file.** Cụ thể:

- **GHI file ĐỘC LẬP → fan-out writer-subagent (≤4, loại có quyền Write):** mỗi writer SỞ HỮU
  **đúng MỘT** file output không-dùng-chung và chỉ ghi file đó — một `docs/features/<slug>.md`
  (Bước 2 dưới), hoặc một file taxonomy `NN-*.md` (Bước 3 dưới). Writer tự mine + tự viết +
  tự thêm anchor TRONG-FILE của nó (vd `<!-- BEGIN: feature-<slug> -->`). Hai writer KHÔNG
  bao giờ trỏ cùng một path; prompt mỗi writer phải chốt rõ ranh giới file đó.
- **GHI file DÙNG CHUNG → chỉ MAIN, TUẦN TỰ:** `_meta/manifest.yml`, `CHANGELOG.md`, và
  anchor `scan-*` (do `gen-knowledge.py` ghi, KHÔNG đụng lại ở đây) là tài nguyên chung
  → **chỉ main** đụng, lần lượt; writer-subagent TUYỆT ĐỐI không chạm. Sau khi các writer
  xong, main mới wire phần dùng chung (trỏ `knowledge_anchors` của manifest vào doc, 1 dòng
  CHANGELOG).
- Mẫu chuẩn lặp ở Bước 2/3: **fan-out (mine và/hoặc viết file-độc-lập, ≤4) → main serialize
  phần file-dùng-chung**.

---

## Bước 1 — Review & duyệt manifest feature (DỪNG HỎI user)

Từ `_meta/snapshots/latest-diff.json` (persist bởi `kb-scan`): gom endpoint/permission theo
**resource-group** (service + segment tài nguyên), đề xuất feature (id, bounded_context,
owner_service, endpoints khớp byte-chính-xác chuỗi `"METHOD path"`, permissions).

- **Một endpoint hoặc hai:** đề xuất 1 manifest feature entry cho user (đừng blindly append).
- **Một chục endpoint từ cùng controller:** đề xuất 1 feature dùng resource của controller làm id.
- **Tất cả permission của 1 service:** gom theo resource (`Orders.Order.*` → 1 feature `orders.crud`).

**Hỏi user duyệt** cách gom (1 feature/resource? gom nhỏ? feature nào bỏ?). Skill này chạy
inline trong session gọi nó (không phải agent bị chặn `AskUserQuestion`) — nên việc hỏi vẫn
làm bình thường: skill tự dừng và hỏi trong report của nó, không cần tool đặc biệt nào khác.
Hành vi "dừng hỏi" này giữ nguyên y hệt bản gốc.

Sau khi user duyệt → cập nhật manifest bằng
`./_meta/scripts/manifest-patch.py append --section features --json '{...}'`
(1 lệnh/feature, KHÔNG `Read` cả `manifest.yml` rồi `Edit` — nhất là khi duyệt
một loạt N feature cùng lúc lúc onboard, chi phí nạp cả file chỉ để thêm N
entry là đúng thứ luồng này cần tránh), chạy `validate-manifest.sh` tới
`exit 0`, mỗi thay đổi 1 dòng CHANGELOG.

> Drift mục tiêu sau khi duyệt: `0 undocumented / 0 stale`, matches cao → check
> Critical `manifest-code-drift` = 10 (không FAIL/UNVERIFIED).

**Nếu chạy trong orchestrator `kb-generate`:** chốt checkpoint phase `manifest-review`
trong `_meta/state/kb-sync-state.yml`.

---

## Bước 2 — Sinh `docs/features/` từ code (code→doc reverse)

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
   trỏ `knowledge_anchors` của feature trong `_meta/manifest.yml` vào doc. `manifest-patch.py update`
   là merge NÔNG theo field — nếu payload chỉ gửi anchor mới, nó GHI ĐÈ (xoá mất) anchor cũ của
   feature đó chứ không cộng dồn. Vì vậy: đọc `knowledge_anchors` HIỆN CÓ trước bằng
   `yq eval '.features[] | select(.id=="<id>") | .knowledge_anchors' _meta/manifest.yml`
   (không `Read` cả file, chỉ trích đúng field này), rồi gửi payload là TOÀN BỘ mảng (anchor cũ +
   anchor mới):
   `./_meta/scripts/manifest-patch.py update --section features --id <id> --json '{"knowledge_anchors":[<anchor cũ...>,{"file":"docs/features/<slug>.md","anchor":"feature-<slug>"}]}'`
   (1 lệnh/feature — không `Read` cả manifest cho từng feature trong batch) + ghi 1 dòng
   `CHANGELOG.md`. Đụng `manifest.yml`/`CHANGELOG.md`/anchor `scan-*` **chỉ main làm, lần lượt**
   (bất biến "Song song hóa an toàn" ở đầu skill). Cuối đợt chạy `validate-manifest.sh` tới `exit 0`.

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
- Pilot 3 stack trước (1 .NET + 1 Angular + 1 Flutter) = batch đầu (3 writer song song), verify đạt chuẩn
  (Panel B của `/kb-audit`), **báo user xin go-ahead** rồi mở rộng theo batch — KHÔNG cố sinh tất cả 1 lần.

**Nếu chạy trong orchestrator `kb-generate`:** chốt checkpoint phase `docs-features`.

---

## Bước 3 — Điền taxonomy 00-14 mức CODE-suy-được (đừng bỏ trống)

> **Vì sao bước này (đừng bỏ qua):** onboard chỉ sinh `services/` + `docs/features/` rồi dừng
> sẽ để 00-14 (architecture, tech-stack, conventions…) NGUYÊN placeholder `{{...}}` — KB "có
> feature nhưng rỗng kiến thức nền". Đây là gap phổ biến nhất. Điền những gì code nói được NGAY.

**Fan-out writer SONG SONG (≤4, loại có quyền Write) — mỗi writer SỞ HỮU đúng MỘT file `NN-*.md`:**
mỗi 00-14 là một file ĐỘC LẬP nên chia theo FILE, không phải theo "nhóm" chồng lấn — vd 1 writer lo
`02-tech-stack.md` (mine `.csproj`/`package.json`/`pubspec.yaml` mỗi repo → viết), 1 writer lo
`01-architecture.md` (service map + inter-service contract từ `scan-config.yml` + manifest), 1 writer
lo `03-conventions.md` (layering/route-prefix/naming), 1 writer lo `12-api-catalog.md` (tổng hợp từ
anchor `scan-endpoints-*` đã sinh ở `kb-scan`). Mỗi writer tự mine (`path:line`) + tự viết đúng file của nó +
giữ frontmatter OKF-style; **không chạm file 00-14 khác, không chạm manifest/CHANGELOG**. Main chỉ
ghi 1 dòng CHANGELOG sau cùng (file dùng chung).

> **⚠️ Anchor discipline cho file có `scan-*` (đặc biệt `12-api-catalog.md`):** file này chứa khối
> auto-managed `<!-- BEGIN: scan-catalog-* -->` + `scan-endpoints-*` do `gen-knowledge.py` sinh ở
> `kb-scan` (Bước 3.3) — writer sở hữu `12-api-catalog.md` **chỉ viết phần free-form quanh chúng** (tổng hợp /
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
> completeness không còn báo "rỗng", phần nghiệp vụ điền dần khi có BA. Audit `/kb-audit` sau
> đó sẽ liệt kê chính xác file nào còn thiếu gì.

**Nếu chạy trong orchestrator `kb-generate`:** chốt checkpoint phase `taxonomy-fill`.

---

## Bước 4 — Fill in the *human* parts of each service doc + Draft diagrams

Each `services/<id>.md` has free-form sections that the scan can't populate. Walk the user through them, one service at a time:

| Section | What to ask |
|---------|-------------|
| §1 Quick facts | runtime version, DB schema, ports, owning bounded contexts |
| §2 Responsibilities | one sentence on what this service is for |
| §3 Project layout | tree of `src/` or equivalent (read directly from disk) |
| §4 Domain model | one row per aggregate — read entity files for names |
| §9 External clients | infer from scan's `notes` plus search for HTTP-client constructions |
| §10 Pitfalls | ASK the user — pitfalls are tribal knowledge, never present in code |

Don't fabricate pitfalls. If the user doesn't know any, leave `§10` as `_(none known yet)_`.

**Draft diagrams:** for each significant flow you can infer (e.g. a `POST` endpoint that
triggers a worker), generate a `diagrams/<module>.md` stub from `diagrams/_template.md`.
Fill in the actors and transport from the scan; ask the user to confirm the scenario name + slug.

**Nếu chạy trong orchestrator `kb-generate`:** chốt checkpoint phase `human-parts`.

---

## Hoàn tất & bàn giao

Báo cáo cuối cùng cho user/agent gọi phải nêu rõ:

1. **Manifest feature đã duyệt** (danh sách id + resource-group + endpoints), `_meta/manifest.yml#features`
   không còn rỗng.
2. **`docs/features/*.md`** đã sinh (danh sách slug) — file nào còn `TODO (cần Core/BA)`.
3. **Taxonomy `00-14`** đã điền mức code-derivable — file nào vẫn chờ BA quyết.
4. **Service doc human parts** (§1/§2/§3/§9/§10) đã điền tới đâu, và **diagram stub** nào đã tạo.

Append 1 dòng `CHANGELOG.md [Unreleased]` cho mỗi phần đã đụng (feature duyệt, docs/features
sinh, taxonomy điền, human parts + diagram — có thể gộp thành các dòng riêng nếu chạy tách rời).

Next: chạy skill `kb-wire-agent-context` để sinh `.claude/`+`CLAUDE.md` cho workspace root/mỗi
repo + dev-skills theo stack, rồi `/kb-audit` để chấm điểm.

---

## Hard rules

- **KHÔNG tự append manifest feature** — Bước 1 phải hỏi user duyệt trước khi ghi.
- **KHÔNG bịa business intent/rule** — thiếu thì `> TODO (cần Core/BA)`.
- **KHÔNG bịa pitfalls (§10)** — pitfalls là tribal knowledge, không nằm trong code. Hỏi
  user; nếu chưa biết, để `_(none known yet)_`.
- **Fan-out an toàn bằng sở-hữu-file:** writer-subagent chỉ ghi đúng MỘT file độc lập của nó
  (1 feature doc / 1 taxonomy `NN-*.md`); file dùng chung (`manifest.yml`, `CHANGELOG.md`,
  anchor `scan-*`) chỉ MAIN ghi, tuần tự. Hai tiến trình KHÔNG bao giờ cùng ghi một file;
  cap ≤4 bản/đợt (đọc lẫn ghi).
- **Anchor `scan-*` là read-only ở skill này** — do `gen-knowledge.py` (chạy trong `kb-scan`) sở
  hữu; chỉ viết phần free-form quanh nó.
- KHÔNG đụng source code của repo nào. KHÔNG commit/push trừ khi user yêu cầu.
- Nếu `_meta/snapshots/latest-diff.json` không tồn tại → DỪNG, báo user chạy `kb-scan` trước;
  không tự ý chạy lại pipeline scan ở đây.
