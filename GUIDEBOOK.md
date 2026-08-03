# GUIDEBOOK — Hướng dẫn toàn diện Knowledge-Base (KB) repo

> **Tài liệu tham chiếu toàn cảnh** về repo KB: cấu trúc, lifecycle, skill/agent, rule, cách dùng từng phần kèm ví dụ.
> Dành cho session/team mới muốn hiểu bức tranh tổng mà không phải mò từng file.
>
> **Hai entrypoint chính:**
> - [`CLAUDE.md`](./CLAUDE.md) — operating manual cho **agent** (routing table, hard rules, skill list). Đọc trước khi làm bất kỳ task nào.
> - [`README.md`](./README.md) — onboarding cho **người** (quick start, scaffold, placeholder convention).
>
> **Quan hệ với các tài liệu khác:**
> - **GUIDEBOOK.md (file này)** — bức tranh tổng + lifecycle + ví dụ, nối tất cả lại.
> - `AGENTS.md` — context card 1 màn hình cho coding agent + role/ownership + Lead PR Review.
> - `AUTOMATION.md` — chi tiết các flow (anchor, manifest, CHANGELOG, workdocs lifecycle).
>
> **2 entrypoint cho team (mở Claude trong KB, gõ skill — hoặc mô tả tự nhiên để skill auto-trigger):**
> - `/kb-generate` — team **chưa có KB**: AI tự gen KB lần đầu từ code (MODE INIT).
> - `/kb-upgrade` — team **đã có KB** (bản cũ/ZIP hoặc đã clone main): AI tự
>   detect MIGRATE hay UPGRADE rồi đưa KB lên bản mới nhất, giữ trọn tri thức team.

---

## 1. KB này là gì — và KHÔNG là gì

KB này là **bản tóm tắt có cấu trúc, máy-đọc-được, về cách một hệ thống phần mềm vận hành** —
KHÔNG phải bản thân mã nguồn. Mã nguồn sống ở repo code (cạnh KB này). **Code là source of
truth**; KB là lớp tài liệu curated bên trên, được sinh/đồng bộ từ code và bổ sung tri thức
nghiệp vụ (REQ/BR/ADR) mà code không tự nói ra.

**Vì sao tồn tại:** để agent (và người) trả lời nhanh "X hoạt động thế nào / ai sở hữu Y /
thêm feature Z ở đâu" mà không phải đọc lại toàn bộ source mỗi lần — và để tri thức nghiệp vụ
(tại sao làm thế này, REQ nào, business rule nào) không bị mất khi người rời dự án.

**KB này là một SCAFFOLD DÙNG CHUNG:** nhiều team clone về, wire vào codebase của mình, đi
nhánh riêng, điền tri thức dự án vào. Upstream (repo gốc) thỉnh thoảng nâng cấp **engine**
(scripts/skills/rubric) → team kéo bản nâng về qua `/kb-upgrade` mà không mất tri thức của mình.
Đây là lý do có sự phân biệt **ENGINE vs DATA** (mục 7).

---

## 2. Cấu trúc repo — mỗi thư mục là gì, vì sao có

### 2.1. Taxonomy 00–14 (tri thức ổn định, ở root)

13 file `.md` + 2 thư mục, đánh số để agent route nhanh "câu hỏi → file" (xem bảng routing
trong `CLAUDE.md §2`):

| Path | Chứa | Trả lời câu hỏi |
|------|------|-----------------|
| `00-glossary.md` | Thuật ngữ, viết tắt, framework, domain term theo bounded-context | "X nghĩa là gì?" |
| `01-architecture.md` | Sơ đồ hệ thống, service map, data flow, bounded context, contract liên service | "Hệ thống wiring ra sao?" |
| `02-tech-stack.md` | Runtime/ngôn ngữ, framework BE/FE, datastore, messaging, infra | "Dùng version/lib gì?" |
| `03-conventions.md` | Layering, naming, HTTP route prefix, schema/migration, error, logging, test | "Convention cho … là gì?" |
| `04-business-domain.md` | Bản đồ bounded-context, mục đích từng BC, business rule liên context, enum/status | "X nghĩa gì trong domain?" |
| `05-flows.md` | Index + step-by-step các luồng E2E (pairs với `diagrams/`) | "Luồng X chạy thế nào?" |
| `06-integrations.md` | Chi tiết tích hợp hệ thống ngoài (outbound, webhook, email) | "Mình nói chuyện với hệ X sao?" |
| `07-security-permissions.md` | Threat model, auth, token, secret, phân loại data, cây permission | "Ai được làm X? Secret ở đâu?" |
| `08-deployment-cicd.md` | Môi trường, boot local, build artifact, deploy/rollback | "Deploy / rollback sao?" |
| `09-requirements/` | (thư mục) REQ backlog + business rules + traceability matrix | "PM/BA đang yêu cầu gì?" |
| `10-adr/` | (thư mục) Architecture Decision Records (MADR) | "Vì sao chọn X thay vì Y?" |
| `11-observability.md` | SLO/SLI, log, metric, trace, dashboard, alert | "SLO / alert / dashboard nào?" |
| `12-api-catalog.md` | HTTP endpoint, gRPC method, async event, versioning | "Endpoint/RPC/event nào tồn tại?" |
| `13-data-dictionary.md` | Inventory entity, cấm cross-service join, PII inventory, migration rule | "Bảng/cột nào? Có PII không?" |
| `14-events.md` | Convention event async, catalog, DLQ, anti-pattern | "Event/topic nào được publish?" |

### 2.2. Thư mục chức năng

| Path | Là gì |
|------|-------|
| `services/<id>.md` | **Deep-dive từng service** (deployable unit). Phần `scan-*` anchor do scanner sinh; phần văn xuôi (§1/§2/§10) do người viết. |
| `docs/features/*.md` | Feature doc E2E (sinh từ code hoặc từ REQ). `docs/benchmark.md` = rubric 10 tiêu chí chấm 1 doc; `docs/completeness-checklist.md` = checklist Pass G (KB-wide completeness). |
| `diagrams/*.md` | Sơ đồ Mermaid sequence/state/flow (mỗi scenario 1 anchor để manifest trỏ tới). |
| `playbooks/*.md` | How-to: `add-feature.md`, `add-migration.md`, `add-rpc-method.md`. |
| `runbooks/RB-*.md` | Ứng phó sự cố (page-able): trigger → first moves → diagnose → mitigate → resolve. |
| `workdocs/<date>-<ticket>-<slug>/` | Scratchpad per-task (5 file: plan/todos/log/test-guide/handoff). Ephemeral, giữ 2-4 tuần. |
| `_templates/` | Template fill-in-the-blank cho service/feature/ADR/runbook/workdocs… + `repo-skills/` = nguồn duy nhất các flow per-repo dev skill (`add-feature`/`update-feature`/`implement-req`/`verify`) mà Bước 5.9 wrap vào từng repo. |
| `agents/*.md` | Walkthrough của các subagent (đặc tả markdown) + `scan-and-update.sh`. Xem mục 5. |
| `kb_tools/` | **Python package** (scanner engine): tree-sitter AST cho C#/.NET + regex fallback các stack khác, Typer CLI (`kb-scan`/`kb-diff-manifest`/`kb-benchmark`). `_meta/scripts/scan-code.py` giờ là shim mỏng gọi vào đây. Xem mục 9. |
| `pyproject.toml` | Đóng gói `kb_tools` (package `kb-tools` v0.1.0) + config dùng chung `[tool.pytest]`/`[tool.ruff]`/`[tool.mypy]`. Dep tree-sitter pin theo cặp ABI tương thích. |
| `tests/` | Test suite deterministic (pytest): golden fixtures, AST-vs-regex parity, upgrade-safety, cross-file-sync, benchmark units. Là cái bảo vệ tính "deterministic" của Panel A. Xem mục 9.1. |
| `_meta/` | Lớp máy-đọc: manifest, schema, scan-config, expectations, version pin, scripts. Xem mục 2.3. |
| `_sync/` | Engine sync với kênh PM/BA — mỗi kênh một folder, mỗi chiều một subfolder: `drive/{outbound,inbound}` (transport: Google Drive MCP). Xem mục 6. |
| `.claude/` | Config Claude Code: `settings.json`, `hooks/`, `agents/` (symlink), `skills/` (catalog ở `.claude/skills/README.md`). |
| `.gitlab-ci.yml` | **CI gate thật** (GitLab): lint (ruff+mypy) → test (pytest) → audit deterministic trên MR vào `dev`/`main`. Xem mục 9.1. |

### 2.3. `_meta/` — lớp máy-đọc (trái tim của KB)

| File | Vai trò |
|------|---------|
| `manifest.yml` | **Index máy-đọc của cả KB**: services, bounded_contexts, features, adrs, runbooks… Map feature → owning service → file tri thức. Bắt đầu mọi câu hỏi đa-file ở đây. |
| `manifest.schema.json` | JSON Schema (draft 2020-12) định nghĩa cấu trúc manifest. |
| `scan-config.yml` | Config scanner: `code_root`, danh sách `services[]` (id/path/language). Wire KB vào codebase thật. |
| `scan-config.example.yml` | Mẫu copy-and-edit (có ví dụ .NET/Go/Angular/Flutter/React). |
| `kb-expectations.yml` | **Chuẩn chấm điểm** (9 check + trọng số + verdict rule) cho `/kb-audit`. Mang `suite_version` = nguồn engine-version chính thức. |
| `kb-version.yml` | **Pin ENGINE version + lịch sử upgrade.** `/kb-upgrade` đọc & bump. Xem mục 8. |
| `kb-version.example.yml` | Mẫu cho file pin version. |
| `kb-sync-state.yml` (live, do skill tạo) | Checkpoint CODE↔KB (đã scan tới commit nào, phase nào). `/kb-generate` ghi, `kb-sync-status.py` đọc. |
| `kb-sync-state.example.yml` | Mẫu cho checkpoint. |
| `scripts/` | Engine pipeline DÙNG CHUNG (xem mục 9). |
| `stack-profiles/` | Thư viện stack profile (`dotnet`/`react`/`angular`/`flutter`/`python`/`go` + `_generic`) cho Bước 5.9: mỗi `language` trong `scan-config.yml` map sang 1 profile; `gen-repo-skills.py` tự điền block `repo-specifics` từ repo thật (`.sln`+TargetFramework, `package.json`, `go.mod`, `pubspec.yaml`, pyproject…). Thêm stack mới = thêm 1 file ở đây. |
| `snapshots/` | Output scan + audit (gitignore `*.json`). |

---

## 3. Cơ chế ANCHOR — vì sao quan trọng

`services/<id>.md` và `12-api-catalog.md` chứa các vùng **đánh dấu bằng marker**:

```markdown
<!-- BEGIN: scan-endpoints-ticket -->
| Method | Path | Controller | Permission | Notes |
| ... bảng do scanner sinh ... |
<!-- END: scan-endpoints-ticket -->
```

- Vùng **giữa** BEGIN/END do `gen-knowledge.py` **sở hữu** — chạy scan lại sẽ ghi đè. **KHÔNG sửa tay.**
- Vùng văn xuôi ngoài anchor (§1 mô tả, §2 trách nhiệm, §10 ghi chú) **của người** — scanner không đụng.

4 anchor chuẩn (do `add-anchors.py` chèn, `gen-knowledge.py` điền): `scan-endpoints-<id>`,
`scan-grpc-<id>`, `scan-workers-<id>`, `scan-permissions-<id>`. Frontend/mobile có thêm
`scan-routes-<id>` / `scan-state-<id>` (chỉ mọc khi scan ra route/state).

**Vì sao:** anchor tạo vùng máy-sở-hữu nằm xen kẽ văn xuôi người-viết → scanner regenerate
fact-từ-code (endpoint, gRPC, worker, permission) mỗi lần chạy mà KHÔNG đè mất phần người viết.
`validate-manifest.sh` cross-check anchor mà manifest trỏ tới có thật tồn tại.

> **Thêm anchor mới?** Đừng gõ tay marker `<!-- BEGIN/END -->` — chạy `add-anchors.py` để nó
> chèn đúng cặp + đúng vị trí. Gõ tay dễ lệch ID / thiếu END → scanner không nhận hoặc validate fail.

---

## 4. SKILLS — gọi bằng `/<tên>`, kèm ví dụ

Skill = folder `.claude/skills/<tên>/SKILL.md` (tên folder = lệnh). Nhóm theo chức năng.

> **Danh sách skill canonical (1 nguồn): [`CLAUDE.md §5`](./CLAUDE.md#5-subagents--skills-this-repo) + [`.claude/skills/README.md`](./.claude/skills/README.md).**
> Mục này dạy *cách dùng + ví dụ* theo nhóm chức năng, KHÔNG phải sổ đăng ký — thêm/bớt skill thì sửa
> 2 nguồn canonical kia trước (Hard Rule §6: skill đăng ký đủ ở cả 2 nơi), rồi mới bổ sung ví dụ ở đây.

### Nhóm A — Sinh & đồng bộ KB

**`/kb-generate`** — orchestrate E2E sinh/cập nhật/đồng bộ toàn bộ KB từ codebase.
Luôn bắt đầu **Bước S — STATUS** (`kb-sync-status.py`) rồi rẽ 3 mode:
- **INIT** (onboard lần đầu): explore repos → wire `scan-config.yml` → pipeline scan 5 mắt xích →
  review feature → sinh `docs/features/` → seed agent-context curated (Bước 5.8) + per-repo
  stack-tuned dev skills (Bước 5.9, `gen-repo-skills.py`) → `/kb-audit` → pin `engine_version`.
- **RESUME** (làm dở, mất điện/đổi session): nhảy thẳng phase chưa xong.
- **SYNC** (code đổi sau lần scan): `CODE_AHEAD` → re-scan + sync docs + refresh kit dev của repo
  đổi (`gen-repo-skills.py --service <id>`); `DOCS_AHEAD` → cảnh báo doc nói về code không còn tồn
  tại, hỏi user (không tự xoá). Bước 6 audit chạy `--drift` để bắt kit lệch code.
> Ví dụ: `/kb-generate` (lần đầu, KB còn seed) → tự chạy INIT, hỏi codebase ở đâu, wire,
> scan, audit, để lại verdict + checkpoint. Lần sau gõ lại → tự biết RESUME hay SYNC.
> Chỉ GHI trong KB + agent-context/`.claude/` kit per-repo (Bước 5.8/5.9); KHÔNG sửa source code.

### Nhóm B — Audit / chấm điểm

**`/kb-audit`** — benchmark & audit TOÀN BỘ KB (read-only).
- **Panel A** (cấu trúc, deterministic) qua `kb-benchmark.py`: 9 check, verdict
  `FAIL / UNVERIFIED / INDICATIVE_ONLY / PASS`.
- **Panel B** (nội dung, opt-in) qua agent `kb-benchmark-judge`: chấm 10/10 từng doc + đo %
  luồng thêm-feature; mọi điểm kèm citation `file:line`. **2 panel KHÔNG trộn điểm.**
> Ví dụ: `/kb-audit` → "VERDICT: PASS, Panel A 8.3/10" + bảng từng check. Dùng trước khi báo cáo
> độ hoàn thiện KB, hoặc làm gác cổng trong `/kb-upgrade`.

### Nhóm C — Dev implement (2 skill DUY NHẤT được sửa source code)

**`/kb-feature-task`** — nhận task/feature/bug mô-tả-tự-nhiên (KHÔNG cần REQ-id), chạy 5 Phase:
workdocs → explore (`kb-explore`) → **implement (sửa source)** → sync docs/manifest/CHANGELOG →
PR gate (`/kb-review`).
> Ví dụ: `add API: tạo endpoint xoá comment khỏi ticket` → tự tạo workdoc, explore code, implement,
> đồng bộ doc, chạy gate.

**`/kb-implement-from-req`** — implement từ file REQ đã duyệt (`09-requirements/backlog/REQ-NNNN`):
gate `status: approved`, đọc AC + business rule, implement code + test (mỗi AC ≥1 test), lật REQ
`status: done`, cập nhật traceability matrix.
> Ví dụ: `/kb-implement-from-req REQ-0042`. Phân biệt: REQ-driven (vs `kb-feature-task` task tự nhiên).

**`/kb-which-service`** (routing phụ trợ) — phân giải feature/entity/endpoint → owning service +
bounded context từ manifest. Trả ≤10 dòng. Ambiguous → hỏi, không tự đoán.

### Nhóm D — Gate trước commit

**`/kb-review`** — gate read-only trên diff TRƯỚC `/kb-commit`. 11 check (1–6 mechanical:
anchor không bị sửa tay, CHANGELOG updated, no secret, no placeholder, manifest reviewed,
validator pass; 7–11 semantic PR Sync Gate: REQ done có test, feature mới mang `requirement_ids`,
behavior đổi có changelog row, stable doc 00-14 cập nhật khi API/DB đổi, REQ↔doc drift). **Step 2c**
chạy `check-cross-file-sync.py` kiểm bất biến cross-file. Báo READY / NOT READY, không tự sửa.

**`/kb-commit`** — tạo git commit theo Conventional Commits, quét blocker (secret, debug, PII),
trình message rồi mới commit. Không `git add -A`, không push.

### Nhóm E — Nâng cấp engine

**`/kb-upgrade`** — nâng ENGINE của KB-template (scripts+skills+rubric) theo tag SemVer, **tuần tự
từng bậc**, audit 2 lớp gác cổng before/after + tự rollback. Xem mục 8.

### Nhóm F — Sync với PM/BA qua Drive

**`/kb-push-to-drive`** (outbound: KB → Drive `knowledge-from-code/`, cho PM/BA đọc).
**`/kb-pull-from-drive`** (inbound: Drive `requirements-from-ba/` → `09-requirements/`, tạo PR draft).
> Một cặp ngược chiều. Cả hai một chiều, không auto-merge.

---

## 5. AGENTS — `agents/*.md` (subagent chuyên biệt)

**Orchestrator (context cô lập, `tools:` +`Skill`/`Agent(scoped)` — điều phối nhiều bước/skill con):**

| Agent | Vai trò | Quyền |
|-------|---------|-------|
| `kb-generate` | Orchestrator "Generate Knowledge" — MODE INIT/RESUME/SYNC; tự chạy Bước 0-3 (scan) + agent-context/dev-skills (wire) NỘI BỘ (không dispatch agent con riêng nữa — hỗ trợ `MODE: SCAN-ONLY`/`MODE: WIRE-ONLY` cho 2 skill stub cùng tên), rồi `Skill(kb-synthesize)` → `Agent(kb-audit)`. Dispatch bởi skill stub `kb-generate`. | Ghi (chỉ trong KB) |
| `kb-upgrade` | Orchestrator "Upgrade KB" — tự detect MIGRATE/UPGRADE, SAFETY CONTRACT 3 lớp (dry-run/backup-tag/STOP-CONFIRM) + resolve ENGINE/DATA/MIXED + audit gate qua `Agent(kb-generate)`/`Agent(kb-audit)`. Dispatch bởi skill stub `kb-upgrade`. | Ghi (chỉ trong KB) |
| `kb-feature-task` | Orchestrator "Feature Task" dev-flow — workdocs → explore (`Agent(kb-explore)`) → implement → sync docs → PR Sync Gate (`Agent(kb-review)`). Dispatch bởi skill stub `kb-feature-task`. | **Ghi source code repo** (1 trong 2 luồng DUY NHẤT được phép) |

**Wrapper (context cô lập, domain hoàn chỉnh — không dispatch nhiều bước con):**

| Agent | Vai trò | Quyền |
|-------|---------|-------|
| `kb-audit` | Benchmark & audit TOÀN KB — Panel A script + Panel B qua `Agent(kb-benchmark-judge)`, VERDICT `KB READY/NOT READY`. Dispatch bởi skill stub `kb-audit`, hoặc bởi `kb-generate`/`kb-upgrade` như bước con. | Read-only |
| `kb-review` | Gate Hard Rules + PR Sync Gate trên diff hiện tại (12 check). Dispatch bởi skill stub `kb-review`, hoặc bởi `kb-feature-task` Phase 5. | Read-only |
| `kb-drive` | Domain "Drive sync" — xử lý CẢ outbound (push KB→Drive) lẫn inbound (pull Drive→KB) qua `MODE: PUSH`/`MODE: PULL` đọc từ dòng đầu prompt. Dispatch bởi skill stub `kb-push-to-drive` (MODE PUSH) hoặc `kb-pull-from-drive` (MODE PULL). | Ghi (KB) + MCP Drive |

**Leaf (bị khoá cứng — không `Skill`/`Agent`, không dispatch được ai, không có `AskUserQuestion`):**

| Agent | Vai trò | Quyền |
|-------|---------|-------|
| `kb-explore` | Khám phá code qua grep/Glob/Read/git (không MCP) — symbol, call chain, impact + `kb-graph` topology accelerator tuỳ chọn. Có Freshness Gate gắn commit. | Read-only |
| `kb-init` | Khởi tạo KB MỚI: cá nhân hoá clone tại chỗ (chạy `init-knowledge.sh` in-place), rồi `/kb-generate`. | Ghi (trong KB root đã clone) |
| `kb-benchmark-judge` | Panel B của `/kb-audit`: chấm nội dung 10/10 + citation `file:line`. | Read-only |
| `kb-doctor` | Health-check doc↔code (stale, dead link, anchor lệch, placeholder, orphan) + content 10/10. | Read-only |
| `kb-navigator` | Hỏi-đáp cross-file có citation `file § heading`. | Read-only |
| `kb-adr-author` | Author ADR mới + đăng ký manifest. | Ghi (chỉ KB) |
| `kb-runbook-author` | Author runbook mới + wire alert⇄runbook. | Ghi (chỉ KB) |
| `kb-traceability-auditor` | Audit REQ→feature→code→test→matrix. | Chỉ ghi `traceability-matrix.md` sau confirm |

`agents/scan-and-update.sh` = bản script CI-friendly, độc lập với Agent, của pipeline scan — chạy
**7 bước thật** (`Step 1/7`…`Step 7/7`: scan-code → archive snapshot → add-anchors → gen-knowledge →
diff-manifest → validate-manifest → rebuild `kb-graph`), không chỉ 5 bước "mắt xích" canonical mà
`Agent(kb-generate)` chạy nội bộ; cờ `--dry-run` / `--service <id>`. `.gitlab-ci.yml` thực tế KHÔNG
gọi script này (job `kb:drift` gọi thẳng `scan-code.py`/`diff-manifest.py`). Chi tiết + so khớp với
luồng engine thật — xem `docs/engine/README.md` sơ đồ 11.

> Chi tiết cơ chế điều khiển Skill↔Agent↔Subagent (ai gọi được ai, `tools:` allow-list, giao thức
> `STATUS:`) — xem `docs/engine/README.md` sơ đồ 10.

---

## 6. Sync với PM/BA qua Google Drive (`_sync/drive/`)

Hai module một chiều, đối xứng:
- **Outbound** (`_sync/drive/outbound/`): KB → Drive `knowledge-from-code/`. Sync business rule/flow/permission,
  KHÔNG sync convention/tech-stack/CI. **Conflict: knowledge wins** (Drive bị đè).
- **Inbound** (`_sync/drive/inbound/`): Drive `requirements-from-ba/` → `09-requirements/`. Convert
  docx/xlsx → md, tạo **PR draft (không auto-merge)**. **Conflict: drive wins** nhưng REQ đã
  approved/linked → đẩy vào `.pending-conflicts/` cho người merge tay.

Cả hai tuân `CLAUDE.local.md § Drive MCP` scope guard: cấm `list_recent_files`, cấm `search_files`
thiếu `parentId`, tuyên bố trước mỗi tool call.

---

## 7. Ranh giới ENGINE vs DATA (nền tảng cho upgrade)

Vì KB là scaffold dùng chung được nâng cấp theo thời gian, mọi path được phân 3 nhóm
(chi tiết: `.claude/skills/kb-upgrade/reference.md`):

- **ENGINE** (upstream sở hữu, rủi ro thấp → upgrade apply thẳng): `_meta/scripts/*`, `*.schema.json`,
  `kb-expectations.yml`, `.claude/skills/*`, `agents/*`, `_templates/*`, `playbooks/*`,
  `scripts/init-knowledge.sh`, `_sync/drive/outbound/scripts/*`, `docs/engine/*` (doc engine-meta, vd `docs/engine/README.md` = System Overview trực quan).
- **DATA** (team sở hữu, phải sống sót upgrade): `manifest.yml`, `scan-config.yml`,
  `kb-sync-state.yml`, **`kb-version.yml`**, `services/<id>.md`, `docs/features/*`,
  `09-requirements/**`, `10-adr/ADR-*`, `runbooks/RB-*`, `diagrams/*`, `workdocs/**`.
- **MIXED** (vừa engine vừa team → merge thông minh): `00-14*.md`, `CLAUDE.md`/`AGENTS.md`,
  `README.md`, `GUIDEBOOK.md`, `AUTOMATION.md`, `_sync/drive/outbound/drive-sync.yml`.

> **Why:** kẻ ranh giới này thì pull engine mới = không mất tri thức team. Mượn mô hình từ
> Copier (3-way merge) + Cruft (skip-list = danh sách DATA) + compat-gate riêng bằng `/kb-audit`.

---

## 8. BA TRỤC VERSION — đừng lẫn (điểm dễ nhầm nhất)

| File | Trục | Ai đọc/ghi | Ý nghĩa |
|------|------|-----------|---------|
| `_meta/versions/kb-version.yml` | **engine_version** + `history[]` | `/kb-upgrade` | Team đang xài ENGINE version nào của KB-template (team ↔ upstream). |
| `_meta/state/kb-sync-state.yml` | checkpoint scan/sync docs | `/kb-generate` | Team gen/sync DOCS tới commit nào (team ↔ codebase của họ). |
| `_meta/manifest.yml#version` | version nội dung manifest | — | Version nội dung team. `/kb-upgrade` KHÔNG đụng. |

Ba trục chạy **độc lập**. `engine_version` lấy `suite_version` (`kb-expectations.yml`) làm nguồn
chính thức. SemVer: MAJOR = đổi schema/bỏ check · MINOR = thêm tính năng · PATCH = fix bug.

### Cơ chế `/kb-upgrade` — 2 MODE tự-detect (branch-based, merge từ `main`)

> **Mô hình phân phối:** base KB chuẩn ở **`main`** repo KB-template (chỉ ENGINE, không DATA).
> Team **clone `main` → đi nhánh `feat/<project>`** rồi gen DATA. Khi `main` có engine mới, team
> **`git merge origin/main`** về nhánh họ. User chỉ gõ **"dùng skill kb-upgrade" / "tôi cần
> upgrade KB"** — skill **tự chạy Bước D detect** rồi rẽ 1 trong 2 mode, người chỉ approve plan.

**Bước D — auto-detect:** kiểm `kb-version.yml` có chưa + có chung lineage git với `main` không
(`git merge-base HEAD origin/main`). Có pin + chung gốc → **UPGRADE**; chưa pin / không chung gốc
(KB nhận qua ZIP) → **MIGRATE**. *Guard quan trọng:* KB là git-repo có history mà `origin` chỉ
tạm không với tới được → **DỪNG hỏi**, KHÔNG tự migrate (migrate nhầm phá lineage team).

- **MODE UPGRADE** (đã clone main + đi nhánh): `git fetch origin main` → **audit-before** → `git
  merge origin/main` → resolve theo ranh giới (ENGINE lấy main · DATA giữ team · MIXED merge tay)
  → engine mới có thể nâng chuẩn nên **vá DATA** nếu tụt → **audit-after gác cổng** (`kb-upgrade-diff.py`
  so before↔after, không check nào được tụt) → bump `engine_version` + commit local.
- **MODE MIGRATE** (KB cũ ZIP, lần đầu): **clone `main` mới** (có lineage) → **purge seed của clone**
  → **bê DATA cũ sang** (manifest/services/docs-features/REQ… giữ nguyên) → **reset history** (1 entry
  `migrate`, không kế thừa init-PASS của clone) → **vòng lặp vá**: `/kb-audit` → vá bằng
  `/kb-generate` SYNC → audit lại, tới khi **READY**. Gác cổng = **audit-after tuyệt đối**
  (không so before, vì KB cũ chưa từng audit kiểu mới). Thiếu source code → KHÔNG bịa doc, ghi
  `status: incomplete` + PENDING. Sau migrate, lần sau là UPGRADE.
  - **2 sub-case của MIGRATE:** (a) **SAME-TEMPLATE** — KB nguồn là bản cũ template mình (có
    `_meta/manifest.yml` + taxonomy + anchor) → bê DATA theo path. (b) **FOREIGN** — KB nguồn
    cấu trúc KHÁC hẳn (không manifest/anchor/taxonomy; có `service-map.md`/`erd.md`/feature doc
    layout riêng, skill tên khác) → **salvage theo LOẠI tri thức** rồi map vào đúng artifact
    template mình (feature→`docs/features/`, erd→`13-data-dictionary`, service-map→`scan-config`+manifest…).
    Salvage best-effort cái rõ ràng tái dùng được; phần không chắc để `/kb-audit` Pass G bắt là
    gap rồi vòng lặp vá. **Cả 2 sub-case đều hội tụ về cùng cổng cuối: audit theo template mình.**

> **Gác cổng cuối CẢ 2 mode = `/kb-audit` VERDICT TỔNG (KB READY?):** Panel A không Critical FAIL
> **VÀ** Pass G hết gap-bắt-buộc (mọi feature có doc + 00-14 code-derivable đã điền + service doc
> đạt benchmark). `TODO (cần BA)` KHÔNG chặn READY. Chưa READY → vá tiếp, KHÔNG bump mù.

> **Sau khi xong:** skill DỪNG ở commit local (không push). Người tự `git push` + mở PR cho Lead
> duyệt (Hard Rule 8: không auto-merge). *(Biến thể tag-based tuần tự — nâng từng bậc SemVer +
> commit-per-bậc + rollback — giữ ở `reference.md` cho base phát hành theo tag.)*

---

## 9. SCRIPTS — engine pipeline

> **Scanner đã được đóng gói thành package `kb_tools/`** (xem mục 2.2). Logic scan
> không còn là các file `.py` rời trong `_meta/scripts/` nữa — nó nằm trong package
> importable, có `pyproject.toml` + Typer console-scripts (`kb-scan` / `kb-diff-manifest`
> / `kb-benchmark`). Các path `_meta/scripts/*.py` dưới đây mà CI/skill vẫn gọi được
> giữ lại làm **shim mỏng** trỏ vào `kb_tools` (prepend KB root vào `sys.path` để chạy
> được từ checkout trần, không cần `pip install`).

**Dùng chung nhiều skill → `_meta/scripts/`:**
- `scan-code.py` — **shim** trỏ vào `kb_tools.scan`. Scanner thật: **AST tree-sitter cho C#/.NET**, các stack khác (Go/Python/React/Angular/Flutter) dùng **regex fallback** (chưa migrate sang tree-sitter — grammar còn ở `[project.optional-dependencies].grammars`). Output: JSON inventory.
- `add-anchors.py` — chèn 4 anchor chuẩn vào `services/<id>.md` còn thiếu.
- `gen-knowledge.py` — điền anchor từ scan (chỉ vùng giữa BEGIN/END).
- `diff-manifest.py` — so scan vs manifest (undocumented / stale / matches).
- `validate-manifest.sh` — validate manifest (yq + ajv) + cross-check anchor.
- `kb-benchmark.py` — Panel A: chấm 9 check, verdict (deterministic, không LLM).
- `kb-sync-status.py` — trạng thái CODE↔KB (INIT_NEEDED / RESUME / CODE_AHEAD / DOCS_AHEAD / …).
- `gen-repo-skills.py` — sinh **per-repo stack-tuned dev kit** (Bước 5.9): đọc `scan-config.yml`, map `language` → `_meta/stack-profiles/<stack>.md`, tự điền `repo-specifics` từ repo, ghi wrapper SKILL.md (`add-feature`/`update-feature`/`implement-req`/`verify`) trỏ về flow chuẩn ở `_templates/repo-skills/`. Adaptive (`implement-req` chỉ sinh khi KB dùng REQ workflow), idempotent, write-scoped `.claude/**` (bỏ qua file team có marker `generated-by`). Cờ: `--dry-run`, `--check`, `--service <id>`, `--drift` (gác trôi kit↔code).
- `check-frontmatter.py` — thêm/gác YAML frontmatter tự-mô-tả (`type`/`title`/`description`/`tags`) cho doc taxonomy 00-14 (OKF-compatible). Gate trong CI / `/kb-review`.
- `export-okf.py` — adapter một chiều: KB engine → bundle Open Knowledge Format (v0.1) cho tool/agent bên thứ ba. ADDITIVE, không đụng engine; output gitignore ở `_meta/exports/`. **Consumer:** tool/agent OKF ngoài (visualizer, enrichment, chia sẻ cross-org) — chạy tay `./_meta/scripts/export-okf.py [--out DIR]`. **Gác:** CI job `okf:export` (chạy standalone trên KB thật) + test `tests/test_export_okf.py` (contract: mọi concept có `type`, đủ index.md/log.md).

**Dùng riêng 1 skill → `scripts/` của skill đó** (chuẩn Claude Code `my-skill/scripts/`):
- `.claude/skills/kb-upgrade/scripts/kb-upgrade-diff.py` — gác cổng so audit before↔after từng check.
- `.claude/skills/kb-review/scripts/check-cross-file-sync.py` — kiểm bất biến cross-file: engine↔suite version, skill đăng ký đủ 2 nơi, example đủ cặp, rubric & Hard Rules single-source, **mọi thư mục top-level phải được nhắc trong GUIDEBOOK §2.2** (chống component mới trôi ngoài tài liệu — chính lỗi `kb_tools/` tụt 2 release).

### 9.1. Test suite + CI gate — cái bảo vệ "deterministic"

Panel A của `/kb-audit` quảng cáo là **deterministic, không LLM** (mục 4 nhóm B). Lời hứa đó
được giữ bằng một tầng test + CI thật, không phải niềm tin suông:

- **`tests/` (pytest)** — golden fixtures, **AST-vs-regex parity** (`test_scanner_ast_vs_regex.py`:
  bảo đảm scanner tree-sitter ra cùng kết quả với regex fallback), `test_kb_upgrade_safety.py`,
  `test_check_cross_file_sync_units.py`, `test_benchmark_units.py`, `test_frontmatter_units.py`,
  `test_diff_manifest_units.py`, `test_cli_argv_guards.py`. Config ở `pyproject.toml [tool.pytest]`.
- **`.gitlab-ci.yml`** — gate trên MR vào `dev`/`main`, 3 stage **blocking**:
  `lint` (ruff + mypy) → `test` (pytest + golden fixtures) → `audit` (benchmark + `--determinism-check`
  + cross-file-sync). Verdict `FAIL` / vi phạm Hard Rule / benchmark không reproducible → **CHẶN MR**.
  `UNVERIFIED`/`INDICATIVE_ONLY` → cảnh báo. Drift code↔manifest → advisory comment, không chặn.
- Output cho Owner: 1 comment tự động trên MR (verdict + scorecard + drift) → Lead chỉ đọc MR đã PASS lớp máy.

> CI chạy hoàn toàn trên **GitLab** (`.gitlab-ci.yml`). Không dùng GitHub / GitHub Actions.

---

## 10. LIFECYCLE — vòng đời điển hình

```
GĐ0 — Khởi tạo KB mới (project chưa có KB)
   git clone <repo> → agent kb-init → init-knowledge.sh IN-PLACE:
                           thay placeholder + reset kb-version.yml (history[0]=init)
        ▼
GĐ1 — Onboard codebase / gen KB từ code
   /kb-generate (MODE INIT): explore → wire scan-config → pipeline scan →
        review feature → sinh docs/features → /kb-audit → pin engine_version
        ▼
GĐ2 — Dùng hằng ngày (dev)
   /kb-which-service → định owner
   /kb-feature-task (task tự nhiên) HOẶC /kb-implement-from-req (REQ đã duyệt) → implement + sync docs
   /kb-review → gate diff → /kb-commit
   /kb-pull-from-drive, /kb-push-to-drive → trao đổi REQ/docs với PM/BA
   kb-explore, kb-navigator → hỏi-đáp khi cần
        ▼
GĐ3 — Giữ đồng bộ + audit định kỳ
   /kb-generate (MODE SYNC/RESUME) → code đổi thì re-scan, sửa doc
   /kb-audit → chấm điểm toàn KB
   agents kb-doctor (doc rot) + kb-traceability-auditor (REQ→test) khi cần
        ▼
GĐ4 — Nâng cấp / Migrate engine (khi `main` của KB-template có bản mới)
   /kb-upgrade (tự detect): MIGRATE (KB cũ/ZIP → clone main mới + bê DATA cũ sang) HOẶC
        UPGRADE (đã có lineage → git merge origin/main) → vá DATA đạt chuẩn mới (loop
        audit→vá→audit) → /kb-audit VERDICT TỔNG (KB READY?) → pin engine_version
```

> **GĐ0 hay GĐ1?** KB clone sẵn (đã có scaffold 00-14, các skill) → vào **thẳng `/kb-generate`**.
> Chỉ chạy agent `kb-init` (GĐ0) khi tạo KB cho một project **CHƯA hề có KB**.

**Workdocs lifecycle** (GĐ2): task multi-step → copy `_templates/workdocs/…` (5 file:
plan/todos/log/test-guide/handoff) → điền `plan.md` trước, `todos.md` (Kanban 6 cột, 1 IN
PROGRESS) liên tục → điền test-guide/handoff khi gần xong → **sync tri thức durable về stable
docs (00-14/services/manifest)** trước khi archive → giữ 2-4 tuần.

---

## 11. HARD RULES (đừng vi phạm)

> Canonical Hard Rules: **[`CLAUDE.md §6`](./CLAUDE.md#6-hard-rules-dont-violate)** — nguồn duy nhất, không được sửa ở đây.
> Tóm tắt nhanh (nhớ mà không cần đọc lại toàn bộ):

1. Không commit secret — `.env.production/staging`, SDK JSON read-blocked.
2. Code là source of truth — doc lệch code → sửa doc.
3. Không sửa source repo từ trong KB (chỉ `/kb-feature-task` & `/kb-implement-from-req` được sửa code).
4. Anchor block `<!-- BEGIN: scan-* -->` / `END` là auto-managed — không sửa tay.
5. Manifest feature cần user review — không blind-append.
6. CHANGELOG mọi thay đổi — kể cả PR doc-only.
7. Giữ bất biến cross-file (`engine_version` ↔ `suite_version`; skill đăng ký đủ 2 nơi).
8. Không auto-merge PR — luôn human review.
9. Không bịa (ADR/runbook/SLO/PII/business rule) — thiếu → `TODO Core/BA`.
10. Không commit/push trừ khi user yêu cầu.

---

## 12. Bắt đầu nhanh — "tôi nên gõ gì?"

| Bạn muốn | Gõ |
|----------|-----|
| **Team MỚI — chưa có KB, gen lần đầu từ code** | `/kb-generate` (MODE INIT, 1 phát ăn luôn) |
| **Team CŨ — đã có KB, nâng lên bản mới nhất** | `/kb-upgrade` (tự detect migrate/upgrade) |
| Code đổi rồi, đồng bộ lại docs | `/kb-generate` (tự nhận SYNC) |
| Chấm điểm / đánh giá độ hoàn thiện KB (VERDICT TỔNG: KB READY?) | `/kb-audit` |
| Code 1 feature/bug (task tự nhiên) | `/kb-feature-task <mô tả>` |
| Code từ REQ đã duyệt | `/kb-implement-from-req REQ-NNNN` |
| Feature này thuộc service nào? | `/kb-which-service <mô tả>` |
| Hiểu 1 phần code | agent `kb-explore` |
| Kiểm tra diff trước khi commit | `/kb-review` |
| Tạo commit | `/kb-commit` |
| Nâng/migrate KB theo kịp `main` mới | `/kb-upgrade` (tự detect MIGRATE vs UPGRADE) |
| Đẩy docs cho PM/BA đọc | `/kb-push-to-drive` |
| Lấy REQ PM/BA viết về | `/kb-pull-from-drive` |

> Khi chưa chắc: cứ chạy `kb-sync-status.py` (hoặc `/kb-generate` Bước S) — nó cho biết
> KB đang ở trạng thái nào và nên làm gì tiếp.
