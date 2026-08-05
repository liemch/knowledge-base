# Automated Article Writing (Auto-Write)

> Source Commit: `liemch/contentwrite@550a4c69ef426c252663b0507fcc91ac1d6e624c`
> Scan Coverage: `src/app/api/auto-write/run/route.ts, src/app/api/auto-write/tick/route.ts, src/app/api/cron/auto-write/route.ts, src/lib/auto-write/runner.ts, src/lib/auto-write/schedule.ts, src/lib/auto-write/topic-dedupe.ts, src/lib/tfes/workflow.ts (runWorkflowStep, shared), src/lib/tfes/final-verification.ts, src/lib/tfes/retry-policy.ts, src/lib/tfes/state-machine.ts (deriveLegacyProjection/isWorkflowTerminal/transitionArticle/patchWorkflowArticle, shared), src/lib/tfes/fact-ledger.ts (isFactRemediationExhausted, shared), src/lib/tfes/contract.ts (TFES_CONTRACT.finalReview, shared), src/lib/tfes/human-review.ts, src/lib/tfes/domains.ts, src/lib/tfes/pipeline-config.ts, src/components/auto-write-watcher.tsx, src/app/dashboard/page.tsx, src/app/settings/page.tsx, prisma/schema.prisma (model AutoWriteConfig, model Article workflowState/status/currentStep), vercel.json, .env.example`
> Evidence: `file inspection (Read/Grep) tại commit 550a4c69ef426c252663b0507fcc91ac1d6e624c`
> Last Audited: 2026-08-04

<!-- BEGIN: feature-content-auto-write -->

## Business Intent

Auto-Write là bộ máy lên lịch (scheduler) chạy KHÔNG người can thiệp bài viết `source: "auto"` qua đúng state machine biên tập đã mô tả ở `content.articles-workflow` (`docs/features/content-articles-workflow.md`) — tự chọn chủ đề chưa trùng, tự tạo `Article`, rồi tự gọi từng bước pipeline (Research → Insight → Write → Finalize) cho tới khi `isAutoWorkflowDone()` (`src/lib/auto-write/runner.ts:74-93`) coi bài là xong — gồm `PUBLISH_READY`, các nhánh "hết lượt sửa" (fact/revision/final-verification), hoặc phải dừng chờ người duyệt AI Review. Giá trị nghiệp vụ: cho phép sản xuất nội dung liên tục theo lịch (hoặc theo yêu cầu admin "Chạy ngay") mà không cần biên tập viên tự tay bấm từng bước, đồng thời tự giới hạn số bài chờ duyệt để tránh ngập hàng đợi review (`maxPendingReview`, `src/lib/auto-write/runner.ts:361-384`).

`content.auto-write` (manifest `_meta/manifest.yml:146-162`) — bounded context `editorial-content`, owned bởi service `web`.

> TODO (cần Core/BA): xác nhận rationale nghiệp vụ đằng sau các ngưỡng cụ thể — tại sao mặc định lịch "daily 9h" (`src/lib/auto-write/runner.ts:109-114`) và cron Vercel chạy `0 2 * * *` UTC (`vercel.json:6-9`, tức 9h sáng giờ `Asia/Ho_Chi_Minh`), tại sao `maxPendingReview` mặc định = 3 (`prisma/schema.prisma:271`), và tại sao ngưỡng retry mới `MAX_REVISION_REMEDIATION_RETRIES=3`/`MAX_FINAL_VERIFICATION_FORMAT_RETRIES=2` (`src/lib/tfes/retry-policy.ts:1-2`) hay `minimumTotalScore=95`/`minimumInsightScore=22` (`src/lib/tfes/contract.ts:9-10`) được chọn ở đúng mức đó. Code chỉ thể hiện cơ chế, không nêu lý do biên tập đằng sau các con số này.

## Actors / Roles

| Actor / Role | Quyền / Trách nhiệm |
|---|---|
| Admin đã đăng nhập (`requireAdmin()`, `src/lib/auth.ts:115-121`) | Gọi `POST /auto-write/run` (force=true, nút "Chạy ngay" ở `/settings`) và `POST /auto-write/tick` (force=false). Không có `EDITOR` nào được gọi 2 endpoint này — khác hẳn `content.articles-workflow` nơi `EDITOR` đủ quyền cho action trên bài của chính mình |
| Vercel Cron / bất kỳ ai giữ `CRON_SECRET` (`authorizeCron`, `src/app/api/cron/auto-write/route.ts:4-16`) | Gọi `GET`/`POST /cron/auto-write` — **KHÔNG qua `requireUser`/`requireAdmin`**, xác thực bằng header `Authorization: Bearer <CRON_SECRET>` hoặc header `x-vercel-cron: 1` (kèm cùng bearer). Nếu `CRON_SECRET` không được set: cho phép tự do khi `NODE_ENV !== "production"` (dev/local), chặn hoàn toàn khi production (`src/app/api/cron/auto-write/route.ts:6-9`) |
| System — `tickAutoWrite()` (`src/lib/auto-write/runner.ts:345-522`) | Hàm lõi dùng chung bởi cả 3 endpoint auth khác nhau ở trên; tự chọn/resume `Article`, gọi lại `runWorkflowStep()` (`src/lib/tfes/workflow.ts:484`, thuộc `content.articles-workflow`) đúng 1 lần mỗi invocation |
| Admin qua `GET/PUT /settings/auto-write` (feature khác, `admin.settings`, `_meta/manifest.yml:210-229`) | Cấu hình `enabled`, lịch, domain, seed topics, `maxPendingReview`, word count mặc định — nằm ngoài phạm vi rà soát của doc này (feature con riêng), chỉ ghi nhận vì mọi field đọc ở đây bắt nguồn từ đó |

Không có hệ thống permission-key hình thức trong codebase này (giống `content.articles-workflow`/`content.articles-crud`) — phân quyền chỉ dựa trên `role` (ADMIN) cho 2 endpoint đầu, và một secret bearer token (không phải role) cho 2 endpoint cron.

## Main Flow

```mermaid
flowchart TD
    A[Trigger: admin Run now / admin tick / Vercel Cron] --> B{Auth check}
    B -- "requireAdmin() fail (run/tick)" --> E1[401/403]
    B -- "authorizeCron() fail (cron)" --> E2[401 Unauthorized]
    B -- OK --> C[tickAutoWrite force?]
    C --> D{"!force && (disabled OR chưa đến nextRunAt)"}
    D -- Yes --> S1[Trả ran=false, skipped]
    D -- No --> H{"pendingReady + pendingHuman >= maxPendingReview"}
    H -- Yes --> S3[Trả ran=false, dời nextRunAt, ghi lastError]
    H -- No --> I{"Có Article workflowState ∈ AUTO_RUNNABLE_STATES resume được (không chờ Human Review)?"}
    I -- Yes --> K[Dùng lại Article đó]
    I -- No --> J["pickDomain + pickFreshTopic, tạo Article workflowState=IDEA mới"]
    J --> K
    K --> L["runWorkflowStep(article.id) — 1 bước state machine (transaction atomic)"]
    L --> M{"isAutoWorkflowDone(finished)?"}
    M -- Yes --> N["done=true → tính nextRunAt theo lịch"]
    M -- No --> O["done=false → nextRunAt = +60s (tick tiếp)"]
    N --> P["Update AutoWriteConfig: lastRunAt/nextRunAt/lastArticleId/lastDomain/lastError — Article KHÔNG bị runner.ts ghi thêm"]
    O --> P
    P --> Q[Trả AutoWriteRunResult]
    L -- throw --> R{Timeout pattern?}
    R -- Yes --> R1["nextRunAt=+45s; Article giữ nguyên như runWorkflowStep để lại (không ép state)"]
    R -- No --> R2["nextRunAt theo lịch; Article giữ nguyên; AutoWriteConfig.lastError ghi message"]
    R1 --> Q
    R2 --> Q
```

`tickAutoWrite({ force })` (`src/lib/auto-write/runner.ts:345-522`) chỉ chạy **đúng 1 bước** của `runWorkflowStep()` mỗi lần gọi (giới hạn Vercel Hobby ≤60s, comment `src/lib/auto-write/runner.ts:340-341`). So với bản trước (`e486c531`), 2 guard "recover Article kẹt RUNNING >90s về DRAFT" và "đang có bài auto RUNNING" đã bị **XOÁ HOÀN TOÀN** khỏi hàm này — v1.6 chuyển hẳn sang transition atomic qua `prisma.$transaction` (`transitionArticle`/`patchWorkflowArticle`, `src/lib/tfes/state-machine.ts:143,247`), không còn khái niệm trạng thái "đang RUNNING" cần dọn dẹp giữa các lần gọi. Bảo vệ song song duy nhất còn lại là optimistic-concurrency (`expectedState`/`expectedVersion`, throw `"Workflow conflict…"` nếu đụng độ, `src/lib/tfes/state-machine.ts:159-171`) — xem Known Limitations.

Khác biệt `run` vs `tick` KHÔNG nằm ở số bước chạy (cả hai đều 1 bước/gọi) mà ở cờ `force`:
- `force=true` (`POST /auto-write/run`, `src/app/api/auto-write/run/route.ts:12`): bỏ qua `enabled` và `nextRunAt` — chạy ngay bất kể lịch. UI "Chạy ngay" (`src/app/settings/page.tsx:316-395`) tự lặp gọi endpoint này tối đa `PIPELINE_CONFIG.retries.autoWriteRunNowMaxSteps = 24` lần (`src/lib/tfes/pipeline-config.ts:26`) cho tới khi `status` (nay là một giá trị `WorkflowState`, xem Data Schema) bằng `"PUBLISH_READY"` (`src/app/settings/page.tsx:377`) — bản thân route/hàm không có vòng lặp, vòng lặp nằm ở client. Lưu ý: nhánh dừng sớm còn lại của cùng điều kiện, `lastStatus === "FAILED"`, nay là dead code vì `WorkflowState` không có giá trị nào tên `FAILED` — xem Known Limitations.
- `force=false` (`POST /auto-write/tick`, `GET/POST /cron/auto-write`): tôn trọng `config.enabled` và `isDue(config.nextRunAt)` (`src/lib/auto-write/runner.ts:350-359`, `src/lib/auto-write/schedule.ts:140-143`) — không chạy nếu tắt hoặc chưa đến giờ.

## APIs / Events / Jobs

| Type | Method / Event / Job | Path / Topic | Mục đích | Payload / Notes |
|---|---|---|---|---|
| API | `POST` | `/auto-write/run` | Force-chạy 1 bước auto-write bất kể lịch/enabled — dùng cho nút "Chạy ngay" | Không cần body; auth `requireAdmin()` (`src/app/api/auto-write/run/route.ts:9-19`); trả `AutoWriteRunResult` JSON |
| API | `POST` | `/auto-write/tick` | Chạy 1 bước auto-write CHỈ khi `enabled=true` và đến `nextRunAt` — dùng khi admin mở app | Không cần body; auth `requireAdmin()` (`src/app/api/auto-write/tick/route.ts:6-16`) |
| Job (cron) | `GET`/`POST` | `/cron/auto-write` | Trigger tick theo lịch từ Vercel Cron — schedule `0 2 * * *` UTC = 9h `Asia/Ho_Chi_Minh` (`vercel.json:6-9`) | Auth bằng `CRON_SECRET` bearer token (`authorizeCron`, `src/app/api/cron/auto-write/route.ts:4-16`), KHÔNG dùng session/role; `POST` chỉ forward sang `GET` (`:33-35`) |

Cả 4 endpoint khai `export const maxDuration = 300` (giây) vì `runWorkflowStep` bên trong có thể gọi LLM lâu (`src/app/api/auto-write/run/route.ts:22`, `.../tick/route.ts:19`, `.../cron/auto-write/route.ts:37`) — dù comment trong code nhắc tới giới hạn thực tế của gói Vercel Hobby (~60s, thấp hơn con số khai báo này).

Không có event/Kafka phát ra trực tiếp từ nhóm endpoint này; toàn bộ side-effect là ghi DB (`Article`, `AutoWriteConfig`) qua Prisma.

Từ v1.6 (migration `ArticleStatus`/`WorkflowStep` → `WorkflowState` + atomic transitions), trường `status` trong JSON `AutoWriteRunResult` mà cả `run`/`tick` trả về là một giá trị `WorkflowState` (vd. `DRAFTED`, `FACT_CHECKED`, `PUBLISH_READY`, hoặc chuỗi phái sinh `"AWAITING_HUMAN_REVIEW"` khi đang chờ người) — KHÔNG còn là `ArticleStatus` cũ (`DRAFT`/`RUNNING`/`PUBLISH_READY`/`FAILED`) (`src/lib/auto-write/runner.ts:481`). Client tiêu thụ giá trị này ở `src/app/settings/page.tsx:374-384` (xem Known Limitations về hệ quả của thay đổi này).

## Data Schema

| Entity / Table | Trường khóa / quan trọng | Quan hệ / Notes |
|---|---|---|
| `AutoWriteConfig` (`prisma/schema.prisma:256-286`) | `id` (singleton `"default"`, `CONFIG_ID`, `src/lib/auto-write/runner.ts:38`), `enabled`, `scheduleMode` (`interval`\|`daily`), `intervalHours`, `preferredHour`, `timezone`, `domain` (`engineering`\|`soft-skills`\|`product`\|`ai-ml`\|`security`\|`rotate`), `useSeedTopics`, `customTopics`, `seedTopicsEngineering`, `seedTopicsSoftSkills`, `maxPendingReview` (default 3, `:271`), `defaultTargetWordCount` (default 1200), `defaultAvoidFormats` (default `"table"`), `ownerUserId`, `lastRunAt`, `nextRunAt`, `lastError`, `lastArticleId`, `lastDomain` | Bảng cấu hình singleton (luôn đúng 1 dòng `id="default"`, tự tạo lần đầu nếu chưa có — `getAutoWriteConfig`, `src/lib/auto-write/runner.ts:102-117`); `ownerUserId` là FK optional tới `User` (`onDelete: SetNull`, `prisma/schema.prisma:278`) |
| `Article` (chia sẻ với `content.articles-workflow`, `prisma/schema.prisma:90-162`) | `source` (`"auto"` cho bài do scheduler tạo), **`workflowState`** (nguồn sự thật chính từ v1.6, enum `WorkflowState` ~25 giá trị, `:108`), `workflowVersion` (optimistic-concurrency token, tăng mỗi lần transition, `:111`), `status`/`currentStep` (nay chỉ là **legacy projection** suy từ `workflowState` qua `deriveLegacyProjection()` — `src/lib/tfes/state-machine.ts:48-97` — KHÔNG còn được `runner.ts` gán trực tiếp ngoại trừ lúc tạo bài mới), `topic`, `domain`, `targetWordCount`, `avoidFormats`, `createdById`, `errorMessage` | Auto-Write chỉ TẠO (`prisma.article.create`, `src/lib/auto-write/runner.ts:425-439`, gán `workflowState: WorkflowState.IDEA` + `status`/`currentStep` từ `deriveLegacyProjection(WorkflowState.IDEA)` tính ở `:424`) và ĐỌC/RESUME (`findMany` theo `source: "auto"` + `workflowState: { in: AUTO_RUNNABLE_STATES }`, `:387-395`) — toàn bộ field pipeline (`researchBrief`, `insightGate`, …) do `runWorkflowStep()` ghi qua transaction atomic (`transitionArticle`/`patchWorkflowArticle`, `src/lib/tfes/state-machine.ts:143,247`), thuộc phạm vi `content.articles-workflow`. Thay đổi hành vi quan trọng so với bản trước: khi `runWorkflowStep` throw, `runner.ts` **không còn tự ghi `Article.status`/`errorMessage`** — chỉ `AutoWriteConfig.lastError` được cập nhật (xem Business Rules + Known Limitations) |

## Dependencies

| Dependency | Loại | Mục đích | Tác động khi lỗi |
|---|---|---|---|
| `runWorkflowStep()` (`src/lib/tfes/workflow.ts:484`, feature `content.articles-workflow`) | Module nội bộ | Hàm lõi thực thi 1 bước pipeline — Auto-Write chỉ là caller theo lịch, không tự viết logic bước | Lỗi/throw được `tickAutoWrite` bắt lại chỉ để tính `nextRunAt`/`AutoWriteConfig.lastError` (phân loại timeout vs lỗi khác) — **KHÔNG** còn tự ghi `Article.status`/`errorMessage` như bản cũ (`src/lib/auto-write/runner.ts:489-521`) |
| `isRevisionRemediationExhausted` / `isFinalVerificationFormatExhausted` (`src/lib/tfes/retry-policy.ts:4-14`, shared với `content.articles-workflow`) | Module nội bộ (mới) | Regex-match `Article.errorMessage` để `isAutoWorkflowDone()` (`runner.ts:74-93`) biết một bài đã hết lượt sửa (`MAX_REVISION_REMEDIATION_RETRIES=3` hoặc `MAX_FINAL_VERIFICATION_FORMAT_RETRIES=2`, `retry-policy.ts:1-2`) do `runWorkflowStep` đánh dấu (`workflow.ts:1157-1166,1394-1416`) | Nếu chuỗi `errorMessage` mà `workflow.ts` sinh ra lệch khỏi 2 regex này, Auto-Write không nhận ra bài đã hết lượt → có thể tiếp tục resume mỗi tick (+60s) mà không bao giờ coi là `done` |
| `inspectFinalVerification` / `assertFinalVerificationPassed` (`src/lib/tfes/final-verification.ts:38,108`, thuộc `content.articles-workflow`) | Module nội bộ (mới) | Kiểm tra output bước Final Verification (9b) đủ điều kiện `publishReady` (điểm số, gates, fact-check, open actions, blocking claims — xem Business Rules) trước khi `runWorkflowStep` cho chuyển `PUBLISH_READY`; Auto-Write KHÔNG gọi 2 hàm này trực tiếp, chỉ chịu ảnh hưởng gián tiếp qua `errorMessage` | Không đạt → `workflow.ts` giữ bài lại remediation loop; Auto-Write chỉ biết "dừng" khi hết lượt qua `retry-policy.ts` (row trên) |
| PostgreSQL qua Prisma (`src/lib/db.ts`) | DB | Đọc/ghi `AutoWriteConfig`, `Article`, `KnowledgeRecord` (đếm topic đã dùng) | Lỗi DB propagate thành `500 { error }` ở cả 3 route (`.../run/route.ts:14-18`, `.../tick/route.ts:11-15`, `.../cron/auto-write/route.ts:27-29`) |
| `CRON_SECRET` (env var, `.env.example:25-26`) | Config/secret | Xác thực Vercel Cron gọi `GET/POST /cron/auto-write` qua bearer token | Thiếu ở production → mọi request cron bị từ chối `401` (`src/app/api/cron/auto-write/route.ts:6-9`); thiếu ở non-production → tự động cho phép (rủi ro nếu deploy staging nhầm không set `NODE_ENV=production`) |
| `content/ai-tfes/*.md` seed-topic profile qua `parseSeedTopics` (`src/lib/auto-write/schedule.ts:36-48`) + DB override (`hydrateTfesOverrides`, `src/lib/tfes/tfes-docs.ts`, gọi ở `src/lib/auto-write/runner.ts:346`) | File + DB | Nguồn seed topic mặc định theo domain khi `useSeedTopics=true` | Đọc file lỗi → catch rỗng, trả `[]` (không throw, `src/lib/auto-write/schedule.ts:45-47`) — im lặng bỏ qua seed file, không cảnh báo |
| `isTopicUsed`/`topicsOverlap` (`src/lib/auto-write/topic-dedupe.ts:56-89`) | Module nội bộ | Lọc trùng chủ đề (exact + Jaccard similarity + shared-acronym heuristic) trước khi chọn topic mới | Hết topic chưa dùng → `pickTopic` throw (`runner.ts:308-312`), `tickAutoWrite` bắt lại, dời `nextRunAt` theo lịch và ghi `lastError` (`:402-422`) — KHÔNG retry ngay, đợi tới lịch kế tiếp |
| `deriveLegacyProjection` / `isWorkflowTerminal` (`src/lib/tfes/state-machine.ts:48,98`, thuộc `content.articles-workflow`) | Module nội bộ | Auto-Write gọi trực tiếp để: (a) suy `status`/`currentStep` legacy khi tạo bài mới ở `IDEA` (`runner.ts:424`), (b) kiểm tra state kết trong `isAutoWorkflowDone` (`runner.ts:80`) | Nếu bảng ánh xạ legacy (`state-machine.ts:48-97`) thiếu 1 nhánh `WorkflowState`, `status`/`currentStep` legacy hiển thị có thể sai — không ảnh hưởng `workflowState` thật |
| `GET/PUT /settings/auto-write` (feature khác, `admin.settings`, `_meta/manifest.yml:210-229`) | HTTP API nội bộ | Nơi admin thực sự thay đổi `enabled`/lịch/seed/`maxPendingReview` mà Auto-Write đọc | Ngoài phạm vi doc này — xem `admin.settings` |
| `POST /settings/suggest-seeds` (`src/app/api/settings/suggest-seeds/route.ts`, dùng `suggestTrendSeedTopics`, `src/lib/auto-write/suggest-seeds.ts`) | HTTP API + 3rd-party (Tavily + LLM) | Gợi ý seed topic mới theo xu hướng — công cụ hỗ trợ nhập seed, KHÔNG được `tickAutoWrite`/`runner.ts` gọi tới (đứng độc lập) | Ngoài phạm vi doc này |

## Business Rules

- Terminal/"done" detection cho Auto-Write nay tập trung trong `isAutoWorkflowDone()` (`src/lib/auto-write/runner.ts:74-93`, hàm mới hoàn toàn — thay thế check `Article.status` cũ), trả `true` khi bất kỳ điều nào sau đúng:
  - `workflowState` là trạng thái kết (`isWorkflowTerminal`, `src/lib/tfes/state-machine.ts:98-103`: `PUBLISH_READY`/`APPROVED`/`PUBLISHED`/`CORRECTION_REQUIRED`/`RETRACTED`);
  - `isAwaitingHumanReview()` đúng (chờ người xác nhận AI Review, không đổi so với trước);
  - `workflowState === INSIGHT_REJECTED` (Insight Gate từ chối ý tưởng — trạng thái mới của v1.6);
  - `workflowState === FACT_CHECK_FAILED` **và** `isFactRemediationExhausted(errorMessage)` (`src/lib/tfes/fact-ledger.ts:123-125`, hết `MAX_FACT_REMEDIATION_RETRIES=3` lượt sửa Fact Check);
  - `isRevisionRemediationExhausted(errorMessage)` (`src/lib/tfes/retry-policy.ts:1,4-8`) — khớp `errorMessage` mẫu `"Revision chưa đạt sau N lần remediation"` do `runWorkflowStep` ghi khi vượt `MAX_REVISION_REMEDIATION_RETRIES=3` (`src/lib/tfes/workflow.ts:1157-1166`). Điều kiện này **không gate theo `workflowState` cụ thể** — chỉ match `errorMessage`;
  - `isFinalVerificationFormatExhausted(errorMessage)` (`src/lib/tfes/retry-policy.ts:2,10-14`) — khớp mẫu `"Final Verification sai định dạng sau N lần"` khi output LLM bước Final Verification (9b) không đọc được máy (`!machineReadable`) quá `MAX_FINAL_VERIFICATION_FORMAT_RETRIES=2` lần (`src/lib/tfes/workflow.ts:1394-1416`) — cũng không gate theo `workflowState`;
  - `workflowState === READER_SIMULATION_FAILED` và `errorMessage` khớp `/chưa đạt sau/i` (regex lỏng, không có hằng số riêng như 2 mục trên).
- Final Verification (bước 9b, `src/lib/tfes/final-verification.ts`, thuộc `content.articles-workflow` — Auto-Write không gọi trực tiếp) chỉ cho `publishReady=true` khi ĐỦ CẢ: `FINAL_TOTAL_SCORE >= TFES_CONTRACT.finalReview.minimumTotalScore` (95, `src/lib/tfes/contract.ts:9`), `FINAL_INSIGHT_SCORE >= minimumInsightScore` (22, `:10`), `GATES_G1_G8 = PASSED`, Fact Check `verificationStatus = PASSED`, `OPEN_REQUIRED_ACTIONS = 0`, và không còn "blocking claim" nào (fact claim `Unsupported`/`Contradicted`/`Failed`/`Major Issue`, hoặc `Unverifiable` mà KHÔNG được phân loại `Opinion`/`Prediction`) (`src/lib/tfes/final-verification.ts:56-105`). Không đạt → `runWorkflowStep` giữ bài lại remediation loop; chỉ khi hết lượt mới rơi vào 1 trong 2 nhánh "exhausted" ở trên mà Auto-Write nhận biết được qua `retry-policy.ts`.
  > TODO (cần Core/BA): xác nhận rationale cho các ngưỡng cụ thể 95/100, 22/30, và số lượt retry tối đa 3 (revision remediation) / 2 (final-verification format) — `src/lib/tfes/final-verification.ts:38-106`, `src/lib/tfes/retry-policy.ts:1-2`, `src/lib/tfes/contract.ts:8-12` chỉ thể hiện cơ chế, không nêu lý do biên tập.
- Khi `runWorkflowStep` throw lỗi (timeout hay không), `tickAutoWrite` **KHÔNG còn tự ghi `Article.status`/`errorMessage`** như bản trước — hàm chỉ update `AutoWriteConfig` (`lastRunAt`, `nextRunAt`, `lastArticleId`, `lastDomain`, `lastError`) rồi trả kết quả; bản thân `Article` được để nguyên như transaction atomic (`transitionArticle`/`patchWorkflowArticle`, `src/lib/tfes/state-machine.ts:143,247`) đã để lại (`src/lib/auto-write/runner.ts:489-521`). Vì `WorkflowState` không còn giá trị `FAILED`, một lỗi không-timeout không còn "khoá cứng" bài vào trạng thái hỏng vĩnh viễn như `ArticleStatus.FAILED` cũ — nếu `workflowState` hiện tại của bài vẫn nằm trong `AUTO_RUNNABLE_STATES`, lần tick/cron kế tiếp SẼ resume lại và gọi `runWorkflowStep` lần nữa trên cùng bài đó.
- Lỗi có pattern timeout (`/timed? ?out|timeout|Hobby chỉ cho/i`) → chỉ đổi lịch: `nextRunAt = now + 45s` (retry nhanh) và `AutoWriteConfig.lastError` prefix `"Timeout — tự retry sau 45s: …"`; lỗi khác → `nextRunAt` tính theo lịch bình thường (`src/lib/auto-write/runner.ts:491-500`).
- Guard "recover Article kẹt RUNNING quá 90s" và guard "đang có bài auto RUNNING" của bản trước **đã bị xoá hoàn toàn** khỏi `runner.ts` (không còn `ArticleStatus.RUNNING`/state tương đương trong `WorkflowState` — v1.6 chuyển sang transaction atomic, `src/lib/tfes/state-machine.ts:157`, nên không còn trạng thái "đang chạy dở" cần dọn ở tầng ứng dụng). Chạy song song trên cùng 1 bài nay chỉ còn được chặn gián tiếp qua optimistic-concurrency (`expectedState`/`expectedVersion` throw `"Workflow conflict…"`, `src/lib/tfes/state-machine.ts:159-171`) — KHÔNG còn guard tường minh + skip-message thân thiện ở tầng `runner.ts` như trước.
- Ngưỡng dừng hàng đợi: `pendingReady` (đếm `workflowState=PUBLISH_READY`) + `pendingHuman` (đếm bài đang chờ Human Review qua `isAwaitingHumanReview`, `src/lib/tfes/human-review.ts:145-154`) phải `< maxPendingReview` mới cho tạo/chạy bài mới; đủ ngưỡng thì bỏ qua lần chạy, dời `nextRunAt` theo lịch và ghi `lastError` mô tả rõ (`src/lib/auto-write/runner.ts:361-384`).
- Resume ưu tiên bài auto gần nhất (12 bài gần nhất, sắp theo `updatedAt desc`) có `workflowState` nằm trong `AUTO_RUNNABLE_STATES` (20 giá trị "đang chạy dở" của v1.6, `src/lib/auto-write/runner.ts:51-72` — KHÔNG gồm các state kết `PUBLISH_READY`/`APPROVED`/`PUBLISHED`/`CORRECTION_REQUIRED`/`RETRACTED`/`INSIGHT_REJECTED`) và **KHÔNG** chờ Human Review (`isRunnableAutoDraft`, `:95-100`; resume query ở `:387-395`). Lưu ý: `AUTO_RUNNABLE_STATES` KHÔNG loại trừ bài đã hết lượt remediation/format-retry (tức `isAutoWorkflowDone`=true) — Auto-Write vẫn có thể chọn lại và gọi `runWorkflowStep` trên bài đó ở lần tick sau (xem Known Limitations).
- Chọn domain mới chỉ khi tạo bài mới (không có bài để resume): `domain="rotate"` → domain kế tiếp theo `lastDomain` trong danh sách cố định `["engineering","soft-skills","product","ai-ml","security"]` (`nextRotatedDomain`, `src/lib/tfes/domains.ts:124-127`); domain cụ thể → dùng thẳng (`pickDomain`, `src/lib/auto-write/runner.ts:215-222`).
- Chọn topic (`pickTopic`, `src/lib/auto-write/runner.ts:274-315`): gộp seed theo domain (nếu `useSeedTopics`) + seed vận hành riêng domain (`seedTopicsEngineering`/`seedTopicsSoftSkills`) + `customTopics`, dedupe theo key thường-hoá, rồi lọc bỏ topic đã trùng với `topic`/`title` mọi `Article` cùng domain và `title`/`keywords` mọi `KnowledgeRecord` cùng domain (`collectUsedTopics`, `:224-251`) qua heuristic Jaccard/acronym (`topicsOverlap`, `src/lib/auto-write/topic-dedupe.ts:56-84`). Hết topic mới → throw, KHÔNG quay vòng dùng lại topic trùng (`:308-312`).
- Bài mới được tạo ở `workflowState: WorkflowState.IDEA` (không còn `status: DRAFT` gán trực tiếp) — `status`/`currentStep` legacy được suy qua `deriveLegacyProjection(WorkflowState.IDEA)` (`src/lib/tfes/state-machine.ts:48`) rồi gán vào `prisma.article.create` (`src/lib/auto-write/runner.ts:424-439`).
- Sau mỗi lần gọi `runWorkflowStep` thành công: nếu `isAutoWorkflowDone(finished)` thì `nextRunAt` tính lại theo lịch cấu hình (`computeNextRunAt`); nếu CHƯA thì `nextRunAt = now + 60s` để tick/cron kế tiếp tự tiếp tục sớm, không đợi lịch daily/interval (`src/lib/auto-write/runner.ts:451-458`).
  > Phát hiện khi rà soát: điều kiện quyết định `lastError`/`error` trả về (`runner.ts:467-469,485-487`) dùng `!AUTO_RUNNABLE_STATES.includes(finished.workflowState)` để suy "đã fail" — nhưng `AUTO_RUNNABLE_STATES` cũng KHÔNG chứa các state THÀNH CÔNG (`PUBLISH_READY`, `APPROVED`, `PUBLISHED`, `CORRECTION_REQUIRED`, `RETRACTED`) lẫn `INSIGHT_REJECTED` (chúng bị loại vì không cần resume nữa, không phải vì là "fail"). Hệ quả: một lượt chạy đạt `PUBLISH_READY` (thành công) vẫn khớp điều kiện "fail" này, nên `AutoWriteConfig.lastError` bị ghi `finished.errorMessage ?? "Pipeline FAILED"` dù bài THỰC RA đã publish-ready thành công (chi tiết ở Edge Cases + Known Limitations).
- `computeNextRunAt` (`src/lib/auto-write/schedule.ts:107-138`): `scheduleMode="interval"` → `from + intervalHours` giờ (kẹp 1–168h, `src/lib/auto-write/runner.ts:163`); `scheduleMode="daily"` → lần kế tiếp đúng `preferredHour:00` theo `timezone` (nếu đã qua giờ đó trong ngày thì nhảy sang hôm sau).
- `updateAutoWriteConfig` (`src/lib/auto-write/runner.ts:160-213`, thuộc `admin.settings`) kẹp mọi input vào khoảng an toàn: `intervalHours` 1–168, `preferredHour` 0–23, `maxPendingReview` 1–20, `defaultTargetWordCount` trong `[MIN_TARGET_WORD_COUNT, MAX_TARGET_WORD_COUNT]` = 400–2500 (`src/lib/tfes/pipeline-config.ts:11-13`).
- Chưa có REQ/BR liên kết chính thức (dự án mới onboard) — `09-requirements/` chưa có entry trỏ tới `content.auto-write`.

## Edge Cases & Error Handling

| Case | Hành vi mong đợi | Notes |
|---|---|---|
| Admin thường (không phải ADMIN) gọi `/auto-write/run` hoặc `/auto-write/tick` | `403 { error: "Chỉ admin mới được thực hiện" }` | `src/lib/auth.ts:115-121`, `authErrorResponse` (`:131-136`) |
| Chưa đăng nhập gọi `/auto-write/run`/`/auto-write/tick` | `401 { error: "Unauthorized" }` | `src/lib/auth.ts:96-99` |
| Gọi `/cron/auto-write` không có/sai `Authorization: Bearer <CRON_SECRET>` khi secret đã set | `401 { error: "Unauthorized" }` | `src/app/api/cron/auto-write/route.ts:10-16,20-22` |
| `CRON_SECRET` không set + `NODE_ENV=production` | Luôn `401` (an toàn theo mặc định) | `src/app/api/cron/auto-write/route.ts:6-9` |
| `CRON_SECRET` không set + không phải production | Cho phép gọi tự do, không cần header | `src/app/api/cron/auto-write/route.ts:7-9` — chủ ý cho dev/local, nhưng là bẫy nếu staging thiếu `NODE_ENV=production` |
| `enabled=false` và không force | `{ ran: false, skipped: "Auto-write đang tắt" }` | `src/lib/auto-write/runner.ts:350-352` |
| Chưa đến `nextRunAt` và không force | `{ ran: false, skipped: "Chưa đến giờ (next: …)" }` | `src/lib/auto-write/runner.ts:354-359` |
| Đã đủ `pending >= maxPendingReview` | `{ ran: false, skipped: "Đã đủ N/M bài chờ người…" }`, dời `nextRunAt`, ghi `lastError` | `src/lib/auto-write/runner.ts:361-384` |
| Hết topic mới chưa trùng (mọi seed/custom đã dùng) | `{ ran: false, skipped: "<message>", domain }`, dời `nextRunAt`, ghi `lastError`, KHÔNG tạo `Article` | `src/lib/auto-write/runner.ts:308-312,402-422` |
| `runWorkflowStep` throw lỗi timeout | `nextRunAt = +45s`, `AutoWriteConfig.lastError` prefix `"Timeout — tự retry sau 45s: …"`; **`Article` KHÔNG bị `runner.ts` sửa** (khác bản cũ — không còn ép về `DRAFT`) | `src/lib/auto-write/runner.ts:489-512` |
| `runWorkflowStep` throw lỗi khác (không phải timeout) | `nextRunAt` tính theo lịch bình thường, `AutoWriteConfig.lastError` = message (cắt 500 ký tự); **`Article` KHÔNG bị `runner.ts` sửa** — không còn khái niệm `status=FAILED` khoá cứng; bài vẫn còn trong `AUTO_RUNNABLE_STATES` nên sẽ được resume lại ở lần tick sau | `src/lib/auto-write/runner.ts:489-512` |
| Bài rơi vào `FACT_CHECK_FAILED` (hết lượt fact-remediation), hoặc `errorMessage` khớp `isRevisionRemediationExhausted`/`isFinalVerificationFormatExhausted` khi tick tới | `isAutoWorkflowDone` = `true` → coi là `done`, tính lại `nextRunAt` theo lịch (không phải +60s); bài KHÔNG bị Auto-Write đổi state nhưng vẫn còn trong `AUTO_RUNNABLE_STATES` nên có thể bị resume/gọi `runWorkflowStep` lại ở lần chạy kế (xem Known Limitations) | `src/lib/auto-write/runner.ts:74-93` |
| Bài đạt `workflowState=PUBLISH_READY` (thành công) khi tick tới | Coi là `done=true`, tính lại `nextRunAt` theo lịch — **NHƯNG** `AutoWriteConfig.lastError` vẫn bị ghi `finished.errorMessage ?? "Pipeline FAILED"` vì `PUBLISH_READY` không nằm trong `AUTO_RUNNABLE_STATES` (điều kiện coi mọi state "không resumable" là "fail", kể cả state thành công) | `src/lib/auto-write/runner.ts:467-469` — xem Known Limitations |
| Bài đang chờ Human Review khi tick tới | Coi là `done=true`, `lastError = "Chờ người xác nhận Review AI — mở bài trên Biên tập"` | `src/lib/auto-write/runner.ts:470-471` |
| Nút "Chạy ngay" ở client chờ nhận `status="FAILED"` để dừng sớm | KHÔNG BAO GIỜ khớp nữa — server nay trả `status: finished.workflowState` (một giá trị `WorkflowState`, không có `"FAILED"`); vế `lastStatus === "FAILED"` của điều kiện dừng sớm phía client thành dead code | `src/app/settings/page.tsx:377`, `src/lib/auto-write/runner.ts:481` |
| Route-level lỗi bất kỳ khác (ngoài `AuthError`) ở `/auto-write/run`, `/auto-write/tick` | `500 { error: message }` | `src/app/api/auto-write/run/route.ts:14-18`, `.../tick/route.ts:11-15` |
| Route-level lỗi bất kỳ ở `/cron/auto-write` | `500 { error: message }` | `src/app/api/cron/auto-write/route.ts:27-29` |

## Code Map

| Area | Path / Symbol | Trách nhiệm |
|---|---|---|
| Controller / API — force run | `src/app/api/auto-write/run/route.ts:9` (`POST`) | `requireAdmin()` + `tickAutoWrite({ force: true })` |
| Controller / API — scheduled tick (user-triggered) | `src/app/api/auto-write/tick/route.ts:6` (`POST`) | `requireAdmin()` + `tickAutoWrite({ force: false })` |
| Controller / API — cron tick | `src/app/api/cron/auto-write/route.ts:19` (`GET`), `:33` (`POST`, forward sang `GET`) | `authorizeCron()` (`:4-16`) rồi `tickAutoWrite({ force: false })`, không qua session |
| Scheduler engine (state machine driver) | `src/lib/auto-write/runner.ts:345` (`tickAutoWrite`) | Toàn bộ logic: guard pending queue, resume-or-create Article theo `AUTO_RUNNABLE_STATES`, gọi `runWorkflowStep` 1 lần, cập nhật `AutoWriteConfig`. KHÔNG còn tự ghi `Article` khi lỗi (guard "recover RUNNING" cũ đã xoá) |
| Terminal/"done" detection (Auto-Write, mới) | `src/lib/auto-write/runner.ts:51` (`AUTO_RUNNABLE_STATES`), `:74` (`isAutoWorkflowDone`) | Thay thế hoàn toàn logic dựa trên `ArticleStatus` cũ — nguồn sự thật nay là `WorkflowState` + regex trên `errorMessage` |
| Config CRUD (đọc/khởi tạo/ghi) | `src/lib/auto-write/runner.ts:102` (`getAutoWriteConfig`), `:119` (`serializeConfig`), `:160` (`updateAutoWriteConfig`) | Singleton `AutoWriteConfig` (`id="default"`) |
| Topic selection | `src/lib/auto-write/runner.ts:215` (`pickDomain`), `:224` (`collectUsedTopics`), `:257` (`pickFreshTopic`), `:274` (`pickTopic`) | Chọn domain (rotate/fixed) + topic chưa trùng |
| Dedup heuristic | `src/lib/auto-write/topic-dedupe.ts:56` (`topicsOverlap`), `:87` (`isTopicUsed`) | Jaccard + shared-acronym overlap check |
| Schedule math | `src/lib/auto-write/schedule.ts:107` (`computeNextRunAt`), `:140` (`isDue`), `:36` (`parseSeedTopics`), `:50` (`parseCustomTopics`) | Tính giờ chạy kế tiếp theo timezone; parse seed/custom topic text |
| Shared state machine (feature khác) | `src/lib/tfes/workflow.ts:484` (`runWorkflowStep`, `content.articles-workflow`) | Auto-Write KHÔNG tự viết logic bước — gọi lại hàm này |
| State-machine helpers Auto-Write gọi trực tiếp (feature khác) | `src/lib/tfes/state-machine.ts:48` (`deriveLegacyProjection`), `:98` (`isWorkflowTerminal`), `:143` (`transitionArticle`), `:247` (`patchWorkflowArticle`) | `deriveLegacyProjection`/`isWorkflowTerminal` được `runner.ts` import và gọi trực tiếp; `transitionArticle`/`patchWorkflowArticle` là engine transaction atomic bên trong `runWorkflowStep` (liệt kê ở đây để giải thích vì sao guard RUNNING cũ ở `runner.ts` không còn cần thiết) |
| Final Verification (feature khác, mới) | `src/lib/tfes/final-verification.ts:38` (`inspectFinalVerification`), `:108` (`assertFinalVerificationPassed`) | Auto-Write không gọi trực tiếp — chỉ bị ảnh hưởng gián tiếp qua `errorMessage` mà `runWorkflowStep` ghi khi bước 9b fail |
| Retry-policy exhaustion helpers (mới, shared) | `src/lib/tfes/retry-policy.ts:1` (`MAX_REVISION_REMEDIATION_RETRIES=3`), `:2` (`MAX_FINAL_VERIFICATION_FORMAT_RETRIES=2`), `:4` (`isRevisionRemediationExhausted`), `:10` (`isFinalVerificationFormatExhausted`) | Dùng trong `isAutoWorkflowDone()` (`runner.ts:89-90`) để Auto-Write biết dừng resume khi bài hết lượt sửa |
| Human review gate check | `src/lib/tfes/human-review.ts:145` (`isAwaitingHumanReview`) | Auto-Write dùng để đếm hàng chờ + loại bài khỏi resume |
| Fact-check remediation exhaustion (feature khác) | `src/lib/tfes/fact-ledger.ts:123` (`MAX_FACT_REMEDIATION_RETRIES=3`), `:125` (`isFactRemediationExhausted`) | Dùng trong `isAutoWorkflowDone()` (`runner.ts:86-88`), chỉ áp dụng khi `workflowState=FACT_CHECK_FAILED` |
| Domain registry | `src/lib/tfes/domains.ts:3` (`DOMAIN_IDS`), `:106` (`resolveDomainId`), `:110` (`resolveDomainMode`), `:124` (`nextRotatedDomain`) | Nguồn sự thật domain hợp lệ + xoay vòng |
| Client "Chạy ngay" loop | `src/app/settings/page.tsx:316-395` (`runNow`) | Vòng lặp gọi `POST /auto-write/run` tối đa 24 lần ở phía client; điều kiện dừng sớm `lastStatus === "FAILED"` (`:377`) nay là dead code — xem Known Limitations |
| Client "tick khi mở app" (đã tắt) | `src/components/auto-write-watcher.tsx:8` (`AutoWriteWatcher`), dùng ở `src/app/dashboard/page.tsx:6,120` | Component no-op — xem Known Limitations |
| Config (constants) | `src/lib/tfes/pipeline-config.ts:26` (`autoWriteRunNowMaxSteps=24`), `src/lib/tfes/writing-prefs.ts:9-12` (word count bounds) | Ngưỡng dùng chung cho Auto-Write |
| Final Verification score thresholds (feature khác) | `src/lib/tfes/contract.ts:9-10` (`minimumTotalScore=95`, `minimumInsightScore=22`) | Ngưỡng pass dùng bởi `inspectFinalVerification` |
| Cron schedule declaration | `vercel.json:5-9` | `0 2 * * *` UTC gọi `GET /cron/auto-write` |
| Data / Entity | `prisma/schema.prisma:256` (`AutoWriteConfig`), `:108` (`Article.workflowState`) | Schema DB cấu hình scheduler + state machine |
| Related feature doc | `docs/features/content-articles-workflow.md` | State machine `runWorkflowStep`/`WorkflowState`/Final Verification/retry-policy được Auto-Write tái sử dụng, mô tả chi tiết ở đó |
| Service doc | `services/web.md` | Tổng quan service `web` (owner bounded context `editorial-content`) |

## Test / Verification

> TODO (cần Core/DEV): không tìm thấy automated test (unit/integration) cho `tickAutoWrite`, `isAutoWorkflowDone`, `pickTopic`/`topicsOverlap`, `inspectFinalVerification`/`retry-policy`, hay 3 route auto-write/cron trong phạm vi rà soát (`find ... -iname "*auto-write*|*final-verification*|*retry-policy*"` không trả về file test nào) — cần xác nhận có test suite riêng ở nơi khác hay đây là gap thật.

- Gọi `POST /auto-write/tick` khi `AutoWriteConfig.enabled=false` -> kết quả: `{ ran: false, skipped: "Auto-write đang tắt" }`, không tạo/động tới `Article` nào (`src/lib/auto-write/runner.ts:350-352`).
- Gọi `POST /auto-write/run` (force) khi có bài auto ở một `workflowState` thuộc `AUTO_RUNNABLE_STATES` dở dang -> kết quả: resume đúng bài đó (không tạo bài mới), chạy tiếp 1 bước `runWorkflowStep` (`src/lib/auto-write/runner.ts:387-395,445-446`).
- Gọi `GET /cron/auto-write` không có header `Authorization` khi `CRON_SECRET` đã set trên production -> kết quả: `401 { error: "Unauthorized" }`, không chạm `tickAutoWrite` (`src/app/api/cron/auto-write/route.ts:20-22`).
- Cấu hình `maxPendingReview=1`, đã có 1 bài `workflowState=PUBLISH_READY` -> gọi tick -> kết quả: `{ ran: false, skipped: "Đã đủ 1/1 bài chờ người…" }`, `AutoWriteConfig.lastError` được ghi (`src/lib/auto-write/runner.ts:361-384`).
- Domain hết seed/custom topic chưa trùng -> gọi tick -> kết quả: `{ ran: false, skipped: "Hết chủ đề mới cho domain…" }`, không có `Article` mới được tạo (`src/lib/auto-write/runner.ts:308-312,402-422`).
- (Mới) Bài có `errorMessage` khớp `"Revision chưa đạt sau 3 lần remediation"` hoặc `"Final Verification sai định dạng sau 2 lần"` -> gọi tick -> kết quả: `isAutoWorkflowDone` = `true`, `nextRunAt` tính theo lịch (không phải +60s) — nhưng bài vẫn còn `workflowState` trong `AUTO_RUNNABLE_STATES` nên có thể bị resume lại ở lần gọi sau (`src/lib/auto-write/runner.ts:74-93,387-395`).

## Known Limitations

- Cơ chế "tick khi admin mở app" mà comment trong route mô tả (`src/app/api/auto-write/tick/route.ts:6`) thực chất đã bị VÔ HIỆU HOÁ ở tầng UI: `AutoWriteWatcher` được render có điều kiện (`src/app/dashboard/page.tsx:120`) nhưng component chỉ `return null`, không gọi `fetch` nào (`src/components/auto-write-watcher.tsx:8-10`, comment giải thích lý do: tránh `FUNCTION_INVOCATION_TIMEOUT` 504 trên Vercel Hobby khi tick trong request dựng dashboard). Kết quả thực tế: `POST /auto-write/tick` hiện KHÔNG có caller nào trong codebase (chỉ cron và nút "Chạy ngay" `/auto-write/run` là đường chạy thật) — endpoint tồn tại nhưng dead ở phía client.
- `runFullWorkflowToReview()` (`src/lib/auto-write/runner.ts:317-328`, loop tối đa 24 lần gọi `runWorkflowStep` liên tục trong CÙNG 1 request) được export nhưng không có caller nào trong codebase — có vẻ là hàm dự phòng/cũ, rủi ro timeout nếu ai đó gọi trực tiếp trên môi trường Hobby.
- Trên non-production khi `CRON_SECRET` không set, `/cron/auto-write` mở hoàn toàn không cần header (`src/app/api/cron/auto-write/route.ts:7-9`) — an toàn cho dev nhưng là điểm cần review kỹ nếu môi trường staging deploy thiếu `NODE_ENV=production`.
- `maxDuration = 300` khai trên cả 3 route nhưng comment code nhiều chỗ nói rõ giới hạn thực tế của gói Vercel Hobby chỉ ~60s — con số 300 nhiều khả năng chỉ có hiệu lực trên gói Pro trở lên; chưa xác nhận plan Vercel thực tế của dự án.
- Seed topic đọc từ file `content/ai-tfes/*.md` lỗi (file thiếu/hỏng) bị nuốt im lặng, trả mảng rỗng (`src/lib/auto-write/schedule.ts:45-47`) — không có log/cảnh báo nào cho biết seed file đang không đọc được.
- (Mới) 2 guard chống chạy song song của bản trước — "recover Article kẹt RUNNING >90s về DRAFT" và "đang có bài auto RUNNING" — đã bị XOÁ hoàn toàn khỏi `runner.ts` trong đợt migration `ArticleStatus`/`WorkflowStep` → `WorkflowState` (không còn state `RUNNING` tương đương). Bảo vệ song song duy nhất còn lại nằm ở tầng transaction (`expectedState`/`expectedVersion` optimistic-concurrency, `src/lib/tfes/state-machine.ts:159-171`, throw `"Workflow conflict…"` nếu đụng độ) — không còn thông báo skip thân thiện như trước ở `runner.ts`; lỗi conflict rơi thẳng vào nhánh catch "lỗi khác" (không phải timeout) của `tickAutoWrite`.
- (Mới) `AUTO_RUNNABLE_STATES` (`runner.ts:51-72`) bị dùng cho 2 mục đích khác nhau: (a) lọc bài "còn resume được" ở query resume (`:387-395`) — hợp lý, loại các state kết; (b) discriminator "coi là fail" khi tính `lastError`/`error` trả về (`:467-469,485-487`) — điều kiện `!AUTO_RUNNABLE_STATES.includes(finished.workflowState)` coi MỌI state không nằm trong (a) là fail, kể cả các state THÀNH CÔNG (`PUBLISH_READY`, `APPROVED`, `PUBLISHED`, `CORRECTION_REQUIRED`, `RETRACTED`) và `INSIGHT_REJECTED`. Hệ quả quan sát được từ code: một lượt chạy đạt `PUBLISH_READY` (thành công) vẫn bị ghi `AutoWriteConfig.lastError = finished.errorMessage ?? "Pipeline FAILED"`. Chưa rõ đây là chủ ý hay sai sót tồn đọng khi refactor — cần Core/Dev xác nhận (xem TODO ở Business Rules).
- (Mới) Vòng lặp "Chạy ngay" ở client (`src/app/settings/page.tsx:377`) kiểm tra `lastStatus === "PUBLISH_READY" || lastStatus === "FAILED"` để dừng sớm, nhưng `status` server trả về nay là giá trị `WorkflowState` (`runner.ts:481`) — không có giá trị nào literal là `"FAILED"` — nên vế thứ hai thành dead code; loop chỉ còn dừng sớm ở `PUBLISH_READY`, khi server trả `ran:false` (skip), hoặc khi chạy hết `autoWriteRunNowMaxSteps=24` bước.
- (Mới) Bài đã hết lượt remediation/format-retry (`isAutoWorkflowDone`=true qua `isRevisionRemediationExhausted`/`isFinalVerificationFormatExhausted`) vẫn còn `workflowState` nằm trong `AUTO_RUNNABLE_STATES` nên vẫn bị query resume chọn lại (`runner.ts:387-395`) ở lần tick/"Chạy ngay" sau — `isAutoWorkflowDone` chỉ ảnh hưởng lịch `nextRunAt` của lượt chạy VỪA XONG, không tự loại bài này khỏi vòng resume tương lai. Hành vi chính xác của `runWorkflowStep` khi được gọi lại trên một bài đã "hết lượt" thuộc phạm vi `content.articles-workflow`, chưa rà soát sâu ở phạm vi doc này.

## Changelog

> Sync Gate. Changelog mới nhất phải trỏ về `workdocs/<task>/` nếu doc được cập nhật từ task/bug/feature cụ thể.

| Version | Date | Workdoc | Summary | Updated By |
|---|---|---|---|---|
| v1.0.0 | 2026-08-03 | — | Tạo tài liệu feature ban đầu (kb-synthesize, onboarding) | kb-generate |
| v1.0.1 | 2026-08-03 | — | Sửa 3 citation `_meta/manifest.yml` lệch dòng (manifest bị sửa sau khi doc này được sinh, thêm entry mới làm trôi số dòng) | kb-generate |
| v1.0.2 | 2026-08-04 | — | Refresh theo commit `550a4c69ef42` (10 commit kể từ `e486c531`, gồm migration `ArticleStatus`/`WorkflowStep` → `WorkflowState` v1.6 + transaction atomic chạm tới `runner.ts`, và fix cuối cùng "final verification parsing and retries"): thêm `isAutoWorkflowDone()`/`AUTO_RUNNABLE_STATES` (`runner.ts:51-93`) thay guard "recover RUNNING" cũ (đã xoá hoàn toàn); thêm 2 dependency mới `final-verification.ts` (Final Verification bước 9b — score/gates/fact/open-actions/blocking-claims) và `retry-policy.ts` (`MAX_REVISION_REMEDIATION_RETRIES=3`, `MAX_FINAL_VERIFICATION_FORMAT_RETRIES=2`) dùng để phát hiện bài hết lượt sửa; `runner.ts` không còn tự ghi `Article.status`/`errorMessage` khi `runWorkflowStep` throw; cập nhật toàn bộ Main Flow/Business Rules/Edge Cases/Data Schema/Dependencies/Code Map/Known Limitations theo đó; phát hiện thêm 1 khả năng sai lệch tồn đọng (`lastError` ghi `"Pipeline FAILED"` trên cả lượt chạy thành công `PUBLISH_READY`) — flagged TODO cần Core/Dev xác nhận | kb-generate |

<!-- END: feature-content-auto-write -->
