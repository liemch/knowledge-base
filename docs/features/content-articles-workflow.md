# Article Editorial Workflow (AI-Assisted)

> Source Commit: `liemch/contentwrite@e486c531e0ef1ade0091891ada594920de23fd1e`
> Scan Coverage: `src/app/api/articles/[id]/actions/route.ts, src/lib/tfes/workflow.ts, src/lib/tfes/human-review.ts, src/lib/tfes/fact-ledger.ts, src/lib/tfes/desk-state.ts, src/lib/access.ts, src/lib/auth.ts, prisma/schema.prisma (model Article, enum ArticleStatus/WorkflowStep, model KnowledgeRecord)`
> Evidence: `file inspection (Read/Grep) tại commit e486c531e0ef1ade0091891ada594920de23fd1e`
> Last Audited: 2026-08-03

<!-- BEGIN: feature-content-articles-workflow -->

## Business Intent

Đây là pipeline biên tập AI-assisted lõi của hệ thống: đưa một `Article` từ topic rỗng qua Research (tìm ≥3 nguồn độc lập) → Insight Gate (chấm mức L0–L3) → Write (viết 2 nửa) → Finalize (AI review → chờ người xác nhận → fact-check → polish → reader simulation), rồi qua bước duyệt biên tập của con người (`approve`) trước khi `publish`. Đây là feature nghiệp vụ quan trọng nhất trong app vì nó mã hoá chính quy trình "làm sao để sản xuất nội dung AI đáng tin cậy": nhiều cổng chất lượng (số nguồn tối thiểu, ngưỡng Insight Gate, self-check, reader simulation), bắt buộc con người xác nhận từng finding của AI Review + chốt từng claim Fact-check trước khi được phép `approve`, và một điểm biên tập (1–5) gắn với mỗi bài đã duyệt (`reviewerNotes`, `editorialScore`, `approvedAt`). Giá trị nghiệp vụ: cho phép đội biên tập nhỏ mở rộng quy mô viết bài bằng AI mà vẫn giữ quyền kiểm soát chất lượng và trách nhiệm giải trình.

`content.articles-workflow` (manifest `_meta/manifest.yml:107-119`) — bounded context `editorial-content`, owned bởi service `web`.

> TODO (cần Core/BA): xác nhận rationale nghiệp vụ đằng sau các ngưỡng cụ thể — tại sao Insight Gate lấy mốc "≥ L2", tại sao tối đa 2 lần nghiên cứu lại (`MAX_GATE_RESEARCH_RETRIES`, `src/lib/tfes/workflow.ts:161`), tại sao Reader Simulation chỉ retry 1 lần (`PIPELINE_CONFIG.retries.maxReaderSimRetries`, `src/lib/tfes/pipeline-config.ts:24`) rồi cho soft-pass thay vì chặn cứng. Code chỉ thể hiện cơ chế, không nêu lý do biên tập đằng sau các con số này.

## Actors / Roles

| Actor / Role | Quyền / Trách nhiệm |
|---|---|
| `EDITOR`/`ADMIN` đã đăng nhập (`requireUser()`, `src/lib/auth.ts:96-113`) | Gọi mọi action trên bài **do chính mình tạo**; `ADMIN` không giới hạn quyền sở hữu (`assertCanAccessArticle`, `src/lib/access.ts:20-27`) |
| Guest / chưa đăng nhập | `401 Unauthorized` ngay tại `requireUser()`, trước khi chạm tới bất kỳ action nào (`src/lib/auth.ts:96-99`, `src/app/api/articles/[id]/actions/route.ts:20`) |
| System — Auto-Write scheduler (feature khác, `content.auto-write`, `_meta/manifest.yml:146-162`) | Gọi trực tiếp `runWorkflowStep()` (không qua HTTP endpoint này) từ job nền để tự động chạy pipeline cho bài `source: "auto"` (`src/lib/auto-write/runner.ts:268,418`) — vai trò `admin`/`cron-secret`, nằm ngoài phạm vi rà soát của doc này, chỉ ghi nhận vì dùng chung state machine |

Không có hệ thống permission-key hình thức trong codebase này (giống `content.articles-crud`) — phân quyền chỉ dựa trên `role` (ADMIN/EDITOR) + so khớp `createdById` qua `assertCanAccessArticle` (`src/lib/access.ts:20-27`). Không action nào trong nhóm này yêu cầu `requireAdmin()` (`src/lib/auth.ts:115-121`).

## Main Flow

```mermaid
stateDiagram-v2
    [*] --> DRAFT

    DRAFT --> RUNNING: action=run-step (workflow.ts L452-455)

    state RUNNING {
        [*] --> RESEARCH
        RESEARCH --> INSIGHT: brief synthesized (workflow.ts L556-570)
        INSIGHT --> RESEARCH: Gate dưới L2, còn lượt retry (workflow.ts L616-637)
        INSIGHT --> WRITE: planning xong (workflow.ts L700-737)
        WRITE --> FINALIZE: draft A+B ghép xong (workflow.ts L804-847)
        FINALIZE --> FINALIZE: review / await-human / fact / polish loop nội bộ (workflow.ts L862-1393)
        FINALIZE --> [*]: reader-sim xong
    }

    RUNNING --> DRAFT: phase xong còn bước tiếp, hoặc lỗi recoverable timeout/quality (workflow.ts L1413)
    RUNNING --> FAILED: Insight Gate dưới L2 hết lượt retry (workflow.ts L598-613), hoặc lỗi không recoverable khác (workflow.ts L1413)
    RUNNING --> PUBLISH_READY: FINALIZE reader-sim đạt hoặc soft-pass hết lượt (workflow.ts L1164-1182)

    FAILED --> RUNNING: action=run-step retry — chỉ PUBLISHED bị chặn, FAILED KHÔNG bị chặn (workflow.ts L446-450)

    PUBLISH_READY --> APPROVED: action=approve, đủ hero image/điểm 1-5/ack review/ack fact-check (workflow.ts L1504-1599)
    PUBLISH_READY --> PUBLISHED: action=publish, bỏ qua hoàn toàn approve (workflow.ts L1604-1614)
    APPROVED --> PUBLISHED: action=publish (workflow.ts L1604-1614)

    PUBLISHED --> [*]: run-step bị chặn cứng, trạng thái cuối (workflow.ts L446-448)

    DRAFT --> DRAFT: action=reset, xoá mọi artifact pipeline (workflow.ts L1431-1453)
    RUNNING --> DRAFT: action=reset
    FAILED --> DRAFT: action=reset
    PUBLISH_READY --> DRAFT: action=reset
    APPROVED --> DRAFT: action=reset
    PUBLISHED --> DRAFT: action=reset, không có guard theo status
```

Chi tiết các phase con bên trong `FINALIZE` (review → await-human → fact → polish → reader-sim) không vẽ hết trong diagram vì quá sâu — xem bảng **Business Rules** bên dưới, mỗi phase đều trích dẫn `path:line`.

## APIs / Events / Jobs

| Type | Method / Event / Job | Path / Topic | Mục đích | Payload / Notes |
|---|---|---|---|---|
| API | `POST` (`action: "run-step"`) | `/api/articles/:id/actions` | Chạy 1 bước tiếp theo của pipeline (RESEARCH→INSIGHT→WRITE→FINALIZE, nhiều phase con mỗi bước) | Không cần payload thêm; trả `{ article, timings }` (`src/app/api/articles/[id]/actions/route.ts:51-61`) |
| API | `POST` (`action: "reset"`) | `/api/articles/:id/actions` | Xoá toàn bộ artifact pipeline, đưa bài về `DRAFT`/`RESEARCH` | Không guard theo status hiện tại (`src/app/api/articles/[id]/actions/route.ts:62-65`, `src/lib/tfes/workflow.ts:1431-1453`) |
| API | `POST` (`action: "confirm-human-review"`) | `/api/articles/:id/actions` | Người xác nhận từng finding (Fail/Revision) trong AI Editorial Review, mở khoá Fact-check | Body: `{ items: HumanReviewItem[], notes? }` (`src/app/api/articles/[id]/actions/route.ts:66-72`, `src/lib/tfes/workflow.ts:1458-1502`) |
| API | `POST` (`action: "polish-human-edits"`) | `/api/articles/:id/actions` | Polish nhẹ bản sạch, tôn trọng chỉnh sửa tay của biên tập viên | Body: `{ notes? }` (`src/app/api/articles/[id]/actions/route.ts:73-76`, `src/lib/tfes/workflow.ts:1685-1781`) |
| API | `POST` (`action: "save-fact-verdicts"`) | `/api/articles/:id/actions` | Lưu xác nhận người cho từng claim Fact-check (fixed/accept/pending) vào `deskJson` | Body: `{ factClaims: [{ id, humanDisposition, note? }] }` (`src/app/api/articles/[id]/actions/route.ts:77-80`, `src/lib/tfes/workflow.ts:1784-1799`) |
| API | `POST` (`action: "approve"`) | `/api/articles/:id/actions` | Duyệt bài (`PUBLISH_READY` → `APPROVED`) kèm hero image, điểm biên tập, ack review + fact-check | Body: `{ notes?, allowWithoutHero?, editorialScore, checklist?, reviewFindingsAck? }` (`src/app/api/articles/[id]/actions/route.ts:81-89`, `src/lib/tfes/workflow.ts:1504-1599`) |
| API | `POST` (`action: "publish"`) | `/api/articles/:id/actions` | Đăng bài (`APPROVED` hoặc `PUBLISH_READY` → `PUBLISHED`) | Không cần payload thêm (`src/app/api/articles/[id]/actions/route.ts:90-93`, `src/lib/tfes/workflow.ts:1601-1639`) |

Không có event/Kafka/cron nào phát ra trực tiếp từ endpoint này. Side-effect "nuôi gold sample" sau `publish` là nội bộ (best-effort DB write), không phải event/queue thật (`src/lib/tfes/workflow.ts:1616-1636`). `maxDuration = 300` giây được khai báo trên route vì mỗi phase có thể gọi LLM lâu (`src/app/api/articles/[id]/actions/route.ts:105`).

## Data Schema

| Entity / Table | Trường khóa / quan trọng | Quan hệ / Notes |
|---|---|---|
| `Article` | `status` (`ArticleStatus`: DRAFT/RUNNING/PUBLISH_READY/APPROVED/PUBLISHED/FAILED, `prisma/schema.prisma:10-17`), `currentStep` (`WorkflowStep`: RESEARCH/INSIGHT/WRITE/FINALIZE, nullable, `prisma/schema.prisma:19-24`), `researchBrief`, `insightGate`, `draft12`, `factCheck`, `knowledgeRecord`, `cleanPublish`, `heroBrief`, `deskJson`, `reviewerNotes`, `approvedAt`, `publishedAt`, `errorMessage` (`prisma/schema.prisma:47-100`) | Mỗi bước pipeline lưu vào field text/markdown riêng, có "marker" ẩn (HTML comment, xem `src/lib/tfes/parser.ts:4-27`) để biết bước đã xong tới đâu — không có bảng phụ cho từng bước |
| `KnowledgeRecord` (model DB) | `articleId` (unique), `title`, `domain`, `coreMessage`, `editorialScore` (`prisma/schema.prisma:135-146`) | Upsert khi `approveArticle` thành công và `article.title` tồn tại (`src/lib/tfes/workflow.ts:1580-1596`); soft-link qua `articleId`, không có `@relation` khai báo tới `Article` (giống `content.articles-crud`) |
| `deskJson` (JSON blob trên `Article`, không phải bảng riêng) | `factClaims: FactClaimState[]` (`id, humanDisposition, note?`), `editNote`, `editedAt`, `factAckAt` (`src/lib/tfes/desk-state.ts:1-14`) | Nơi `save-fact-verdicts` ghi và `approve` đọc lại để chặn duyệt khi còn claim Fact-check xấu chưa chốt |

## Dependencies

| Dependency | Loại | Mục đích | Tác động khi lỗi |
|---|---|---|---|
| LLM qua `chatCompletion` (`src/lib/nvidia.ts`, dùng ở mọi phase trong `src/lib/tfes/workflow.ts`) | 3rd-party (LLM API) | Sinh research brief, insight gate/decision/planning, draft A/B, AI review, fact-check, polish, hero brief, reader-sim | Timeout/lỗi → catch-all redact secrets rồi set `DRAFT` (retry được) hoặc `FAILED` tuỳ pattern lỗi (`src/lib/tfes/workflow.ts:1397-1428`); route có `maxDuration = 300`s (`src/app/api/articles/[id]/actions/route.ts:105`) |
| Web search Tavily qua `webSearch` (`src/lib/search.ts`) | 3rd-party API | Research Phase 1 — cần ≥3 nguồn độc lập | 0 kết quả hoặc <3 URL độc lập → throw ngay, request trả `400` (`src/lib/tfes/workflow.ts:501-510`) |
| PostgreSQL qua Prisma (`src/lib/db.ts`) | DB | Đọc/ghi toàn bộ state `Article`/`KnowledgeRecord` | `DATABASE_URL` thiếu → throw lúc khởi tạo client |
| `src/lib/access.ts` (`assertCanAccessArticle`) | Module nội bộ | Chặn user không sở hữu bài (trừ `ADMIN`) trước khi vào switch action | Không đúng quyền → `403` (`src/app/api/articles/[id]/actions/route.ts:26`) |
| `src/lib/tfes/quality.ts`, `src/lib/tfes/parser.ts` | Module nội bộ | Toàn bộ cổng chất lượng (word bounds, dry-opener check, self-check) + parser marker ẩn điều khiển phase hiện tại | Fail gate → giữ `DRAFT` + `errorMessage` mô tả lỗi cụ thể, không tự nhảy step |
| `src/lib/tfes/fact-ledger.ts`, `src/lib/tfes/desk-state.ts` | Module nội bộ | Parse claim Fact-check + chặn `approve` khi còn claim xấu chưa chốt | `unresolvedBadClaims.length > 0` → `approveArticle` throw, `400` (`src/lib/tfes/workflow.ts:1552-1562`) |
| `src/lib/auto-write/runner.ts` (feature khác, `content.auto-write`) | Module nội bộ | Gọi lại `runWorkflowStep()` theo lịch cho bài `source: "auto"` — dùng chung state machine này | Lỗi ở job đó không ảnh hưởng trực tiếp tới endpoint `/actions` (job độc lập, ngoài phạm vi doc này) |

## Business Rules

- `run-step` chỉ bị chặn cứng khi `status === PUBLISHED`; **`FAILED` KHÔNG bị chặn** — gọi `run-step` lại trên bài `FAILED` sẽ tiếp tục chạy từ `currentStep` hiện tại (`src/lib/tfes/workflow.ts:446-450`). Mỗi lần `run-step` luôn set `status = RUNNING` trước khi xử lý, bất kể status trước đó (`src/lib/tfes/workflow.ts:452-455`).
- RESEARCH gồm 2 phase: (1) Tavily search — cần **≥3 URL độc lập**, đánh dấu `<!--TFES_SEARCH_BLOB-->`; (2) LLM verify+synthesis → chuyển `currentStep=INSIGHT` (`src/lib/tfes/workflow.ts:476-570`).
- INSIGHT gồm Gate (L0–L3) → Decision → Planning (`insightPhaseOf`, `src/lib/tfes/workflow.ts:139-158`). Gate "CHƯA ĐẠT" (< L2, `failedInsightGate`, `src/lib/tfes/workflow.ts:419-436`) quay lại RESEARCH tối đa `MAX_GATE_RESEARCH_RETRIES = 2` lần, xoá sạch `researchBrief/draft12/factCheck/knowledgeRecord/cleanPublish/heroBrief` để làm lại (`src/lib/tfes/workflow.ts:161,616-637`); hết lượt → `status=FAILED` kèm `errorMessage` giải thích (`src/lib/tfes/workflow.ts:598-613`).
- WRITE viết theo 2 nửa (Phase A/B, đánh dấu `WRITE_HALF_MARK`/`WRITE_DONE_MARK`); mỗi nửa phải qua `assertWritePhaseQuality`, bản ghép phải qua `assertFullDraftQuality` trước khi chuyển `FINALIZE` (`src/lib/tfes/workflow.ts:754-847`).
- FINALIZE là chuỗi phase dài nhất, xác định qua `finalizePhaseOf` (`src/lib/tfes/workflow.ts:393-417`): `review` (AI review + đánh dấu chờ người, `862-901`) → `await-human` (khoá cứng, KHÔNG gọi LLM, chỉ chờ action `confirm-human-review`, `904-913`) → `fact` (fact-check, `916-957`) → `publish`-phase nội bộ (dựng `cleanPublish` lần đầu — **tên trùng nhưng KHÁC action `publish`**, `1185-1393`) → `polish` (polish + self-check + hero brief, `960-1107`) → `reader-sim` (mô phỏng người đọc, `1110-1182`) → `PUBLISH_READY`.
- `await-human`: pipeline không tự vượt qua được — bắt buộc gọi `confirm-human-review` (`isAwaitingHumanReview`, `src/lib/tfes/human-review.ts:145-154`) và phải xác nhận (`fixed`/`accept`) **từng** finding do `parseEditorialFindings` trích ra từ AI Review; thiếu cái nào bị chặn kèm số lượng còn thiếu (`src/lib/tfes/workflow.ts:1464-1480`).
- Reader Simulation: fail thì retry tối đa `PIPELINE_CONFIG.retries.maxReaderSimRetries = 1` lần (quay lại polish kèm feedback); hết lượt vẫn cho **soft-pass** lên `PUBLISH_READY` (không chặn cứng) (`src/lib/tfes/workflow.ts:163,1139-1182`, `src/lib/tfes/pipeline-config.ts:24`).
- `approve` (`PUBLISH_READY` → `APPROVED`) yêu cầu ĐỦ các điều kiện: (1) status đúng `PUBLISH_READY`; (2) có `heroImageUrl` hoặc `allowWithoutHero=true`; (3) `editorialScore` nguyên 1–5; (4) nếu điểm ≤2 phải có `notes` ≥8 ký tự; (5) mọi finding AI Review đã có trong `reviewFindingsAck`; (6) mọi claim Fact-check "xấu" (`Unsupported/Contradicted/Failed/Major Issue`) đã được người chốt (`fixed`/`accept`) trong `deskJson` (`src/lib/tfes/workflow.ts:1504-1562`). Thành công còn upsert model `KnowledgeRecord` nếu `article.title` tồn tại (`src/lib/tfes/workflow.ts:1580-1596`).
- `publish` chấp nhận CẢ `APPROVED` LẪN `PUBLISH_READY` làm status nguồn — nghĩa là có thể **bỏ qua hoàn toàn bước `approve`** nếu bài đang `PUBLISH_READY` (`src/lib/tfes/workflow.ts:1604-1606`). Thành công có side-effect "nuôi gold sample" nếu `KnowledgeRecord.editorialScore >= 4`, best-effort — lỗi không chặn publish (`src/lib/tfes/workflow.ts:1616-1636`).
- `reset` KHÔNG có bất kỳ guard theo status nào — có thể reset cả bài đã `PUBLISHED`, xoá sạch mọi field pipeline (`researchBrief, insightGate, draft12, factCheck, knowledgeRecord, cleanPublish, heroBrief, heroImage*, galleryJson, deskJson`) về `DRAFT`/`RESEARCH` (`src/lib/tfes/workflow.ts:1431-1453`).
- `polish-human-edits` chặn khi bài đã `PUBLISHED`, yêu cầu `cleanPublish` hiện có ≥80 ký tự; giữ nguyên `PUBLISH_READY` nếu bài từng đạt tới đó (hoặc đã `APPROVED`/có mark `READER_SIM_DONE_MARK`), ngược lại hạ về `DRAFT`; lỗi LLM ở action này KHÔNG BAO GIỜ set `FAILED` (khác `run-step`) (`src/lib/tfes/workflow.ts:1690-1697,1744-1780`).

Chưa có REQ/BR liên kết chính thức (dự án mới onboard) — `09-requirements/` chưa có entry trỏ tới `content.articles-workflow`.

## Edge Cases & Error Handling

| Case | Hành vi mong đợi | Notes |
|---|---|---|
| Chưa đăng nhập / session hết hạn / tài khoản `active=false` | `401 { error: "Unauthorized" }` hoặc message cụ thể | `src/lib/auth.ts:96-105` |
| Article id không tồn tại | `404 { error: "Not found" }` | `src/app/api/articles/[id]/actions/route.ts:22-25` |
| Truy cập bài không thuộc quyền sở hữu | `403 { error: "Không có quyền với bài này" }` | `src/lib/access.ts:20-27` |
| `action` không thuộc 7 giá trị hợp lệ | `400 { error: "action không hợp lệ" }` | `src/app/api/articles/[id]/actions/route.ts:94-95` |
| `run-step` gọi khi `status=PUBLISHED` | Throw "Bài đã đăng, không thể chạy lại chu trình" → `400` | `src/lib/tfes/workflow.ts:446-448` |
| Research: Tavily trả 0 kết quả | Throw kèm gợi ý kiểm tra `TAVILY_API_KEY` → `400` | `src/lib/tfes/workflow.ts:501-505` |
| Research: <3 nguồn độc lập | Throw yêu cầu đổi topic/thử lại → `400` | `src/lib/tfes/workflow.ts:506-510` |
| Insight Gate < L2 sau `MAX_GATE_RESEARCH_RETRIES=2` lần | `status=FAILED`, `errorMessage` giải thích rõ, cần đổi topic/góc hoặc gọi `reset` | `src/lib/tfes/workflow.ts:598-613` |
| WRITE Phase A/B trả rỗng | Throw "Viết nửa đầu/sau trả về rỗng — chạy lại bước Viết bài" → `400`, giữ nguyên step để retry | `src/lib/tfes/workflow.ts:782-784,827-829` |
| LLM timeout (`timed? ?out`/`Hobby chỉ cho`) | `status=DRAFT` (retryable), giữ `currentStep`, message đã redact secrets | `src/lib/tfes/workflow.ts:1400,1410-1414` |
| Lỗi chất lượng (quality gate fail, thiếu nguồn, nghi bịa nội dung…) | `status=DRAFT` (retryable) thay vì `FAILED` | `src/lib/tfes/workflow.ts:1401-1414` |
| Lỗi "listicle" ở draft | Xoá `draft12`, đưa `currentStep` về `WRITE` để viết lại từ đầu | `src/lib/tfes/workflow.ts:1406,1415-1419` |
| Lỗi chất lượng bản sạch (Clean Publish) không phải listicle | Giữ nguyên `cleanPublish` cũ, `currentStep=FINALIZE` để polish tiếp lần sau (không viết lại từ nháp) | `src/lib/tfes/workflow.ts:1408,1420-1424` |
| Lỗi khác không khớp pattern timeout/quality | `status=FAILED` (terminal — cần `reset` hoặc can thiệp tay) | `src/lib/tfes/workflow.ts:1413` |
| `confirm-human-review` gọi khi bài không ở trạng thái chờ review | Throw "Bài này không đang chờ xác nhận Review người" → `400` | `src/lib/tfes/human-review.ts:145-154`, `src/lib/tfes/workflow.ts:1464-1466` |
| `confirm-human-review` thiếu ack cho 1+ finding | Throw kèm số lượng còn thiếu → `400` | `src/lib/tfes/workflow.ts:1468-1480` |
| `approve` khi `status !== PUBLISH_READY` | Throw "Chỉ duyệt bài ở trạng thái Publish Ready" → `400` | `src/lib/tfes/workflow.ts:1516-1518` |
| `approve` thiếu hero image và không `allowWithoutHero` | Throw yêu cầu gen ảnh trước hoặc chọn duyệt-không-ảnh → `400` | `src/lib/tfes/workflow.ts:1520-1524` |
| `approve` thiếu/điểm ngoài 1–5, hoặc điểm ≤2 thiếu ghi chú | Throw tương ứng → `400` | `src/lib/tfes/workflow.ts:1526-1539` |
| `approve` còn claim Fact-check xấu chưa chốt | Throw kèm số lượng → `400` | `src/lib/tfes/workflow.ts:1552-1562` |
| `publish` khi status không phải `APPROVED`/`PUBLISH_READY` | Throw "Bài cần được duyệt trước khi publish" → `400` | `src/lib/tfes/workflow.ts:1604-1606` |
| `polish-human-edits` khi bài đã `PUBLISHED` | Throw "Bài đã publish" → `400` | `src/lib/tfes/workflow.ts:1691-1693` |
| `polish-human-edits` khi chưa có `cleanPublish` ≥80 ký tự | Throw "Chưa có bản sạch để polish theo chỉnh sửa" → `400` | `src/lib/tfes/workflow.ts:1695-1697` |
| `polish-human-edits` LLM lỗi | `errorMessage` set, status về `PUBLISH_READY` (nếu đang ở đó) hoặc `DRAFT` — KHÔNG bao giờ set `FAILED` (khác `run-step`) | `src/lib/tfes/workflow.ts:1767-1780` |
| Gold-sample nurture lỗi sau `publish` | Nuốt lỗi (try/catch rỗng), không chặn `publish` | `src/lib/tfes/workflow.ts:1616-1636` |
| Lỗi bất kỳ khác trong handler (catch chung route) | `400 { error: message }` (trừ khi là `AuthError` → dùng status của lỗi đó) | `src/app/api/articles/[id]/actions/route.ts:97-102` |

## Code Map

| Area | Path / Symbol | Trách nhiệm |
|---|---|---|
| Controller / API | `src/app/api/articles/[id]/actions/route.ts:18` (`POST`) | Dispatch theo `body.action` (7 nhánh), auth + ownership check trước switch |
| Auth | `src/lib/auth.ts:96` (`requireUser`), `:131` (`authErrorResponse`) | Xác thực session |
| Authorization | `src/lib/access.ts:20` (`assertCanAccessArticle`) | Chặn user không sở hữu bài (trừ `ADMIN`) |
| State machine — Research/Insight/Write/Finalize | `src/lib/tfes/workflow.ts:438` (`runWorkflowStep`) | Hàm lõi — toàn bộ logic 4 `WorkflowStep` + nhiều phase con |
| State machine — reset | `src/lib/tfes/workflow.ts:1431` (`resetWorkflow`) | Xoá mọi artifact pipeline |
| State machine — human review gate | `src/lib/tfes/workflow.ts:1458` (`confirmHumanReview`), `src/lib/tfes/human-review.ts:43` (`parseEditorialFindings`), `:145` (`isAwaitingHumanReview`), `:185` (`applyHumanReviewToKnowledge`) | Chặn Fact-check tới khi người xác nhận đủ finding |
| State machine — human edit polish | `src/lib/tfes/workflow.ts:1685` (`polishFromHumanEdits`) | Polish tôn trọng sửa tay, không đổi status cứng nhắc |
| State machine — fact verdicts | `src/lib/tfes/workflow.ts:1784` (`saveFactHumanVerdicts`), `src/lib/tfes/fact-ledger.ts:30` (`parseFactClaims`), `:91` (`unresolvedBadClaims`), `src/lib/tfes/desk-state.ts:30` (`mergeDeskJson`) | Lưu + kiểm tra tình trạng chốt claim Fact-check |
| State machine — approve | `src/lib/tfes/workflow.ts:1504` (`approveArticle`) | `PUBLISH_READY` → `APPROVED` + mọi precondition |
| State machine — publish | `src/lib/tfes/workflow.ts:1601` (`publishArticle`) | `APPROVED`/`PUBLISH_READY` → `PUBLISHED` + gold-sample nurture |
| Quality gates | `src/lib/tfes/quality.ts` (`assertWritePhaseQuality`, `assertFullDraftQuality`, `assertCleanPublishQuality`, `editorialSelfCheck`, …) | Toàn bộ ngưỡng chất lượng chặn/sửa nội dung AI |
| Pipeline markers/phase detection | `src/lib/tfes/parser.ts:4-27` (các hằng `*_MARK`), `src/lib/tfes/workflow.ts:139` (`insightPhaseOf`), `:393` (`finalizePhaseOf`) | Marker ẩn (HTML comment) trong text field điều khiển phase hiện tại |
| Config | `src/lib/tfes/pipeline-config.ts:24` (`maxReaderSimRetries`) | Ngưỡng retry Reader Simulation |
| Data / Entity | `prisma/schema.prisma:10` (`ArticleStatus`), `:19` (`WorkflowStep`), `:47` (`Article`), `:135` (`KnowledgeRecord`) | Schema DB |
| Related feature (dùng chung state machine, job khác) | `src/lib/auto-write/runner.ts:268,418` | Gọi `runWorkflowStep` theo lịch cho `content.auto-write` |
| Service doc | `services/web.md` | Tổng quan service `web` (owner bounded context `editorial-content`) |

## Test / Verification

> TODO (cần Core/DEV): chưa tìm thấy automated test (unit/integration) trực tiếp cho endpoint `/api/articles/:id/actions` hoặc `src/lib/tfes/workflow.ts` trong phạm vi rà soát — cần xác nhận có test suite riêng hay không trước khi coi đây là gap thật.

- Gọi `run-step` liên tục trên 1 bài mới tạo (topic hợp lệ, ≥3 nguồn search) -> kết quả: đi hết RESEARCH→INSIGHT→WRITE→FINALIZE, status cuối `PUBLISH_READY`, `currentStep=null` (`src/lib/tfes/workflow.ts:1164-1182`).
- Gọi `run-step` khi Tavily trả <3 nguồn độc lập -> kết quả: `400`, `researchBrief` không được lưu (`src/lib/tfes/workflow.ts:506-510`).
- Gọi `approve` khi chưa tick đủ `reviewFindingsAck` cho các finding từ AI Review -> kết quả: `400` kèm số lượng còn thiếu (`src/lib/tfes/workflow.ts:1541-1550`).
- Gọi `publish` trực tiếp trên bài `PUBLISH_READY` (chưa từng gọi `approve`) -> kết quả: `200`, status `PUBLISHED`, `approvedAt` vẫn `null` (`src/lib/tfes/workflow.ts:1604-1614`).
- Gọi `reset` trên bài `PUBLISHED` -> kết quả: status về `DRAFT`, `currentStep=RESEARCH`, mọi field pipeline về `null`, không có cảnh báo/guard nào chặn (`src/lib/tfes/workflow.ts:1431-1453`).

## Known Limitations

- `reset` không guard theo status — có thể vô tình xoá dữ liệu pipeline của một bài đã `PUBLISHED` (`src/lib/tfes/workflow.ts:1431-1453`); an toàn (nếu có) phải nằm ở tầng UI (confirm dialog), chưa xác nhận UI có làm việc này.
- `publish` không bắt buộc phải qua `approve` (chấp nhận cả `PUBLISH_READY`) — mọi validation của `approveArticle` (điểm biên tập, ack review, ack fact-check) có thể bị bỏ qua hoàn toàn nếu FE gọi thẳng action `publish` (`src/lib/tfes/workflow.ts:1604-1606`).
- `run-step` không chặn khi `status=FAILED` — chỉ chặn `PUBLISHED` — nên "FAILED là ngõ cụt" chỉ đúng nếu FE tự ẩn nút retry; API vẫn cho phép chạy lại (`src/lib/tfes/workflow.ts:446-450`).
- Toàn bộ state machine điều khiển bằng marker HTML-comment ẩn trong các field text (`researchBrief`, `insightGate`, `draft12`, `knowledgeRecord`, `cleanPublish`) thay vì một cột trạng thái tường minh riêng cho từng phase — không có validation nào phát hiện nếu marker bị mất/hỏng do thao tác ngoài luồng API này (script/migration/DB edit trực tiếp).

## Changelog

> Sync Gate. Changelog mới nhất phải trỏ về `workdocs/<task>/` nếu doc được cập nhật từ task/bug/feature cụ thể.

| Version | Date | Workdoc | Summary | Updated By |
|---|---|---|---|---|
| v1.0.0 | 2026-08-03 | — | Tạo tài liệu feature ban đầu (kb-synthesize, onboarding) | kb-generate |
| v1.0.1 | 2026-08-03 | — | Sửa 2 citation `_meta/manifest.yml` lệch dòng (manifest bị sửa sau khi doc này được sinh, thêm entry mới làm trôi số dòng) | kb-generate |

<!-- END: feature-content-articles-workflow -->
