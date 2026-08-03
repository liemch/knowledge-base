---
type: flow
title: System Overview — Folder interactions & KB workflows
description: Sơ đồ tương tác giữa các folder của KB-engine + các luồng chính (thêm/sửa/xóa
  feature, search/hỏi-đáp, generate/sync/upgrade) để người mới vào xem là hiểu hệ thống.
  Sơ đồ 7/8 đã cập nhật theo kiến trúc Agent-orchestrator (kb-generate/kb-upgrade/kb-feature-task
  giờ là Agent context cô lập, dispatch bởi Skill stub cùng tên + vòng lặp checkpoint). Sơ đồ 7/8/9
  cập nhật lần 2: 6 skill "mồ côi" (kb-audit/kb-review/kb-push-to-drive/kb-pull-from-drive/kb-scan/
  kb-wire-agent-context) giờ cũng bọc Agent riêng, dispatch qua `Agent(...)` thay vì `Skill(...)`
  trong 3 orchestrator — fix bug bubble-up `NEEDS_APPROVAL` ở `kb-upgrade`. Cập nhật lần 3 (refactor
  "gộp Agent 1:1-với-skill thành domain agent thật"): `kb-push-to-drive`+`kb-pull-from-drive` gộp
  thành 1 Agent domain `kb-drive` (MODE PUSH/PULL, sơ đồ 9); `kb-scan`+`kb-wire-agent-context` gộp
  THẲNG vào `agents/kb-generate.md` làm nội bộ (MODE SCAN-ONLY/WIRE-ONLY, sơ đồ 7) — không còn 2
  Agent riêng nữa; `kb-audit`/`kb-review` giữ nguyên (domain hoàn chỉnh độc lập, có chủ đích). Sơ đồ
  10 liệt kê đủ 14 Agent (3 orchestrator + 3 wrapper + 8 leaf, giảm từ 17). Cập nhật lần 4 — sơ đồ
  11 (mới): vẽ luồng THẬT của `agents/scan-and-update.sh` (đọc trực tiếp code, 165 dòng) — script này
  chạy **7 bước** (`Step 1/7`…`Step 7/7`), không phải 5 như prose "5 mắt xích" mọi nơi khác vẫn mô tả;
  2 bước lệch (archive snapshot + rebuild `kb-graph`) không có trong pipeline nội bộ của
  `Agent(kb-generate)`, và `.gitlab-ci.yml` thực tế KHÔNG gọi script này dù tài liệu gọi nó
  "CI-friendly". Đã sửa prose lỗi thời tương ứng ở `GUIDEBOOK.md`.
tags:
- overview
- architecture
- workflows
- onboarding
audience: người/agent mới muốn hiểu KB vận hành thế nào
updated: '2026-07-17'
---
# System Overview — Tương tác folder & các luồng KB

> Sơ đồ Mermaid mô tả **chính hệ thống Knowledge-Base (engine repo này)**: các folder liên kết
> với nhau ra sao, và các luồng người dùng chạy hằng ngày (thêm/sửa/xóa feature, search, generate/sync/upgrade).
>
> **Cách xem:** GitLab / VSCode (+ Mermaid extension) render inline. Standalone → dán code block vào <https://mermaid.live>.
>
> **Đọc kèm:** [`GUIDEBOOK.md`](../../GUIDEBOOK.md) (bức tranh tổng bằng chữ), [`CLAUDE.md §2`](../../CLAUDE.md) (routing table),
> [`AUTOMATION.md`](../../AUTOMATION.md) (chi tiết anchor/manifest/workdocs), [`05-flows.md`](../../05-flows.md) (luồng của hệ thống *được tài liệu hoá*).
>
> ⚠️ File này (`docs/engine/README.md`) là **doc ENGINE-meta** — vẽ chính engine của KB, upstream sở hữu. KHÁC với `diagrams/<feature>.md` (DATA, vẽ luồng của *hệ thống mà KB đang tài liệu hoá*).

## Index

| # | Sơ đồ | Anchor | Trả lời câu hỏi |
|---|-------|--------|-----------------|
| 0 | [Prompt tự nhiên → Agent chọn skill](#0-bạn-chỉ-cần-mô-tả--agent-tự-chọn-skill) | `diagram-intent-router` | "Không biết `/skill` nào? Cứ mô tả, ai chọn?" |
| 1 | [Bản đồ tương tác folder](#1-bản-đồ-tương-tác-folder) | `diagram-folder-map` | "Các folder liên kết nhau ra sao? Đâu là trái tim?" |
| 2 | [Thêm feature](#2-thêm-feature-add) | `diagram-feature-add` | "Thêm 1 tính năng thì chạm những đâu?" |
| 3 | [Sửa feature](#3-sửa-feature-update) | `diagram-feature-update` | "Sửa 1 tính năng đang có thì cập nhật gì?" |
| 4 | [Xóa / khai tử feature](#4-xóa--khai-tử-feature-deprecate) | `diagram-feature-delete` | "Bỏ 1 tính năng thì dọn ở đâu?" |
| 5 | [Vòng đời feature (state)](#5-vòng-đời-1-feature-state-machine) | `diagram-feature-lifecycle` | "Một feature đi qua các trạng thái nào?" |
| 6 | [Search / hỏi-đáp](#6-search--hỏi-đáp) | `diagram-search-qa` | "Hỏi 1 câu thì hệ thống tìm câu trả lời thế nào?" |
| 7 | [Generate / Sync](#7-generate--sync-kb-từ-code) | `diagram-generate-sync` | "Sinh/đồng bộ KB từ code chạy ra sao?" |
| 8 | [Upgrade / Migrate](#8-upgrade--migrate-engine) | `diagram-upgrade` | "Nâng engine KB lên bản mới thế nào?" |
| 9 | [Sync với PM/BA qua Drive](#9-sync-với-pmba-qua-drive) | `diagram-drive-sync` | "KB trao đổi tài liệu với PM/BA ra sao?" |
| 10 | [Điều khiển: Skill ↔ Agent ↔ Subagent](#10-điều-khiển-skill--agent--subagent-ai-gọi-được-ai) | `diagram-control-hierarchy` | "Skill điều khiển Agent hay Agent điều khiển Skill? Agent có gọi được Agent con không?" |
| 11 | [`scan-and-update.sh` — 7 bước thật](#11-scan-and-updatesh--bash-orchestrator-độc-lập-7-bước-thật) | `diagram-scan-and-update-sh` | "Chạy tay/CI script `.sh` thì các bước thật là gì? Có khớp '5 mắt xích' và CI thật có gọi nó không?" |

---

## 0. Bạn chỉ cần mô tả — Agent tự chọn skill

<!-- BEGIN: diagram-intent-router -->

> **Người dùng KHÔNG cần nhớ hay gõ `/skill`.** Bạn viết **prompt tự nhiên** (tiếng Việt/Anh) mô tả điều muốn làm;
> **Agent (Claude Code)** đọc prompt, so khớp với **trigger** khai báo trong `description` của từng skill
> (`.claude/skills/<tên>/SKILL.md`) rồi **tự gọi Skill tool** đúng skill. Gõ `/tên-skill` chỉ là lối tắt tùy chọn khi bạn đã biết.

```mermaid
flowchart TB
  P["💬 Prompt tự nhiên của bạn<br/>vd: 'thêm API xoá comment', 'KB còn thiếu gì', 'nâng cấp KB'"] --> AG{"🤖 Agent đánh giá intent<br/>khớp trigger trong description skill"}

  AG -->|"'scan code', 'sinh/đồng bộ KB'"| G["/kb-generate"]
  AG -->|"'thêm API/feature', 'sửa bug' (task tự nhiên)"| FT["/kb-feature-task"]
  AG -->|"'làm REQ-0042', 'ship requirement'"| IR["/kb-implement-from-req"]
  AG -->|"'feature này thuộc service nào'"| WS["/kb-which-service"]
  AG -->|"'chấm điểm/độ hoàn thiện KB', 'audit'"| AU["/kb-audit"]
  AG -->|"'kiểm diff trước commit'"| RV["/kb-review"]
  AG -->|"'commit giúp'"| CM["/kb-commit"]
  AG -->|"'nâng cấp/migrate KB'"| UP["/kb-upgrade"]
  AG -->|"'đẩy docs cho PM/BA' / 'lấy REQ về'"| SY["/kb-push-to-drive · /kb-pull-from-drive"]
  AG -->|"'X hoạt động sao', 'ai gọi hàm Y' (chỉ hỏi)"| EXse["agent kb-explore / kb-navigator<br/>(không phải skill /)"]

  style P fill:#fff3bf,stroke:#f08c00
  style AG fill:#ffe8cc,stroke:#e8590c,stroke-width:2px
```

**Bảng ánh xạ — bạn nói gì → Agent tự chọn gì** (nguồn trigger: `description` mỗi skill + `GUIDEBOOK §12`):

| Bạn nói (prompt tự nhiên) | Agent tự chọn |
|---------------------------|---------------|
| "chưa có KB, scan code sinh tài liệu" / "code đổi rồi, sync lại docs" | `/kb-generate` |
| "thêm API lấy X theo Y" / "viết endpoint Z" / "sửa bug ..." | `/kb-feature-task` |
| "làm REQ-0042" / "ship requirement này" | `/kb-implement-from-req` |
| "feature này thuộc service nào" / "thêm Y ở đâu" | `/kb-which-service` |
| "chấm điểm KB" / "KB còn thiếu gì" / "audit toàn bộ" | `/kb-audit` |
| "kiểm tra diff trước khi commit" | `/kb-review` |
| "commit giúp" / "tạo commit" | `/kb-commit` |
| "nâng cấp KB" / "migrate KB lên bản mới" | `/kb-upgrade` |
| "đẩy docs cho PM/BA đọc" / "lấy REQ PM viết về" | `/kb-push-to-drive` · `/kb-pull-from-drive` |
| "X hoạt động thế nào" / "ai gọi hàm Y" / "hiểu kiến trúc" | agent `kb-explore` / `kb-navigator` *(read-only, không phải skill)* |

**Ghi chú:**
- Trigger sống trong `description` của skill (Skill tool đọc để quyết định). Mô tả càng rõ ý định → Agent chọn càng đúng.
- **Nhập nhằng** (prompt khớp nhiều skill) → Agent hỏi lại 1 câu để chốt, KHÔNG tự đoán bừa.
- Các sơ đồ dưới đây vẫn ghi tên skill (`/kb-*`) để bạn biết **cái gì đang chạy bên dưới** — nhưng bạn chỉ cần mô tả, phần chọn skill là việc của Agent.
- **`/kb-generate`, `/kb-upgrade`, `/kb-feature-task` giờ là Skill *stub*** — bấm/gõ y hệt trước, nhưng bên dưới chúng **dispatch 1 Agent orchestrator cùng tên** (`agents/kb-{generate,upgrade,feature-task}.md`, chạy trong context CÔ LẬP riêng, `tools: …Skill, Agent(scoped)`). Lý do: Agent con không có tool `AskUserQuestion`, nên mọi gate "dừng hỏi user" (duyệt manifest feature, duyệt plan upgrade, xác nhận rollback) được Agent trả về dưới dạng `STATUS: NEEDS_APPROVAL` — Skill stub (ở session gọi, còn `AskUserQuestion`) hỏi thật rồi dispatch lại. Xem chi tiết ở sơ đồ 7 và 8.

<!-- END: diagram-intent-router -->

---

## 1. Bản đồ tương tác folder

<!-- BEGIN: diagram-folder-map -->

**Ý chính:** người dùng chỉ **prompt tự nhiên** → **Agent** khớp intent, tự gọi skill (xem §0). `_meta/manifest.yml` là **trái tim máy-đọc** — mọi câu hỏi đa-file bắt đầu ở đó, nó trỏ tới mọi file khác. `kb_tools/` là **engine scan** ghi vào `services/`.

```mermaid
flowchart TB
  subgraph ACTORS["👤 Người dùng / PM-BA"]
    U["User (prompt tự nhiên)"]
    PM["PM / BA"]
  end

  subgraph ENTRY["Agent + Entrypoint"]
    AG["🤖 Agent (Claude Code)<br/>đọc prompt → khớp trigger<br/>→ tự gọi Skill tool"]
    SK["/kb-* skills (.claude/skills/*)<br/>stub: generate·upgrade·feature-task·drive(push/pull)·scan·wire-agent-context (MODE-tagged)<br/>thật: audit·review·commit·which-service·implement-from-req<br/>nguyên tử: synthesize (skill duy nhất chưa bọc Agent)"]
    AGO["🧩 Agent orchestrator (agents/*.md)<br/>kb-generate·kb-upgrade·kb-feature-task<br/>context CÔ LẬP, tools: +Skill+Agent(scoped)"]
    RT["CLAUDE.md §2<br/>Routing table (hỏi-đáp)"]
  end

  subgraph HEART["🫀 Lớp máy-đọc — _meta/"]
    MAN["_meta/manifest.yml<br/>(index của cả KB)"]
    GR["🕸️ graph/*.jsonl<br/>(dẫn xuất, topology, gitignored)"]
    CFG["scan-config.yml"]
    EXP["kb-expectations.yml<br/>(rubric chấm điểm)"]
    VER["versions/kb-version.yml<br/>(pin engine)"]
  end

  subgraph STABLE["Tri thức ổn định (root)"]
    TAX["00–14 *.md<br/>(glossary…events)"]
    REQ["09-requirements/<br/>(REQ · BR · matrix)"]
    ADR["10-adr/"]
  end

  subgraph DEEP["Tri thức chi tiết"]
    SVC["services/[id].md<br/>(anchor scan-*)"]
    FEAT["docs/features/*.md"]
    DIA["diagrams/*.md<br/>(luồng feature dự án)"]
    PB["playbooks/"]
    RB["runbooks/RB-*"]
  end

  subgraph ENGINE["Engine (không phải nội dung)"]
    KT["kb_tools/<br/>(scanner tree-sitter/regex)"]
    SC["_meta/scripts/*<br/>(pipeline)"]
    TST["tests/ + .gitlab-ci.yml<br/>(gác deterministic)"]
  end

  WD["workdocs/[task]/<br/>(scratchpad tạm)"]
  SYNC["_sync/drive/<br/>{outbound,inbound}"]
  CODE[("Repo source code<br/>(source of truth)")]

  U -->|prompt tự nhiên| AG
  AG -->|chọn skill theo intent| SK
  AG -->|câu hỏi| RT
  RT --> MAN
  SK -->|"3 luồng lớn: dispatch Agent"| AGO
  AGO -->|"[nội bộ scan+wire] + Skill(kb-synthesize) + Agent(kb-audit)"| MAN
  SK -->|"skill khác: đọc/ghi thẳng"| MAN
  SK -.->|task multi-step| WD
  AGO -.->|"STATUS: NEEDS_APPROVAL"| SK

  MAN --> TAX & SVC & FEAT & DIA & PB & RB & ADR & REQ
  MAN -->|kb-graph build| GR
  GR -.->|"topology (qua kb-explore)"| SK
  CFG --> KT
  KT -->|đọc code| CODE
  KT -->|ghi anchor| SVC
  SC --> MAN
  EXP --> TST
  VER --> SK

  WD -.->|sync tri thức durable| SVC & FEAT & MAN

  SYNC <-->|REQ vào / docs ra| REQ
  PM <--> SYNC

  classDef heart fill:#ffe8cc,stroke:#e8590c,stroke-width:2px;
  classDef code fill:#d3f9d8,stroke:#2f9e44;
  class MAN heart;
  class CODE code;
```

**Đọc sơ đồ:**
- **Bạn luôn vào bằng prompt tự nhiên** → **Agent** phân loại intent (xem §0): là *câu hỏi* → `CLAUDE.md §2` routing table → taxonomy (đa-file thì **bắt đầu ở `manifest.yml`**); là *hành động* → Agent **tự chọn `/kb-*` skill** → skill điều phối, đọc `manifest.yml`, có thể mở `workdocs/`.
- **3 luồng lớn** (`generate`/`upgrade`/`feature-task`) đi qua thêm 1 tầng: Skill stub **dispatch Agent orchestrator** (context cô lập, xem sơ đồ 7/8) — Agent này mới thật sự đọc/ghi `manifest.yml`: `kb-generate` tự chạy phần scan+wire NỘI BỘ (không còn agent con `kb-scan`/`kb-wire-agent-context` riêng) rồi dispatch `Skill(kb-synthesize)` (skill nguyên tử duy nhất chưa bọc Agent) + `Agent(kb-audit)`, và trả `STATUS: NEEDS_APPROVAL` ngược về Skill stub khi cần hỏi user thật.
- **`_meta/graph/` là artifact DẪN XUẤT từ `manifest.yml`** (qua `kb-graph build`, gitignored) — tầng tăng tốc cho câu hỏi *topology*; nguồn sự thật vẫn là manifest + code (xem §6).
- **`kb_tools/` chỉ ĐỌC code** (source of truth) và **chỉ GHI trong `services/`** (vùng anchor). Không bao giờ sửa source từ trong KB (Hard Rule 3).
- Ranh giới **ENGINE vs DATA** (GUIDEBOOK §7): folder engine (`kb_tools/`, `_meta/scripts/`, `.claude/skills/`, `tests/`) do upstream sở hữu; nội dung (`services/`, `docs/features/`, `09-requirements/`, `diagrams/`, `manifest.yml`) do team sở hữu và phải sống sót qua upgrade.

<!-- END: diagram-folder-map -->

---

> ### 🕸️ Nguyên tắc vàng cho MỌI thay đổi (sơ đồ 2–4)
> **Trước khi thêm/sửa/xóa bất cứ gì: explore-trước qua agent `kb-explore`, ưu tiên tầng RẺ nhất trả lời được** — 3 tầng rẻ→đắt (`kb-explore` Quy tắc vàng #5):
> **(1) INDEX** `manifest.yml` → **(2) TOPOLOGY** `kb-graph` (accelerator, artifact dẫn xuất) → **(3) mức-hàm** `grep/Read` có mục tiêu.
> Với câu hỏi *quan hệ* (reference & impact), `kb-explore` **thử `kb-graph` trước** (`neighbors`/`impact`/`orphans`; refresh bằng `kb-graph build` nếu STALE) để **liệt kê ĐẦY ĐỦ** file/anchor/service/REQ liên quan; câu hỏi *mức-hàm* thì rơi về `grep/Read`.
> Mục tiêu: **không sót file** (đặc biệt tham chiếu gián tiếp: service tiêu thụ event/gRPC, anchor ở doc khác, REQ↔matrix). **Không skill nào gọi `kb-graph` trực tiếp** — luôn qua `kb-explore`; `kb-graph` là accelerator **tùy chọn, không bắt buộc**. Không dựa trí nhớ; nguồn sự thật vẫn là manifest + code.

## 2. Thêm feature (ADD)

<!-- BEGIN: diagram-feature-add -->

**Bạn nói (prompt tự nhiên):** vd "thêm API xoá comment khỏi ticket" hoặc "làm REQ-0042" → **Agent tự chọn** `/kb-feature-task` (task ad-hoc) **hoặc** `/kb-implement-from-req` (khi prompt nhắc REQ-id đã duyệt).
**Đây là 1 trong 2 skill DUY NHẤT được sửa source code** (Hard Rule 3).

> **Lưu ý kiến trúc:** `/kb-feature-task` giờ là Skill *stub* — dispatch `Agent(kb-feature-task)`
> (context CÔ LẬP, `tools: …Skill(kb-review), Agent(kb-explore,kb-adr-author,kb-runbook-author)`)
> chạy trọn 5 Phase dưới đây rồi trả `STATUS: DONE`. `/kb-implement-from-req` vẫn là Skill thật
> (không phải Agent) — nó dispatch thẳng `Agent(kb-feature-task)` ở Step 2 sau khi lớp thêm REQ-specific
> (Step 1/3/4). Không có hard-gate mid-pipeline ở luồng này nên KHÔNG cần vòng lặp checkpoint (khác
> `kb-generate`/`kb-upgrade` ở sơ đồ 7/8) — các bước dưới đây không đổi, chỉ đổi NƠI chúng chạy.

```mermaid
sequenceDiagram
  autonumber
  actor U as User
  participant AG as 🤖 Agent (chọn skill)
  participant SK as /kb-feature-task · /kb-implement-from-req
  participant WD as workdocs/[task]/
  participant MAN as _meta/manifest.yml (INDEX)
  participant GR as 🕸️ kb-graph (topology)
  participant TAX as 📚 taxonomy 00–14
  participant DOC as services/ + docs/features/
  participant EX as kb-explore (agent)
  participant CODE as Repo source
  participant CL as CHANGELOG.md
  participant RV as /kb-review · /kb-commit

  U->>AG: prompt tự nhiên ("thêm API...", "làm REQ-0042")
  AG->>AG: khớp trigger → chọn skill đúng
  AG->>SK: dispatch skill phù hợp
  SK->>WD: tạo workdoc (plan·todos·log·test-guide·handoff)

  Note over SK,DOC: ĐỊNH VỊ RẺ TRƯỚC — explore qua kb-explore, chưa đụng source
  SK->>MAN: /kb-which-service → owning service + bounded_context + knowledge_anchors
  MAN-->>SK: service id + con trỏ file:anchor
  SK->>EX: explore reference & impact (feature:[id])
  EX->>GR: (tầng topology) kb-graph neighbors/impact — build nếu STALE
  GR-->>EX: MỌI node liên quan: cross-service, sibling feature, anchor, REQ → CHỐNG SÓT FILE
  EX-->>SK: danh sách file/anchor/service/REQ cần chạm
  SK->>DOC: Read đúng services/[id].md + docs/features/ (targeted, theo list)
  DOC-->>SK: contract, endpoint, permission đã tài liệu hoá

  Note over SK,TAX: ĐỌC TAXONOMY đúng chỗ (routing CLAUDE.md §2) để làm ĐÚNG chuẩn
  SK->>TAX: Read 03-conventions · 04-business-domain · 12-api-catalog · 07-security (+ 00/02 khi cần)
  TAX-->>SK: layering/naming/route-prefix, business rule, endpoint đã có (tránh trùng), cây permission

  Note over SK,CODE: CHỈ khi cần điểm-chèn mức-hàm mà doc/graph không có
  SK->>EX: nhờ định vị chính xác trong file đã khoanh vùng
  EX->>CODE: grep/Read CÓ MỤC TIÊU (không quét cả repo)
  EX-->>SK: path:line + call chain

  SK->>CODE: implement (code + test) — tuân convention/domain vừa đọc
  Note over SK,CODE: chỉ /kb-feature-task & /kb-implement-from-req được ghi source
  SK->>MAN: append features[] (id·owner·endpoints·requirement_ids) — user review
  SK->>TAX: cập nhật taxonomy bị ảnh hưởng: 12-api-catalog (anchor endpoint), 07-security (permission), 13-data / 14-events (nếu có)
  SK->>DOC: cập nhật service doc + docs/features/[slug].md
  SK->>CL: append 1 dòng [Unreleased]
  SK->>WD: sync tri thức durable → stable docs
  AG->>RV: chạy /kb-review (11 check) → /kb-commit (chờ user duyệt)
  RV-->>U: READY / NOT READY
```

**Vì sao qua manifest trước:** Phase Explore theo `kb-explore` Quy tắc vàng #5 — leo thang 3 tầng rẻ→đắt: **(1) INDEX** `manifest.yml` (`/kb-which-service` → owning service + `knowledge_anchors` + `file:anchor`); **(2) TOPOLOGY** `kb-graph neighbors/impact feature:<id>` để biết feature đụng service/cross-service nào (1 lệnh, không grep); **(3)** `Read` đúng `services/<id>.md` + `docs/features/` **và các file taxonomy 00–14 mà `knowledge_anchors` trỏ tới** — tối thiểu `03-conventions` (layering/naming/route-prefix), `04-business-domain` (business rule/enum), `12-api-catalog` (endpoint đã có → tránh trùng, đúng versioning), `07-security-permissions` (cây permission); thêm `13-data-dictionary`/`14-events` nếu chạm DB/event. **Chỉ** khi cần chi tiết mức-hàm (điểm chèn chính xác, call chain) mới `grep/Read` **có mục tiêu vào file đã khoanh vùng** — không quét cả source repo (tránh đốt token). Xem §6 cho tầng graph + bảng routing 00–14.

**Ghi ngược lại taxonomy:** khi hành vi mới đổi API/permission/DB/event → cập nhật **đúng file 00–14 tương ứng** (12/07/13/14 — endpoint qua anchor `scan-*`), không chỉ `services/` + `docs/features/`. `/kb-review` Step 7–11 chặn nếu API/DB đổi mà stable doc 00–14 chưa cập nhật.

**Side effects khi thêm feature:**
- `_meta/manifest.yml#features[]` có entry mới (⚠️ cần **user review**, không blind-append — Hard Rule 5).
- Nếu có anchor scan mới → chạy `add-anchors.py`, KHÔNG gõ tay marker.
- `docs/features/<slug>.md` + có thể `diagrams/<module>.md` (paired với `05-flows.md`).
- Nếu từ REQ: cập nhật `09-requirements/traceability-matrix.md`, lật REQ `status: done`, mỗi AC ≥ 1 test.

<!-- END: diagram-feature-add -->

---

## 3. Sửa feature (UPDATE)

<!-- BEGIN: diagram-feature-update -->

**Trigger:** hành vi feature đang có thay đổi (đổi endpoint, permission, side-effect, business rule…).

```mermaid
flowchart TB
  A["Thay đổi hành vi<br/>trong source code"] --> IMP["🕸️ BƯỚC 0 — explore qua kb-explore<br/>(tầng topology: kb-graph impact --files [file] + neighbors feature:[id]; build nếu STALE)<br/>LIỆT KÊ ĐẦY ĐỦ node tham chiếu — KHÔNG dựa trí nhớ"]
  IMP --> B{"Explore chỉ ra node/loại nào?"}
  B -->|API / endpoint| C["12-api-catalog.md<br/>+ anchor scan-endpoints-[id]"]
  B -->|DB / cột| D["13-data-dictionary.md"]
  B -->|Flow| E["05-flows.md + diagrams/"]
  B -->|Permission| F["07-security-permissions.md<br/>+ anchor scan-permissions-[id]"]
  B -->|Event| G["14-events.md"]
  B -->|"Cross-service consumer<br/>(edge CALLS / consumes)"| X["service tiêu thụ khác<br/>← DỄ SÓT nếu không có graph"]
  C & D & E & F & G & X --> H["Cập nhật features[] tương ứng<br/>trong _meta/manifest.yml"]
  H --> I["docs/features/[slug].md<br/>thêm Changelog row → workdocs/"]
  I --> J["CHANGELOG.md [Unreleased]"]
  J --> K["/kb-review → /kb-commit"]

  style A fill:#fff3bf,stroke:#f08c00
  style IMP fill:#e5dbff,stroke:#7048e8,stroke-width:2px
  style X fill:#ffe3e3,stroke:#e03131
  style K fill:#d0ebff,stroke:#1971c2
```

**Nguyên tắc:**
- **Explore-trước để KHÔNG sót file.** Qua `kb-explore`, tầng topology `kb-graph impact --files [file]` / `neighbors feature:[id]` liệt kê **mọi** doc/anchor/service tham chiếu feature → các nhánh trên là *kết quả explore*, không phải đoán theo trí nhớ. Bỏ bước này dễ quên nhánh gián tiếp (vd service khác gọi gRPC/tiêu thụ event của feature). Graph STALE → `kb-graph build` trước; câu hỏi mức-hàm thì `kb-explore` rơi về `grep/Read`. **Không skill nào gọi `kb-graph` trực tiếp — luôn qua `kb-explore`.**
- **Code là source of truth** (Hard Rule 2): nếu doc lệch code → sửa doc theo code.
- Vùng anchor `scan-*` là **auto-managed** — đừng sửa tay; chạy lại scan (`/kb-generate` SYNC) để regenerate. Chỉ sửa tay phần văn xuôi ngoài anchor.
- `/kb-review` Step 7–11 (PR Sync Gate) sẽ chặn nếu API/DB/flow đổi mà stable doc 00–14 chưa cập nhật.

<!-- END: diagram-feature-update -->

---

## 4. Xóa / khai tử feature (DEPRECATE)

<!-- BEGIN: diagram-feature-delete -->

**Trigger:** feature bị bỏ khỏi code, hoặc `/kb-generate` SYNC phát hiện `DOCS_AHEAD` (doc nói về code không còn tồn tại).

```mermaid
sequenceDiagram
  autonumber
  participant GEN as /kb-generate (SYNC)
  participant DIFF as diff-manifest.py
  participant U as User
  participant EX as kb-explore (agent)
  participant GR as 🕸️ kb-graph
  participant MAN as _meta/manifest.yml
  participant DOC as services/ · docs/features/ · diagrams/
  participant CL as CHANGELOG.md

  GEN->>DIFF: so scan(code) vs manifest
  DIFF-->>GEN: STALE = feature có trong doc, mất trong code
  GEN->>U: ⚠️ cảnh báo — KHÔNG tự xoá (Hard Rule 9: không bịa/không tự huỷ)
  U->>EX: explore MỌI tham chiếu inbound (neighbors feature:[id] + orphans)
  EX->>GR: (tầng topology) kb-graph neighbors + orphans
  GR-->>EX: node trỏ tới feature
  EX-->>U: danh sách doc/anchor/manifest/diagram/REQ trỏ tới feature
  U->>MAN: xác nhận → gỡ features[] entry (hoặc đánh dấu deprecated)
  U->>DOC: gỡ/đánh dấu MỌI file graph liệt kê — gồm taxonomy 00–14 (12-api-catalog endpoint, 07-security, 14-events, 05-flows) + services/ + docs/features/ + diagrams/
  U->>CL: append [Unreleased]: removed feature X
  Note over U,DOC: nếu từ REQ → cập nhật traceability-matrix + REQ status
```

**Lưu ý:**
- **Explore liệt kê tham chiếu trước khi gỡ.** Qua `kb-explore`, tầng topology `kb-graph neighbors feature:[id]` (mọi node trỏ tới) + `kb-graph orphans` (link mồ côi sau khi gỡ) → xoá không để lại reference gãy. Graph STALE → `kb-graph build` trước. **Không skill nào gọi `kb-graph` trực tiếp — luôn qua `kb-explore`.**
- Scanner **không tự xoá** nội dung — chỉ *báo drift*. Người quyết định gỡ hẳn hay đánh dấu `deprecated`. Vùng anchor rỗng đi sau scan là bình thường; phần văn xuôi cần người dọn tay.

<!-- END: diagram-feature-delete -->

---

## 5. Vòng đời 1 feature (state machine)

<!-- BEGIN: diagram-feature-lifecycle -->

```mermaid
stateDiagram-v2
  [*] --> REQ: PM/BA viết (tùy chọn)
  REQ --> Implementing: /kb-implement-from-req\n(approved) HOẶC /kb-feature-task
  [*] --> Implementing: task ad-hoc\n(không REQ)
  Implementing --> Documented: sync manifest + docs + CHANGELOG
  Documented --> Reviewed: /kb-review (READY)
  Reviewed --> Committed: /kb-commit
  Committed --> Updated: hành vi đổi (mục 3)
  Updated --> Reviewed: /kb-review lại
  Committed --> Deprecated: bỏ khỏi code (mục 4)
  Updated --> Deprecated
  Deprecated --> [*]
```

<!-- END: diagram-feature-lifecycle -->

---

## 6. Search / hỏi-đáp

<!-- BEGIN: diagram-search-qa -->

**Trigger:** người/agent hỏi "X là gì / X hoạt động thế nào / ai sở hữu Y / thêm Z ở đâu".

```mermaid
flowchart TB
  Q["❓ Câu hỏi"] --> R{"CLAUDE.md §2<br/>Routing table<br/>(câu hỏi → file 00–14)"}
  R -->|1 file rõ ràng| TAX
  R -->|đa-file / topology| MAN["🫀 _meta/manifest.yml — INDEX máy-đọc<br/>feature→service→file:anchor"]

  MAN -->|"kb-graph build (fresh)"| GR["🕸️ _meta/graph/*.jsonl<br/>topology (neighbors·trace·impact·orphans)"]
  GR -->|resolve node → file:anchor| MAN
  MAN --> WHICH["/kb-which-service<br/>→ owning service + anchor"]
  MAN --> NAV["kb-navigator<br/>(cross-file, citation)"]

  WHICH -->|trỏ tới anchor trong| TAX
  NAV -->|Read đúng chỗ| TAX

  TAX["📚 ĐỌC file canonical 00–14 (+ services/, docs/features/)<br/>00 glossary · 01 arch · 02 stack · 03 conv · 04 domain · 05 flows · 06 integ<br/>07 security · 08 deploy · 11 obs · 12 api · 13 data · 14 events"]

  MAN -.->|CHỈ chi tiết mức-hàm<br/>graph/manifest/doc không có| EXP["kb-explore → grep/Read<br/>CÓ MỤC TIÊU vào file đã định vị"]
  EXP -.->|targeted, KHÔNG quét cả repo| CODE[("Repo source")]

  TAX --> ANS["📌 Trả lời = con trỏ file + heading + citation<br/>(KHÔNG paraphrase — KB là canonical text)"]
  EXP --> ANS

  style Q fill:#fff3bf,stroke:#f08c00
  style MAN fill:#ffe8cc,stroke:#e8590c,stroke-width:2px
  style GR fill:#e5dbff,stroke:#7048e8,stroke-width:2px
  style TAX fill:#d0ebff,stroke:#1971c2,stroke-width:2px
  style CODE fill:#ffe3e3,stroke:#e03131
  style ANS fill:#d3f9d8,stroke:#2f9e44
```

> **Đọc mạch:** index (`manifest.yml`/`kb-graph`) chỉ **phân giải** "câu hỏi → `file:anchor`"; thứ **thực sự được đọc để trả lời** là **file canonical 00–14** (+ `services/`, `docs/features/`). Câu hỏi 1-file thì routing table đi thẳng vào file 00–14; source code chỉ chạm khi cần chi tiết mức-hàm.

**Bảng routing 00–14 (CLAUDE.md §2 — câu hỏi ↔ file thực sự đọc):**

| Câu hỏi | File đọc |
|---------|----------|
| "X (thuật ngữ/viết tắt) là gì?" | `00-glossary.md` |
| "Hệ thống wiring / service map?" | `01-architecture.md` |
| "Dùng version / lib gì?" | `02-tech-stack.md` |
| "Convention (layering/naming/error/log/test)?" | `03-conventions.md` |
| "X nghĩa gì trong domain / business rule?" | `04-business-domain.md` |
| "Luồng X chạy thế nào?" | `05-flows.md` + `diagrams/` |
| "Nói chuyện với hệ ngoài X sao?" | `06-integrations.md` |
| "Ai được làm X? Secret ở đâu?" | `07-security-permissions.md` |
| "Deploy / rollback?" | `08-deployment-cicd.md` |
| "SLO / alert / dashboard?" | `11-observability.md` |
| "Endpoint / RPC / event nào tồn tại?" | `12-api-catalog.md` |
| "Bảng / cột nào? Có PII?" | `13-data-dictionary.md` |
| "Event / topic nào publish?" | `14-events.md` |
| "PM/BA yêu cầu gì?" / "Vì sao chọn X?" | `09-requirements/` · `10-adr/` |

**Nguyên tắc trả lời (CLAUDE.md §4 + `kb-explore` Quy tắc vàng #5):**
- **3 tầng, rẻ → đắt:** `manifest.yml` (index) → `kb-graph` (topology, dẫn xuất) → `grep/Read` source (mức-hàm). Luôn dùng tầng rẻ nhất trả lời được.
- **`kb-graph` = tầng tăng tốc topology.** Chiếu `manifest.yml` (+ scan JSON tùy chọn) thành graph phẳng `_meta/graph/*.jsonl`; **1 lệnh** (`search`/`neighbors`/`trace`/`impact`/`orphans`/`stats`) trả lời câu hỏi *quan hệ* — chính xác hơn + ít token hơn nhiều `grep` + đọc manifest tay. Node id dạng `feature:ticket.comment`, `requirement:REQ-0001`.
- **Graph là artifact DẪN XUẤT, phải fresh:** `_meta/graph/` gitignored; nguồn sự thật vẫn là `manifest.yml` + code. Lệnh tự in `⚠ STALE` khi manifest đổi kể từ lần build → chạy `kb-graph build` rồi mới tin (freshness gắn `manifest_sha256` + `kb_commit` trong `graph.meta.yml`).
- **Mức-hàm thì graph chịu** (ai gọi hàm, thân hàm ở dòng nào) → rơi về `grep/Read` **có mục tiêu vào đúng file** đã định vị, KHÔNG quét cả repo.
- Ưu tiên **chỉ đường** (file + heading) hơn chép nội dung; cross-file → **`kb-navigator`** (citation `file § heading`); "feature thuộc service nào" → **`/kb-which-service`**.

> Sơ đồ **build graph** (nguồn → artifact) và **cây quyết định graph-vs-grep** đầy đủ nằm ở [`agents/kb-explore.md § Graph accelerator`](../../agents/kb-explore.md) — không lặp lại ở đây.

<!-- END: diagram-search-qa -->

---

## 7. Generate / Sync KB từ code

<!-- BEGIN: diagram-generate-sync -->

**Bạn nói:** "scan code sinh KB", "sync lại docs vì code đổi", "onboard repo này" → **Agent tự chọn**
`/kb-generate` (Skill *stub*, có `AskUserQuestion`) → **dispatch `Agent(kb-generate)`** (orchestrator
thật, context CÔ LẬP riêng) → Agent luôn bắt đầu **Bước S (STATUS)** rồi rẽ 3 mode.

> **Vì sao có 2 tầng (stub + Agent) thay vì 1 skill duy nhất như trước:** Agent con **không có tool
> `AskUserQuestion`** (giới hạn nền tảng của Claude Code) — không thể tự dừng hỏi user giữa pipeline như
> bản thiết kế cũ (lúc đó mọi thứ chạy inline trong session chính, vốn luôn có `AskUserQuestion`). Nên
> mọi gate "dừng hỏi" (duyệt feature ở MODE INIT) giờ làm bằng giao thức **`STATUS: NEEDS_APPROVAL`** —
> Agent kết thúc turn, trả `CHECKPOINT` + `QUESTION`; Skill stub (ở session gọi) hỏi user thật, rồi
> **dispatch lại** Agent để resume đúng chỗ (dùng lại chính cơ chế checkpoint `kb-sync-state.yml` vốn đã
> có sẵn cho RESUME). Đổi lại: pipeline giờ chạy trong context riêng, không làm phình context session
> chính qua cả 1 lần generate dài. **1 bước con (`kb-synthesize`) tách thành skill nguyên tử** gọi được
> độc lập; 2 bước con còn lại (scan · agent-context/dev-skills/wire) giờ chạy **TRỰC TIẾP nội bộ** trong
> chính `kb-generate` (không còn 2 agent riêng `kb-scan`/`kb-wire-agent-context` để dispatch tới — gộp lại
> vì đây chỉ là bước con của cùng 1 pipeline mà `kb-generate` vốn đã là domain owner), hỗ trợ thêm 2 mode
> hẹp `MODE: SCAN-ONLY`/`MODE: WIRE-ONLY` cho 2 skill stub cùng tên (`kb-scan`, `kb-wire-agent-context`)
> muốn chạy riêng 1 phần mà không qua toàn bộ state-machine.

```mermaid
flowchart TB
  START(["/kb-generate<br/>(skill stub)"]) --> DISP["Dispatch Agent(kb-generate)<br/>context CÔ LẬP riêng"]
  DISP --> S["Agent Bước S — kb-sync-status.py<br/>trạng thái CODE↔KB"]
  S --> MODE{"Mode?"}
  MODE -->|chưa có KB| INITM["MODE INIT — onboard lần đầu"]
  MODE -->|làm dở| RESUME["MODE RESUME<br/>nhảy vào checkpoint còn thiếu"]
  MODE -->|CODE_AHEAD| SYNCM["MODE SYNC — code đổi, re-scan<br/>(1 segment, không hard gate)"]
  MODE -->|"ENGINE_CHANGED<br/>(vừa /kb-upgrade)"| ENGCH["MODE SYNC bắt buộc<br/>dù source CHƯA đổi"]
  MODE -->|DOCS_AHEAD| WARN["cảnh báo drift → hỏi user<br/>(mục 4)"]

  subgraph SEGA["Segment A (MODE INIT) — chạy NỘI BỘ trong chính kb-generate"]
    direction LR
    INITM --> SKSCAN["[Nội bộ] Bước 0-3<br/>pre-flight+explore(Agent(kb-explore))+wire-config<br/>+ pipeline scan 5 mắt xích<br/>(scan-code→add-anchors→gen-knowledge→diff-manifest→validate)<br/>persist diff → latest-diff.json<br/>(KHÔNG dispatch agent con — tự chạy trong context kb-generate)"]
  end

  SKSCAN --> NA["Agent kết thúc turn:<br/>STATUS: NEEDS_APPROVAL<br/>CHECKPOINT: manifest-review"]
  NA --> ASK["Skill stub hỏi user THẬT<br/>qua AskUserQuestion"]
  ASK --> REDISP["Dispatch LẠI Agent(kb-generate)<br/>resume checkpoint + quyết định user"]

  subgraph SEGB["Segment B"]
    direction LR
    REDISP --> SKSYN["Skill(kb-synthesize)<br/>duyệt feature · sinh docs/features<br/>· taxonomy 00-14 · human-parts service doc<br/>· draft diagram stub"]
    SKSYN --> SKWIRE["[Nội bộ] Agent-context · Dev-skills · Refine<br/>.claude/+CLAUDE.md · dev-skills theo stack · refine (grep/read<br/>trực tiếp, KHÔNG dispatch kb-explore)<br/>(KHÔNG dispatch agent con — tự chạy trong context kb-generate)"]
    SKWIRE --> AUD["Bước 6 — Agent(kb-audit)<br/>VERDICT TỔNG (KB READY?)"]
    AUD --> PIN["pin engine_version<br/>+ checkpoint kb-sync-state.yml"]
  end

  RESUME -.->|đọc phases_pending| SEGA
  RESUME -.->|hoặc| SEGB
  SYNCM --> SKSCANS["[Nội bộ] Bước 0-3 scope hẹp"] --> SKSYNS["Skill(kb-synthesize) scope hẹp"] --> SKWIRES["[Nội bộ] Agent-context/Dev-skills/Refine scope hẹp"] --> AUDS["Agent(kb-audit)"]
  ENGCH --> SKSCANS
  AUDS --> DONE2["STATUS: DONE"]
  PIN --> DONE["STATUS: DONE<br/>→ relay SUMMARY cho user<br/>(offer ADR/runbook nếu có)"]

  style START fill:#d0ebff,stroke:#1971c2
  style AUD fill:#ffe8cc,stroke:#e8590c,stroke-width:2px
  style NA fill:#ffe3e3,stroke:#e03131,stroke-width:2px
  style ASK fill:#fff3bf,stroke:#f08c00,stroke-width:2px
  style ENGCH fill:#e5dbff,stroke:#7048e8,stroke-width:2px
```

**Ghi chú:** `Agent(kb-generate)` **chỉ GHI trong KB** + kit agent-context/`.claude/` per-repo; **KHÔNG
sửa source**. Checkpoint ghi vào `_meta/state/kb-sync-state.yml` → mất điện/đổi session/dispatch lại vẫn
RESUME được (cùng 1 cơ chế phục vụ CẢ resume-sau-gián-đoạn LẪN resume-sau-approval-gate).
`Agent(kb-generate)` tự chạy phần scan (Bước 0-3) + phần agent-context/dev-skills/refine **TRỰC TIẾP
nội bộ** (không còn 2 agent riêng `kb-scan`/`kb-wire-agent-context` để dispatch tới — gộp thẳng vào
`kb-generate` vì đây chỉ là 2 bước con của cùng 1 pipeline "sinh KB" mà `kb-generate` vốn đã là domain
owner), fan-out `Agent(kb-explore)` bên trong 2 phần đó như cũ. `Agent(kb-generate)` **chỉ được dispatch
ra ngoài qua `Agent(...)` đúng 4 cái đã liệt kê** (`kb-explore`, `kb-adr-author`, `kb-runbook-author`,
`kb-audit`) **+ qua `Skill(...)` đúng 1 cái chưa bọc Agent** (`kb-synthesize` — không có Agent riêng,
quyết định giữ nguyên Skill vì có hard-gate riêng + standalone hiếm) — block "⛔ CẤM" trong
`agents/kb-generate.md` chặn tự ý gọi `kb-commit`/`kb-push-to-drive`/`kb-pull-from-drive`/
`kb-review`/`kb-upgrade`/`kb-feature-task`/`kb-implement-from-req` dù `Skill` tool về mặt kỹ thuật cho
phép gọi bất kỳ skill nào. **Rule bubble-up (phòng hờ):** nếu `Agent(kb-explore)`/`Agent(kb-adr-author)`/
`Agent(kb-runbook-author)`/`Agent(kb-audit)` trả `STATUS: NEEDS_APPROVAL` (hiện không cái nào có gate như
vậy — ghi rule để không tái phát bug tương lai nếu 1 trong các cái đó sau này thêm gate), `kb-generate`
PHẢI tự kết thúc turn với `STATUS: NEEDS_APPROVAL` + `CHECKPOINT: nested:<agent-con>:<checkpoint-con>` +
forward nguyên văn `QUESTION` — KHÔNG tự gọi `AskUserQuestion` (không có), không tự đoán quyết định thay
user.

> **`ENGINE_CHANGED` (nhánh không hiển nhiên):** khi engine vừa được `/kb-upgrade` lên bản khác `scan_engine_version` đã pin, scanner có thể đã đổi → scan cũ STALE **dù source code chưa đổi**. `kb-sync-status.py` phát hiện qua chênh version và **buộc re-scan** (bỏ `scan-pipeline` khỏi `phases_done` rồi vào pipeline), để bản vá scanner kịp lan tới docs. Đừng skip vì "source chưa đổi". `kb-sync-status.py` còn 2 verdict phụ không vẽ ở đây: `CHECKPOINT_STALE` (code khớp scan nhưng chưa chốt checkpoint → chạy audit) và `DOC_LINK_BROKEN` (feature có `knowledge_anchor` treo → sửa anchor/doc).

<!-- END: diagram-generate-sync -->

---

## 8. Upgrade / Migrate engine

<!-- BEGIN: diagram-upgrade -->

**Bạn nói:** "nâng cấp KB", "migrate KB lên bản mới", "KB cũ pull bản mới về" → **Agent tự chọn**
`/kb-upgrade` (Skill *stub*, có `AskUserQuestion`) → **dispatch `Agent(kb-upgrade)`** (orchestrator thật,
context CÔ LẬP riêng) → Agent **tự detect** MIGRATE vs UPGRADE.

> Cùng lý do như sơ đồ 7: Agent con không có `AskUserQuestion`, nên 2 cổng-duyệt-người-thật (approve
> plan; xác nhận rollback trước `git reset --hard`) giờ đi qua giao thức `STATUS: NEEDS_APPROVAL` +
> Skill stub hỏi thật + dispatch lại — **KHÔNG có gate nào bị bỏ hay tự-động-hoá ngầm**, chỉ đổi CƠ CHẾ
> chuyển tiếp câu hỏi ra ngoài Agent.

```mermaid
flowchart TB
  U(["/kb-upgrade<br/>(skill stub)"]) --> DISPU["Dispatch Agent(kb-upgrade)<br/>context CÔ LẬP riêng"]
  DISPU --> D{"Bước D — detect:<br/>có pin kb-version.yml<br/>+ chung lineage git với main?"}
  D -->|có pin + chung gốc| UPM["MODE UPGRADE"]
  D -->|chưa pin / nhận qua ZIP| MGM["MODE MIGRATE"]
  D -->|lineage bị mất| STOP["⛔ DỪNG, hỏi user<br/>(tránh phá lineage)"]

  subgraph SEGA["Segment A"]
    direction LR
    UPM --> U0["U0 pre-flight + lập plan"]
    MGM --> M01["M0+M1 nhận diện<br/>SAME-TEMPLATE/FOREIGN + lập plan"]
  end

  U0 --> NA1["STATUS: NEEDS_APPROVAL<br/>CHECKPOINT: upgrade-plan"]
  M01 --> NA2["STATUS: NEEDS_APPROVAL<br/>CHECKPOINT: migrate-plan"]
  NA1 --> ASK["Skill stub hỏi user THẬT<br/>qua AskUserQuestion"]
  NA2 --> ASK
  ASK --> REDISP["Dispatch LẠI Agent(kb-upgrade)<br/>resume + quyết định user"]

  subgraph SEGB["Segment B"]
    direction LR
    REDISP --> U2["U2 UPGRADE: BACKUP-TAG bắt buộc<br/>→ git merge origin/main (ENGINE/DATA/MIXED)<br/>→ Agent(kb-generate) SYNC vá DATA<br/>→ Agent(kb-audit) audit-after"]
    REDISP --> M2["M2-M4 MIGRATE: purge seed → bê DATA<br/>(FOREIGN: đọc trực tiếp Grep/Read, KHÔNG kb-explore)<br/>→ Agent(kb-generate) INIT nếu FOREIGN<br/>→ vòng lặp vá TỰ CHẠY: Agent(kb-audit) ⟷ Agent(kb-generate) SYNC<br/>→ audit-after tuyệt đối"]
  end

  U2 -->|audit-after PASS| DONE1["bump engine_version<br/>+ commit local (KHÔNG push)<br/>STATUS: DONE"]
  U2 -->|audit-after FAIL| NA3["STATUS: NEEDS_APPROVAL<br/>CHECKPOINT: rollback-confirm<br/>(STOP-CONFIRM checklist 4 ô, NGUYÊN VĂN)"]
  NA3 --> ASK2["Stub hỏi user xác nhận rollback"]
  ASK2 -->|confirm| SEGC["Segment C — thực thi rollback<br/>(git reset --hard + clean -fd)"]
  ASK2 -->|từ chối| DONESTOP["STATUS: DONE<br/>(dừng nguyên trạng, KHÔNG tự rollback)"]
  SEGC --> DONE2["STATUS: DONE"]

  M2 -->|READY| DONE3["STATUS: DONE"]
  M2 -->|"NOT-READY (source unreachable)"| DONE4["chốt tạm status: incomplete<br/>STATUS: DONE"]
  M2 -->|"NOT-READY (Critical FAIL)"| DONE5["báo user cần can thiệp tay<br/>STATUS: DONE"]

  style U fill:#d0ebff,stroke:#1971c2
  style NA1 fill:#ffe3e3,stroke:#e03131,stroke-width:2px
  style NA2 fill:#ffe3e3,stroke:#e03131,stroke-width:2px
  style NA3 fill:#ffe3e3,stroke:#e03131,stroke-width:2px
  style STOP fill:#ffe3e3,stroke:#e03131
  style SEGC fill:#ffe3e3,stroke:#e03131,stroke-width:2px
  style ASK fill:#fff3bf,stroke:#f08c00,stroke-width:2px
```

**Nguyên tắc:** cả 2 mode chỉ chốt khi **audit cuối đạt READY** (qua `Agent(kb-audit)`); Agent dừng ở
commit local, **người tự push + mở PR** (Hard Rule 8: không auto-merge). SAFETY CONTRACT 3 lớp (dry-run
→ backup-tag+stash → STOP-CONFIRM checklist) giữ NGUYÊN VĂN trong `agents/kb-upgrade.md`. `Agent(kb-upgrade)`
**chỉ được dispatch qua `Agent(...)` CHÍNH XÁC 2 cái**: `kb-generate`/`kb-audit` (block "⛔ CẤM" chặn gọi
tắt `Skill(kb-synthesize)` trực tiếp — phải đi qua `Agent(kb-generate)`, agent đó mới là nơi điều phối
skill con này, và giờ cũng tự chạy nội bộ phần scan + agent-context/dev-skills mà không cần agent con
`kb-scan`/`kb-wire-agent-context` riêng nữa). Xem `GUIDEBOOK §7–8`.

> **Đây chính là điểm đã sửa 1 bug thật (bubble-up `NEEDS_APPROVAL`).** Bản thiết kế cũ dispatch
> `Skill(kb-generate)` (không phải `Agent(kb-generate)`) ở U2 và M2.1-B — vì Skill chạy **INLINE trong
> context của bên gọi**, khi `Skill(kb-generate)` MODE INIT chạm gate `NEEDS_APPROVAL` (Bước 1/manifest-
> review — gần như chắc chắn chạm ở nhánh FOREIGN vì chưa có manifest), nội dung inline đó chỉ đạo "gọi
> `AskUserQuestion`" — nhưng `agents/kb-upgrade.md` là 1 subagent, **không bao giờ có tool này** dù
> frontmatter ghi gì, nên không có cách nào bubble-up câu hỏi đó ra ngoài. Giờ dispatch thẳng
> `Agent(kb-generate)`/`Agent(kb-audit)` (context CÔ LẬP MỚI, không phải inline): agent con tự trả về
> `STATUS: NEEDS_APPROVAL` + `CHECKPOINT` + `QUESTION` cho ĐÚNG agent cha (`kb-upgrade`), không có prose
> "gọi AskUserQuestion" nào bị lạc vào context của agent cha nữa — `kb-upgrade` PHẢI forward nguyên văn
> bằng rule bubble-up tường minh (`CHECKPOINT: nested:<agent-con>:<checkpoint gốc>`) tại **cả 5 điểm
> dispatch** (U1, U2, M2.1-B, M3.1, M4) thay vì tự hỏi hay tự đoán quyết định thay user. Xem block
> "⛔ CẤM" trong `agents/kb-upgrade.md` cho nguyên văn rule.

<!-- END: diagram-upgrade -->

---

## 9. Sync với PM/BA qua Drive

<!-- BEGIN: diagram-drive-sync -->

**Bạn nói:** "đẩy docs cho PM/BA đọc" → Agent chọn `/kb-push-to-drive`; "lấy REQ PM viết về" → `/kb-pull-from-drive`. **Hai module một chiều, đối xứng** (`_sync/drive/{outbound,inbound}`).

```mermaid
sequenceDiagram
  autonumber
  participant KB as Knowledge Base
  participant DRV as Agent(kb-drive)<br/>(1 Agent domain, 2 mode: PUSH/PULL)
  participant DR as Google Drive
  participant PM as PM / BA

  Note over KB,PM: MODE: PUSH — outbound KB → Drive (conflict: knowledge wins)
  KB->>DRV: /kb-push-to-drive dispatch Agent(kb-drive) "MODE: PUSH"
  DRV->>DR: đẩy business rule / flow / permission vào knowledge-from-code/
  DR-->>PM: PM/BA đọc

  Note over KB,PM: MODE: PULL — inbound Drive → KB (conflict: drive wins)
  PM->>DR: viết REQ (docx/xlsx) vào requirements-from-ba/
  DR->>DRV: /kb-pull-from-drive dispatch Agent(kb-drive) "MODE: PULL" → fetch
  DRV->>DRV: convert docx/xlsx → markdown
  DRV->>KB: import vào 09-requirements/ (PR draft, KHÔNG auto-merge)
```

**Lưu ý:** outbound KHÔNG sync convention/tech-stack/CI. Inbound tạo **PR draft** (người merge); REQ đã approved/linked mà xung đột → đẩy vào `.pending-conflicts/` cho người xử lý tay.

> **Ghi chú kiến trúc:** `/kb-push-to-drive` và `/kb-pull-from-drive` giờ là **Skill stub** — cả 2 cùng
> dispatch **1 Agent domain `Agent(kb-drive)`** (context CÔ LẬP riêng, gộp outbound+inbound vì đây là 2
> hướng của cùng 1 khả năng "Drive sync"), rẽ nhánh theo dòng `MODE: PUSH`/`MODE: PULL` đầu prompt, chạy
> trọn các Phase ở trên rồi relay SUMMARY cuối cho user; không có hard-gate mid-run nên KHÔNG cần vòng
> lặp checkpoint. Logic nghiệp vụ outbound/inbound (conflict rule, PR draft, `.pending-conflicts/`) không
> đổi — chỉ đổi NƠI chúng chạy (1 agent thay vì 2).

<!-- END: diagram-drive-sync -->

---

## 10. Điều khiển: Skill ↔ Agent ↔ Subagent (ai gọi được ai)

<!-- BEGIN: diagram-control-hierarchy -->

**Câu hỏi hay bị hiểu lầm:** *"Skill điều khiển Agent hay Agent điều khiển Skill?"* Câu trả lời đúng —
**không bên nào có agency cố định**; agency nằm ở **session đang chạy nó** (main session, hoặc 1 Agent
đã được dispatch). Cơ chế nền tảng của Claude Code (áp dụng chung, không riêng KB này):

| Sự thật nền tảng | Ý nghĩa |
|---|---|
| **Skill = instructions bị động**, không có context riêng | Khi 1 Skill được gọi (bởi main session HAY bởi 1 Agent), nội dung nó nạp **INLINE** vào context của bên gọi — KHÔNG tạo context mới. Nói "Skill gọi Agent" là nói tắt của "session đang chạy Skill đó tự dispatch Agent". |
| **`tools:` trong frontmatter Agent = hard allow-list**, gate CẢ `Skill` lẫn `Agent`/`Task` | Không khai `tools:` → Agent có full quyền mặc định. Khai tường minh mà thiếu `Skill`/`Agent` → Agent đó **không thể** gọi bất kỳ skill nào hay dispatch agent con nào — leaf-node tuyệt đối. |
| **`Skill` trong `tools:` là all-or-nothing** | KHÔNG có cú pháp `Skill(tên1, tên2)` để giới hạn theo tên (khác `Agent(...)`). Agent có `Skill` gọi được **bất kỳ** skill nào trong repo — giới hạn thực tế chỉ làm được bằng **PROMPT** (block "⛔ CẤM" trong file Agent), không phải platform. |
| **`Agent(tên1, tên2)` giới hạn ĐƯỢC theo tên** | Chỉ những agent con được liệt kê mới dispatch được — least-privilege thật, có enforcement. |
| **Subagent KHÔNG có `AskUserQuestion`** dù có liệt kê trong `tools:` | Không thể tự dừng hỏi user giữa 1 lần dispatch. Mọi gate duyệt-thật chỉ xảy ra TRƯỚC dispatch hoặc SAU khi Agent trả báo cáo cuối — xem cách sơ đồ 7/8 giải quyết bằng giao thức `STATUS: NEEDS_APPROVAL`. |
| **Độ sâu dispatch Agent bị giới hạn 5 tầng** tính từ main session | Agent ở tầng 5 không còn nhận được tool `Agent` nữa (chặn đệ quy vô hạn). Lý do phần nội bộ "Agent-context · Dev-skills · Refine" của `kb-generate` (Bước 3 refine) và M2.1-B (`kb-upgrade`) trong sơ đồ 7/8 **cố tình đọc code bằng `grep`/`Read` trực tiếp thay vì dispatch `kb-explore`** — giữ margin, tránh chạm trần. |

```mermaid
flowchart TB
  U["👤 User prompt"] --> M["🟦 Main session (Claude CLI)<br/>AGENCY ĐẦY ĐỦ — luôn có AskUserQuestion<br/>+ Skill (mọi skill) + Agent (mọi agent)"]

  M -->|"load INLINE<br/>(cùng context, không mới)"| SK["📄 Skill (.claude/skills/*)<br/>= instructions BỊ ĐỘNG, không agency<br/>đa số giờ là stub mỏng dispatch 1 Agent"]
  M -->|"dispatch<br/>(context CÔ LẬP MỚI)"| AGO["🧩 Orchestrator Agent (3 cái)<br/>kb-generate · kb-upgrade · kb-feature-task<br/>tools: +Skill (all-or-nothing) +Agent(scoped)"]
  M -->|"dispatch<br/>(context CÔ LẬP MỚI)"| WRAP["🛠️ Wrapper Agent (3 cái)<br/>kb-audit · kb-review · kb-drive (MODE PUSH/PULL)<br/>tools: scoped hẹp — KHÔNG có Skill; 1 cái có Agent(1 leaf) nội bộ"]
  M -->|"dispatch<br/>(context CÔ LẬP MỚI)"| LEAF["🍃 Leaf Agent (8 cái)<br/>kb-doctor·kb-explore·kb-navigator·kb-benchmark-judge<br/>kb-adr-author·kb-runbook-author·kb-traceability-auditor·kb-init<br/>tools: KHÔNG Skill, KHÔNG Agent"]

  AGO -->|"Skill(kb-synthesize)<br/>(giới hạn bằng PROMPT '⛔ CẤM', KHÔNG bằng platform —<br/>Skill tool kỹ thuật gọi được BẤT KỲ skill nào)"| SK2["kb-synthesize — skill nguyên tử<br/>DUY NHẤT chưa có Agent riêng"]
  AGO -->|"Agent(kb-audit, kb-review,<br/>kb-generate)<br/>SCOPE thật theo tên"| WRAP2["Đúng Agent được liệt kê<br/>(kb-upgrade→kb-generate,kb-audit;<br/>kb-generate→kb-audit (kb-scan/kb-wire-agent-context<br/>giờ chạy NỘI BỘ, không dispatch agent con nữa);<br/>kb-feature-task→kb-review)"]
  AGO -->|"Agent(kb-explore, kb-adr-author,<br/>kb-runbook-author, kb-benchmark-judge…)<br/>SCOPE thật theo tên"| LEAF2["Đúng Leaf Agent được liệt kê"]
  AGO -.->|"KHÔNG có AskUserQuestion<br/>→ kết thúc turn với STATUS: NEEDS_APPROVAL<br/>+ CHECKPOINT: nested:&lt;agent-con&gt;:&lt;checkpoint&gt;<br/>thay vì tự hỏi giữa chừng (FIX bug bubble-up)"| M

  WRAP -->|"kb-audit → Agent(kb-benchmark-judge)<br/>(1/3 wrapper có fan-out nội bộ)"| LEAF2
  WRAP -.->|"KHÔNG hard-gate mid-run đã biết<br/>(rule bubble-up ghi PHÒNG HỜ nếu có gate tương lai)"| M

  LEAF -->|"KHÔNG THỂ dispatch/gọi gì cả"| STOP["⛔ terminal — leaf-node tuyệt đối"]

  style M fill:#d0ebff,stroke:#1971c2,stroke-width:2px
  style AGO fill:#ffe8cc,stroke:#e8590c,stroke-width:2px
  style WRAP fill:#e5dbff,stroke:#7048e8,stroke-width:2px
  style WRAP2 fill:#e5dbff,stroke:#7048e8,stroke-width:2px
  style LEAF fill:#d3f9d8,stroke:#2f9e44
  style LEAF2 fill:#d3f9d8,stroke:#2f9e44
  style SK fill:#fff3bf,stroke:#f08c00
  style SK2 fill:#fff3bf,stroke:#f08c00
  style STOP fill:#ffe3e3,stroke:#e03131,stroke-width:2px
```

**`tools:` thật của cả 14 Agent trong repo này** (nguồn sự thật — đọc frontmatter, đừng suy đoán):

| Agent | `tools:` | Vai trò |
|---|---|---|
| `kb-generate` | `Read,Glob,Grep,Bash,Edit,Write,Skill,Agent(kb-explore,kb-adr-author,kb-runbook-author,kb-audit)` | Orchestrator (3) |
| `kb-upgrade` | `Read,Glob,Grep,Bash,Edit,Write,Skill,Agent(kb-generate,kb-audit)` | Orchestrator (3) |
| `kb-feature-task` | `Read,Glob,Grep,Bash,Edit,Write,Skill,Agent(kb-explore,kb-adr-author,kb-runbook-author,kb-review)` | Orchestrator (3) |
| `kb-audit` | `Read,Glob,Grep,Bash,Agent(kb-benchmark-judge)` | Wrapper (3) — bọc `.claude/skills/kb-audit` cũ |
| `kb-review` | `Read,Glob,Grep,Bash` (không Skill/Agent) | Wrapper (3) — bọc `.claude/skills/kb-review` cũ |
| `kb-drive` | `Read,Glob,Grep,Bash,Edit,Write,mcp__claude_ai_Google_Drive__create_file,mcp__claude_ai_Google_Drive__search_files,mcp__claude_ai_Google_Drive__download_file_content` | Wrapper (3) — gộp `.claude/skills/kb-push-to-drive`+`kb-pull-from-drive` cũ thành 1 Agent domain, rẽ nhánh `MODE: PUSH`/`MODE: PULL` |
| `kb-doctor`, `kb-explore`, `kb-navigator`, `kb-benchmark-judge` | `Read,Glob,Grep,Bash` (không Skill/Agent) | Leaf (8) — read-only |
| `kb-adr-author`, `kb-runbook-author`, `kb-init` | `Read,Glob,Grep,Bash,Edit,Write` (không Skill/Agent) | Leaf (8) — được ghi file nhưng vẫn không dispatch được ai |
| `kb-traceability-auditor` | `Read,Glob,Grep,Bash,Edit` (không Skill/Agent) | Leaf (8) |

> **`kb-scan`/`kb-wire-agent-context` KHÔNG còn là Agent riêng** (đã gộp THẲNG vào `agents/kb-generate.md`
> làm 2 phần nội bộ, chạy được qua `MODE: SCAN-ONLY`/`MODE: WIRE-ONLY`) — 2 skill stub cùng tên vẫn tồn
> tại, nhưng giờ dispatch `Agent(kb-generate)` kèm dòng `MODE:` tương ứng thay vì dispatch 1 agent riêng.

**Vì sao thiết kế này (least-privilege, đúng SOLID):** 3 Orchestrator Agent thật sự cần điều phối nhiều
bước dài (generate/upgrade/feature-task) mới được cấp `Skill`+`Agent(scoped)` đầy đủ; 3 Wrapper Agent
(mỗi cái = 1 domain hoàn chỉnh đủ nặng/đủ hay đứng standalone, chạy trong context cô lập — xem tiêu chí
"domain thật, không phải 1:1 skill↔agent máy móc" ở `CHANGELOG.md [Unreleased]`) chỉ cấp ĐÚNG tool
nghiệp vụ cần (1/3 có thêm `Agent(1 leaf)` để fan-out — `kb-audit`→`kb-benchmark-judge`; `kb-drive` gộp
2 hướng push/pull của cùng 1 khả năng "Drive sync" vào 1 Agent thay vì 2; `kb-scan`/`kb-wire-agent-context`
không còn là Wrapper Agent riêng nữa — 2 bước con của cùng pipeline "sinh KB" mà `kb-generate` vốn đã là
domain owner, tách Agent riêng là bọc dư 1 lớp không cần thiết); 8 Leaf Agent còn lại là "thợ chuyên biệt"
bị khoá cứng hoàn toàn (không `Skill`, không `Agent`) — giảm bề mặt kiểm soát, dễ audit (đồ thị gọi tĩnh,
liệt kê hết được), và **không phá vỡ hợp đồng read-only** của các Agent như
`kb-doctor`/`kb-explore`/`kb-navigator`/`kb-benchmark-judge` (chúng không thể tự ý gọi
`kb-commit`/`kb-push-to-drive` dù có side-effect skill nào tồn tại trong repo). **2 skill giữ nguyên
Skill thuần, không bọc Agent** vì có hard-gate riêng hoặc quá nhẹ để đáng bọc (quyết định với user):
`kb-synthesize` (hard-gate Bước 1 riêng, standalone hiếm, đã cô lập đúng khi qua `kb-generate` Segment
A/B) và `kb-commit` (nhẹ, luôn gọi trực tiếp bởi user, gate confirm giữa chừng không đáng Segment A/B).
`kb-which-service`/`kb-implement-from-req` cũng giữ Skill thuần (quá nhẹ, hoặc đã tự dispatch
`Agent(kb-feature-task)` cho phần nặng).

> Chi tiết đầy đủ hơn (kèm bối cảnh & lý do từng quyết định) đã được thảo luận và chốt khi refactor kiến
> trúc này — xem `CHANGELOG.md [Unreleased]` mục "Đảo mô hình Skill↔Agent" (refactor 1: 3 orchestrator),
> mục "bọc Agent cho skill mồ côi + fix bug bubble-up" (refactor 2: 6 wrapper + fix `kb-upgrade`), và mục
> "gộp Agent 1:1-với-skill thành domain agent thật" (refactor 3: 6 wrapper → 3 wrapper — `kb-drive` gộp
> push/pull, `kb-scan`/`kb-wire-agent-context` gộp thẳng vào `kb-generate`) + `agents/README.md`.

<!-- END: diagram-control-hierarchy -->

---

## 11. `scan-and-update.sh` — Bash orchestrator độc lập (7 bước thật)

<!-- BEGIN: diagram-scan-and-update-sh -->

**Câu hỏi:** *"`agents/scan-and-update.sh` chạy thật có bao nhiêu bước? Có khớp '5 mắt xích' hay không? Nó có phải là thứ CI thật sự đang gọi không?"*

> **Vì sao vẽ riêng sơ đồ này:** `scan-and-update.sh` là bản **twin CI-friendly, độc lập với Agent** của
> cùng pipeline scan mà `Agent(kb-generate)` chạy nội bộ ở sơ đồ 7 (mục "[Nội bộ] Bước 0-3") — nhưng đọc
> đúng code (`agents/scan-and-update.sh`, 165 dòng) cho thấy nó **KHÔNG chỉ 5 bước** như prose ở mọi nơi
> khác trong repo mô tả ("5 mắt xích": `scan-code → add-anchors → gen-knowledge → diff-manifest →
> validate`, khớp đúng `agents/kb-generate.md` Bước 3.1–3.5) — bản thân file `.sh` tự đánh số `Step 1/7`
> … `Step 7/7` trong log của chính nó, thêm **2 bước KHÔNG nằm trong "5 mắt xích" canonical**: archive
> snapshot có ngày (Step 2/7) và rebuild `kb-graph` (Step 7/7 — thêm sau khi vá bug path-mismatch, xem
> `CHANGELOG.md` mục "Wire scan JSON vào luồng build của `kb-graph`"). Trước sơ đồ này, không file nào vẽ
> luồng thật của riêng script `.sh` — `GUIDEBOOK.md` từng mô tả nó bằng đúng câu "5 mắt xích" (thiếu 2
> bước), nay đã sửa lại để trỏ sang sơ đồ này.

```mermaid
flowchart TB
  START(["./agents/scan-and-update.sh<br/>[--dry-run] [--service &lt;id&gt;]"]) --> PRE["Pre-flight — pyyaml có sẵn?<br/>+ 5 script con tồn tại<br/>(scan-code·add-anchors·gen-knowledge·diff-manifest·validate-manifest)"]
  PRE --> S1["Step 1/7 — scan-code.py --json<br/>→ _meta/snapshots/latest.json<br/>(LUÔN chạy, kể cả --dry-run)"]
  S1 --> D1{"--dry-run?"}
  D1 -->|không| S2["Step 2/7 — cp latest.json →<br/>_meta/snapshots/YYYY-MM-DD.json<br/>(archive có ngày)"]
  D1 -->|có| S2X["Step 2/7 — SKIP archive<br/>(chỉ cảnh báo, không ghi file)"]
  S2 --> S3
  S2X --> S3["Step 3/7 — add-anchors.py<br/>--scan latest.json [--dry-run]<br/>= mắt xích 2/5 canonical"]
  S3 --> S4["Step 4/7 — gen-knowledge.py<br/>--scan latest.json [--service id] [--dry-run]<br/>= mắt xích 3/5 canonical"]
  S4 --> S5["Step 5/7 — diff-manifest.py<br/>--snapshot latest.json --json<br/>→ drift-report.json<br/>= mắt xích 4/5 canonical"]
  S5 --> S6["Step 6/7 — validate-manifest.sh<br/>capture VALIDATE_RC (0|1), KHÔNG abort ngay<br/>= mắt xích 5/5 canonical"]
  S6 --> S7["Step 7/7 — kb_tools.graph.cli build<br/>--scan latest.json → _meta/graph/<br/>NON-FATAL nếu lỗi (graph là accelerator dẫn xuất)"]
  S7 --> SUM["In Summary: tổng drift từ drift-report.json<br/>+ cảnh báo riêng nếu --dry-run"]
  SUM --> EXIT["exit $VALIDATE_RC<br/>(mã thoát = kết quả Step 6 — Step 7 KHÔNG bao giờ đổi mã thoát)"]

  style START fill:#d0ebff,stroke:#1971c2
  style S6 fill:#ffe8cc,stroke:#e8590c,stroke-width:2px
  style S7 fill:#e5dbff,stroke:#7048e8,stroke-width:2px
  style EXIT fill:#d3f9d8,stroke:#2f9e44
  style D1 fill:#fff3bf,stroke:#f08c00
```

**So khớp với "engine đang chạy thật" (không chỉ đọc code `.sh` một mình):**

| Câu hỏi | Kết quả verify | Nguồn |
|---|---|---|
| `.sh` script có đúng 5 bước như prose mọi nơi nói không? | **Không — 7 bước thật.** 5 bước canonical (Step 1,3,4,5,6) khớp đúng `agents/kb-generate.md` Bước 3.1–3.5; Step 2 (archive) và Step 7 (`kb-graph build`) là 2 bước script-only, không có trong "5 mắt xích" ở bất kỳ file nào khác | `agents/scan-and-update.sh:63,83,93,100,108,116,137` |
| `Agent(kb-generate)` (thứ `/kb-generate` thật sự dispatch) có tự rebuild `kb-graph` sau khi scan như Step 7/7 không? | **Không.** `agents/kb-generate.md` Bước 3 dừng ở 3.5 Validate — không gọi `kb-graph build`. Graph chỉ được rebuild **lazy** khi `kb-explore` phát hiện STALE lúc cần tầng topology | `agents/kb-generate.md:511-596` (không có `graph.cli build`); `agents/kb-explore.md:96` (nhánh `"thiếu / stale"| BUILD["kb-graph build"]`) |
| `.gitlab-ci.yml` có thật sự gọi `scan-and-update.sh` không (dù nhiều nơi gọi nó là "CI-friendly")? | **Không.** Job `kb:drift` gọi thẳng `scan-code.py` + `diff-manifest.py` (2 script con), KHÔNG qua wrapper `.sh`. Script này là tiện ích **chạy tay / độc lập Agent**; "CI-friendly" mô tả *khả năng* dùng trong CI (idempotent, có mã thoát đúng), không phải một bước CI thật đang wire | `.gitlab-ci.yml` job `kb:drift` |

**Vì sao có 2 bước lệch khỏi "5 mắt xích":**
- **Step 2 (archive snapshot có ngày):** giữ lịch sử scan qua thời gian để so sánh drift theo mốc — `Agent(kb-generate)` không cần bước này vì checkpoint `kb-sync-state.yml` đã tự ghi `scanned_at_commit` mỗi lần chạy.
- **Step 7 (`kb-graph build`):** thêm sau khi vá bug path-mismatch (`_meta/state/scan.json` cũ vs `_meta/snapshots/latest.json` thật — xem `CHANGELOG.md` mục "Wire scan JSON vào luồng build của `kb-graph`") để **ai chạy `.sh` thủ công** có graph fresh ngay, không phải đợi `kb-explore` build lazy ở lần dùng đầu tiên.

**Không đổi hành vi nào của `Agent(kb-generate)` hay CI** — sơ đồ này chỉ vẽ đúng luồng đã có sẵn trong
`agents/scan-and-update.sh`, và sửa 1 chỗ prose lỗi thời (`GUIDEBOOK.md`) từng mô tả sai số bước.

<!-- END: diagram-scan-and-update-sh -->

---

## Conventions

- **File này là ENGINE-meta, KHÔNG phải diagram của dự án.** Nó vẽ chính engine của KB (upstream sở hữu, upgrade lấy bản mới) → sống ở `docs/engine/` chứ không nằm trong `diagrams/` (folder DATA, dành cho luồng feature của hệ được tài liệu hoá) và KHÔNG đăng ký ở `_meta/manifest.yml#diagrams` (index đó chỉ dành cho diagram dự án).
- Mỗi sơ đồ có anchor `<!-- BEGIN/END: diagram-<slug> -->` để tham chiếu ổn định qua reorg.
- Ưu tiên Mermaid (render inline trên GitLab; mở thư mục `docs/engine/` là README này tự render).
- Khi thêm folder/skill mới vào engine → cập nhật sơ đồ **1. Bản đồ tương tác folder** cho khớp (đồng thời với `GUIDEBOOK §2.2`).
