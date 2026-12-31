# KB Completeness Checklist — rubric "KB đã hoàn thiện chưa"

> **Vì sao có file này:** Panel A (`kb-benchmark.py`) chấm được những thứ *đếm tất định*
> (manifest hợp lệ, anchor cân bằng, drift, byte-coverage). Nhưng "file architecture đã
> điền đủ chưa", "tech-stack có đúng không", "đã có docs/features cho MỌI feature chưa"
> là việc **máy không chấm nổi** — phải một con người/Opus **đọc từng file, đối chiếu code,
> tự đánh giá**. File này là **rubric** cho việc đó: Pass G của `agents/kb-benchmark-judge.md`
> (Panel B) đi theo checklist này, chấm từng mục, và **trả ra danh sách "còn thiếu gì +
> làm gì để hoàn thiện"** để con người approve rồi hoàn thiện tiếp.
>
> **Đây là Panel B (judgement), KHÔNG phải Panel A.** Read-only — chỉ đánh giá + khuyên,
> không tự sửa. Mọi mục đánh giá PHẢI kèm citation `file:line` (hoặc nêu rõ file trống).

---

## Cách dùng (cho judge)

Với mỗi mục dưới đây: chấm **DONE / PARTIAL / MISSING** + `.reason` (citation `file:line`
hoặc "file còn N placeholder `{{...}}`"). Cuối cùng tổng hợp thành bảng "required fixes"
xếp theo độ ưu tiên, mỗi fix ghi rõ: **file nào, thiếu gì, điền từ đâu** (code-derivable
hay cần BA), **skill/lệnh nào hoàn thiện được**.

**Cột NGUỒN** quyết định ai điền được:
- **CODE** = suy được từ source code (scan/đọc code) → Opus/`/kb-generate` tự điền.
- **BA** = nghiệp vụ, chỉ người (PM/BA/Core) biết → để `TODO (cần BA xác nhận)`, KHÔNG bịa.
- **MIX** = phần khung từ code, phần ý nghĩa nghiệp vụ cần BA.

> Một file **MIX/BA còn TODO rõ ràng** vẫn tính **DONE** ở mức onboard (đã điền hết phần
> code-derivable, phần BA đánh dấu TODO trung thực). Chỉ tính MISSING/PARTIAL khi phần
> **CODE-derivable** còn bỏ trống / còn `{{PLACEHOLDER}}` mà đáng lẽ điền được từ code.

---

## Phần 1 — Taxonomy 00-14 (tri thức nền)

| File | "Hoàn thiện" nghĩa là | Nguồn |
|------|----------------------|-------|
| `00-glossary.md` | Acronym + framework/lib (từ tech-stack) đã liệt; domain term có định nghĩa | MIX |
| `01-architecture.md` | Elevator pitch, sơ đồ hệ thống, service map, data flow, bounded context, inter-service contract — khớp manifest/scan | CODE |
| `02-tech-stack.md` | Runtime/lang, framework BE/FE, datastore, messaging, infra — suy từ `.csproj`/`package.json`/`pubspec.yaml` | CODE |
| `03-conventions.md` | Layering, naming, route shape, error/logging/migration convention — suy từ pattern code thật | CODE |
| `04-business-domain.md` | Bounded-context map + mục đích từng BC, business rule xuyên BC, status/enum glossary | BA |
| `05-flows.md` | Index các flow + step-by-step (auth, dispatch, sync…) — khung từ code, ý nghĩa nghiệp vụ cần BA | MIX |
| `06-integrations.md` | Per external system: outbound/inbound/webhook/email — từ HTTP client + config code | CODE |
| `07-security-permissions.md` | Permission tree (từ scan permission), authn/authz cơ chế; threat model cần BA | MIX |
| `08-deployment-cicd.md` | Environment, build artifact, deploy/rollback — từ `.gitlab-ci.yml`, Dockerfile, env | CODE |
| `11-observability.md` | Logs/metrics/traces/correlation-id từ code; SLO/alert target cần BA | MIX |
| `12-api-catalog.md` | HTTP/gRPC/event endpoint — từ scan (anchor `scan-*`). Phần versioning/deprecation cần người | CODE |
| `13-data-dictionary.md` | Entity inventory + trường chính từ code; cờ PII cần BA xác nhận | MIX |
| `14-events.md` | Event/topic catalog + per-event detail — từ Kafka/event code | CODE |

> `09-requirements/` và `10-adr/` là thư mục (xem Phần 4 & 5), không phải file taxonomy.

**Tiêu chí chấm mỗi file:**
- **DONE** — phần CODE/MIX-code đã điền (không còn `{{PLACEHOLDER}}` ở vùng code-derivable), số liệu khớp scan/manifest; phần BA (nếu có) đánh dấu `TODO (cần BA)` rõ ràng.
- **PARTIAL** — điền một phần, còn `{{PLACEHOLDER}}` ở vùng đáng lẽ suy được từ code.
- **MISSING** — còn nguyên scaffold (đa số dòng còn `{{...}}`), chưa chạm.

---

## Phần 2 — Services coverage

- [ ] **MỌI** service trong `_meta/manifest.yml#services[]` có `services/<id>.md` **non-stub** (>200 byte, không còn `{{PLACEHOLDER}}`).
- [ ] Mỗi service doc: 4 anchor `scan-*` (endpoints/grpc/workers/permissions) đã được `gen-knowledge.py` điền, KHÔNG để trống.
- [ ] Phần văn xuôi người-viết (§1 mô tả, §2 trách nhiệm, §10 ghi chú) đã điền ở mức code-derivable.
- [ ] Metadata `Source Commit` không phải `Chưa xác định` (lấy từ `git rev-parse HEAD`).

**Chấm:** đếm `<số service có doc non-stub> / <số service trong manifest>`. Liệt kê service nào thiếu.

---

## Phần 3 — Features coverage ⚠ (gap hay bị bỏ sót nhất)

- [ ] **MỌI** feature trong `_meta/manifest.yml#features[]` có `docs/features/<id>.md` tương ứng.
- [ ] Mỗi feature doc đạt rubric `docs/benchmark.md` (10 tiêu chí) ở mức code-derivable; nghiệp vụ thiếu → `TODO (cần BA)`.
- [ ] `knowledge_anchors` của feature trỏ tới file + anchor **tồn tại thật**.

**Chấm:** đếm `<số feature có docs/features/> / <số feature trong manifest>`. **Đây là chỗ onboard
hay dừng nửa chừng** (vd "35 feature nhưng chỉ 3 pilot docs" → PARTIAL 3/35, phải liệt kê 32 feature còn thiếu).

> **Quy ước onboard:** pilot vài feature trước rồi mở rộng là CHẤP NHẬN ĐƯỢC, nhưng audit
> PHẢI nêu rõ con số "X/Y feature có doc" + danh sách còn thiếu — không được im lặng cho qua.

---

## Phần 4 — Requirements (hai chiều)

- [ ] **Chiều REQ→docs:** mỗi REQ thật trong `09-requirements/backlog/REQ-*.md` (status approved+) được ít nhất 1 feature tham chiếu qua `requirement_ids`.
- [ ] **Chiều CODE→docs:** feature sinh từ code, nếu chưa có REQ thì KHÔNG bịa REQ (onboard CODE→DOCS là đủ).
- [ ] `traceability-matrix.md` phản ánh đúng REQ↔feature↔test hiện có.
- [ ] REQ `done`/`verified` có test artifact thật (file test / TC-id).

**Chấm:** nêu rõ có REQ thật không; nếu có thì tỷ lệ link; nếu chưa có REQ → ghi "onboard CODE→DOCS, chưa có REQ (đúng chủ trương)".

---

## Phần 5 — Artifact phụ trợ (ADR / runbook / diagram / events / data)

| Artifact | Hoàn thiện khi | Nguồn |
|----------|---------------|-------|
| `10-adr/ADR-*.md` | Quyết định kiến trúc quan trọng có ADR (ít nhất ADR cơ chế nền) | BA/Lead |
| `runbooks/RB-*.md` | Mỗi alert page-able có runbook; onboard đầu có thể chưa | BA/Ops |
| `diagrams/*.md` | Flow chính có sequence/state diagram | MIX |
| Events (14 + manifest#events) | Nếu có Kafka/event trong code → catalog đã liệt | CODE |
| Data entities (13 + manifest#data_entities) | Entity chính đã inventory | CODE |

> Phần này onboard đầu **thường còn trống** — chấm theo "có code tương ứng mà chưa tài liệu hoá" mới tính thiếu; không có code thì không đòi.

---

## Phần 6 — Agent-context (`.claude/` + `CLAUDE.md`) — workspace root + repos

> Đây là output của **Bước 5.8** trong `/kb-generate`: operating-manual cho agent ở
> workspace root + mỗi repo code, **trỏ ngược về KB**. Chúng nằm NGOÀI `knowledge-base/`
> (ở `code_root` = thư mục cha + trong từng repo) nên **chỉ chấm được khi truy cập được source**
> (`code_root` tồn tại). **SOURCE-ABSENT → ghi N/A "không verify được agent-context"**, không tính gap.

| Artifact | "Hoàn thiện" nghĩa là | Nguồn |
|----------|----------------------|-------|
| `<code_root>/CLAUDE.md` (root) | 1 bản bao quát mọi repo: liệt kê repo + routing rule trỏ câu hỏi tri thức về KB (`<KB>/_meta/manifest.yml`) + service/repo map | CODE |
| `<code_root>/.claude/` (root) | Tối thiểu — README trỏ về `<KB>/.claude/` (không nhân bản skill) | CODE |
| `<code_root>/<repo>/CLAUDE.md` (per-repo) | Repo là gì + stack + layout, và trỏ canonical về `<KB>/services/<id>.md` + `docs/features/` | CODE |

**Tiêu chí chấm:**
- **DONE** — root `CLAUDE.md` + `.claude/` tồn tại và trỏ về KB; **mọi** repo trong
  `_meta/config/scan-config.yml#services[].path` có `CLAUDE.md` non-stub trỏ về service doc tương ứng.
- **PARTIAL** — có root nhưng thiếu một số repo, hoặc file tồn tại nhưng KHÔNG trỏ về KB (mất tác dụng).
- **MISSING** — không có root `CLAUDE.md` (agent vào workspace bị "mù").
- **N/A** — chạy SOURCE-ABSENT (không thấy `code_root`) → không kết luận, ghi rõ.

**Chấm:** đếm `<số repo có CLAUDE.md trỏ KB> / <số repo trong scan-config>` + trạng thái root.

> **Đây là gap BẮT BUỘC (blocking) — thiếu thì NOT-READY** (khi source truy cập được). KB chỉ
> chứa **doc, không có code**; để dev một feature, agent phải mở ở **workspace root**, đọc root
> `CLAUDE.md` để **tự điều hướng** sang đúng repo + `services/<id>.md`. Không có lớp navigation
> này → không code repo nào được → KB chưa dùng được để phát triển. Thiếu → REQUIRED FIXES
> *"chạy `/kb-generate` Bước 5.8"* (ưu tiên CAO). **N/A khi SOURCE-ABSENT** — không verify
> được thì không chặn.

---

## Phần 7 — Tổng hợp output bắt buộc (cho audit report)

Judge PHẢI trả về (đây là phần "audit nói còn thiếu gì để hoàn thiện"):

```markdown
## Panel B — KB Completeness (Pass G, INDICATIVE)

### Taxonomy 00-14
| File | Trạng thái | Thiếu gì | Nguồn | Hoàn thiện bằng |
|------|-----------|----------|-------|-----------------|
| 02-tech-stack.md | MISSING | còn 43 {{}} | CODE | đọc .csproj/package.json → điền |
| 04-business-domain.md | PARTIAL | rule nghiệp vụ trống | BA | TODO cần BA |
| … | | | | |

### Coverage
- Services: <a>/<b> có doc non-stub. Thiếu: <list>
- Features: <c>/<d> có docs/features. Thiếu: <list 32 feature>  ← nêu cụ thể
- Requirements: <tình trạng 2 chiều>
- Agent-context: root CLAUDE.md <có/thiếu> · repos <e>/<f> có CLAUDE.md trỏ KB (hoặc N/A nếu SOURCE-ABSENT)

### REQUIRED FIXES (ưu tiên cao→thấp)
1. [CODE] Điền 02-tech-stack.md / 01-architecture.md từ scan — `/kb-generate` (MODE SYNC/RESUME) hoặc điền tay.
2. [CODE] Sinh docs/features cho 32 feature còn thiếu — mở rộng pilot.
3. [BA]   04-business-domain.md cần PM/BA xác nhận rule — để TODO.
…

### Next action
→ KB ở mức "<onboard / dùng được / hoàn thiện>". Để đạt PASS đầy đủ, hoàn thiện các REQUIRED FIXES trên rồi chạy lại /kb-audit.
```

---

## Pass / Fail (mức KB-wide)

- **COMPLETE** — mọi mục CODE-derivable DONE; phần BA có TODO rõ; coverage services + features = 100%; agent-context (Phần 6) đầy đủ khi source truy cập được (SOURCE-ABSENT → N/A).
- **ONBOARD-OK** — services/features pilot có doc, taxonomy code-derivable phần lớn điền, còn fix rõ ràng (trạng thái điển hình sau lần onboard đầu).
- **INCOMPLETE** — taxonomy còn nguyên scaffold (đa số file MISSING) hoặc coverage features rất thấp mà không nêu lý do.

> Đây là thang **định tính bổ trợ**, KHÔNG thay verdict Panel A. In RIÊNG, không cộng gộp.
