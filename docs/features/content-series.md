# Article Series Management

> Source Commit: `liemch/contentwrite@e486c531e0ef1ade0091891ada594920de23fd1e`
> Scan Coverage: `src/app/api/series/route.ts, src/app/api/series/[id]/route.ts, src/lib/tfes/series.ts, src/lib/tfes/domains.ts, src/lib/auth.ts, prisma/schema.prisma (model Series/Article)`
> Evidence: `file inspection (Read/Grep) tại commit e486c531e0ef1ade0091891ada594920de23fd1e`
> Last Audited: 2026-08-03

<!-- BEGIN: feature-content-series -->

## Business Intent

Cho phép user đã đăng nhập nhóm nhiều `Article` lại thành một **series** (chuyên đề/tuyến bài) — ví dụ một chuỗi bài cùng chủ đề được đăng theo thứ tự (`seriesOrder`). Giá trị nghiệp vụ: tổ chức nội dung theo mạch, hỗ trợ tránh trùng lặp góc nhìn giữa các bài trong cùng chuyên đề (UI mô tả "Memory tránh trùng góc trong series" — `src/app/series/page.tsx:69`) và cho phép trình bày danh sách bài viết detail-hoá theo thứ tự đọc.

`content.series` (manifest `_meta/manifest.yml:179-193`) — bounded context `distribution`, owned bởi service `web`.

> TODO (cần Core/BA): không có REQ/BR chính thức mô tả lý do nghiệp vụ đằng sau series (chỉ suy ra được cơ chế từ code + UI copy, chưa có tài liệu gốc).

## Actors / Roles

| Actor / Role | Quyền / Trách nhiệm |
|---|---|
| User đã đăng nhập (bất kỳ role nào, qua `requireUser()`) | CRUD đầy đủ trên **mọi** series — không có kiểm tra sở hữu (không có field `createdById` trên `Series`, `prisma/schema.prisma:103-113`) và không phân biệt `ADMIN`/`EDITOR` (`src/app/api/series/route.ts:9,22`, `src/app/api/series/[id]/route.ts:9,44,74`). |
| Guest / chưa đăng nhập | Không có quyền — mọi endpoint trả `401 Unauthorized` qua `requireUser()` (`src/lib/auth.ts:96-113`). |

Không có hệ thống permission-key hình thức trong codebase này. Khác với `content.articles-crud` (phân quyền theo `createdById` + role qua `src/lib/access.ts`), nhóm endpoint series **không có module tương đương** — mọi user hợp lệ có quyền như nhau trên mọi series.

## Main Flow

```mermaid
flowchart TD
    A[Request tới /series hoặc /series/:id] --> B{requireUser}
    B -- Không có session hợp lệ --> E1[401 Unauthorized]
    B -- OK --> C{Method?}
    C -- GET list --> D1[listSeries theo domain filter tuỳ chọn] --> R1[200: series + _count.articles + top 8 articles]
    C -- POST create --> D2{title rỗng?}
    D2 -- Có --> E2[400: Cần tiêu đề series]
    D2 -- Không --> D3[resolveDomainId] --> D4[uniqueSeriesSlug] --> D5[prisma.series.create] --> R2[201: series]
    C -- GET :id --> D6[prisma.series.findUnique + include articles]
    D6 -- Không thấy --> E3[404 Not found]
    D6 -- Thấy --> R3[200: series + full articles]
    C -- PATCH :id --> D7[prisma.series.findUnique tồn tại?]
    D7 -- Không --> E4[404 Not found]
    D7 -- Có --> D8[update title/description theo field có mặt] --> R4[200: series]
    C -- DELETE :id --> D9[article.updateMany: seriesId/seriesOrder = null] --> D10[prisma.series.delete] --> R5[200: ok]
```

## APIs / Events / Jobs

| Type | Method / Event / Job | Path / Topic | Mục đích | Payload / Notes |
|---|---|---|---|---|
| API | `GET` | `/api/series` | Liệt kê series, lọc theo domain (tuỳ chọn) | Query `?domain=`; trả `{ series: Series[] }` mỗi series kèm `_count.articles` + tối đa 8 bài mới nhất (`src/app/api/series/route.ts:7-18`, `src/lib/tfes/series.ts:25-46`) |
| API | `POST` | `/api/series` | Tạo series mới | Body: `{ title, description?, domain? }` → `201 { series }` hoặc `400` nếu thiếu title (`src/app/api/series/route.ts:20-49`) |
| API | `GET` | `/api/series/:id` | Xem chi tiết 1 series + toàn bộ articles (đầy đủ, không giới hạn 8) | `200 { series }` hoặc `404` (`src/app/api/series/[id]/route.ts:7-40`) |
| API | `PATCH` | `/api/series/:id` | Cập nhật `title`/`description` | Body: `{ title?, description? }` → `200 { series }` hoặc `404` (`src/app/api/series/[id]/route.ts:42-70`) |
| API | `DELETE` | `/api/series/:id` | Xóa series, gỡ liên kết article khỏi series | `200 { ok: true }`; không kiểm tra tồn tại trước xóa (`src/app/api/series/[id]/route.ts:72-88`) |

Không có event/Kafka/cron nào phát ra từ 5 endpoint này.

## Data Schema

| Entity / Table | Trường khóa / quan trọng | Quan hệ / Notes |
|---|---|---|
| `Series` | `id`, `title`, `slug` (unique), `description?`, `domain` (default `"engineering"`), `createdAt`, `updatedAt` (`prisma/schema.prisma:103-113`) | 1-n với `Article` qua `Article.seriesId`; **không có `createdById`** — không gắn chủ sở hữu |
| `Article` (liên quan) | `seriesId?`, `seriesOrder?` (`prisma/schema.prisma:85-88`) | `series → Series` với `onDelete: SetNull` (`prisma/schema.prisma:86`) — chỉ tự động null hoá `seriesId` ở tầng Prisma referential action, **không** tự null `seriesOrder`; index `@@index([seriesId])` (`prisma/schema.prisma:97`) |

## Dependencies

| Dependency | Loại | Mục đích | Tác động khi lỗi |
|---|---|---|---|
| PostgreSQL qua Prisma (`src/lib/db.ts`) | DB | Lưu trữ `Series`/`Article` | `DATABASE_URL` thiếu → throw lúc khởi tạo client |
| Session/JWT (`src/lib/auth.ts:96-113`) | Auth | Xác thực user qua cookie session | Cookie thiếu/hết hạn/`active=false` → `401` |
| `src/lib/tfes/series.ts` (`slugifySeriesTitle`, `uniqueSeriesSlug`, `listSeries`) | Module nội bộ | Sinh slug duy nhất + truy vấn danh sách series | Lỗi query DB bubble lên catch chung → `400` |
| `src/lib/tfes/domains.ts` (`resolveDomainId`) | Module nội bộ (AI-TFES) | Chuẩn hoá `domain` khi tạo series (fallback `"engineering"` nếu không hợp lệ) | Không throw — luôn trả về 1 `DomainId` hợp lệ |

## Business Rules

- Slug được sinh tự động, không cho client truyền tay: `slugifySeriesTitle` chuẩn hoá tiêu đề (lowercase, bỏ dấu, thay ký tự không phải `a-z0-9` bằng `-`, cắt tối đa 60 ký tự, fallback `series-<timestamp36>` nếu rỗng) (`src/lib/tfes/series.ts:3-12`).
- Đảm bảo slug duy nhất bằng vòng lặp hậu tố tăng dần: nếu slug base đã tồn tại, thử `-1`, `-2`, ... cho tới khi tìm được slug trống (`src/lib/tfes/series.ts:14-23`).
- `domain` khi **tạo** series được chuẩn hoá qua `resolveDomainId` — giá trị không nằm trong `DOMAIN_IDS` sẽ fallback về `"engineering"` (`src/lib/tfes/domains.ts:106-108`, `src/app/api/series/route.ts:32`). Ngược lại, `domain` khi **lọc danh sách** (`GET ?domain=`) được truyền thẳng vào `where` **không qua** `resolveDomainId` — 1 giá trị domain tùy ý/không hợp lệ chỉ âm thầm trả về danh sách rỗng, không lỗi (`src/lib/tfes/series.ts:25-28`).
- `listSeries` (dùng cho `GET /series`) chỉ nhúng kèm tối đa 8 bài viết gần nhất mỗi series (sort theo `seriesOrder asc, createdAt asc`) + tổng số đếm `_count.articles`; muốn xem đầy đủ phải gọi `GET /series/:id` (không giới hạn `take`) (`src/lib/tfes/series.ts:29-44` so với `src/app/api/series/[id]/route.ts:13-29`).
- `POST /series` bắt buộc `title` non-empty sau `trim()`, ngược lại `400` (`src/app/api/series/route.ts:28-31`); `description` optional, rỗng/không truyền → lưu `null`.
- `PATCH /series/:id` chỉ cập nhật field có mặt trong body: `title` chỉ đổi nếu truyền và non-empty sau trim; `description` đổi khi field có mặt trong body (kể cả set về `null`) (`src/app/api/series/[id]/route.ts:56-61`). Không có kiểm tra "không có field nào để update" — body rỗng vẫn trả `200` (chỉ bump `updatedAt`), khác với hành vi `PATCH /articles/:id` (feature `content.articles-crud` trả `400` khi không có field nhận diện).
- `DELETE /series/:id` gỡ liên kết trước khi xóa: `prisma.article.updateMany` set `seriesId = null` VÀ `seriesOrder = null` cho mọi article thuộc series, rồi mới `prisma.series.delete` (`src/app/api/series/[id]/route.ts:76-80`). Bước dọn `seriesOrder` là bắt buộc thủ công vì `onDelete: SetNull` khai báo trên relation Prisma (`prisma/schema.prisma:86`) chỉ tự động null hoá cột FK `seriesId`, không đụng tới `seriesOrder` (field số nguyên độc lập, không phải FK).
- Xóa series **không xóa** các `Article` liên quan — chỉ gỡ liên kết, bài viết vẫn tồn tại độc lập sau khi series bị xóa.

Chưa có REQ/BR liên kết chính thức (dự án mới onboard) — `09-requirements/` chưa có entry trỏ tới `content.series`.

## Edge Cases & Error Handling

| Case | Hành vi mong đợi | Notes |
|---|---|---|
| Chưa đăng nhập / session hết hạn / tài khoản `active=false` | `401 { error: "Unauthorized" }` hoặc message cụ thể qua `authErrorResponse` | `src/lib/auth.ts:96-113`, cả 5 route |
| `POST /series` với `title` rỗng/chỉ khoảng trắng | `400 { error: "Cần tiêu đề series" }` | `src/app/api/series/route.ts:28-31` |
| `GET /series/:id` — id không tồn tại | `404 { error: "Not found" }` | `src/app/api/series/[id]/route.ts:31-33` |
| `PATCH /series/:id` — id không tồn tại | `404 { error: "Not found" }` (kiểm tra tồn tại tường minh trước update) | `src/app/api/series/[id]/route.ts:50-53` |
| `DELETE /series/:id` — id không tồn tại | **Không có check tồn tại trước** — `updateMany` khớp 0 dòng (không lỗi), sau đó `prisma.series.delete` ném lỗi Prisma "record not found" (P2025), rơi vào catch chung → `400` với message thô của Prisma, **không** phải `404 Not found` như GET/PATCH | `src/app/api/series/[id]/route.ts:74-87` — inconsistency giữa DELETE và GET/PATCH |
| `domain` không hợp lệ trên `GET /series?domain=` | Không lỗi — trả `{ series: [] }` (danh sách rỗng, vì filter Prisma không khớp giá trị nào) | `src/lib/tfes/series.ts:25-28` — khác với tạo series (fallback `"engineering"`) |
| Series có nhiều article liên kết bị xóa | Article không bị xóa; `seriesId`/`seriesOrder` của chúng về `null`, article trở thành "không thuộc series nào" | `src/app/api/series/[id]/route.ts:76-79` |
| `PATCH /series/:id` với body rỗng `{}` | `200 { series }` — không có field nào đổi ngoài `updatedAt` (bump timestamp tự động của Prisma) | `src/app/api/series/[id]/route.ts:56-62` |

## Code Map

| Area | Path / Symbol | Trách nhiệm |
|---|---|---|
| Controller / API (list, create) | `src/app/api/series/route.ts:7` (`GET`), `:20` (`POST`) | Danh sách + tạo series |
| Controller / API (detail, update, delete) | `src/app/api/series/[id]/route.ts:7` (`GET`), `:42` (`PATCH`), `:72` (`DELETE`) | Xem/sửa/xóa 1 series |
| Service / Logic | `src/lib/tfes/series.ts:3` (`slugifySeriesTitle`), `:14` (`uniqueSeriesSlug`), `:25` (`listSeries`) | Sinh slug + truy vấn danh sách kèm nested articles |
| Domain resolver | `src/lib/tfes/domains.ts:106` (`resolveDomainId`) | Chuẩn hoá domain khi tạo series |
| Auth | `src/lib/auth.ts:96` (`requireUser`), `:131` (`authErrorResponse`) | Xác thực session, chuẩn hoá lỗi auth |
| Data / Entity | `prisma/schema.prisma:103` (`Series`), `:85-88` (`Article.seriesId`/`seriesOrder`) | Schema DB |
| Frontend consumer | `src/app/series/page.tsx:36` (GET list), `:50` (POST create); `src/app/series/[id]/page.tsx:36` (GET detail); `src/app/articles/new/page.tsx:62` (GET list — dropdown chọn series khi tạo bài) | UI gọi endpoint series |
| Service doc | `services/web.md` | Tổng quan service `web` (owner của bounded context `distribution`) |

## Test / Verification

> TODO (cần Core/DEV): chưa tìm thấy automated test (unit/integration) cho 5 route này trong phạm vi rà soát — cần xác nhận có test suite riêng hay không trước khi coi đây là gap thật.

- Tạo 2 series cùng `title` -> kết quả: series thứ 2 nhận `slug` có hậu tố `-1` (vd. `abc` rồi `abc-1`) (`src/lib/tfes/series.ts:14-22`).
- Gọi `GET /api/series?domain=security` khi có series ở nhiều domain khác nhau -> kết quả: chỉ trả series có `domain === "security"` (`src/lib/tfes/series.ts:25-28`).
- `DELETE /api/series/:id` cho series đang có article liên kết -> kết quả: article vẫn tồn tại, `seriesId`/`seriesOrder` của article đó = `null`, series bị xóa hẳn (`src/app/api/series/[id]/route.ts:76-81`).
- `PATCH /api/series/:id` với body `{}` -> kết quả: `200`, series trả về không đổi field nghiệp vụ (chỉ `updatedAt` bump), không có lỗi "không có field để cập nhật" (`src/app/api/series/[id]/route.ts:56-62`).

## Known Limitations

- Không có mô hình sở hữu (ownership) trên `Series` — bất kỳ user đã đăng nhập nào (không phân biệt `ADMIN`/`EDITOR`, không cần là người tạo) đều PATCH/DELETE được series của người khác; khác hẳn với `content.articles-crud` vốn có `src/lib/access.ts` kiểm tra `createdById`. `Series` không có field `createdById` trong schema (`prisma/schema.prisma:103-113`).
- `DELETE /series/:id` không kiểm tra tồn tại trước khi xóa, dẫn tới response lỗi không nhất quán (`400` message thô thay vì `404 Not found` như GET/PATCH) khi gọi trên id không tồn tại (`src/app/api/series/[id]/route.ts:72-88`).
- `GET /series?domain=` không validate domain qua `resolveDomainId` (khác với path tạo mới) — domain sai chính tả âm thầm trả danh sách rỗng thay vì báo lỗi hoặc fallback (`src/lib/tfes/series.ts:25-28`).
- Không có UI hiện tại gọi `PATCH`/`DELETE /api/series/:id` — rà soát toàn bộ `src/app` chỉ tìm thấy call site cho `GET`/`POST` (`src/app/series/page.tsx`, `src/app/series/[id]/page.tsx`, `src/app/articles/new/page.tsx`); 2 endpoint này tồn tại server-side nhưng chưa được wiring vào bất kỳ hành động UI nào trong phạm vi rà soát.
- Không có phân trang cho `GET /series` — luôn trả toàn bộ danh sách (lọc theo domain nếu có), sắp xếp `updatedAt desc` (`src/lib/tfes/series.ts:25-28`).

> TODO (cần Core/BA): xác nhận việc thiếu ownership trên series là chủ ý thiết kế (series là tài nguyên chung toàn team) hay là gap cần bổ sung.
> TODO (cần Core/BA): xác nhận `PATCH`/`DELETE /api/series/:id` chưa có UI là do tính năng quản lý series đang dang dở (sắp có màn hình edit/xóa) hay endpoint chỉ phục vụ mục đích khác (script/admin tool ngoài phạm vi rà soát).

## Changelog

> Sync Gate. Changelog mới nhất phải trỏ về `workdocs/<task>/` nếu doc cập nhật từ task/bug/feature cụ thể.

| Version | Date | Workdoc | Summary | Updated By |
|---|---|---|---|---|
| v1.0.0 | 2026-08-03 | — | Tạo tài liệu feature ban đầu (kb-synthesize, onboarding) | kb-generate |
| v1.0.1 | 2026-08-03 | — | Sửa citation `_meta/manifest.yml` lệch dòng (manifest bị sửa sau khi doc này được sinh, thêm entry mới làm trôi số dòng) | kb-generate |

<!-- END: feature-content-series -->
