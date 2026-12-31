# Knowledge Base — Generic Scaffold

> A reusable, project-agnostic knowledge-base scaffold. Drop it into any project to give engineers, agents, and PM/BA a single source of truth: architecture, conventions, domain rules, integrations, security, deploy, and requirements.
>
> **Status:** Templates only — every file ships with `{{PLACEHOLDER}}` tokens and example sections you fill in for your project.

> **Two front doors:**
> - **Humans (you):** this file (`README.md`) — quick start, scaffold overview, placeholder convention.
> - **Agents (Claude Code):** [`CLAUDE.md`](./CLAUDE.md) — operating manual, routing table, hard rules, skill list.
>
> 📖 **Want the full tour?** Read [`GUIDEBOOK.md`](./GUIDEBOOK.md) — structure, lifecycle (gen → sync → audit → upgrade), all skills/agents, and the "why" behind the design. One read, whole repo understood.
>
> ⚡ **Just want it done in one shot?** Open Claude Code inside the KB and run `/kb-generate` (first-time: generate KB from your code) or `/kb-upgrade` (already have a KB: bring it up to the latest engine + benchmark). You can also just describe the task in plain language — the skills auto-trigger. The agent reads the GUIDEBOOK + skills and runs the whole flow; you just approve the plan.

---

## 0. Dùng KB thế nào — onboard hay upgrade?

> **Nguyên tắc version:** luôn clone KB từ Git nhánh `main`, đi **branch-based** (KHÔNG tag-based),
> pin version ở `_meta/versions/kb-version.yml`. Tạo nhánh data riêng (vd `data/platform-A`) để tri thức đã
> tích luỹ không bị đụng khi kéo engine mới từ `main` về (không cần copy/giải nén ZIP nữa).

- **Chưa có KB** — gen lần đầu từ code → **onboard**, dùng skill **`/kb-generate`** (MODE INIT).
- **Đã có KB cũ / KB format lạ** — nâng version hoặc migrate → **upgrade**, dùng skill **`/kb-upgrade`** (skill **tự nhận diện** mode).

Cả hai đều kết thúc bằng **`/kb-audit`** với **VERDICT TỔNG (KB READY?)** — chưa READY thì skill tự lặp
audit → vá → audit cho tới khi đủ (hoặc chỉ còn `TODO (cần BA)`).

> Cần làm ngay → xuống **[§1 Quick start](#1-quick-start)**.
> Cần sơ đồ luồng + 3 trường hợp migrate chi tiết → xem **[§8 Onboard / Upgrade — luồng chi tiết](#8-onboard--upgrade--luồng-chi-tiết)** ở cuối file.

---

## 1. Quick start

```bash
# 1. Clone this repo AS your project's knowledge base. The clone IS the KB —
#    it already carries the whole engine (kb_tools/, CI, _meta scripts, skills/agents).
git clone <this-repo> my-project-knowledge && cd my-project-knowledge

# 1b. Check this machine has what the KB needs (run it on every new dev machine).
./_meta/scripts/doctor.sh

# 2. Personalize the clone IN PLACE (substitutes placeholders, pins the engine version).
#    No copy step — git clone already gave you a complete KB.
./scripts/init-knowledge.sh \
  --name "My Project" \
  --code MYP \
  --owner-email lead@example.com

# 3. Generate the docs from your source code, then verify (inside Claude Code)
/kb-generate     # scan the code repos -> generate docs
/kb-audit        # benchmark & verify the KB

# 4. Commit the initialized KB
git add -A && git commit -m "chore: init knowledge base for My Project"
```

Run `./scripts/init-knowledge.sh --help` for all flags. Pass nothing for an interactive prompt.

> For an agent-driven walkthrough that prompts you per section, see [`agents/kb-init.md`](./agents/kb-init.md).

---

## 2. What's in the scaffold

### 2.1 Cross-cutting docs (00-14 + runbooks/)

| # | File | What you fill in |
|---|------|------------------|
| 00 | [`00-glossary.md`](./00-glossary.md) | Acronyms, domain vocabulary |
| 01 | [`01-architecture.md`](./01-architecture.md) | Services, transports, persistence, observability summary |
| 02 | [`02-tech-stack.md`](./02-tech-stack.md) | Pinned versions, why each piece, gotchas |
| 03 | [`03-conventions.md`](./03-conventions.md) | Layering, naming, routes, tests, commits |
| 04 | [`04-business-domain.md`](./04-business-domain.md) | Bounded contexts, aggregates, business rules |
| 05 | [`05-flows.md`](./05-flows.md) | End-to-end flows (login, sync, notification, …) |
| 06 | [`06-integrations.md`](./06-integrations.md) | External systems we talk to |
| 07 | [`07-security-permissions.md`](./07-security-permissions.md) | Auth, tokens, secrets, permission tree |
| 08 | [`08-deployment-cicd.md`](./08-deployment-cicd.md) | Environments, CI pipeline, deploy, rollback |
| 09 | [`09-requirements/`](./09-requirements/) | PM/BA requirements (REQ/BR/UC/US) + traceability |
| 10 | [`10-adr/`](./10-adr/) | Architecture Decision Records (one file per ADR) |
| 11 | [`11-observability.md`](./11-observability.md) | SLOs/SLIs, logs/metrics/traces, dashboards, alerts |
| 12 | [`12-api-catalog.md`](./12-api-catalog.md) | Cross-service API/event catalog (auto-populated) |
| 13 | [`13-data-dictionary.md`](./13-data-dictionary.md) | Table/column inventory, PII flags |
| 14 | [`14-events.md`](./14-events.md) | Async event/topic catalog, schemas, retry |
| — | [`runbooks/`](./runbooks/) | Incident response runbooks (one file per RB-NNN) |

### 2.2 Machine-readable scaffolds

| Path | Purpose |
|------|---------|
| [`_meta/README.md`](./_meta/README.md) | Map of `_meta/` — one folder per responsibility (`versions/`, `benchmark/`, `state/`, `config/`, `scripts/`, …) |
| [`_meta/manifest.yml`](./_meta/manifest.yml) | Machine-readable index — services, bounded contexts, features, externals |
| [`_meta/manifest.schema.json`](./_meta/manifest.schema.json) | JSON Schema for the manifest |
| [`_meta/scripts/`](./_meta/scripts/) | Validators (`validate-manifest.sh`, `add-anchors.py`, scan / diff utilities) |
| [`_meta/graph/`](./_meta/graph/) | File-based knowledge graph (nodes/edges JSONL) built by `kb-graph` from the manifest + scan — **derived artifact, gitignored** (see §5) |
| [`_templates/`](./_templates/) | Fill-in-the-blank templates for new features, endpoints, bounded contexts |
| [`_sync/`](./_sync/) | Sync bridges with PM/BA channels — one folder per channel, one subfolder per direction: `drive/{outbound,inbound}` |
| [`_sync/drive/outbound/`](./_sync/drive/outbound/) | Outbound sync (knowledge → Drive for PM/BA review) |
| [`_sync/drive/inbound/`](./_sync/drive/inbound/) | Inbound sync (Drive docx/xlsx → `09-requirements/`) |

### 2.3 Per-section scaffolds

| Path | Purpose |
|------|---------|
| [`services/`](./services/) | One file per service (deep-dive, file map, APIs) — fill once per service |
| [`diagrams/`](./diagrams/) | One file per module (sequence / state / flowchart Mermaid) |
| [`playbooks/`](./playbooks/) | How-to recipes (add-feature, add-grpc-method, ef-migration) |
| [`agents/`](./agents/) | Agent definitions (Claude Code subagents) |
| [`kb_tools/`](./kb_tools/) | Importable Python package: scanner engine (tree-sitter AST + regex fallback), CLI, JSON inventory contract |
| [`tests/`](./tests/) | Deterministic pytest suite (golden fixtures, AST-vs-regex parity, upgrade-safety, cross-file-sync) — guards Panel A's "no-LLM" determinism |
| [`pyproject.toml`](./pyproject.toml) | Packaging for `kb_tools` + shared `pytest` / `ruff` / `mypy` config |
| [`scripts/`](./scripts/) | Top-level scripts. Includes `init-knowledge.sh`. |
| [`AUTOMATION.md`](./AUTOMATION.md) | Agent workflow — agents read the section for what they are changing |
| [`CHANGELOG.md`](./CHANGELOG.md) | Change log (Keep a Changelog format) |

---

## 3. Filling it in — recommended order

You don't need to fill everything before the scaffold is useful. Suggested order:

1. **README.md (this file)** — replace the "Generic Scaffold" framing with your project's elevator pitch (one paragraph).
2. **`_meta/manifest.yml`** — list your services and bounded contexts. The validator script keeps you honest.
3. **`01-architecture.md`** — sketch the system. Text/Mermaid is fine.
4. **`03-conventions.md`** — codify the rules your team already follows. Don't invent new rules here.
5. **`services/<service>.md`** — one per service, when you onboard contributors to that service.
6. **`10-adr/ADR-0002…`** — write the first ADR the moment you make a real architectural choice (don't wait — losing the reasoning is the cost).
7. **`runbooks/RB-NNN`** — add a runbook the first time on-call is paged for something the team hadn't seen before.
8. **`11-observability.md`** — fill SLOs/dashboards/alerts when you stand up monitoring (not before — empty rows here mislead more than they help).
9. **`13-data-dictionary.md` / `14-events.md`** — populate as schemas / events ship. `12-api-catalog.md` auto-populates from the scan.
10. **Everything else** — fill on demand.

Anything you skip stays as a placeholder. That's fine — placeholders are visible by design.

---

## 4. Placeholder convention

All scaffold files use `{{UPPER_SNAKE_PLACEHOLDER}}` tokens. The init script substitutes a known set automatically:

| Placeholder | Provided by |
|-------------|-------------|
| `{{PROJECT_NAME}}` | `--name` |
| `{{PROJECT_CODE}}` | `--code` |
| `{{PROJECT_CODE_LOWER}}` | derived from `--code` |
| `{{OWNER_EMAIL}}` | `--owner-email` |
| `{{KNOWLEDGE_REPO}}` | `--knowledge-repo` |
| `{{DATE}}` | today's date |
| `{{DRIVE_PARENT_FOLDER}}` | `--drive-folder` (optional) |
| `{{DRIVE_PARENT_FOLDER_ID}}` | `--drive-folder-id` (optional) |

Anything else (e.g. `{{SERVICE_1}}`, `{{BC_1_PURPOSE}}`) is left for you to fill manually — it's a signal that the section needs human input.

Find leftover placeholders any time:

```bash
grep -RE '\{\{[A-Z_][A-Z0-9_]*\}\}' . --exclude-dir=_templates --exclude-dir=.git -l
```

---

## 5. Agent integration

| Agent / script | Purpose |
|----------------|---------|
| [`agents/kb-init.md`](./agents/kb-init.md) | Drives an interactive scaffold + initial fill-in walkthrough |
| [`agents/kb-scan.md`](./agents/kb-scan.md) | Scans the source code and produces a full knowledge base (manifest + services + diagrams) |
| [`agents/scan-and-update.sh`](./agents/scan-and-update.sh) | Bash orchestrator for the scan pipeline (CI-friendly) |
| [`kb_tools/`](./kb_tools/) | Packaged scanner engine — **tree-sitter AST for C# / .NET**, regex fallback for other stacks; Typer CLI (`kb-scan` / `kb-diff-manifest` / `kb-benchmark`) |
| [`kb_tools/graph/`](./kb_tools/graph/) | File-based knowledge graph — `kb-graph` CLI (topology-first code intelligence over the manifest + scan; no SQL/daemon). See §5.1 |
| [`_meta/scripts/scan-code.py`](./_meta/scripts/scan-code.py) | Thin shim over `kb_tools` (kept for CI/skill invocation paths) — AST scanning is C#-only today; Go/Python/TS use the regex fallback |
| [`_meta/scripts/diff-manifest.py`](./_meta/scripts/diff-manifest.py) | Diff: code vs manifest (drift report) |
| [`_meta/scripts/gen-knowledge.py`](./_meta/scripts/gen-knowledge.py) | Populate auto-managed anchor blocks in `services/<id>.md` |
| [`_meta/scripts/add-anchors.py`](./_meta/scripts/add-anchors.py) | Ensure every service doc has the four scan anchor blocks |
| [`_meta/scripts/gen-repo-skills.py`](./_meta/scripts/gen-repo-skills.py) | Generate per-repo, stack-tuned dev skills (`/kb-generate` Bước 5.9) from `_meta/stack-profiles/` — writes thin wrapper SKILL.md into each repo's `.claude/`; `--check` / `--dry-run` / `--drift` |
| [`_meta/scripts/validate-manifest.sh`](./_meta/scripts/validate-manifest.sh) | Run before commit |
| [`_sync/drive/outbound/RUNBOOK.md`](./_sync/drive/outbound/RUNBOOK.md) | Step-by-step for Drive sync (outbound) |
| [`_sync/drive/inbound/RUNBOOK.md`](./_sync/drive/inbound/RUNBOOK.md) | Step-by-step for Drive sync (inbound) |

> **Agents read the relevant section of [`AUTOMATION.md`](./AUTOMATION.md) before editing.** It encodes the rules (anchor markers, manifest updates, CHANGELOG entries) that keep this knowledge base coherent.

### Scan workflow in one shot

After you've scaffolded a project and edited `_meta/config/scan-config.yml` to point at your code:

```bash
# 1. Scan source code
./_meta/scripts/scan-code.py --json -o _meta/snapshots/latest.json

# 2. Ensure anchor blocks exist in every service doc
./_meta/scripts/add-anchors.py --scan _meta/snapshots/latest.json

# 3. Fill the anchor blocks
./_meta/scripts/gen-knowledge.py --scan _meta/snapshots/latest.json

# 4. See what's in code but missing from the manifest
./_meta/scripts/diff-manifest.py
```

> **Scan came back empty?** If the snapshot has `0 results` for every service, the usual cause is a wrong `code_root` in `_meta/config/scan-config.yml` — it is resolved relative to the KB root (the KB normally sits *beside* the repos it scans). `scan-code.py` now prints a one-line stderr warning naming the bad path; fix `code_root` (and each service `path`) and re-run. A single empty service instead points at a detector mismatch (framework / router-var / file-naming) — see the silent-miss note in that service's snapshot entry.

For a guided walkthrough that also asks you about pitfalls, business rules, and bounded contexts, ask Claude to use the `kb-scan` agent.

### 5.1 Code intelligence graph — `kb-graph` (topology-first, no SQL / no daemon)

`kb-graph` projects the KB's own structured sources — [`_meta/manifest.yml`](./_meta/manifest.yml) (always) plus an optional `kb-scan` JSON — into a **flat-file graph** (`_meta/graph/*.jsonl`) you can query for **relationships**: which service owns a feature, who implements a requirement, cross-service gRPC calls, blast-radius by file, traceability gaps. It's the fast path the [`kb-explore`](./agents/kb-explore.md) agent tries *before* falling back to `grep`.

> **Note — scope & mechanics (read this first):**
> - **Topology only.** Nodes are service / feature / requirement / endpoint / rpc / permission and the edges the KB already knows (ownership, traceability, cross-service gRPC). It is **not** a function-level call graph — *"who calls function X"* still needs `grep`.
> - **No SQL, no daemon.** A query loads the JSONL into memory for one CLI invocation and exits. The agent runs the command and gets a **short answer**; it never reads the graph files into its context (that's the token win).
> - **Derived artifact.** `_meta/graph/` is gitignored (like the OKF bundle). The manifest + code stay the source of truth — rebuild with `kb-graph build`. Queries print a freshness warning on stderr when the manifest changed since the last build.

**How it's built** (source → derived artifact):

```mermaid
flowchart LR
    M["_meta/manifest.yml<br/>(source of truth)"] --> B["kb-graph build"]
    S["kb-scan --json -o<br/>_meta/snapshots/latest.json<br/>(optional: code-level edges)"] --> B
    B --> N["_meta/graph/nodes.jsonl"]
    B --> E["_meta/graph/edges.jsonl"]
    B --> MT["graph.meta.yml<br/>(manifest_sha256 + kb_commit<br/>→ freshness)"]
```

**How the agent uses it** (decision flow — topology → `kb-graph`, function-level → `grep`):

```mermaid
flowchart TD
    Q["Question about code / architecture"] --> T{"Which kind?"}
    T -->|"topology: who owns X, who implements REQ,<br/>cross-service, impact by file, orphans"| G{"_meta/graph/ present &amp; fresh?"}
    T -->|"function-level: who calls Y,<br/>read a body, exact symbol line"| GREP["grep / Glob / Read"]
    G -->|"missing / stale"| BUILD["kb-graph build"] --> QRY
    G -->|"present &amp; fresh"| QRY["kb-graph trace / neighbors /<br/>impact / orphans / search"]
    QRY --> A{"Enough to answer?"}
    A -->|"yes"| ANS["Answer + node id + citation"]
    A -->|"need implementation detail"| GREP
    GREP --> ANS
```

**Example — "Who implements REQ-0001?"**

```text
$ kb-graph trace requirement:REQ-0001 --direction in
requirement:REQ-0001 → feature:ticket.comment

$ kb-graph neighbors feature:ticket.comment
  ──► OWNED_BY       service:ticket
  ──► EXPOSES        endpoint:ticket:POST /tickets/{id}/comments   [TicketController.cs]
  ──► REQUIRES_PERM  permission:Ticket.Comment.Create
```

Two commands, a cited answer — versus opening the manifest and grepping features by hand.

**Commands:** `kb-graph build | stats | search | neighbors | trace | impact | orphans` (add `--json` for machine output). Node/edge model: [`_meta/graph/README.md`](./_meta/graph/README.md). Routing rules the agent follows: [`agents/kb-explore.md`](./agents/kb-explore.md).

---

### 5.2 Trỏ scanner vào dự án của bạn (`_meta/config/scan-config.yml`)

- `ref: origin/<nhánh>` (hoặc `scan_ref` riêng cho một service): quét đúng commit đó qua bản xuất tạm,
  không phụ thuộc nhánh đang checkout. Scanner không tự `git fetch`.
- `extract:`: khai báo cách dự án viết quyền, job định kỳ, bảng DB, topic và route web. Ví dụ đủ khoá nằm trong
  [`scan-config.example.yml`](./_meta/config/scan-config.example.yml). Không khai thì bỏ qua phần đó.

### 5.3 Công cụ tiết kiệm token (chạy bằng script, không cần agent)

| Lệnh | Trả lời câu hỏi |
|------|-----------------|
| `./_meta/scripts/manifest-query.py find <từ>` / `get <id>` | Mục nào trong manifest? (thay cho đọc cả file) |
| `./_meta/scripts/doc-read.py outline/get <doc>` · `find <từ>` | Mục nào của doc? (thay cho đọc cả file) |
| `./_meta/scripts/req-check.py check` · `diff <cũ> <mới>` | REQ còn khớp URD/PRD không? BA sửa tài liệu thì ảnh hưởng REQ nào? |
| `./_meta/scripts/citations.py check [doc]` | Trích dẫn `file:line` nào còn đúng, lệch dòng, đã sửa, mất file? |
| `./_meta/scripts/citations.py stamp <doc>…` | Đưa `Source Commit` của doc đã xem lại về commit vừa sync |
| `./_meta/scripts/citations.py impact` | Lần sync này cần mở doc nào? File nào đổi mà chưa doc nào nhắc? |
| `./_meta/scripts/sync-gate.py <base> --repo ../<repo>` | Code đổi mà doc đã đổi theo chưa? (`--strict` để chặn) |
| `./_meta/scripts/kb-task.py before/after` (chạy trong repo source) | KB biết gì về việc này? Code vừa sửa làm sai dòng KB nào? |
| `./_meta/scripts/kb-task.py report` | Feature nào hay bị fix, code nào chưa có doc? (cho tech lead) |
| `./_meta/scripts/kb-dashboard.py --fetch --open` | Trang tổng quan để xem: phần hay lỗi, tài liệu cần xem lại, REQ, tra cứu feature |
| `./_meta/scripts/kb-update.py check` | KB base có cải tiến gì mới? (`/kb-update` để lấy về) |
| `./_meta/scripts/audit-cache.py plan` | `/kb-audit` cần chấm lại doc nào? |
| `./_meta/scripts/doc-size.py` | Doc nào quá to, đọc tốn token? |
| `./_meta/scripts/gen-knowledge.py --scan <json> --split-endpoints` | Chuyển bảng endpoint dài sang `services/generated/` |

Cần cấu hình trước khi dùng:
- `citations.py` so từ `scanned_at_commit` trong `_meta/state/kb-sync-state.yml` đến commit của lần quét mới nhất
  (`_meta/snapshots/latest.json`), nên phải quét trước và phải chạy **trước** khi ghi mốc mới.
- `sync-gate.py` cần `_meta/config/sync-map.yml` (copy từ
  [`sync-map.example.yml`](./_meta/config/sync-map.example.yml) rồi sửa theo cấu trúc code). Muốn chặn MR thì gọi
  trong CI của repo source; CI của KB không tự làm việc này.

Giới hạn: `citations.py` chỉ kiểm vị trí trích dẫn, không biết câu mô tả đúng hay sai. Dòng đã sai từ trước mốc
sync vẫn có thể được báo `ok`.

## 6. House rules

> The authoritative Hard Rules for agents are in [`CLAUDE.md §6`](./CLAUDE.md#6-hard-rules-dont-violate). For human contributors, the short version:

- **Code is the source of truth.** When docs disagree with code, fix the docs.
- **Anchor everything.** New section → wrap in `<!-- BEGIN: id -->` / `<!-- END: id -->`. The manifest references anchors, not line numbers.
- **One PR = one logical change.** A feature PR updates code + manifest + service doc + CHANGELOG together.
- **Don't commit secrets.** `.env.*`, vendor credential JSONs are blocked at the Claude Code permission layer.

---

## 7. Project-specific customization

This file (`README.md`) is the natural place to put your project's overview. Replace sections §1 and §6 with your team's specifics; keep §2–§5 close to the originals so newcomers know the scaffold structure.

When customizing further, prefer adding new sections over reshuffling — the navigation in `_meta/manifest.yml#diagrams` and `_meta/manifest.yml#features` references file paths, not headings.

---

## 8. Onboard / Upgrade — luồng chi tiết

> Tóm tắt ở **[§0](#0-dùng-kb-thế-nào--onboard-hay-upgrade)**. Mục này là sơ đồ đầy đủ + 3 trường hợp migrate.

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

Đứng ở folder platform (có cả KB + các repo code), mở Claude, chạy skill **`/kb-generate`** (hoặc mô tả tự nhiên để skill auto-trigger):

```
/kb-generate — gen cho tôi KB các service /portal-service, /api-service,
sau khi chạy xong hãy dùng skill kb-audit
```

### 8.2 Upgrade KB — dự án đã có KB hoặc cần migrate

Luôn **clone KB mới từ Git** trước (đi theo Git, không giải nén ZIP), nên đi ra nhánh riêng như `data/platform-A`.
Có 3 trường hợp, đều dùng skill **`/kb-upgrade`** (skill **tự nhận diện** mode):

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

> Mọi trường hợp (onboard hay upgrade) đều kết thúc bằng **`kb-audit`** với **VERDICT TỔNG (KB READY?)** —
> nếu chưa READY, skill tự lặp audit → vá → audit cho tới khi đủ (hoặc chỉ còn `TODO (cần BA)`).
