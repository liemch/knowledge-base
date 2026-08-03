# Articles CRUD

> Source Commit: `liemch/contentwrite@e486c531e0ef1ade0091891ada594920de23fd1e`
> Scan Coverage: `src/app/api/articles/route.ts, src/app/api/articles/[id]/route.ts, src/lib/auth.ts, src/lib/access.ts, src/lib/db.ts, prisma/schema.prisma (model Article/Series/KnowledgeRecord/User)`
> Evidence: `file inspection (Read/Grep) tại commit e486c531e0ef1ade0091891ada594920de23fd1e`
> Last Audited: 2026-08-03

<!-- BEGIN: feature-content-articles-crud -->

## Business Intent

Cho phép user đã đăng nhập (EDITOR hoặc ADMIN) quản lý vòng đời cơ bản của một bài viết (`Article`): liệt kê, tạo mới, xem chi tiết, cập nhật một số trường biên tập, và xóa. Đây là entry point CRUD nền tảng mà các flow khác (workflow biên tập AI-assisted, auto-write, hero image, digest...) đều xây dựng lên trên aggregate `Article`. Giá trị nghiệp vụ chính: cho phép editor tự quản bài của mình trong hạn mức ngày (quota), trong khi admin có toàn quyền quan sát/quản trị mọi bài viết trong hệ thống.

`content.articles-crud` (manifest `_meta/manifest.yml:91-106`) — bounded context `editorial-content`, owned bởi service `web`.

> TODO (cần Core/BA): xác nhận lý do nghiệp vụ đằng sau hạn mức tạo bài hàng ngày (`dailyArticleLimit`) — file code chỉ thể hiện cơ chế (quota theo ngày VN), không nêu rationale (chống lạm dụng AI-write? chi phí LLM? khác?).

## Actors / Roles

| Actor / Role | Quyền / Trách nhiệm |
|---|---|
| `EDITOR` (user đã đăng nhập, `role=EDITOR`) | CRUD trên **bài do chính mình tạo** (`createdById === user.userId`); bị giới hạn tạo bài mới theo `dailyArticleLimit` mỗi ngày (`src/lib/access.ts:12-27,84-87`). |
| `ADMIN` (user đã đăng nhập, `role=ADMIN`) | CRUD trên **mọi bài** không giới hạn quyền sở hữu (`src/lib/access.ts:7-9,16`); vẫn bị áp dụng quota tạo bài theo `dailyArticleLimit` riêng của tài khoản admin đó. |
| Guest / chưa đăng nhập | Không có quyền — mọi endpoint trả `401 Unauthorized` qua `requireUser()` (`src/lib/auth.ts:96-113`). |

Không có hệ thống permission-key hình thức (không có concept "permission attribute") trong codebase này — phân quyền chỉ dựa trên `role` (`ADMIN`/`EDITOR`) + so khớp `createdById`. Không có endpoint nào trong nhóm CRUD này yêu cầu `requireAdmin()` (`src/lib/auth.ts:115-121`).

## Main Flow

```mermaid
flowchart TD
    A[Request tới /articles hoặc /articles/:id] --> B{requireUser}
    B -- Không có session hợp lệ --> E1[401 Unauthorized]
    B -- OK --> C{Method?}
    C -- GET list --> D1[editorialWhere theo role] --> D2[prisma.article.findMany + quota] --> R1[200: articles + quota]
    C -- POST create --> D3{assertCanCreateArticle: quota còn?}
    D3 -- Hết hạn mức --> E2[403/429 kèm quota]
    D3 -- OK --> D4[resolve domain/publishFormat, auto-pick topic nếu trống, resolve seriesId/seriesOrder] --> D5[prisma.article.create] --> R2[201: article + quota]
    C -- GET/PATCH/DELETE :id --> D6[prisma.article.findUnique] 
    D6 -- Không thấy --> E3[404 Not found]
    D6 -- Thấy --> D7{assertCanAccessArticle: đúng chủ hoặc admin?}
    D7 -- Không --> E4[403 Forbidden]
    D7 -- Có --> D8{Method chi tiết}
    D8 -- GET --> R3[200: article đầy đủ]
    D8 -- PATCH --> D9[validate field theo nhánh: cleanPublish / series / publishFormat] --> D10[prisma.article.update] --> R4[200: article]
    D8 -- DELETE --> D11[deleteMany KnowledgeRecord theo articleId] --> D12[prisma.article.delete] --> D13[best-effort unlink hero image file] --> R5[200: ok]
```

## APIs / Events / Jobs

| Type | Method / Event / Job | Path / Topic | Mục đích | Payload / Notes |
|---|---|---|---|---|
| API | `GET` | `/api/articles` | Liệt kê bài viết (scoped theo role) | Không có query param; trả `{ articles: Article[] (select rút gọn), quota }` (`src/app/api/articles/route.ts:16-47`) |
| API | `POST` | `/api/articles` | Tạo bài viết mới | Body: `{ topic?, domain?, targetWordCount?, avoidFormats?, publishFormat?, seriesId?, seriesOrder? }` → `201 { article, quota }` (`src/app/api/articles/route.ts:49-146`) |
| API | `GET` | `/api/articles/:id` | Xem chi tiết 1 bài (đầy đủ field, không select rút gọn) | `200 { article }` hoặc `404` (`src/app/api/articles/[id]/route.ts:11-28`) |
| API | `PATCH` | `/api/articles/:id` | Cập nhật 1 số field biên tập (clean publish text, series, publish format) | Body: `{ cleanPublish?, editNote?, seriesId?, seriesOrder?, publishFormat? }` — chỉ 1 trong các nhánh áp dụng theo field có mặt (`src/app/api/articles/[id]/route.ts:30-112`) |
| API | `DELETE` | `/api/articles/:id` | Xóa bài viết + dọn dữ liệu liên quan | `200 { ok: true }` hoặc `404` (`src/app/api/articles/[id]/route.ts:114-141`) |

Không có event/Kafka/cron nào phát ra trực tiếp từ 5 endpoint CRUD này (khác với `content.articles-workflow`/auto-write — xem `_meta/manifest.yml:107-119`).

## Data Schema

| Entity / Table | Trường khóa / quan trọng | Quan hệ / Notes |
|---|---|---|
| `Article` | `id`, `title`, `topic`, `domain`, `status` (`ArticleStatus` enum: DRAFT/RUNNING/PUBLISH_READY/APPROVED/PUBLISHED/FAILED), `currentStep` (`WorkflowStep`), `source` ("manual"/"auto"), `publishFormat`, `createdById`, `seriesId`, `seriesOrder`, `targetWordCount`, `avoidFormats`, `cleanPublish` (`prisma/schema.prisma:47-100`) | `createdBy → User` (`onDelete: SetNull`), `series → Series` (`onDelete: SetNull`) |
| `Series` | `id`, `title`, `slug` (unique), `domain` (`prisma/schema.prisma:103-113`) | 1-n với `Article` qua `Article.seriesId` |
| `KnowledgeRecord` | `id`, `articleId` (unique), `title`, `domain` (`prisma/schema.prisma:135-146`) | **Không có `@relation` khai báo tới `Article`** trong Prisma schema — liên kết `articleId` là soft-link, không có FK/cascade ở tầng DB; route DELETE phải tự `deleteMany` thủ công (`src/app/api/articles/[id]/route.ts:124`) |
| `User` | `id`, `role` (`UserRole`: ADMIN/EDITOR), `dailyArticleLimit`, `active` (`prisma/schema.prisma:31-45`) | 1-n với `Article` qua `Article.createdById`; `active=false` chặn `requireUser()` (`src/lib/auth.ts:103-105`) |

## Dependencies

| Dependency | Loại | Mục đích | Tác động khi lỗi |
|---|---|---|---|
| PostgreSQL qua Prisma (`src/lib/db.ts:1-23`) | DB | Lưu trữ `Article`/`Series`/`KnowledgeRecord`/`User` | `DATABASE_URL` thiếu → throw ngay lúc khởi tạo client (`src/lib/db.ts:8-10`) |
| Session/JWT (`src/lib/auth.ts`) | Auth | Xác thực user, lấy role/id từ cookie session | Cookie thiếu/không hợp lệ/`active=false` → `401` (`src/lib/auth.ts:96-105`) |
| `src/lib/access.ts` (assertCanAccessArticle, editorialWhere, assertCanCreateArticle, getQuotaInfo) | Module nội bộ | Toàn bộ logic phân quyền + quota | Lỗi ở đây trả `403`/`429` tùy nhánh |
| `src/lib/auto-write/runner.ts` (`pickFreshTopic`, `getAutoWriteConfig`) | Module nội bộ (feature khác) | POST tự sinh `topic` khi user không nhập | Lỗi (vd. hết topic) → `400` với message cụ thể (`src/app/api/articles/route.ts:80-84`) |
| `src/lib/tfes/domains.ts`, `src/lib/tfes/publish-formats.ts`, `src/lib/tfes/writing-prefs.ts`, `src/lib/tfes/tfes-docs.ts` | Module nội bộ (AI-TFES framework) | Resolve domain/publish-format hợp lệ + default word-count/avoid-formats, hydrate override từ DB | Không throw trực tiếp trong đường CRUD này ngoài validate format ở PATCH |
| `src/lib/tfes/workflow.ts` (`saveCleanPublishEdit`) | Module nội bộ (workflow biên tập) | Nhánh PATCH riêng khi body có `cleanPublish` | Ném `Error` (đã publish / quá ngắn) → catch chung trả `400` (`src/app/api/articles/[id]/route.ts:106-110`) |
| Local filesystem `public/generated/heroes/` | File storage | DELETE dọn file ảnh hero đã sinh | Lỗi unlink bị nuốt (best-effort, không rollback DB) (`src/app/api/articles/[id]/route.ts:127-133`) |

## Business Rules

- Phân quyền theo sở hữu: `EDITOR` chỉ thấy/sửa/xóa bài có `createdById === user.userId`; `ADMIN` không giới hạn (`src/lib/access.ts:7-9,12-18,20-27,84-87`).
- Quota tạo bài mỗi ngày (`dailyArticleLimit`) tính theo lịch **Asia/Ho_Chi_Minh**, chỉ đếm bài có `source: "manual"` tạo trong ngày (`src/lib/access.ts:29-54,62-82`); `limit<=0` → chặn tạo bài (`403`), `used>=limit` → hết hạn mức hôm nay (`429`) (`src/lib/access.ts:70-82`).
- Mọi bài tạo qua endpoint này được gán cứng `source: "manual"` (`src/app/api/articles/route.ts:120`) — phân biệt với bài do auto-write tạo.
- Nếu không truyền `topic`, hệ thống tự chọn chủ đề còn "tươi" theo domain qua `pickFreshTopic` dựa trên cấu hình `AutoWriteConfig` (`src/app/api/articles/route.ts:72-84`).
- `publishFormat` mặc định `"blog"` nếu thiếu hoặc không hợp lệ khi tạo (`src/app/api/articles/route.ts:65-67`).
- `seriesOrder` tự tăng (max hiện tại trong series + 1) khi không truyền tường minh, cả lúc tạo (`src/app/api/articles/route.ts:97-113`) lẫn khi đổi/gán series lúc update (`src/app/api/articles/[id]/route.ts:63-77`).
- Không được đổi `publishFormat` sau khi bài đã có bản `cleanPublish` đủ dài (>80 ký tự) — phải tạo bài mới (`src/app/api/articles/[id]/route.ts:90-96`).
- Nhánh cập nhật `cleanPublish` (PATCH) đi qua `saveCleanPublishEdit`, tách biệt hoàn toàn khỏi nhánh update field khác trong cùng request — có mặt `cleanPublish` (kiểu string) sẽ short-circuit, bỏ qua mọi field khác trong body cùng request (`src/app/api/articles/[id]/route.ts:48-51`); rule con: không sửa được nếu bài đã `PUBLISHED`, và nội dung phải ≥ 80 ký tự (`src/lib/tfes/workflow.ts:1650-1656`).
- Xóa bài (`DELETE`) dọn `KnowledgeRecord` liên quan trước bằng `deleteMany` thủ công (không có FK cascade ở DB) rồi mới xóa `Article`, sau đó best-effort xóa file ảnh hero đã sinh cục bộ (`src/app/api/articles/[id]/route.ts:124-133`).

Chưa có REQ/BR liên kết chính thức (dự án mới onboard) — `09-requirements/` chưa có entry trỏ tới `content.articles-crud`.

## Edge Cases & Error Handling

| Case | Hành vi mong đợi | Notes |
|---|---|---|
| Chưa đăng nhập / session hết hạn / tài khoản `active=false` | `401 { error: "Unauthorized" }` hoặc message cụ thể | `src/lib/auth.ts:96-105`, tất cả 5 route dùng `authErrorResponse`/fallback 401 |
| `GET/PATCH/DELETE /articles/:id` — id không tồn tại | `404 { error: "Not found" }` | `src/app/api/articles/[id]/route.ts:17-19,35-37,119-121` |
| Truy cập bài không thuộc quyền sở hữu (editor khác) | `403 { error: "Không có quyền với bài này" }` | `src/lib/access.ts:20-27` |
| Tạo bài khi `dailyArticleLimit=0` | `403` — tài khoản không được tạo bài | `src/lib/access.ts:72-74` |
| Tạo bài khi đã dùng hết hạn mức hôm nay | `429` kèm `quota` để FE hiển thị | `src/lib/access.ts:75-80`, `src/app/api/articles/route.ts:132-141` |
| Không truyền `topic` và `pickFreshTopic` không tìm được chủ đề | `400` với message lỗi cụ thể | `src/app/api/articles/route.ts:80-84` |
| `seriesId` truyền vào nhưng không tồn tại (create hoặc update) | `400 { error: "Series không tồn tại" }` | `src/app/api/articles/route.ts:100-103`, `src/app/api/articles/[id]/route.ts:64-67` |
| PATCH `publishFormat` không hợp lệ | `400 { error: "Format không hợp lệ" }` | `src/app/api/articles/[id]/route.ts:87-89` |
| PATCH đổi `publishFormat` sau khi đã có bản sạch dài | `400` — yêu cầu tạo bài mới | `src/app/api/articles/[id]/route.ts:90-96` |
| PATCH body không có field nào được nhận diện | `400 { error: "Không có field để cập nhật" }` | `src/app/api/articles/[id]/route.ts:100-102` |
| PATCH `cleanPublish` khi bài đã `PUBLISHED` | `400` — "Bài đã publish — không sửa bản sạch" | `src/lib/tfes/workflow.ts:1650-1652` |
| PATCH `cleanPublish` quá ngắn (< 80 ký tự) | `400` — "Bản sạch quá ngắn" | `src/lib/tfes/workflow.ts:1654-1656` |
| DELETE — file ảnh hero không còn tồn tại trên đĩa | Bỏ qua lỗi unlink, vẫn trả `200 { ok: true }` | `src/app/api/articles/[id]/route.ts:127-133` (best-effort, không transactional với DB) |
| Lỗi bất kỳ khác trong PATCH (catch-all) | `400` với `error.message` thô (khác 401 fallback của GET/POST/DELETE) | `src/app/api/articles/[id]/route.ts:106-110` — **khác biệt hành vi cần lưu ý** giữa PATCH và các method còn lại |

## Code Map

| Area | Path / Symbol | Trách nhiệm |
|---|---|---|
| Controller / API (list, create) | `src/app/api/articles/route.ts:16` (`GET`), `:49` (`POST`) | Danh sách + tạo bài |
| Controller / API (detail, update, delete) | `src/app/api/articles/[id]/route.ts:11` (`GET`), `:30` (`PATCH`), `:114` (`DELETE`) | Xem/sửa/xóa 1 bài |
| Auth | `src/lib/auth.ts:96` (`requireUser`), `:131` (`authErrorResponse`) | Xác thực session, chuẩn hóa lỗi auth |
| Authorization / Quota | `src/lib/access.ts:12` (`canAccessArticle`), `:20` (`assertCanAccessArticle`), `:70` (`assertCanCreateArticle`), `:84` (`editorialWhere`) | Kiểm tra quyền sở hữu + hạn mức tạo bài |
| Workflow (clean publish edit) | `src/lib/tfes/workflow.ts:1644` (`saveCleanPublishEdit`) | Nhánh PATCH riêng cho field `cleanPublish` |
| Auto-write topic picking | `src/lib/auto-write/runner.ts:50` (`getAutoWriteConfig`), `:205` (`pickFreshTopic`) | Tự chọn `topic` khi POST không truyền |
| TFES helpers | `src/lib/tfes/domains.ts:106`, `src/lib/tfes/publish-formats.ts:92,99`, `src/lib/tfes/writing-prefs.ts:9,13,22,54` | Resolve domain/format hợp lệ + default word-count/avoid-formats |
| Data / Entity | `prisma/schema.prisma:47` (`Article`), `:103` (`Series`), `:135` (`KnowledgeRecord`), `:31` (`User`) | Schema DB |
| Prisma client | `src/lib/db.ts:19` | Singleton `PrismaClient` qua adapter `pg` |
| Frontend consumer | `src/app/articles/new/page.tsx:80` (POST), `src/app/articles/[id]/page.tsx:139` (GET), `:723` (DELETE) | UI gọi các endpoint CRUD này |
| Service doc | `services/web.md` | Tổng quan service `web` (owner của bounded context `editorial-content`) |

## Test / Verification

> TODO (cần Core/DEV): chưa tìm thấy automated test (unit/integration) trực tiếp cho 5 route này trong phạm vi rà soát — cần xác nhận có test suite riêng hay không trước khi coi đây là gap thật.

- Gọi `GET /api/articles` với 2 tài khoản EDITOR khác nhau -> kết quả: mỗi tài khoản chỉ thấy bài của chính mình; ADMIN thấy tất cả (`src/lib/access.ts:84-87`).
- Gọi `POST /api/articles` liên tục vượt `dailyArticleLimit` trong cùng ngày VN -> kết quả: request thứ `limit+1` trả `429` kèm `quota.used === quota.limit` (`src/lib/access.ts:75-80`).
- Gọi `PATCH /api/articles/:id` với `publishFormat` mới sau khi `cleanPublish` đã > 80 ký tự -> kết quả: `400`, format không đổi (`src/app/api/articles/[id]/route.ts:90-96`).
- Gọi `DELETE /api/articles/:id` cho bài có `KnowledgeRecord` liên kết -> kết quả: cả `Article` và `KnowledgeRecord` tương ứng đều bị xóa, không còn bản ghi mồ côi (`src/app/api/articles/[id]/route.ts:124-125`).

## Known Limitations

- Không có phân trang/filter/sort tùy chỉnh cho `GET /articles` — luôn trả toàn bộ tập kết quả (scoped theo quyền) sắp xếp `updatedAt desc` (`src/app/api/articles/route.ts:19-21`); có thể là vấn đề hiệu năng khi số bài lớn.
- `KnowledgeRecord` không có ràng buộc FK/cascade thật ở tầng DB tới `Article` — tính toàn vẹn dữ liệu phụ thuộc hoàn toàn vào việc route DELETE gọi đúng `deleteMany` thủ công (`prisma/schema.prisma:135-146`, `src/app/api/articles/[id]/route.ts:124`); nếu có nơi khác xóa `Article` mà quên bước này (vd. script/migration) sẽ để lại bản ghi mồ côi.
- PATCH khi lỗi không phải `AuthError` fallback về `400` + message thô của exception, khác với GET/POST/DELETE fallback `401` — không nhất quán giữa các handler (`src/app/api/articles/[id]/route.ts:106-110`).
- Xóa file ảnh hero là best-effort, không nằm trong transaction với việc xóa `Article`/`KnowledgeRecord` — nếu xóa DB thành công nhưng app crash trước khi unlink, file rác có thể còn sót lại trên đĩa (`src/app/api/articles/[id]/route.ts:124-133`).
- `POST /api/articles` không có permission-key kiểm soát ai được set `seriesId` — mọi user (kể cả EDITOR) đều gán được bài vào series bất kỳ đã tồn tại, không giới hạn theo quyền sở hữu series.

## Changelog

> Sync Gate. Changelog mới nhất phải trỏ về `workdocs/<task>/` nếu doc cập nhật từ task/bug/feature cụ thể.

| Version | Date | Workdoc | Summary | Updated By |
|---|---|---|---|---|
| v1.0.0 | 2026-08-03 | — | Tạo tài liệu feature ban đầu (kb-synthesize, onboarding) | kb-generate |
| v1.0.1 | 2026-08-03 | — | Sửa 2 citation `_meta/manifest.yml` lệch dòng (manifest bị sửa sau khi doc này được sinh, thêm entry mới làm trôi số dòng) | kb-generate |

<!-- END: feature-content-articles-crud -->
