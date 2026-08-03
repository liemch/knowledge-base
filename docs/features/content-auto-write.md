# Automated Article Writing (Auto-Write)

> Source Commit: `liemch/contentwrite@e486c531e0ef1ade0091891ada594920de23fd1e`
> Scan Coverage: `src/app/api/auto-write/run/route.ts, src/app/api/auto-write/tick/route.ts, src/app/api/cron/auto-write/route.ts, src/lib/auto-write/runner.ts, src/lib/auto-write/schedule.ts, src/lib/auto-write/topic-dedupe.ts, src/lib/tfes/workflow.ts (runWorkflowStep, shared), src/lib/tfes/human-review.ts, src/lib/tfes/domains.ts, src/lib/tfes/pipeline-config.ts, src/components/auto-write-watcher.tsx, src/app/dashboard/page.tsx, prisma/schema.prisma (model AutoWriteConfig), vercel.json, .env.example`
> Evidence: `file inspection (Read/Grep) tại commit e486c531e0ef1ade0091891ada594920de23fd1e`
> Last Audited: 2026-08-03

<!-- BEGIN: feature-content-auto-write -->

## Business Intent

Auto-Write là bộ máy lên lịch (scheduler) chạy KHÔNG người can thiệp bài viết `source: "auto"` qua đúng state machine biên tập đã mô tả ở `content.articles-workflow` (`docs/features/content-articles-workflow.md`) — tự chọn chủ đề chưa trùng, tự tạo `Article`, rồi tự gọi từng bước pipeline (Research → Insight → Write → Finalize) cho tới khi bài `PUBLISH_READY`, `FAILED`, hoặc phải dừng chờ người duyệt AI Review. Giá trị nghiệp vụ: cho phép sản xuất nội dung liên tục theo lịch (hoặc theo yêu cầu admin "Chạy ngay") mà không cần biên tập viên tự tay bấm từng bước, đồng thời tự giới hạn số bài chờ duyệt để tránh ngập hàng đợi review (`maxPendingReview`, `src/lib/auto-write/runner.ts:340-358`).

`content.auto-write` (manifest `_meta/manifest.yml:146-162`) — bounded context `editorial-content`, owned bởi service `web`.

> TODO (cần Core/BA): xác nhận rationale nghiệp vụ đằng sau các ngưỡng cụ thể — tại sao mặc định lịch "daily 9h" (`src/lib/auto-write/runner.ts:57-64`) và cron Vercel chạy `0 2 * * *` UTC (`vercel.json:6-9`, tức 9h sáng giờ `Asia/Ho_Chi_Minh`), tại sao `maxPendingReview` mặc định = 3 (`prisma/schema.prisma:164`). Code chỉ thể hiện cơ chế, không nêu lý do biên tập đằng sau các con số này.

## Actors / Roles

| Actor / Role | Quyền / Trách nhiệm |
|---|---|
| Admin đã đăng nhập (`requireAdmin()`, `src/lib/auth.ts:115-121`) | Gọi `POST /auto-write/run` (force=true, nút "Chạy ngay" ở `/settings`) và `POST /auto-write/tick` (force=false). Không có `EDITOR` nào được gọi 2 endpoint này — khác hẳn `content.articles-workflow` nơi `EDITOR` đủ quyền cho action trên bài của chính mình |
| Vercel Cron / bất kỳ ai giữ `CRON_SECRET` (`authorizeCron`, `src/app/api/cron/auto-write/route.ts:4-16`) | Gọi `GET`/`POST /cron/auto-write` — **KHÔNG qua `requireUser`/`requireAdmin`**, xác thực bằng header `Authorization: Bearer <CRON_SECRET>` hoặc header `x-vercel-cron: 1` (kèm cùng bearer). Nếu `CRON_SECRET` không được set: cho phép tự do khi `NODE_ENV !== "production"` (dev/local), chặn hoàn toàn khi production (`src/app/api/cron/auto-write/route.ts:6-9`) |
| System — `tickAutoWrite()` (`src/lib/auto-write/runner.ts:295-504`) | Hàm lõi dùng chung bởi cả 3 endpoint auth khác nhau ở trên; tự chọn/resume `Article`, gọi lại `runWorkflowStep()` (`src/lib/tfes/workflow.ts:438`, thuộc `content.articles-workflow`) đúng 1 lần mỗi invocation |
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
    D -- No --> F[Recover Article RUNNING kẹt quá 90s về DRAFT]
    F --> G{Còn Article auto RUNNING mới?}
    G -- Yes --> S2[Trả ran=false, skip - đang chạy]
    G -- No --> H{"pendingReady + pendingHuman >= maxPendingReview"}
    H -- Yes --> S3[Trả ran=false, dời nextRunAt, ghi lastError]
    H -- No --> I{Có Article auto DRAFT/RUNNING resume được?}
    I -- Yes --> K[Dùng lại Article đó]
    I -- No --> J[pickDomain + pickFreshTopic, tạo Article DRAFT mới]
    J --> K
    K --> L["runWorkflowStep(article.id) — 1 bước state machine"]
    L --> M{status = PUBLISH_READY / FAILED / awaiting-human?}
    M -- Yes --> N["done=true → tính nextRunAt theo lịch"]
    M -- No --> O["done=false → nextRunAt = +60s (tick tiếp)"]
    N --> P[Update AutoWriteConfig: lastRunAt/nextRunAt/lastArticleId/lastDomain/lastError]
    O --> P
    P --> Q[Trả AutoWriteRunResult]
    L -- throw --> R{Timeout pattern?}
    R -- Yes --> R1["nextRunAt=+45s, Article giữ DRAFT (retry được)"]
    R -- No --> R2["Article → FAILED, ghi errorMessage"]
    R1 --> Q
    R2 --> Q
```

`tickAutoWrite({ force })` (`src/lib/auto-write/runner.ts:295-504`) chỉ chạy **đúng 1 bước** của `runWorkflowStep()` mỗi lần gọi (giới hạn Vercel Hobby ≤60s, comment `src/lib/auto-write/runner.ts:290-294`). Khác biệt `run` vs `tick` KHÔNG nằm ở số bước chạy (cả hai đều 1 bước/gọi) mà ở cờ `force`:
- `force=true` (`POST /auto-write/run`, `src/app/api/auto-write/run/route.ts:12`): bỏ qua `enabled` và `nextRunAt` — chạy ngay bất kể lịch. UI "Chạy ngay" (`src/app/settings/page.tsx:315-394`) tự lặp gọi endpoint này tối đa `PIPELINE_CONFIG.retries.autoWriteRunNowMaxSteps = 24` lần (`src/lib/tfes/pipeline-config.ts:26`) cho tới khi `status` là `PUBLISH_READY`/`FAILED` (`src/app/settings/page.tsx:376-383`) — bản thân route/hàm không có vòng lặp, vòng lặp nằm ở client.
- `force=false` (`POST /auto-write/tick`, `GET/POST /cron/auto-write`): tôn trọng `config.enabled` và `isDue(config.nextRunAt)` (`src/lib/auto-write/runner.ts:300-309`, `src/lib/auto-write/schedule.ts:140-143`) — không chạy nếu tắt hoặc chưa đến giờ.

## APIs / Events / Jobs

| Type | Method / Event / Job | Path / Topic | Mục đích | Payload / Notes |
|---|---|---|---|---|
| API | `POST` | `/auto-write/run` | Force-chạy 1 bước auto-write bất kể lịch/enabled — dùng cho nút "Chạy ngay" | Không cần body; auth `requireAdmin()` (`src/app/api/auto-write/run/route.ts:9-19`); trả `AutoWriteRunResult` JSON |
| API | `POST` | `/auto-write/tick` | Chạy 1 bước auto-write CHỈ khi `enabled=true` và đến `nextRunAt` — dùng khi admin mở app | Không cần body; auth `requireAdmin()` (`src/app/api/auto-write/tick/route.ts:6-16`) |
| Job (cron) | `GET`/`POST` | `/cron/auto-write` | Trigger tick theo lịch từ Vercel Cron — schedule `0 2 * * *` UTC = 9h `Asia/Ho_Chi_Minh` (`vercel.json:6-9`) | Auth bằng `CRON_SECRET` bearer token (`authorizeCron`, `src/app/api/cron/auto-write/route.ts:4-16`), KHÔNG dùng session/role; `POST` chỉ forward sang `GET` (`:33-35`) |

Cả 4 endpoint khai `export const maxDuration = 300` (giây) vì `runWorkflowStep` bên trong có thể gọi LLM lâu (`src/app/api/auto-write/run/route.ts:22`, `.../tick/route.ts:19`, `.../cron/auto-write/route.ts:37`) — dù comment trong code nhắc tới giới hạn thực tế của gói Vercel Hobby (~60s, thấp hơn con số khai báo này).

Không có event/Kafka phát ra trực tiếp từ nhóm endpoint này; toàn bộ side-effect là ghi DB (`Article`, `AutoWriteConfig`) qua Prisma.

## Data Schema

| Entity / Table | Trường khóa / quan trọng | Quan hệ / Notes |
|---|---|---|
| `AutoWriteConfig` (`prisma/schema.prisma:149-179`) | `id` (singleton `"default"`, `CONFIG_ID`, `src/lib/auto-write/runner.ts:29`), `enabled`, `scheduleMode` (`interval`\|`daily`), `intervalHours`, `preferredHour`, `timezone`, `domain` (`engineering`\|`soft-skills`\|`product`\|`ai-ml`\|`security`\|`rotate`), `useSeedTopics`, `customTopics`, `seedTopicsEngineering`, `seedTopicsSoftSkills`, `maxPendingReview` (default 3), `defaultTargetWordCount` (default 1200), `defaultAvoidFormats` (default `"table"`), `ownerUserId`, `lastRunAt`, `nextRunAt`, `lastError`, `lastArticleId`, `lastDomain` | Bảng cấu hình singleton (luôn đúng 1 dòng `id="default"`, tự tạo lần đầu nếu chưa có — `getAutoWriteConfig`, `src/lib/auto-write/runner.ts:50-65`); `ownerUserId` là FK optional tới `User` (`onDelete: SetNull`, `prisma/schema.prisma:171`) |
| `Article` (chia sẻ với `content.articles-workflow`, `prisma/schema.prisma:47-100`) | `source` (`"auto"` cho bài do scheduler tạo), `status`, `currentStep`, `topic`, `domain`, `targetWordCount`, `avoidFormats`, `createdById` | Auto-Write chỉ TẠO (`prisma.article.create`, `src/lib/auto-write/runner.ts:398-411`) và ĐỌC/RESUME (`findMany` theo `source: "auto"` + status DRAFT/RUNNING, `:361-369`) — toàn bộ field pipeline (`researchBrief`, `insightGate`, …) do `runWorkflowStep()` ghi, thuộc phạm vi `content.articles-workflow` |

## Dependencies

| Dependency | Loại | Mục đích | Tác động khi lỗi |
|---|---|---|---|
| `runWorkflowStep()` (`src/lib/tfes/workflow.ts:438`, feature `content.articles-workflow`) | Module nội bộ | Hàm lõi thực thi 1 bước pipeline — Auto-Write chỉ là caller theo lịch, không tự viết logic bước | Lỗi/throw được `tickAutoWrite` bắt lại, phân loại timeout vs lỗi khác (`src/lib/auto-write/runner.ts:464-503`) |
| PostgreSQL qua Prisma (`src/lib/db.ts`) | DB | Đọc/ghi `AutoWriteConfig`, `Article`, `KnowledgeRecord` (đếm topic đã dùng) | Lỗi DB propagate thành `500 { error }` ở cả 3 route (`.../run/route.ts:14-18`, `.../tick/route.ts:11-15`, `.../cron/auto-write/route.ts:27-29`) |
| `CRON_SECRET` (env var, `.env.example:25-26`) | Config/secret | Xác thực Vercel Cron gọi `GET/POST /cron/auto-write` qua bearer token | Thiếu ở production → mọi request cron bị từ chối `401` (`src/app/api/cron/auto-write/route.ts:6-9`); thiếu ở non-production → tự động cho phép (rủi ro nếu deploy staging nhầm không set `NODE_ENV=production`) |
| `content/ai-tfes/*.md` seed-topic profile qua `parseSeedTopics` (`src/lib/auto-write/schedule.ts:36-48`) + DB override (`hydrateTfesOverrides`, `src/lib/tfes/tfes-docs.ts`, gọi ở `src/lib/auto-write/runner.ts:296`) | File + DB | Nguồn seed topic mặc định theo domain khi `useSeedTopics=true` | Đọc file lỗi → catch rỗng, trả `[]` (không throw, `src/lib/auto-write/schedule.ts:45-47`) — im lặng bỏ qua seed file, không cảnh báo |
| `isTopicUsed`/`topicsOverlap` (`src/lib/auto-write/topic-dedupe.ts:56-89`) | Module nội bộ | Lọc trùng chủ đề (exact + Jaccard similarity + shared-acronym heuristic) trước khi chọn topic mới | Hết topic chưa dùng → `pickTopic` throw, `tickAutoWrite` bắt lại, dời `nextRunAt` theo lịch và ghi `lastError` (`src/lib/auto-write/runner.ts:256-260,383-396`) — KHÔNG retry ngay, đợi tới lịch kế tiếp |
| `GET/PUT /settings/auto-write` (feature khác, `admin.settings`, `_meta/manifest.yml:210-229`) | HTTP API nội bộ | Nơi admin thực sự thay đổi `enabled`/lịch/seed/`maxPendingReview` mà Auto-Write đọc | Ngoài phạm vi doc này — xem `admin.settings` |
| `POST /settings/suggest-seeds` (`src/app/api/settings/suggest-seeds/route.ts`, dùng `suggestTrendSeedTopics`, `src/lib/auto-write/suggest-seeds.ts`) | HTTP API + 3rd-party (Tavily + LLM) | Gợi ý seed topic mới theo xu hướng — công cụ hỗ trợ nhập seed, KHÔNG được `tickAutoWrite`/`runner.ts` gọi tới (đứng độc lập) | Ngoài phạm vi doc này |

## Business Rules

- `tickAutoWrite` luôn tự-hồi phục `Article` bị kẹt `RUNNING` quá 90 giây (timeout server) về `DRAFT` trước khi làm gì khác, không phân biệt bài auto hay manual (`src/lib/auto-write/runner.ts:311-322`).
- Guard "đang có bài auto RUNNING" chỉ đếm bài `RUNNING` cập nhật trong 90 giây gần nhất (bài cũ hơn coi như đã bị guard trên hồi phục) — mục đích tránh 2 tick chạy song song trên cùng 1 bài (`src/lib/auto-write/runner.ts:324-333`).
- Ngưỡng dừng hàng đợi: `pendingReady` (đếm `status=PUBLISH_READY`) + `pendingHuman` (đếm bài đang chờ Human Review qua `isAwaitingHumanReview`, `src/lib/tfes/human-review.ts:145-154`) phải `< maxPendingReview` mới cho tạo/chạy bài mới; đủ ngưỡng thì bỏ qua lần chạy, dời `nextRunAt` theo lịch và ghi `lastError` mô tả rõ (`src/lib/auto-write/runner.ts:335-358`).
- Resume ưu tiên bài auto DRAFT/RUNNING gần nhất (12 bài gần nhất, sắp theo `updatedAt desc`) đang **KHÔNG** chờ Human Review (`isRunnableAutoDraft`, `src/lib/auto-write/runner.ts:43-48,361-369`) — có nghĩa bài đang `await-human` bị bỏ qua hoàn toàn bởi Auto-Write, chỉ tick tiếp được sau khi người gọi `confirm-human-review` (action thuộc `content.articles-workflow`).
- Chọn domain mới chỉ khi tạo bài mới (không có bài để resume): `domain="rotate"` → domain kế tiếp theo `lastDomain` trong danh sách cố định `["engineering","soft-skills","product","ai-ml","security"]` (`nextRotatedDomain`, `src/lib/tfes/domains.ts:124-127`); domain cụ thể → dùng thẳng (`pickDomain`, `src/lib/auto-write/runner.ts:163-170`).
- Chọn topic (`pickTopic`, `src/lib/auto-write/runner.ts:222-263`): gộp seed theo domain (nếu `useSeedTopics`) + seed vận hành riêng domain (`seedTopicsEngineering`/`seedTopicsSoftSkills`) + `customTopics`, dedupe theo key thường-hoá, rồi lọc bỏ topic đã trùng với `topic`/`title` mọi `Article` cùng domain và `title`/`keywords` mọi `KnowledgeRecord` cùng domain (`collectUsedTopics`, `:172-199`) qua heuristic Jaccard/acronym (`topicsOverlap`, `src/lib/auto-write/topic-dedupe.ts:56-84`). Hết topic mới → throw, KHÔNG quay vòng dùng lại topic trùng (`:256-260`).
- Sau mỗi lần gọi `runWorkflowStep` thành công: nếu bài đã kết thúc (`PUBLISH_READY`/`FAILED`/đang chờ Human Review) thì `nextRunAt` tính lại theo lịch cấu hình (`computeNextRunAt`); nếu CHƯA xong thì `nextRunAt = now + 60s` để tick/cron kế tiếp tự tiếp tục sớm, không đợi lịch daily/interval (`src/lib/auto-write/runner.ts:425-433`).
- Lỗi LLM có pattern timeout (`/timed? ?out|timeout|Hobby chỉ cho/i`) → `Article` giữ `DRAFT` (retryable) và `nextRunAt = now + 45s` (retry nhanh, không đợi lịch); lỗi khác → `Article` → `FAILED`, `nextRunAt` tính theo lịch bình thường (`src/lib/auto-write/runner.ts:464-487`).
- `computeNextRunAt` (`src/lib/auto-write/schedule.ts:107-138`): `scheduleMode="interval"` → `from + intervalHours` giờ (kẹp 1–168h, `src/lib/auto-write/runner.ts:111`); `scheduleMode="daily"` → lần kế tiếp đúng `preferredHour:00` theo `timezone` (nếu đã qua giờ đó trong ngày thì nhảy sang hôm sau).
- `updateAutoWriteConfig` (`src/lib/auto-write/runner.ts:108-161`, thuộc `admin.settings`) kẹp mọi input vào khoảng an toàn: `intervalHours` 1–168, `preferredHour` 0–23, `maxPendingReview` 1–20, `defaultTargetWordCount` trong `[MIN_TARGET_WORD_COUNT, MAX_TARGET_WORD_COUNT]` = 400–2500 (`src/lib/tfes/pipeline-config.ts:11-13`).
- Chưa có REQ/BR liên kết chính thức (dự án mới onboard) — `09-requirements/` chưa có entry trỏ tới `content.auto-write`.

## Edge Cases & Error Handling

| Case | Hành vi mong đợi | Notes |
|---|---|---|
| Admin thường (không phải ADMIN) gọi `/auto-write/run` hoặc `/auto-write/tick` | `403 { error: "Chỉ admin mới được thực hiện" }` | `src/lib/auth.ts:115-121`, `authErrorResponse` (`:131-136`) |
| Chưa đăng nhập gọi `/auto-write/run`/`/auto-write/tick` | `401 { error: "Unauthorized" }` | `src/lib/auth.ts:96-99` |
| Gọi `/cron/auto-write` không có/sai `Authorization: Bearer <CRON_SECRET>` khi secret đã set | `401 { error: "Unauthorized" }` | `src/app/api/cron/auto-write/route.ts:10-16,20-22` |
| `CRON_SECRET` không set + `NODE_ENV=production` | Luôn `401` (an toàn theo mặc định) | `src/app/api/cron/auto-write/route.ts:6-9` |
| `CRON_SECRET` không set + không phải production | Cho phép gọi tự do, không cần header | `src/app/api/cron/auto-write/route.ts:7-9` — chủ ý cho dev/local, nhưng là bẫy nếu staging thiếu `NODE_ENV=production` |
| `enabled=false` và không force | `{ ran: false, skipped: "Auto-write đang tắt" }` | `src/lib/auto-write/runner.ts:300-301` |
| Chưa đến `nextRunAt` và không force | `{ ran: false, skipped: "Chưa đến giờ (next: …)" }` | `src/lib/auto-write/runner.ts:304-309` |
| Đã đủ `pending >= maxPendingReview` | `{ ran: false, skipped: "Đã đủ N/M bài chờ người…" }`, dời `nextRunAt`, ghi `lastError` | `src/lib/auto-write/runner.ts:340-358` |
| Còn Article auto `RUNNING` (cập nhật <90s trước) | `{ ran: false, skipped: "Đang có bài auto RUNNING" }` | `src/lib/auto-write/runner.ts:324-333` |
| Hết topic mới chưa trùng (mọi seed/custom đã dùng) | `{ ran: false, skipped: "<message>", domain }`, dời `nextRunAt`, ghi `lastError`, KHÔNG tạo `Article` | `src/lib/auto-write/runner.ts:256-260,383-396` |
| `runWorkflowStep` throw lỗi timeout | `Article` → `DRAFT` (retryable), `nextRunAt = +45s`, `lastError` prefix `"Timeout — tự retry sau 45s: …"` | `src/lib/auto-write/runner.ts:465-487` |
| `runWorkflowStep` throw lỗi khác | `Article` → `FAILED`, `errorMessage`/`lastError` ghi message (cắt 500 ký tự) | `src/lib/auto-write/runner.ts:488-501` |
| Bài `PUBLISH_READY`/`FAILED`/đang chờ Human Review khi tick tới | Coi là `done=true`, tính lại `nextRunAt` theo lịch cấu hình thay vì +60s | `src/lib/auto-write/runner.ts:420-433` |
| Route-level lỗi bất kỳ khác (ngoài `AuthError`) ở `/auto-write/run`, `/auto-write/tick` | `500 { error: message }` | `src/app/api/auto-write/run/route.ts:14-18`, `.../tick/route.ts:11-15` |
| Route-level lỗi bất kỳ ở `/cron/auto-write` | `500 { error: message }` | `src/app/api/cron/auto-write/route.ts:27-29` |

## Code Map

| Area | Path / Symbol | Trách nhiệm |
|---|---|---|
| Controller / API — force run | `src/app/api/auto-write/run/route.ts:9` (`POST`) | `requireAdmin()` + `tickAutoWrite({ force: true })` |
| Controller / API — scheduled tick (user-triggered) | `src/app/api/auto-write/tick/route.ts:6` (`POST`) | `requireAdmin()` + `tickAutoWrite({ force: false })` |
| Controller / API — cron tick | `src/app/api/cron/auto-write/route.ts:19` (`GET`), `:33` (`POST`, forward sang `GET`) | `authorizeCron()` (`:4-16`) rồi `tickAutoWrite({ force: false })`, không qua session |
| Scheduler engine (state machine driver) | `src/lib/auto-write/runner.ts:295` (`tickAutoWrite`) | Toàn bộ logic: recover stuck RUNNING, guard concurrency/pending queue, resume-or-create Article, gọi `runWorkflowStep` 1 lần, cập nhật `AutoWriteConfig` |
| Config CRUD (đọc/khởi tạo/ghi) | `src/lib/auto-write/runner.ts:50` (`getAutoWriteConfig`), `:67` (`serializeConfig`), `:108` (`updateAutoWriteConfig`) | Singleton `AutoWriteConfig` (`id="default"`) |
| Topic selection | `src/lib/auto-write/runner.ts:163` (`pickDomain`), `:172` (`collectUsedTopics`), `:205` (`pickFreshTopic`), `:222` (`pickTopic`) | Chọn domain (rotate/fixed) + topic chưa trùng |
| Dedup heuristic | `src/lib/auto-write/topic-dedupe.ts:56` (`topicsOverlap`), `:87` (`isTopicUsed`) | Jaccard + shared-acronym overlap check |
| Schedule math | `src/lib/auto-write/schedule.ts:107` (`computeNextRunAt`), `:140` (`isDue`), `:36` (`parseSeedTopics`), `:50` (`parseCustomTopics`) | Tính giờ chạy kế tiếp theo timezone; parse seed/custom topic text |
| Shared state machine (feature khác) | `src/lib/tfes/workflow.ts:438` (`runWorkflowStep`, `content.articles-workflow`) | Auto-Write KHÔNG tự viết logic bước — gọi lại hàm này |
| Human review gate check | `src/lib/tfes/human-review.ts:145` (`isAwaitingHumanReview`) | Auto-Write dùng để đếm hàng chờ + loại bài khỏi resume |
| Domain registry | `src/lib/tfes/domains.ts:3` (`DOMAIN_IDS`), `:106` (`resolveDomainId`), `:110` (`resolveDomainMode`), `:124` (`nextRotatedDomain`) | Nguồn sự thật domain hợp lệ + xoay vòng |
| Client "Chạy ngay" loop | `src/app/settings/page.tsx:315-393` (`runNow`) | Vòng lặp gọi `POST /auto-write/run` tối đa 24 lần ở phía client |
| Client "tick khi mở app" (đã tắt) | `src/components/auto-write-watcher.tsx:8` (`AutoWriteWatcher`), dùng ở `src/app/dashboard/page.tsx:59,100` | Component no-op — xem Known Limitations |
| Config (constants) | `src/lib/tfes/pipeline-config.ts:26` (`autoWriteRunNowMaxSteps=24`), `src/lib/tfes/writing-prefs.ts:9-12` (word count bounds) | Ngưỡng dùng chung cho Auto-Write |
| Cron schedule declaration | `vercel.json:5-9` | `0 2 * * *` UTC gọi `GET /cron/auto-write` |
| Data / Entity | `prisma/schema.prisma:149` (`AutoWriteConfig`) | Schema DB cấu hình scheduler |
| Related feature doc | `docs/features/content-articles-workflow.md` | State machine `runWorkflowStep` được Auto-Write tái sử dụng, mô tả chi tiết ở đó |
| Service doc | `services/web.md` | Tổng quan service `web` (owner bounded context `editorial-content`) |

## Test / Verification

> TODO (cần Core/DEV): không tìm thấy automated test (unit/integration) cho `tickAutoWrite`, `pickTopic`/`topicsOverlap`, hay 3 route auto-write/cron trong phạm vi rà soát (`find ... -iname "*auto-write*"` không trả về file test nào) — cần xác nhận có test suite riêng ở nơi khác hay đây là gap thật.

- Gọi `POST /auto-write/tick` khi `AutoWriteConfig.enabled=false` -> kết quả: `{ ran: false, skipped: "Auto-write đang tắt" }`, không tạo/động tới `Article` nào (`src/lib/auto-write/runner.ts:300-301`).
- Gọi `POST /auto-write/run` (force) khi có bài auto `DRAFT` dở dang -> kết quả: resume đúng bài đó (không tạo bài mới), chạy tiếp 1 bước `runWorkflowStep` (`src/lib/auto-write/runner.ts:361-369,412-415`).
- Gọi `GET /cron/auto-write` không có header `Authorization` khi `CRON_SECRET` đã set trên production -> kết quả: `401 { error: "Unauthorized" }`, không chạm `tickAutoWrite` (`src/app/api/cron/auto-write/route.ts:20-22`).
- Cấu hình `maxPendingReview=1`, đã có 1 bài `PUBLISH_READY` -> gọi tick -> kết quả: `{ ran: false, skipped: "Đã đủ 1/1 bài chờ người…" }`, `AutoWriteConfig.lastError` được ghi (`src/lib/auto-write/runner.ts:335-358`).
- Domain hết seed/custom topic chưa trùng -> gọi tick tạo bài mới -> kết quả: `{ ran: false, skipped: "Hết chủ đề mới cho domain…" }`, không có `Article` mới được tạo (`src/lib/auto-write/runner.ts:256-260,383-396`).

## Known Limitations

- Cơ chế "tick khi admin mở app" mà comment trong route mô tả (`src/app/api/auto-write/tick/route.ts:6`) thực chất đã bị VÔ HIỆU HOÁ ở tầng UI: `AutoWriteWatcher` được render có điều kiện (`src/app/dashboard/page.tsx:100`) nhưng component chỉ `return null`, không gọi `fetch` nào (`src/components/auto-write-watcher.tsx:8-10`, comment giải thích lý do: tránh `FUNCTION_INVOCATION_TIMEOUT` 504 trên Vercel Hobby khi tick trong request dựng dashboard). Kết quả thực tế: `POST /auto-write/tick` hiện KHÔNG có caller nào trong codebase (chỉ cron và nút "Chạy ngay" `/auto-write/run` là đường chạy thật) — endpoint tồn tại nhưng dead ở phía client.
- `runFullWorkflowToReview()` (`src/lib/auto-write/runner.ts:265-278`, loop tối đa 24 lần gọi `runWorkflowStep` liên tục trong CÙNG 1 request) được export nhưng không có caller nào trong codebase — có vẻ là hàm dự phòng/cũ, rủi ro timeout nếu ai đó gọi trực tiếp trên môi trường Hobby.
- Trên non-production khi `CRON_SECRET` không set, `/cron/auto-write` mở hoàn toàn không cần header (`src/app/api/cron/auto-write/route.ts:7-9`) — an toàn cho dev nhưng là điểm cần review kỹ nếu môi trường staging deploy thiếu `NODE_ENV=production`.
- `maxDuration = 300` khai trên cả 3 route nhưng comment code nhiều chỗ nói rõ giới hạn thực tế của gói Vercel Hobby chỉ ~60s — con số 300 nhiều khả năng chỉ có hiệu lực trên gói Pro trở lên; chưa xác nhận plan Vercel thực tế của dự án.
- Seed topic đọc từ file `content/ai-tfes/*.md` lỗi (file thiếu/hỏng) bị nuốt im lặng, trả mảng rỗng (`src/lib/auto-write/schedule.ts:45-47`) — không có log/cảnh báo nào cho biết seed file đang không đọc được.

## Changelog

> Sync Gate. Changelog mới nhất phải trỏ về `workdocs/<task>/` nếu doc được cập nhật từ task/bug/feature cụ thể.

| Version | Date | Workdoc | Summary | Updated By |
|---|---|---|---|---|
| v1.0.0 | 2026-08-03 | — | Tạo tài liệu feature ban đầu (kb-synthesize, onboarding) | kb-generate |
| v1.0.1 | 2026-08-03 | — | Sửa 3 citation `_meta/manifest.yml` lệch dòng (manifest bị sửa sau khi doc này được sinh, thêm entry mới làm trôi số dòng) | kb-generate |

<!-- END: feature-content-auto-write -->
