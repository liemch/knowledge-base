# Editorial Memory (Fact Ledger / Related Angles)

> Source Commit: `liemch/contentwrite@e486c531e0ef1ade0091891ada594920de23fd1e`
> Scan Coverage: `src/app/api/editorial-memory/route.ts, src/lib/tfes/editorial-memory.ts, src/lib/access.ts, src/lib/auth.ts, src/lib/tfes/human-review.ts, src/lib/tfes/parser.ts, src/lib/tfes/domains.ts, src/lib/tfes/tfes-docs.ts, src/lib/tfes/workflow.ts, src/components/memory-hints.tsx, src/app/articles/new/page.tsx, src/app/dashboard/page.tsx, prisma/schema.prisma (model KnowledgeRecord/Article)`
> Evidence: `file inspection (Read/Grep) tại commit e486c531e0ef1ade0091891ada594920de23fd1e`
> Last Audited: 2026-08-03

<!-- BEGIN: feature-content-editorial-memory -->

## Business Intent

`content.editorial-memory` (manifest `_meta/manifest.yml:243-256`, bounded context `editorial-content`, owned bởi service `web`) là bộ nhớ biên tập tích lũy qua các bài viết đã có/đã xuất bản, dùng để:

1. **Gợi ý góc đã viết ("related angles")** khi biên tập viên chuẩn bị viết bài mới — tránh trùng luận điểm cốt lõi (`getRelatedAngles`, `src/lib/tfes/editorial-memory.ts:46-136`), lọc theo `domain`/`topic`/`seriesId`.
2. **Số liệu năng suất bàn biên tập ("desk metrics")** — hàng chờ, sẵn sàng publish, chờ human review, đã publish, điểm biên tập trung bình (`getDeskMetrics`, `src/lib/tfes/editorial-memory.ts:138-195`).

Ngoài endpoint HTTP, cùng module còn cấp 2 khả năng nội bộ không qua route: `buildEditorialMemoryBlock` — dựng block "Editorial Memory" chèn vào prompt LLM ở bước RESEARCH của pipeline viết bài (`src/lib/tfes/workflow.ts:116-121,531`), và `appendGoldSampleFromArticle` — khi 1 bài publish đạt điểm ≥ 4, tự thêm đoạn mở bài mẫu ("gold sample") vào Domain Profile để làm chuẩn "hay" cho các lần viết sau (`src/lib/tfes/workflow.ts:1619-1633`).

**Lưu ý về tên gọi "Fact Ledger":** tên file/tiêu đề tài liệu này gợi liên tưởng tới "Fact Ledger", nhưng đã verify bằng grep — `src/lib/tfes/editorial-memory.ts` **không import/gọi** `src/lib/tfes/fact-ledger.ts`. Đây là 2 module độc lập: `fact-ledger.ts` parse bảng "Fact-Check Ledger" (claim cần kiểm chứng) cho **1 bài viết cụ thể** (dùng ở `src/components/fact-ledger-panel.tsx`, `src/app/articles/[id]/page.tsx`), còn `editorial-memory.ts` là bộ nhớ tổng hợp **xuyên nhiều bài viết** (KnowledgeRecord + Article đã publish). "Fact Ledger" trong tiêu đề file này chỉ là tên gọi lịch sử/liên tưởng, không phải một dependency code thật.

> TODO (cần Core/BA): không có REQ/BR chính thức mô tả bài toán nghiệp vụ đứng sau "editorial memory" — chỉ suy ra được từ code + UI copy (`src/components/memory-hints.tsx:43-46`: "Tránh trùng luận điểm. Chọn góc khác hoặc xoay mở bài / shape.").

## Actors / Roles

| Actor / Role | Quyền / Trách nhiệm |
|---|---|
| User đã đăng nhập, role `ADMIN` (qua `requireUser()` + `isAdmin()`) | `GET /editorial-memory?metrics=1` trả **desk metrics toàn hệ thống** — không filter theo người tạo bài (`isAdmin(user) ? {} : { createdById: user.userId }`, `src/app/api/editorial-memory/route.ts:16-18`; `isAdmin`, `src/lib/access.ts:7-9`). Cũng xem được related angles như mọi user (không phân biệt role ở nhánh này). |
| User đã đăng nhập, role `EDITOR` (không phải admin) | `GET /editorial-memory?metrics=1` trả desk metrics **chỉ scope theo `createdById = user.userId`** — chỉ tính bài do chính mình tạo (`src/app/api/editorial-memory/route.ts:16-18`, `src/lib/tfes/editorial-memory.ts:138-144`). Related angles (không truyền `metrics=1`) **không** bị scope theo `createdById` — mọi user hợp lệ thấy cùng 1 tập góc theo `domain`/`topic`/`seriesId` (`getRelatedAngles` không nhận tham số user, `src/lib/tfes/editorial-memory.ts:46-51`). |
| Guest / chưa đăng nhập | Không có quyền — `requireUser()` ném `AuthError("Unauthorized", 401)` nếu thiếu session hợp lệ hoặc tài khoản `active=false` (`src/lib/auth.ts:96-113`). |
| Pipeline viết bài (server-side, không qua HTTP) | Gọi trực tiếp `buildEditorialMemoryBlock` ở bước RESEARCH (`src/lib/tfes/workflow.ts:116-121,531`) và `appendGoldSampleFromArticle` khi publish bài điểm ≥ 4 (`src/lib/tfes/workflow.ts:1619-1633`) — không đi qua route `/api/editorial-memory`, không có kiểm tra quyền riêng (chạy trong context server action đã có article/domain sẵn). |

Không có hệ thống permission-key hình thức trong codebase này (khớp mô tả manifest: `permissions: []`, `_meta/manifest.yml:253`). Phân biệt admin/user duy nhất nằm ở **desk metrics**, dựa trên `isAdmin()` — không có kiểm tra tương tự cho related angles.

## Main Flow

```mermaid
flowchart TD
    A[GET /editorial-memory] --> B{requireUser}
    B -- Không có session hợp lệ / tài khoản inactive --> E1[401 Unauthorized]
    B -- OK --> C{metrics=1 ?}
    C -- Có --> D1{isAdmin?}
    D1 -- Admin --> D2[getDeskMetrics đã bao gồm mọi Article]
    D1 -- User thường --> D3[getDeskMetrics where createdById = user.userId]
    D2 --> R1[200: { metrics }]
    D3 --> R1
    C -- Không --> F[getRelatedAngles theo domain/topic/seriesId]
    F --> G[Query song song: KnowledgeRecord theo domain, Article PUBLISHED theo domain, Article cùng seriesId nếu có]
    G --> H{topic truyền vào?}
    H -- Không --> R2[200: { angles } — top 6 theo editorialScore/publishedAt]
    H -- Có --> I[Tính overlapScore theo từ trùng lặp topic vs title/core] --> J[Sort theo overlap desc, lọc overlap > 0.08 hoặc là Series sibling] --> R2
```

## APIs / Events / Jobs

| Type | Method / Event / Job | Path / Topic | Mục đích | Payload / Notes |
|---|---|---|---|---|
| API | `GET` | `/api/editorial-memory` | Lấy related angles (mặc định) hoặc desk metrics (`?metrics=1`) | Query: `domain` (default `"engineering"`), `topic?`, `seriesId?`, `metrics=1` để chuyển mode (`src/app/api/editorial-memory/route.ts:6-28`). Không nhận body — chỉ `GET`. |
| Internal call | `buildEditorialMemoryBlock(domain, { seriesId })` | — (không qua HTTP) | Dựng block markdown "Editorial Memory" chèn vào prompt LLM ở bước RESEARCH pipeline viết bài | Trả string; nếu chưa có dữ liệu trả `"kho đang trống — chạy Seeding Mode"` (`src/lib/tfes/editorial-memory.ts:198-251`, gọi từ `src/lib/tfes/workflow.ts:116-121,531`) |
| Internal call | `appendGoldSampleFromArticle(...)` | — (không qua HTTP) | Khi publish bài điểm ≥ 4, thêm 1 "gold sample" (đoạn mở bài mẫu) vào Domain Profile document | Ghi qua `saveTfesDocument` (`src/lib/tfes/tfes-docs.ts:141`); gọi từ `publishArticle` (`src/lib/tfes/workflow.ts:1619-1633`) |

Không có Kafka/event/job/cron trong phạm vi feature này — toàn bộ là request-response đồng bộ hoặc gọi hàm nội bộ trong cùng process.

## Data Schema

| Entity / Table | Trường khóa / quan trọng | Quan hệ / Notes |
|---|---|---|
| `KnowledgeRecord` | `id`, `articleId` (unique), `title`, `domain`, `coreMessage?`, `editorialScore?` (Int), `publishedAt` (`prisma/schema.prisma:135-146`) | Nguồn chính cho `getRelatedAngles` (`where: { domain }`, sort theo `editorialScore desc, publishedAt desc`, `take: 24`, `src/lib/tfes/editorial-memory.ts:54-58`) và cho `avgScore`/`scoredCount`/`highScoreCount` trong desk metrics (`src/lib/tfes/editorial-memory.ts:156-164,178-193`). 1-1 với `Article` qua `articleId`. |
| `Article` | `id`, `domain`, `topic?`, `status` (`ArticleStatus`), `seriesId?`, `seriesOrder?`, `createdById?`, `knowledgeRecord?` (Text), `factCheck?` (Text), `publishedAt?` (`prisma/schema.prisma:47-100`) | Nguồn cho angles từ bài `PUBLISHED` (fallback khi chưa có `KnowledgeRecord`, `src/lib/tfes/editorial-memory.ts:59-72,97-108`), cho angles cùng series (`src/lib/tfes/editorial-memory.ts:73-85,110-121`), và cho desk metrics: đếm theo `status` (`queue` = `DRAFT/RUNNING/FAILED`, `publishReady`, `published`) + `awaitingHumanReview` suy từ `knowledgeRecord`/`factCheck` (`src/lib/tfes/editorial-memory.ts:146-176`). Scope theo `createdById` khi user không phải admin. |
| `ArticleStatus` (enum) | `DRAFT, RUNNING, PUBLISH_READY, APPROVED, PUBLISHED, FAILED` (`prisma/schema.prisma:10-17`) | Dùng để phân loại `queue`/`publishReady`/`published` trong `getDeskMetrics` (`src/lib/tfes/editorial-memory.ts:166-170`). |

Không có bảng riêng cho "Domain Profile" — `appendGoldSampleFromArticle` ghi vào tài liệu markdown quản lý qua `src/lib/tfes/tfes-docs.ts` (path lấy từ `domainProfilePath(domain)`, `src/lib/tfes/domains.ts:115-117`), không phải Prisma model.

## Dependencies

| Dependency | Loại | Mục đích | Tác động khi lỗi |
|---|---|---|---|
| PostgreSQL qua Prisma (`src/lib/db.ts`) | DB | Truy vấn `KnowledgeRecord`/`Article` cho angles và metrics | Lỗi query bubble lên catch chung của route → `400` với message lỗi thô (`src/app/api/editorial-memory/route.ts:29-34`) |
| Session/JWT (`src/lib/auth.ts:96-113`) | Auth | Xác thực user qua cookie session (`requireUser`) | Cookie thiếu/hết hạn/tài khoản inactive → `401` |
| `src/lib/access.ts` (`isAdmin`) | Module nội bộ | Quyết định desk metrics có scope theo `createdById` hay không | Không throw — chỉ ảnh hưởng phạm vi dữ liệu trả về |
| `src/lib/tfes/human-review.ts` (`isAwaitingHumanReview`) | Module nội bộ | Tính `awaitingHumanReview` trong desk metrics (dựa trên marker trong `knowledgeRecord`/`factCheck`) | Logic thuần (không I/O) — lỗi chỉ có thể là sai kết quả đếm, không throw |
| `src/lib/tfes/tfes-docs.ts` (`getTfesDocument`, `saveTfesDocument`) | Module nội bộ | Đọc/ghi Domain Profile document khi `appendGoldSampleFromArticle` chạy | Chỉ ảnh hưởng nhánh gold-sample; `publishArticle` bọc trong `try/catch` nên lỗi ở đây **không chặn publish** (`src/lib/tfes/workflow.ts:1634-1636`) |
| `src/lib/tfes/domains.ts` (`domainProfilePath`) | Module nội bộ | Ánh xạ `domain` → đường dẫn file Domain Profile | Domain không hợp lệ vẫn resolve về path fallback qua `resolveDomainId` |

## Business Rules

- `metrics=1` là cờ duy nhất chuyển mode của route: có cờ → desk metrics, không có → related angles; không thể lấy cả hai trong 1 request (`src/app/api/editorial-memory/route.ts:13-27`).
- Desk metrics scope theo actor: `isAdmin(user) ? {} : { createdById: user.userId }` — admin thấy metrics toàn bộ hệ thống, user thường chỉ thấy metrics của bài do chính mình tạo (`src/app/api/editorial-memory/route.ts:16-18`; `getDeskMetrics`, `src/lib/tfes/editorial-memory.ts:138-144`).
- Khi có `createdById` filter, `KnowledgeRecord` cho tính điểm trung bình cũng được lọc gián tiếp qua `articleId: { in: articles.map(a => a.id) }` — đảm bảo `avgScore`/`scoredCount`/`highScoreCount` chỉ tính trên bài của user đó, không rò rỉ điểm bài người khác (`src/lib/tfes/editorial-memory.ts:156-164`).
- `getRelatedAngles` gộp 3 nguồn theo thứ tự ưu tiên: (1) `KnowledgeRecord` cùng domain (điểm cao/mới nhất trước, `take 24`), (2) `Article` đã `PUBLISHED` cùng domain chưa có trong danh sách (dedupe theo `normalize(title)` — lowercase, bỏ dấu tiếng Việt, bỏ ký tự không phải chữ/số, `src/lib/tfes/editorial-memory.ts:26-34,97-108`), (3) bài cùng `seriesId` (nếu truyền) được **unshift lên đầu** với nhãn `[Series] ` và ghi chú "cùng series — tránh trùng góc" (`src/lib/tfes/editorial-memory.ts:110-121`).
- Khi có `topic`: mỗi angle được chấm `overlapScore` = tỷ lệ từ (dài > 2 ký tự) của topic xuất hiện trong `title` hoặc `core` của angle; sort theo overlap desc rồi theo `score` desc; chỉ giữ angle có `overlap > 0.08` **hoặc** là angle dạng `[Series]` (series sibling luôn được giữ bất kể overlap) (`src/lib/tfes/editorial-memory.ts:127-135`).
- Không truyền `topic`: trả thẳng `limit` (mặc định 6, route truyền cứng `limit: 6`) angle đầu tiên theo thứ tự gộp ở trên, không rank theo overlap (`src/lib/tfes/editorial-memory.ts:123-125`; route: `src/app/api/editorial-memory/route.ts:22-27`).
- `isAwaitingHumanReview` (dùng trong `queue`/`awaitingHumanReview` của desk metrics): true khi `knowledgeRecord` đã có marker `REVIEW_DONE_MARK` (`<!--TFES_REVIEW_DONE-->`) NHƯNG chưa có `HUMAN_REVIEW_DONE_MARK` VÀ `factCheck` còn rỗng (`src/lib/tfes/human-review.ts:145-154`; marker tại `src/lib/tfes/parser.ts:13,17`).
- `avgScore` chỉ tính trên `editorialScore` hợp lệ (`typeof === "number" && >= 1`), tối đa 200 bản ghi gần nhất (`take: 200`, sort `publishedAt desc`); làm tròn 1 chữ số thập phân; `highScoreCount` đếm điểm `>= 4` (`src/lib/tfes/editorial-memory.ts:156-164,178-193`).
- `appendGoldSampleFromArticle` chỉ chạy khi `score >= 4`; bỏ qua nếu không tách được đoạn mở bài dài ≥ 40 ký tự, hoặc nếu Domain Profile đã chứa sample tương tự (khớp cả tiêu đề rút gọn lẫn 60 ký tự đầu đoạn mở); giới hạn tối đa 8 "auto sample" — vượt quá thì xóa sample auto cũ nhất (`src/lib/tfes/editorial-memory.ts:256-328`).

Chưa có REQ/BR liên kết chính thức (dự án mới onboard) — `09-requirements/` chưa có entry trỏ tới `content.editorial-memory`.

## Edge Cases & Error Handling

| Case | Hành vi mong đợi | Notes |
|---|---|---|
| Chưa đăng nhập / session hết hạn / tài khoản `active=false` | `401` qua `authErrorResponse` | `src/lib/auth.ts:96-113,131-136`; toàn bộ route |
| `domain` không truyền | Fallback `"engineering"` | `src/app/api/editorial-memory/route.ts:10` |
| `seriesId` truyền nhưng không có `Article` nào khớp | `seriesArticles` rỗng — không lỗi, chỉ không có angle `[Series]` nào được thêm | `src/lib/tfes/editorial-memory.ts:73-85,110-121` |
| `topic` chỉ gồm từ ngắn (≤ 2 ký tự) hoặc rỗng sau trim | Coi như không có topic — trả theo thứ tự mặc định (không rank overlap) | `normalize`/`overlapScore` lọc từ có `length > 2`; `topic` rỗng đi theo nhánh `if (!topic)` (`src/lib/tfes/editorial-memory.ts:36-43,88,123-125`) |
| Kho trống (chưa có `KnowledgeRecord`/`Article` published nào) khi gọi `buildEditorialMemoryBlock` | Trả chuỗi `"kho đang trống — chạy Seeding Mode"` thay vì rỗng | `src/lib/tfes/editorial-memory.ts:226-228` |
| Lỗi query DB / lỗi bất kỳ trong `try` của route | `400 { error: message }` (message thô từ `Error`, hoặc `"Lỗi"` nếu không phải `Error`) | `src/app/api/editorial-memory/route.ts:29-34` — không phân biệt lỗi hệ thống (500) với lỗi input (400) |
| `appendGoldSampleFromArticle` thất bại (bất kỳ lý do) khi publish | Không chặn publish — bọc trong `try/catch` rỗng ở `workflow.ts`, chỉ có comment `/* không chặn publish nếu gold fail */` | `src/lib/tfes/workflow.ts:1634-1636` |
| Domain Profile đã có sample với tiêu đề + đoạn mở trùng | Bỏ qua, trả `{ appended: false, reason: "đã có sample tương tự" }` — không tạo bản sao | `src/lib/tfes/editorial-memory.ts:284-287` |
| Số "auto sample" trong Domain Profile vượt quá 8 | Xóa block sample auto cũ nhất trước khi thêm mới (giữ file không phình vô hạn) | `src/lib/tfes/editorial-memory.ts:311-319` |

## Code Map

| Area | Path / Symbol | Trách nhiệm |
|---|---|---|
| Controller / API | `src/app/api/editorial-memory/route.ts:6` (`GET`) | Xác thực, đọc query, chọn mode metrics/angles, trả JSON |
| Service / Logic | `src/lib/tfes/editorial-memory.ts:46` (`getRelatedAngles`), `:138` (`getDeskMetrics`), `:198` (`buildEditorialMemoryBlock`), `:256` (`appendGoldSampleFromArticle`), `:331` (`countAwaitingFromRows`) | Toàn bộ business logic: gộp/rank angle, tính metrics, dựng prompt block, ghi gold sample |
| Auth / Access | `src/lib/auth.ts:96` (`requireUser`), `:131` (`authErrorResponse`); `src/lib/access.ts:7` (`isAdmin`) | Xác thực session + phân biệt admin/user cho desk metrics |
| Awaiting-review helper | `src/lib/tfes/human-review.ts:145` (`isAwaitingHumanReview`); `src/lib/tfes/parser.ts:13,17` (marker constants) | Suy trạng thái "chờ human review" từ nội dung `knowledgeRecord`/`factCheck` |
| Domain Profile I/O | `src/lib/tfes/domains.ts:115` (`domainProfilePath`); `src/lib/tfes/tfes-docs.ts:95,141` (`getTfesDocument`, `saveTfesDocument`) | Đọc/ghi tài liệu Domain Profile cho gold sample |
| Pipeline integration | `src/lib/tfes/workflow.ts:116` (`getEditorialMemory` wrapper), `:531` (gọi ở RESEARCH), `:1619-1633` (gọi `appendGoldSampleFromArticle` trong `publishArticle`) | Dùng editorial memory làm ngữ cảnh LLM + nuôi gold sample khi publish |
| Data / Entity | `prisma/schema.prisma:135` (`KnowledgeRecord`), `:47` (`Article`), `:10` (`ArticleStatus`) | Schema DB |
| Frontend consumer | `src/components/memory-hints.tsx:24` (fetch `GET /api/editorial-memory` không kèm `metrics`); `src/app/articles/new/page.tsx:138` (wiring `<MemoryHints>`); `src/app/dashboard/page.tsx:13,46` (gọi thẳng `getDeskMetrics`, không qua route) | UI hiển thị angle gợi ý khi viết bài mới + số liệu desk trên dashboard |
| Service doc | `services/web.md` | Tổng quan service `web` (owner của bounded context `editorial-content`) |

## Test / Verification

> TODO (cần Core/DEV): chưa tìm thấy automated test (unit/integration) cho route hoặc module `editorial-memory.ts` trong phạm vi rà soát — cần xác nhận có test suite riêng hay không trước khi coi đây là gap thật.

- Gọi `GET /api/editorial-memory?metrics=1` với user role `EDITOR` sở hữu 3 bài, hệ thống có 10 bài tổng -> kết quả: `metrics` chỉ phản ánh 3 bài của user đó (`queue`/`publishReady`/`published`/`avgScore` tính trên tập con) (`src/lib/tfes/editorial-memory.ts:138-164`).
- Gọi tương tự với user role `ADMIN` -> kết quả: `metrics` phản ánh toàn bộ 10 bài trong hệ thống (`src/app/api/editorial-memory/route.ts:16-18`).
- Gọi `GET /api/editorial-memory?domain=engineering&topic=kubernetes` khi có angle tiêu đề chứa "Kubernetes" và angle không liên quan -> kết quả: angle "Kubernetes" xếp trước, angle không liên quan bị lọc nếu `overlapScore <= 0.08` (`src/lib/tfes/editorial-memory.ts:127-135`).
- Gọi `GET /api/editorial-memory?seriesId=<id>` cho series có 2 bài -> kết quả: 2 angle dạng `[Series] <title>` xuất hiện đầu danh sách, không phụ thuộc `topic` (`src/lib/tfes/editorial-memory.ts:110-121`).
- Publish 1 bài với `editorialScore = 5` và `cleanPublish` dài ≥ 80 ký tự -> kết quả: Domain Profile tương ứng nhận thêm 1 block `### Sample (auto · ...)`; publish 1 bài điểm `< 4` -> Domain Profile không đổi (`src/lib/tfes/editorial-memory.ts:256-328`, `src/lib/tfes/workflow.ts:1619-1633`).

## Known Limitations

- Related angles (khi không truyền `metrics=1`) **không** được scope theo actor/role — mọi user hợp lệ (kể cả role `EDITOR`) thấy chung 1 tập angle theo `domain`/`topic`/`seriesId`, khác hẳn desk metrics vốn có phân biệt admin/user (`src/lib/tfes/editorial-memory.ts:46-51` không nhận tham số user).
- Route trả `400` cho mọi lỗi ngoài auth (kể cả lỗi hệ thống/DB thật sự) — không phân biệt lỗi input người dùng với lỗi hạ tầng (`src/app/api/editorial-memory/route.ts:29-34`), khác với route khác trong repo có thể trả `500` cho lỗi không mong đợi.
- `overlapScore` là thuật toán đơn giản dựa trên trùng từ (word-overlap), không dùng embedding/semantic search — 2 tiêu đề diễn đạt khác nhau nhưng cùng ý có thể không được nhận diện là trùng góc (`src/lib/tfes/editorial-memory.ts:36-43`).
- `getDeskMetrics` giới hạn `take: 200` cho `KnowledgeRecord` khi tính `avgScore`/`scoredCount`/`highScoreCount` — hệ thống có > 200 bản ghi điểm sẽ không phản ánh toàn bộ lịch sử, chỉ 200 bản ghi mới nhất theo `publishedAt` (`src/lib/tfes/editorial-memory.ts:156-164`).
- Tên gọi "Fact Ledger" trong tiêu đề tài liệu này không tương ứng với module code thật `src/lib/tfes/fact-ledger.ts` (xem giải thích ở Business Intent) — có rủi ro gây nhầm lẫn khi tra cứu theo tên.
- Không có cơ chế invalidate/cache cho related angles hoặc desk metrics — mỗi request query lại DB trực tiếp; chưa xác định mức tải khi domain có nhiều `KnowledgeRecord`/`Article`.

> TODO (cần Core/BA): xác nhận việc related angles không scope theo actor là chủ ý thiết kế (kho ý tưởng dùng chung toàn team) hay là gap cần bổ sung.
> TODO (cần Core/BA): xác nhận ngưỡng `overlap > 0.08` và giới hạn `take: 24`/`limit: 6` có phải giá trị đã tune theo dữ liệu thật hay chỉ là giá trị mặc định tạm thời.

## Changelog

> Sync Gate. Changelog mới nhất phải trỏ về `workdocs/<task>/` nếu doc cập nhật từ task/bug/feature cụ thể.

| Version | Date | Workdoc | Summary | Updated By |
|---|---|---|---|---|
| v1.0.0 | 2026-08-03 | — | Tạo tài liệu feature ban đầu (kb-synthesize, onboarding) | kb-generate |
| v1.0.1 | 2026-08-03 | — | Sửa 2 citation `_meta/manifest.yml` lệch dòng (manifest bị sửa sau khi doc này được sinh, thêm entry mới làm trôi số dòng) | kb-generate |
| v1.0.2 | 2026-08-03 | — | Sửa citation `workflow.ts:1636-1638` → `:1634-1636` (2 chỗ) do `/kb-audit` phát hiện — nội dung claim đúng, chỉ số dòng cited lệch 2 dòng | kb-audit fix |

<!-- END: feature-content-editorial-memory -->
