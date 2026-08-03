# Knowledge Base

> **Knowledge Base (KB) engine** — một scaffold dùng chung, project-agnostic, biến source code thành một lớp tài liệu **curated, máy-đọc-được** (kiến trúc, convention, domain, integration, security, deploy, requirements) để engineer, agent và PM/BA cùng có **một nguồn sự thật duy nhất**.
>
> **Trạng thái:** đây là bản template — mọi file mang token `{{PLACEHOLDER}}` bạn điền cho dự án của mình. Engine hiện tại: **v1.5.0**.

> **Hai cửa vào:**
> - 👤 **Người (bạn):** file này — giới thiệu, cài đặt, quick start, cấu trúc, cách dùng.
> - 🤖 **Agent (Claude Code):** [`CLAUDE.md`](./CLAUDE.md) — operating manual, routing table, hard rules, danh sách skill.
>
> **Muốn hiểu sâu hơn?**
> - 📖 [`GUIDEBOOK.md`](./GUIDEBOOK.md) — bức tranh toàn cảnh bằng chữ: cấu trúc, lifecycle (gen → sync → audit → upgrade), mọi skill/agent, và "tại sao" của thiết kế.
> - 🗺️ [`docs/engine/README.md`](./docs/engine/README.md) — **System Overview**: 10 sơ đồ Mermaid mô tả các folder tương tác ra sao + mọi luồng KB (thêm/sửa/xóa feature, search, generate/sync, upgrade, Drive sync). Bắt đầu ở đây nếu bạn thích trực quan.

---

## Mục lục

1. [Giới thiệu dự án](#1-giới-thiệu-dự-án)
2. [Yêu cầu & Cài đặt](#2-yêu-cầu--cài-đặt)
3. [Quick start](#3-quick-start)
4. [Kiến trúc & cấu trúc repo](#4-kiến-trúc--cấu-trúc-repo)
5. [Các khái niệm cốt lõi](#5-các-khái-niệm-cốt-lõi)
6. [Cách dùng hằng ngày — skills & agents](#6-cách-dùng-hằng-ngày--skills--agents)
7. [Các luồng vận hành (workflows)](#7-các-luồng-vận-hành-workflows)
8. [Onboard / Upgrade — luồng chi tiết](#8-onboard--upgrade--luồng-chi-tiết)
9. [Scan pipeline & Code-intelligence graph](#9-scan-pipeline--code-intelligence-graph)
10. [Placeholder convention](#10-placeholder-convention)
11. [House rules](#11-house-rules)
12. [Bản đồ tài liệu](#12-bản-đồ-tài-liệu)
13. [Owner & Contributors](#13-owner--contributors)

---

## 1. Giới thiệu dự án

**KB này là gì:** một bản **tóm tắt có cấu trúc, máy-đọc-được, về cách một hệ thống phần mềm vận hành** — KHÔNG phải bản thân mã nguồn. Source code sống ở repo code (thường nằm *cạnh* KB này). **Code là source of truth**; KB là lớp tài liệu curated bên trên, được sinh/đồng bộ tự động từ code và bổ sung tri thức nghiệp vụ (REQ / business rule / ADR) mà code không tự nói ra.

**Vì sao tồn tại:**
- Để agent (và người) trả lời nhanh *"X hoạt động thế nào / ai sở hữu Y / thêm feature Z ở đâu"* mà không phải đọc lại toàn bộ source mỗi lần.
- Để tri thức nghiệp vụ (tại sao làm thế này, REQ nào, business rule nào) **không bị mất** khi người rời dự án.

**Điểm khác biệt:**
- **Máy-đọc-được** — `_meta/manifest.yml` là index trung tâm; mọi câu hỏi đa-file bắt đầu ở đó.
- **Sinh từ code, không viết tay** — scanner (`kb_tools/`, tree-sitter AST cho C#/.NET + regex fallback) quét code và điền các vùng anchor `scan-*`, giữ doc luôn khớp code.
- **Deterministic & có gác cổng** — `/kb-audit` chấm điểm cấu trúc không cần LLM (Panel A), CI thật (`.gitlab-ci.yml`) chặn MR khi drift/vi phạm rule.
- **Nâng cấp được** — là scaffold dùng chung: nhiều team clone về, đi nhánh riêng, điền DATA của mình; khi upstream nâng **ENGINE** thì kéo về qua `/kb-upgrade` mà **không mất tri thức team** (ranh giới ENGINE vs DATA — xem [§5](#5-các-khái-niệm-cốt-lõi)).

> Chi tiết triết lý & phạm vi: [`GUIDEBOOK.md §1`](./GUIDEBOOK.md#1-kb-này-là-gì--và-không-là-gì).

---

## 2. Yêu cầu & Cài đặt

### 2.1 Yêu cầu

| Thành phần | Version / Ghi chú |
|-----------|-------------------|
| **Python** | ≥ 3.12 (scanner engine `kb_tools/` target `py312`) |
| **Git** | Bất kỳ bản gần đây — KB đi **branch-based** theo `main` (xem [§3](#3-quick-start)) |
| **Claude Code** | CLI / IDE extension — nơi chạy các skill `/kb-*` |
| `yq` + `ajv` | Cho `validate-manifest.sh` (validate manifest theo JSON Schema) |
| `tree-sitter` grammars | *Tùy chọn* — chỉ cần khi scan AST C#/.NET; các stack khác dùng regex fallback |

### 2.2 Cài đặt

```bash
# 1. Clone KB (chính là bản engine + scaffold đầy đủ)
git clone <this-repo> my-project-knowledge && cd my-project-knowledge

# 2. (Tùy chọn) Cài kb_tools ở chế độ editable để có CLI kb-scan / kb-diff-manifest / kb-benchmark / kb-graph
python3 -m pip install -e .
#    Không muốn pip install? Các script _meta/scripts/*.py là shim mỏng tự thêm KB root vào
#    sys.path nên chạy được từ checkout trần (CI lightweight dùng cách này).

# 3. (Tùy chọn) Cài công cụ validate manifest
#    macOS:  brew install yq && npm i -g ajv-cli
#    Linux:  xem hướng dẫn của yq / ajv-cli tương ứng
```

> Không cần cài gì thêm để **dùng** KB qua Claude Code: mở Claude Code trong thư mục KB rồi gõ skill (hoặc mô tả tự nhiên). Việc cài `kb_tools` chỉ cần khi bạn muốn chạy CLI trực tiếp ngoài skill.

---

## 3. Quick start

> **Nguyên tắc version:** luôn clone KB từ Git nhánh `main`, đi **branch-based** (KHÔNG tag-based), pin version ở `_meta/versions/kb-version.yml`. Tạo nhánh data riêng (vd `data/platform-A`) để tri thức đã tích luỹ không bị đụng khi kéo engine mới từ `main` về.

**Bạn đang ở tình huống nào?**

- 🆕 **Chưa có KB** — gen lần đầu từ code → **onboard**, dùng **`/kb-generate`** (MODE INIT).
- ♻️ **Đã có KB cũ / KB format lạ** — nâng version hoặc migrate → **upgrade**, dùng **`/kb-upgrade`** (skill **tự nhận diện** mode).

### Onboard (chưa có KB) — 4 bước

```bash
# 1. Clone & personalize IN PLACE (thay placeholder, pin engine version)
git clone <this-repo> my-project-knowledge && cd my-project-knowledge
./scripts/init-knowledge.sh \
  --name "My Project" \
  --code MYP \
  --owner-email lead@example.com

# 2. Mở Claude Code trong thư mục KB, sinh docs từ source code rồi verify
/kb-generate     # scan code repos -> sinh docs
/kb-audit        # benchmark & xác minh KB (VERDICT TỔNG: KB READY?)

# 3. Commit KB đã khởi tạo
git add -A && git commit -m "chore: init knowledge base for My Project"
```

Chạy `./scripts/init-knowledge.sh --help` để xem mọi flag; bỏ trống để chạy interactive prompt. Muốn walkthrough có agent dẫn dắt từng mục → [`agents/kb-init.md`](./agents/kb-init.md).

### Upgrade (đã có KB)

```bash
# Mở Claude Code trong KB rồi gõ (hoặc mô tả tự nhiên để skill auto-trigger):
/kb-upgrade      # tự detect MIGRATE vs UPGRADE, đưa KB lên bản mới nhất
```

> Cả hai luồng đều kết thúc bằng **`/kb-audit`** với **VERDICT TỔNG (KB READY?)** — chưa READY thì skill tự lặp audit → vá → audit cho tới khi đủ (hoặc chỉ còn `TODO (cần BA)`). Luồng chi tiết + 3 trường hợp migrate → [§8](#8-onboard--upgrade--luồng-chi-tiết).

> 💡 **Không cần nhớ tên skill** — cứ mô tả điều muốn làm bằng ngôn ngữ tự nhiên ("chưa có KB, scan code giúp tôi", "nâng cấp KB lên bản mới"); Agent tự khớp trigger và gọi đúng skill. Xem [`docs/engine/README.md §0`](./docs/engine/README.md#0-bạn-chỉ-cần-mô-tả--agent-tự-chọn-skill).

---

## 4. Kiến trúc & cấu trúc repo

Bức tranh nhanh: **người/agent** vào bằng prompt tự nhiên → **Agent** khớp intent, gọi `/kb-*` skill hoặc dùng routing table → mọi thứ neo về **`_meta/manifest.yml`** (trái tim máy-đọc) → manifest trỏ tới taxonomy 00–14, `services/`, `docs/features/`… **`kb_tools/`** chỉ *đọc* code và *ghi* vào vùng anchor trong `services/`.

> 🗺️ Sơ đồ tương tác folder đầy đủ (bản đồ folder + trái tim manifest + ranh giới ENGINE/DATA): [`docs/engine/README.md §1`](./docs/engine/README.md#1-bản-đồ-tương-tác-folder). Giải thích từng thư mục bằng chữ: [`GUIDEBOOK.md §2`](./GUIDEBOOK.md#2-cấu-trúc-repo--mỗi-thư-mục-là-gì-vì-sao-có).

### 4.1 Taxonomy 00–14 + runbooks (tri thức ổn định, ở root)

| # | File | Điền gì |
|---|------|---------|
| 00 | [`00-glossary.md`](./00-glossary.md) | Thuật ngữ, viết tắt, domain vocabulary |
| 01 | [`01-architecture.md`](./01-architecture.md) | Service map, transport, persistence, tóm tắt observability |
| 02 | [`02-tech-stack.md`](./02-tech-stack.md) | Version pin, lý do chọn, gotcha |
| 03 | [`03-conventions.md`](./03-conventions.md) | Layering, naming, route, test, commit |
| 04 | [`04-business-domain.md`](./04-business-domain.md) | Bounded context, aggregate, business rule |
| 05 | [`05-flows.md`](./05-flows.md) | Luồng E2E (login, sync, notification…) + pair với `diagrams/` |
| 06 | [`06-integrations.md`](./06-integrations.md) | Hệ thống ngoài mình tích hợp |
| 07 | [`07-security-permissions.md`](./07-security-permissions.md) | Auth, token, secret, cây permission |
| 08 | [`08-deployment-cicd.md`](./08-deployment-cicd.md) | Môi trường, CI, deploy, rollback |
| 09 | [`09-requirements/`](./09-requirements/) | REQ / BR / UC / US + traceability matrix |
| 10 | [`10-adr/`](./10-adr/) | Architecture Decision Records (1 file / ADR) |
| 11 | [`11-observability.md`](./11-observability.md) | SLO/SLI, log/metric/trace, dashboard, alert |
| 12 | [`12-api-catalog.md`](./12-api-catalog.md) | Catalog API/event cross-service (auto-populate) |
| 13 | [`13-data-dictionary.md`](./13-data-dictionary.md) | Inventory bảng/cột, cờ PII |
| 14 | [`14-events.md`](./14-events.md) | Catalog event/topic async, schema, retry |
| — | [`runbooks/`](./runbooks/) | Ứng phó sự cố (1 file / RB-NNN) |

### 4.2 Lớp máy-đọc (`_meta/`)

| Path | Vai trò |
|------|---------|
| [`_meta/manifest.yml`](./_meta/manifest.yml) | **Index của cả KB** — services, bounded contexts, features, externals. Bắt đầu mọi câu hỏi đa-file ở đây. |
| [`_meta/manifest.schema.json`](./_meta/manifest.schema.json) | JSON Schema cho manifest |
| [`_meta/config/`](./_meta/config/) | `scan-config.yml` — wire KB vào codebase thật (`code_root` + `services[]`) |
| [`_meta/benchmark/`](./_meta/benchmark/) | `kb-expectations.yml` — chuẩn chấm điểm `/kb-audit` (mang `suite_version` = engine version) |
| [`_meta/versions/`](./_meta/versions/) | `kb-version.yml` — pin ENGINE version + lịch sử upgrade |
| [`_meta/state/`](./_meta/state/) | Checkpoint scan/sync + run-log của `/kb-generate` |
| [`_meta/scripts/`](./_meta/scripts/) | Engine pipeline dùng chung (validate, add-anchors, gen, diff, benchmark…) |
| [`_meta/graph/`](./_meta/graph/) | Knowledge graph phẳng (nodes/edges JSONL) do `kb-graph` dựng — **derived artifact, gitignored** (xem [§9](#9-scan-pipeline--code-intelligence-graph)) |

### 4.3 Thư mục chức năng & engine

| Path | Là gì |
|------|-------|
| [`services/`](./services/) | Deep-dive từng service (file map, API, anchor `scan-*`) — điền 1 lần / service |
| [`docs/`](./docs/) | `docs/features/*` (feature doc E2E), `docs/benchmark.md` (rubric), `docs/engine/` (System Overview — doc ENGINE-meta) |
| [`diagrams/`](./diagrams/) | Sơ đồ Mermaid **của hệ thống được tài liệu hoá** (sequence/state/flow). Overview của *chính engine* nằm ở `docs/engine/`, không phải đây. |
| [`playbooks/`](./playbooks/) | How-to recipe (add-feature, add-rpc-method, ef-migration) |
| [`agents/`](./agents/) | Định nghĩa subagent Claude Code + `scan-and-update.sh` (orchestrator CI-friendly) |
| [`kb_tools/`](./kb_tools/) | Python package: scanner engine (tree-sitter AST + regex fallback) + CLI |
| [`tests/`](./tests/) | Pytest deterministic (golden fixtures, AST↔regex parity, upgrade-safety, cross-file-sync) — bảo vệ tính "no-LLM" của Panel A |
| [`_templates/`](./_templates/) | Template fill-in-the-blank cho service/feature/ADR/runbook/workdocs + per-repo dev skills |
| [`_sync/`](./_sync/) | Bridge sync với PM/BA — `_sync/drive/{outbound,inbound}` (transport: Google Drive MCP) |
| [`workdocs/`](./workdocs/) | Scratchpad per-task (plan/todos/log/test-guide/handoff) — ephemeral, giữ 2–4 tuần |
| [`scripts/`](./scripts/) | Script top-level (gồm `init-knowledge.sh`) |
| `pyproject.toml` | Đóng gói `kb_tools` + config `pytest`/`ruff`/`mypy` |
| [`AUTOMATION.md`](./AUTOMATION.md) | Chi tiết workflow agent (anchor, manifest, CHANGELOG, workdocs) — must-read cho agent |
| [`CHANGELOG.md`](./CHANGELOG.md) | Change log (Keep a Changelog) |

---

## 5. Các khái niệm cốt lõi

Bốn ý cần nắm trước khi chạm KB (đầy đủ ở [`GUIDEBOOK.md`](./GUIDEBOOK.md)):

- **Manifest là trái tim.** [`_meta/manifest.yml`](./_meta/manifest.yml) là index máy-đọc map *feature → owning service → file tri thức*. Câu hỏi trải nhiều file → bắt đầu ở đây. ([GUIDEBOOK §2.3](./GUIDEBOOK.md#23-meta--lớp-máy-đọc-trái-tim-của-kb))

- **Anchor block = vùng máy-sở-hữu.** Trong `services/<id>.md` và `12-api-catalog.md`, vùng giữa `<!-- BEGIN: scan-* -->` / `<!-- END: scan-* -->` do scanner sinh — **KHÔNG sửa tay** (chạy lại scan để regenerate). Văn xuôi ngoài anchor là của người. ([GUIDEBOOK §3](./GUIDEBOOK.md#3-cơ-chế-anchor--vì-sao-quan-trọng))

- **Ranh giới ENGINE vs DATA.** Vì KB là scaffold dùng chung được nâng cấp theo thời gian, mọi path chia 3 nhóm: **ENGINE** (upstream sở hữu — scripts/skills/rubric/templates), **DATA** (team sở hữu, phải sống sót upgrade — manifest/services/docs/REQ/ADR…), **MIXED** (merge thông minh — 00-14, README, CLAUDE.md…). Kẻ ranh giới này để pull engine mới **không mất tri thức team**. ([GUIDEBOOK §7](./GUIDEBOOK.md#7-ranh-giới-engine-vs-data-nền-tảng-cho-upgrade))

- **3 trục version — đừng lẫn:** `kb-version.yml#engine_version` (team ↔ upstream), `kb-sync-state.yml` (team ↔ codebase của họ — gen/sync docs tới commit nào), `manifest.yml#version` (version nội dung manifest). Ba trục chạy độc lập. ([GUIDEBOOK §8](./GUIDEBOOK.md#8-ba-trục-version--đừng-lẫn-điểm-dễ-nhầm-nhất))

---

## 6. Cách dùng hằng ngày — skills & agents

Mở Claude Code trong KB rồi gõ `/<skill>` (hoặc mô tả tự nhiên để Agent tự chọn). Bảng "tôi nên gõ gì?":

| Bạn muốn | Skill / Agent |
|----------|---------------|
| Team MỚI — gen KB lần đầu từ code | `/kb-generate` (MODE INIT) |
| Team CŨ — nâng KB lên bản mới nhất | `/kb-upgrade` (tự detect migrate/upgrade) |
| Code đổi rồi, đồng bộ lại docs | `/kb-generate` (tự nhận SYNC) |
| Chấm điểm / độ hoàn thiện KB (VERDICT TỔNG) | `/kb-audit` |
| Code 1 feature/bug (task tự nhiên) | `/kb-feature-task <mô tả>` |
| Code từ REQ đã duyệt | `/kb-implement-from-req REQ-NNNN` |
| Feature này thuộc service nào? | `/kb-which-service <mô tả>` |
| Hiểu 1 phần code (định vị, call chain, impact) | agent `kb-explore` |
| Hỏi-đáp cross-file có citation | agent `kb-navigator` |
| Kiểm tra diff trước khi commit | `/kb-review` |
| Tạo commit (Conventional Commits) | `/kb-commit` |
| Đẩy docs cho PM/BA đọc / lấy REQ về | `/kb-push-to-drive` · `/kb-pull-from-drive` |

> Danh sách skill/agent canonical + mô tả đầy đủ: [`CLAUDE.md §5`](./CLAUDE.md#5-subagents--skills-this-repo). Cách dùng + ví dụ theo nhóm chức năng: [`GUIDEBOOK.md §4`](./GUIDEBOOK.md#4-skills--gọi-bằng-tên-kèm-ví-dụ) (skills) & [`§5`](./GUIDEBOOK.md#5-agents--agentsmd-subagent-chuyên-biệt) (agents).
>
> ⚠️ **Chỉ 2 skill được sửa source code:** `/kb-feature-task` và `/kb-implement-from-req`. Mọi skill/agent khác chỉ đọc code và ghi trong KB (Hard Rule 3).

---

## 7. Các luồng vận hành (workflows)

Mọi luồng KB được vẽ thành sơ đồ Mermaid ở **[`docs/engine/README.md`](./docs/engine/README.md)** (System Overview) — không lặp lại ở đây:

| Luồng | Xem |
|-------|-----|
| Prompt tự nhiên → Agent chọn skill | [§0](./docs/engine/README.md#0-bạn-chỉ-cần-mô-tả--agent-tự-chọn-skill) |
| Bản đồ tương tác folder | [§1](./docs/engine/README.md#1-bản-đồ-tương-tác-folder) |
| Thêm / Sửa / Xóa feature | [§2–4](./docs/engine/README.md#2-thêm-feature-add) |
| Vòng đời 1 feature (state machine) | [§5](./docs/engine/README.md#5-vòng-đời-1-feature-state-machine) |
| Search / hỏi-đáp | [§6](./docs/engine/README.md#6-search--hỏi-đáp) |
| Generate / Sync KB từ code | [§7](./docs/engine/README.md#7-generate--sync-kb-từ-code) |
| Upgrade / Migrate engine | [§8](./docs/engine/README.md#8-upgrade--migrate-engine) |
| Sync với PM/BA qua Drive | [§9](./docs/engine/README.md#9-sync-với-pmba-qua-drive) |

Còn luồng nghiệp vụ **của hệ thống bạn tài liệu hoá** (login, thanh toán, đồng bộ…) sống ở [`05-flows.md`](./05-flows.md) + [`diagrams/`](./diagrams/), lifecycle tổng thể ở [`GUIDEBOOK.md §10`](./GUIDEBOOK.md#10-lifecycle--vòng-đời-điển-hình).

---

## 8. Onboard / Upgrade — luồng chi tiết

> Tóm tắt lệnh ở [§3](#3-quick-start). Mục này là sơ đồ đầy đủ + 3 trường hợp migrate.

```mermaid
flowchart TD
    A([Bắt đầu dùng Knowledge Base]) --> B["Clone KB từ Git<br/>Nhánh main"]

    B --> C["Nguyên tắc version KB"]
    C --> C1["Đi branch base theo main"]
    C --> C2["Không đi tag-based"]
    C --> C3["Pin version được quản lý bằng file yml/json"]

    C1 --> D{"Chọn mode sử dụng KB"}

    D -->|Onboard / Init| E["Code base chưa từng chạy scan KB"]
    E --> E1["Đứng ở folder platform<br/>Nơi có cả KB + các git repo"]
    E1 --> E2["Mở Claude"]
    E2 --> E3["Chạy skill /kb-generate:<br/>gen cho tôi KB các service /portal-service, /api-service,<br/>sau khi chạy xong hãy dùng skill kb-audit"]
    E3 --> Z["Chạy KB-AUDIT"]

    D -->|Upgrade KB| F["Dự án đã từng có KB hoặc cần migrate KB"]
    F --> F1["Clone KB mới từ Git"]
    F1 --> F2["Nên tạo nhánh data/platform-A"]
    F2 --> F3["Dữ liệu đã tích luỹ không bị đụng<br/>KB-main dùng để upgrade"]

    F3 --> G{"Trường hợp Upgrade"}

    G -->|TH1| H["Dự án cũ đã từng chạy KB cũ<br/>Đóng file ZIP, cấu trúc tương đồng"]
    H --> H1["Trong platform có:<br/>1 folder KB mới từ Git<br/>1 folder KB cũ đã từng chạy"]
    H1 --> H2["Chạy skill /kb-upgrade:<br/>migrations KB cũ '/path folder migrations cũ'<br/>sang '/path folder migrations mới vừa clone từ git',<br/>sau khi hoàn thành hãy dùng skills kb-audit"]
    H2 --> Z

    G -->|TH2| I["Trước đó đã dùng Git KB<br/>Chỉ upgrade từ version cũ lên version mới nhất"]
    I --> I1["Chạy skill /kb-upgrade:<br/>hãy nâng cấp versions theo KB mới nhất,<br/>sau khi hoàn thành hãy dùng skills kb-audit"]
    I1 --> Z

    G -->|TH3| J["Migration từ format KB lạ<br/>Ép sang KB mới theo chuẩn audit"]
    J --> J1["Dùng cách TH1"]
    J1 --> Z

    Z --> K([Hoàn tất])
```

### 8.1 Onboard / Init — code base chưa từng chạy scan KB

Đứng ở folder platform (có cả KB + các repo code), mở Claude, chạy skill **`/kb-generate`** (hoặc mô tả tự nhiên):

```
/kb-generate — gen cho tôi KB các service /portal-service, /api-service,
sau khi chạy xong hãy dùng skill kb-audit
```

### 8.2 Upgrade KB — dự án đã có KB hoặc cần migrate

Luôn **clone KB mới từ Git** trước (đi theo Git, không giải nén ZIP), nên đi ra nhánh riêng như `data/platform-A`. Có 3 trường hợp, đều dùng skill **`/kb-upgrade`** (skill **tự nhận diện** mode):

- **TH1 — dự án cũ đã chạy KB cũ (ZIP, cấu trúc tương đồng):** trong platform có 1 folder KB mới (Git) + 1 folder KB cũ. Chạy:
  ```
  /kb-upgrade — migrations KB cũ '/path folder migrations cũ' sang
  '/path folder migrations mới vừa clone từ git', sau khi hoàn thành hãy dùng skills kb-audit
  ```
- **TH2 — đã dùng Git KB, chỉ nâng version (đơn giản nhất):** từ version cũ lên mới nhất. Chạy:
  ```
  /kb-upgrade — hãy nâng cấp versions theo KB mới nhất,
  sau khi hoàn thành hãy dùng skills kb-audit
  ```
- **TH3 — migrate từ format KB lạ:** ép sang KB chuẩn của mình (theo chuẩn audit). Dùng **cách TH1** — skill tự salvage tri thức từ KB lạ rồi map về template chuẩn.

> Mọi trường hợp đều kết thúc bằng **`/kb-audit`** với **VERDICT TỔNG (KB READY?)** — chưa READY thì skill tự lặp audit → vá → audit cho tới khi đủ (hoặc chỉ còn `TODO (cần BA)`). Cơ chế `/kb-upgrade` 2-mode tự-detect: [`GUIDEBOOK.md §8`](./GUIDEBOOK.md#cơ-chế-kb-upgrade--2-mode-tự-detect-branch-based-merge-từ-main).

---

## 9. Scan pipeline & Code-intelligence graph

### 9.1 Scan pipeline — sinh docs từ code

Sau khi wire `_meta/config/scan-config.yml` trỏ vào code của bạn (thường `/kb-generate` lo hết), pipeline 5 mắt xích:

```bash
# 1. Scan source code → JSON inventory
./_meta/scripts/scan-code.py --json -o _meta/snapshots/latest.json
# 2. Đảm bảo mọi service doc có đủ anchor block
./_meta/scripts/add-anchors.py --scan _meta/snapshots/latest.json
# 3. Điền anchor từ scan
./_meta/scripts/gen-knowledge.py --scan _meta/snapshots/latest.json
# 4. Xem cái gì trong code nhưng thiếu trong manifest
./_meta/scripts/diff-manifest.py
# 5. Validate manifest + cross-check anchor
./_meta/scripts/validate-manifest.sh
```

> **Scan về rỗng?** `0 results` cho mọi service thường do sai `code_root` trong `scan-config.yml` (resolve tương đối theo KB root — KB thường nằm *cạnh* các repo). `scan-code.py` in cảnh báo stderr chỉ path sai; sửa `code_root` + `path` từng service rồi chạy lại. Một service rỗng lẻ → detector mismatch (framework/router-var/naming).
>
> Scanner đóng gói ở [`kb_tools/`](./kb_tools/); các `_meta/scripts/*.py` là shim mỏng gọi vào đây. **AST tree-sitter chỉ cho C#/.NET** hiện tại; Go/Python/TS/Angular/Flutter dùng regex fallback. Walkthrough có hướng dẫn pitfall: skill [`kb-scan`](./.claude/skills/kb-scan/SKILL.md).

### 9.2 Code-intelligence graph — `kb-graph` (topology-first, không SQL/daemon)

`kb-graph` chiếu [`_meta/manifest.yml`](./_meta/manifest.yml) (luôn) + scan JSON (tùy chọn) thành **graph phẳng** `_meta/graph/*.jsonl` để truy vấn **quan hệ**: service nào sở hữu feature, ai implement REQ, gRPC cross-service, blast-radius theo file, khe hở traceability. Đây là tầng tăng tốc mà agent [`kb-explore`](./agents/kb-explore.md) thử *trước* khi rơi về `grep`.

- **Topology only** — node là service/feature/requirement/endpoint/rpc/permission + edge KB đã biết. KHÔNG phải call-graph mức hàm (*"ai gọi hàm X"* vẫn cần `grep`).
- **Không SQL, không daemon** — query nạp JSONL vào RAM 1 lần gọi CLI rồi thoát; agent chỉ nhận câu trả lời ngắn (đó là điểm tiết kiệm token).
- **Derived artifact** — `_meta/graph/` gitignored; manifest + code vẫn là source of truth. Rebuild: `kb-graph build`. Query in cảnh báo freshness khi manifest đổi kể từ lần build.

```text
$ kb-graph trace requirement:REQ-0001 --direction in
requirement:REQ-0001 → feature:ticket.comment

$ kb-graph neighbors feature:ticket.comment
  ──► OWNED_BY       service:ticket
  ──► EXPOSES        endpoint:ticket:POST /tickets/{id}/comments   [TicketController.cs]
  ──► REQUIRES_PERM  permission:Ticket.Comment.Create
```

**Lệnh:** `kb-graph build | stats | search | neighbors | trace | impact | orphans` (`--json` cho máy đọc). Node/edge model: [`_meta/graph/README.md`](./_meta/graph/README.md). Routing rule agent theo: [`agents/kb-explore.md`](./agents/kb-explore.md). Sơ đồ build & decision-flow: [`docs/engine/README.md §6`](./docs/engine/README.md#6-search--hỏi-đáp).

---

## 10. Placeholder convention

Mọi file scaffold dùng token `{{UPPER_SNAKE_PLACEHOLDER}}`. Script init substitute tự động một tập:

| Placeholder | Nguồn |
|-------------|-------|
| `{{PROJECT_NAME}}` | `--name` |
| `{{PROJECT_CODE}}` | `--code` |
| `{{PROJECT_CODE_LOWER}}` | suy ra từ `--code` |
| `{{OWNER_EMAIL}}` | `--owner-email` |
| `{{KNOWLEDGE_REPO}}` | `--knowledge-repo` |
| `{{DATE}}` | ngày hôm nay |
| `{{DRIVE_PARENT_FOLDER}}` / `{{DRIVE_PARENT_FOLDER_ID}}` | `--drive-folder` / `--drive-folder-id` (tùy chọn) |

Phần còn lại (vd `{{SERVICE_1}}`, `{{BC_1_PURPOSE}}`) để bạn điền tay — nó là tín hiệu "chỗ này cần người". Tìm placeholder còn sót bất kỳ lúc nào:

```bash
grep -RE '\{\{[A-Z_][A-Z0-9_]*\}\}' . --exclude-dir=_templates --exclude-dir=.git -l
```

---

## 11. House rules

> Hard Rules canonical cho agent ở [`CLAUDE.md §6`](./CLAUDE.md#6-hard-rules-dont-violate). Bản rút gọn cho người:

- **Code là source of truth.** Doc lệch code → sửa doc.
- **Anchor mọi thứ.** Section mới → bọc `<!-- BEGIN: id -->` / `<!-- END: id -->`. Manifest tham chiếu anchor, không phải số dòng. Vùng `scan-*` là auto-managed — đừng sửa tay.
- **Một PR = một thay đổi logic.** PR feature cập nhật code + manifest + service doc + CHANGELOG cùng lúc.
- **CHANGELOG mọi thay đổi** — kể cả PR doc-only, append 1 dòng vào `[Unreleased]`.
- **Không commit secret.** `.env.*`, vendor credential JSON bị block ở lớp permission Claude Code.
- **Không auto-merge** — luôn để người review PR.

---

## 12. Bản đồ tài liệu

| Muốn gì | Đọc |
|---------|-----|
| Onboarding cho người (file này) | `README.md` |
| Operating manual cho agent (routing, hard rules, skill list) | [`CLAUDE.md`](./CLAUDE.md) |
| Bức tranh toàn cảnh + lifecycle + "tại sao" | [`GUIDEBOOK.md`](./GUIDEBOOK.md) |
| Sơ đồ tương tác folder + mọi luồng KB (trực quan) | [`docs/engine/README.md`](./docs/engine/README.md) |
| Chi tiết workflow agent (anchor, manifest, CHANGELOG, workdocs) | [`AUTOMATION.md`](./AUTOMATION.md) |
| Context card 1 màn hình cho coding agent + role/ownership | [`AGENTS.md`](./AGENTS.md) |
| Index máy-đọc (bắt đầu câu hỏi đa-file) | [`_meta/manifest.yml`](./_meta/manifest.yml) |
| Cấu hình scanner (copy & edit) | [`_meta/config/scan-config.example.yml`](./_meta/config/scan-config.example.yml) |
| Có gì trong `.claude/` | [`.claude/README.md`](./.claude/README.md) |

---

## 13. Owner & Contributors

> Phần này nói về **chính KB-engine** (scaffold + scanner + skills + rubric mà các team clone về dùng), không phải một KB per-team.

### Owner / Maintainer

- **Owner:** Tam Bui Nhat — **TamBN3@fpt.com** — chủ sở hữu engine, người duyệt PR cuối (Hard Rule 8: không auto-merge, luôn qua human review).
- **Engine version hiện tại:** `v1.5.0` (nguồn: [`_meta/benchmark/kb-expectations.yml`](./_meta/benchmark/kb-expectations.yml#suite_version) · [`_meta/versions/kb-version.yml`](./_meta/versions/kb-version.yml)).

### Contributors

KB-engine được xây dựng bởi team dưới đây (gộp theo email, nhiều → ít commit; xem đầy đủ + cập nhật bằng `git shortlog -sne --all`):

| Contributor | Email |
|-------------|-------|
| Hung (hunght32) | hunght32@fpt.com |

Cảm ơn mọi người đã đóng góp. Muốn tham gia? Đọc [§11 House rules](#11-house-rules) + [`AUTOMATION.md`](./AUTOMATION.md) (quy trình anchor / manifest / CHANGELOG), làm việc trên nhánh riêng, gate diff qua `/kb-review` rồi mở PR cho Owner duyệt.

> **KB per-team (khi bạn clone engine này về):** owner của KB đó do [`scripts/init-knowledge.sh`](./scripts/init-knowledge.sh) điền qua `--owner-email` (`{{OWNER_EMAIL}}`); owner theo *feature/service* khai báo ở [`_meta/manifest.yml`](./_meta/manifest.yml) (`owner_service`) + [`AGENTS.md`](./AGENTS.md).
