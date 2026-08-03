# Weekly Digest Management

> Source Commit: `liemch/contentwrite@e486c531e0ef1ade0091891ada594920de23fd1e`
> Scan Coverage: `src/app/api/digests/route.ts, src/app/api/digests/[id]/route.ts, src/lib/tfes/digest.ts, src/lib/tfes/domains.ts, src/lib/tfes/parser.ts, src/lib/nvidia.ts, src/lib/auth.ts, prisma/schema.prisma (model Digest/KnowledgeRecord/Article), src/app/digests/page.tsx, src/app/digests/[id]/page.tsx`
> Evidence: `file inspection (Read/Grep) tại commit e486c531e0ef1ade0091891ada594920de23fd1e`
> Last Audited: 2026-08-03

<!-- BEGIN: feature-content-digests -->

## Business Intent

Cho phép user đã đăng nhập tổng hợp một "weekly digest" — bản tin nội bộ tóm tắt các bài viết (`Article`) đã publish và có điểm biên tập cao trong ~3 tuần gần nhất — thành một bài viết ngắn do LLM soạn, rồi review/publish nó như một tài liệu độc lập (`Digest`). Giá trị nghiệp vụ chính: giúp team không phải tự đọc lại toàn bộ Thư viện bài viết mỗi tuần, mà có một bản tóm lược insight-cao-nhất kèm gợi ý áp dụng, đồng thời tạo một cách phân phối lại (distribution) nội dung đã có sẵn trong hệ thống.

`content.digests` (manifest `_meta/manifest.yml:163-178`) — bounded context `distribution`, owned bởi service `web`.

> TODO (cần Core/BA): xác nhận có kênh phân phối digest ra ngoài app (email, Slack...) hay không — trong phạm vi rà soát, "publish" digest chỉ đổi `status`/`publishedAt` trong DB, không tìm thấy code gửi digest ra kênh nào khác.

## Actors / Roles

| Actor / Role | Quyền / Trách nhiệm |
|---|---|
| User đã đăng nhập (`role=EDITOR` hoặc `role=ADMIN`, qua `requireUser()`) | Toàn quyền trên **mọi** digest trong hệ thống: liệt kê, sinh mới (POST), xem chi tiết, sửa title/body/status, xóa — không có kiểm tra `createdById` như ở `content.articles-crud` (`src/app/api/digests/route.ts:9,24`, `src/app/api/digests/[id]/route.ts:9,25,61`). |
| Guest / chưa đăng nhập | Không có quyền — mọi endpoint trả `401 Unauthorized` qua `requireUser()` (`src/lib/auth.ts:96-113`). |
| LLM backend (NVIDIA-hosted, qua `chatCompletion`) | Không phải actor người dùng, nhưng đóng vai trò sinh nội dung chính của digest (`src/lib/nvidia.ts:266-286`, `src/lib/tfes/digest.ts:114-141`). |

Không có hệ thống permission-key hình thức trong codebase này (đúng như các feature khác) — phân quyền chỉ dựa trên có session hợp lệ (`requireUser`), **không** phân biệt EDITOR/ADMIN và **không** so khớp chủ sở hữu digest.

## Main Flow

```mermaid
flowchart TD
    A[POST /api/digests] --> B{requireUser}
    B -- Không có session hợp lệ --> E1[401 Unauthorized]
    B -- OK --> C[resolveDomainId nếu domain != 'all'] --> D[generateWeeklyDigest]
    D --> D1[pickDigestSources: KnowledgeRecord score>=4, publishedAt trong ~21 ngày, Article.status=PUBLISHED, top 5]
    D1 -- 0 nguồn hợp lệ --> E2[400: chưa đủ bài điểm cao]
    D1 -- OK --> D2[Lấy excerpt cleanPublish của các Article nguồn]
    D2 --> D3[chatCompletion: prompt hệ thống + user yêu cầu digest tiếng Việt ~450-700 từ]
    D3 -- body < 120 ký tự --> E3[400: LLM trả digest quá ngắn]
    D3 -- OK --> D4[Tách title từ dòng '# ...' đầu tiên, fallback title mặc định]
    D4 --> D5[prisma.digest.create: status=DRAFT, sourceJson, domain]
    D5 --> R1[201: digest + sources]

    R1 --> F[GET /digests/:id xem nháp]
    F --> G{PATCH /digests/:id đổi status}
    G -- status=PUBLISHED lần đầu --> H1[set publishedAt=now nếu chưa có]
    G -- status=DRAFT --> H2[giữ nguyên publishedAt cũ]
    H1 --> R2[200: digest đã publish]
    H2 --> R2
```

## APIs / Events / Jobs

| Type | Method / Event / Job | Path / Topic | Mục đích | Payload / Notes |
|---|---|---|---|---|
| API | `GET` | `/api/digests` | Liệt kê digest gần nhất (mọi user, không lọc theo chủ sở hữu) | Không query param; `orderBy createdAt desc, take 40` → `200 { digests: Digest[] }` (`src/app/api/digests/route.ts:7-20`) |
| API | `POST` | `/api/digests` | Sinh digest tuần mới bằng LLM từ các bài điểm cao | Body: `{ domain?: string|null, weekLabel?: string }` → `201 { digest, sources: DigestSource[] }` hoặc `400` (`src/app/api/digests/route.ts:22-47`) |
| API | `GET` | `/api/digests/:id` | Xem chi tiết 1 digest | `200 { digest }` hoặc `404` (`src/app/api/digests/[id]/route.ts:7-21`) |
| API | `PATCH` | `/api/digests/:id` | Sửa title/body và/hoặc đổi status DRAFT↔PUBLISHED | Body: `{ status?: "DRAFT"\|"PUBLISHED", body?: string, title?: string }` → `200 { digest }` hoặc `400`/`404` (`src/app/api/digests/[id]/route.ts:23-57`) |
| API | `DELETE` | `/api/digests/:id` | Xóa digest | `200 { ok: true }` hoặc `400` nếu id không tồn tại (không phải `404`, xem Edge Cases) (`src/app/api/digests/[id]/route.ts:59-71`) |

Không có event/Kafka/cron kích hoạt digest — toàn bộ vòng đời (sinh → publish → xóa) chỉ khởi tạo thủ công qua UI/API, không có job định kỳ nào gọi `generateWeeklyDigest` (đã grep toàn repo, chỉ 1 call site duy nhất tại `src/app/api/digests/route.ts:34`).

## Data Schema

| Entity / Table | Trường khóa / quan trọng | Quan hệ / Notes |
|---|---|---|
| `Digest` | `id`, `title`, `weekLabel` (vd. `2026-W31`), `domain` (nullable — `null` = mixed/tất cả domain), `body` (`@db.Text`, markdown do LLM sinh), `sourceJson` (`@db.Text`, JSON mảng `DigestSource`), `status` (`"DRAFT"`\|`"PUBLISHED"`, không phải enum Prisma — chỉ `String @default("DRAFT")`), `publishedAt`, `createdById` (`prisma/schema.prisma:116-133`) | Index trên `weekLabel` và `status`; **không có `@relation`** khai báo tới `User` cho `createdById` — soft-link, không FK/cascade ở DB (giống pattern `KnowledgeRecord.articleId`) |
| `KnowledgeRecord` | `articleId` (unique), `title`, `domain`, `coreMessage`, `editorialScore`, `publishedAt` (`prisma/schema.prisma:135-146`) | Nguồn ứng viên cho digest — lọc theo `editorialScore >= minScore` (`src/lib/tfes/digest.ts:35-43`) |
| `Article` | `id`, `title`, `status` (`ArticleStatus`), `cleanPublish` (`prisma/schema.prisma:47-100`, chỉ dùng field `id/cleanPublish/title/status`) | Digest chỉ nhận nguồn có `Article.status === PUBLISHED` tương ứng — double-check lại freshness so với `KnowledgeRecord` (`src/lib/tfes/digest.ts:45-59`) |

## Dependencies

| Dependency | Loại | Mục đích | Tác động khi lỗi |
|---|---|---|---|
| PostgreSQL qua Prisma (`src/lib/db.ts`) | DB | Lưu `Digest`, đọc `KnowledgeRecord`/`Article` làm nguồn | `DATABASE_URL` thiếu → throw lúc khởi tạo client |
| Session/JWT (`src/lib/auth.ts:96-113`) | Auth | Xác thực user cho cả 5 endpoint | Cookie thiếu/hết hạn/`active=false` → `401` |
| NVIDIA-hosted LLM API qua `chatCompletion` (`src/lib/nvidia.ts:14-16,25-27,266-286`) | 3rd-party (OpenAI-compatible client, base URL `NVIDIA_BASE_URL`, model `NVIDIA_MODEL` mặc định `openai/gpt-oss-120b`) | Sinh nội dung digest (title + body markdown tiếng Việt) | `NVIDIA_API_KEY` thiếu → throw ngay; lỗi retriable được retry tối đa 2 lần với backoff (`nvidia.ts:270-286`); lỗi timeout ném ngay không retry |
| `src/lib/tfes/domains.ts:106` (`resolveDomainId`) | Module nội bộ | Chuẩn hóa `domain` filter về 1 trong 5 domain hợp lệ | Domain không hợp lệ (không phải `"all"`) âm thầm fallback về `"engineering"`, không báo lỗi |
| `src/lib/tfes/parser.ts:154-158` (`clipText`) | Module nội bộ | Cắt bớt đoạn trích bài viết (`excerpts`) còn tối đa 3500 ký tự trước khi đưa vào prompt | Tránh timeout LLM do prompt quá dài; nếu bị cắt, phần cuối được thay bằng ghi chú "[…đã cắt N ký tự...]" |

## Business Rules

- Nguồn ứng viên cho digest: `KnowledgeRecord` có `editorialScore >= 4`, `publishedAt` trong vòng ~21 ngày gần nhất, lọc thêm theo `domain` nếu có truyền, sắp theo `editorialScore desc, publishedAt desc`, lấy tối đa `limit*2` rồi lọc còn tối đa **5** bản ghi cuối cùng có `Article.status === PUBLISHED` tương ứng (`src/lib/tfes/digest.ts:24-67`).
- Nếu sau lọc còn **0 nguồn** → không tạo digest, trả lỗi nghiệp vụ "Chưa đủ bài publish điểm ≥4 trong ~3 tuần gần đây để tạo digest." (`src/lib/tfes/digest.ts:84-88`).
- `weekLabel` mặc định là tuần ISO hiện tại (`YYYY-Www`) nếu request không truyền (`src/lib/tfes/digest.ts:15-22,77`); UI cũng tự tính lại label này phía client bằng một bản sao logic độc lập, comment ghi rõ lý do "client-safe (không import digest server)" (`src/app/digests/page.tsx:11-18`).
- Nội dung digest do LLM sinh theo prompt cố định: tiêu đề là dòng `# Digest {weekLabel}: …`, mở bài 2-3 câu, 4-5 mục insight kèm gợi ý áp dụng tuần sau, kết bằng 1 câu hỏi mở, khoảng 450-700 từ, tiếng Việt (`src/lib/tfes/digest.ts:114-141`) — độ dài/định dạng này **không được validate lại** server-side ngoài kiểm tra tối thiểu 120 ký tự.
- Nếu LLM trả về nội dung < 120 ký tự (sau `trim()`) → coi là lỗi sinh, trả "LLM trả digest quá ngắn — thử lại." (`src/lib/tfes/digest.ts:143-146`).
- Title cuối cùng của digest lấy từ dòng markdown H1 đầu tiên trong output LLM; nếu không khớp regex, fallback `Digest {weekLabel} — {n} insight điểm cao` (`src/lib/tfes/digest.ts:148-151`).
- Digest mới luôn được tạo với `status: "DRAFT"` — phải được publish thủ công qua `PATCH` sau đó (`src/lib/tfes/digest.ts:160`).
- `domain` của digest: nếu request không truyền hoặc truyền `"all"` → lưu `null` (nghĩa là mixed/tổng hợp mọi domain); ngược lại resolve về 1 trong 5 domain hợp lệ qua `resolveDomainId` (`src/app/api/digests/route.ts:29-32`, `src/lib/tfes/domains.ts:106-108`).
- `PATCH` chuyển `status` sang `PUBLISHED` lần đầu sẽ set `publishedAt = now`; nếu đã có `publishedAt` từ trước, giữ nguyên giá trị cũ dù publish lại; chuyển về `DRAFT` **không xóa** `publishedAt` đã set (`src/app/api/digests/[id]/route.ts:37-48`).
- `PATCH` chỉ cập nhật `title` khi truyền chuỗi non-empty sau `trim()`, chỉ cập nhật `body` khi kiểu là `string` (kể cả chuỗi rỗng) (`src/app/api/digests/[id]/route.ts:41-42`).

Chưa có REQ/BR liên kết chính thức (dự án mới onboard) — `09-requirements/` chưa có entry trỏ tới `content.digests`.

## Edge Cases & Error Handling

| Case | Hành vi mong đợi | Notes |
|---|---|---|
| Chưa đăng nhập / session hết hạn / tài khoản `active=false` | `401 { error: "Unauthorized" }` hoặc message cụ thể | `src/lib/auth.ts:96-105`, áp dụng cho cả 5 endpoint |
| Không đủ bài publish điểm ≥4 trong ~21 ngày | `400 { error: "Chưa đủ bài publish điểm ≥4 trong ~3 tuần gần đây để tạo digest." }` | `src/lib/tfes/digest.ts:84-88` |
| `NVIDIA_API_KEY` chưa cấu hình | `400` với message `"NVIDIA_API_KEY chưa được cấu hình"` (bị catch chung, không phải lỗi hệ thống 500) | `src/lib/nvidia.ts:25-27` qua catch-all ở route |
| LLM trả nội dung quá ngắn (<120 ký tự) | `400 { error: "LLM trả digest quá ngắn — thử lại." }` | `src/lib/tfes/digest.ts:143-146` |
| `domain` filter truyền giá trị không hợp lệ (không phải 1 trong 5 domain, không phải `"all"`) | Âm thầm fallback về `"engineering"`, **không** báo lỗi | `src/lib/tfes/domains.ts:106-108` — có thể gây nhầm lẫn nếu caller gõ sai domain |
| `GET`/`PATCH` digest với `id` không tồn tại | `404 { error: "Not found" }` | `src/app/api/digests/[id]/route.ts:12-14,33-35` |
| `DELETE` digest với `id` không tồn tại | `400` với message lỗi thô của Prisma (không phải `404` như GET/PATCH) | `src/app/api/digests/[id]/route.ts:59-71` — không có check tồn tại trước khi `delete`, khác pattern với GET/PATCH |
| Bất kỳ user đã login nào (kể cả không phải người tạo) sửa/publish/xóa digest của người khác | Được phép — không có kiểm tra `createdById` | Khác biệt rõ so với `content.articles-crud` (nơi EDITOR bị giới hạn theo quyền sở hữu) |
| Đoạn trích bài viết nguồn (`excerpts`) vượt 3500 ký tự | Bị `clipText` cắt bớt, thêm ghi chú số ký tự đã cắt, không throw | `src/lib/tfes/parser.ts:154-158`, `src/lib/tfes/digest.ts:129` |
| Lỗi LLM dạng "retriable" (không phải timeout) | Tự động retry tối đa 2 lần với backoff `900ms * (attempt+1)` trước khi trả lỗi | `src/lib/nvidia.ts:270-286` |

## Code Map

| Area | Path / Symbol | Trách nhiệm |
|---|---|---|
| Controller / API (list, generate) | `src/app/api/digests/route.ts:7` (`GET`), `:22` (`POST`) | Liệt kê + sinh digest mới |
| Controller / API (detail, update, delete) | `src/app/api/digests/[id]/route.ts:7` (`GET`), `:23` (`PATCH`), `:59` (`DELETE`) | Xem/sửa/xóa 1 digest |
| Service / Logic (sinh digest) | `src/lib/tfes/digest.ts:69` (`generateWeeklyDigest`), `:24` (`pickDigestSources`), `:15` (`currentWeekLabel`) | Chọn nguồn, build prompt, gọi LLM, lưu `Digest` |
| Domain resolve | `src/lib/tfes/domains.ts:106` (`resolveDomainId`) | Chuẩn hóa domain filter |
| Text util | `src/lib/tfes/parser.ts:154` (`clipText`) | Giới hạn độ dài đoạn trích đưa vào prompt |
| LLM client | `src/lib/nvidia.ts:266` (`chatCompletion`) | Gọi NVIDIA-hosted LLM, retry logic |
| Auth | `src/lib/auth.ts:96` (`requireUser`), `:131` (`authErrorResponse`) | Xác thực session, chuẩn hóa lỗi auth |
| Data / Entity | `prisma/schema.prisma:116` (`Digest`), `:135` (`KnowledgeRecord`), `:47` (`Article`) | Schema DB |
| Frontend consumer | `src/app/digests/page.tsx` (list + nút "Tạo digest tuần này" gọi POST), `src/app/digests/[id]/page.tsx` (detail + toggle publish/draft gọi PATCH) | UI cho toàn bộ vòng đời digest |
| Service doc | `services/web.md` | Tổng quan service `web` (owner của bounded context `distribution`) |

## Test / Verification

> TODO (cần Core/DEV): không tìm thấy automated test (unit/integration) nào cho digest trong phạm vi rà soát (`find` theo tên file `*digest*`/`*.test.ts`/`*.spec.ts` không có kết quả) — cần xác nhận có test suite riêng hay đây là gap thật.

- Gọi `POST /api/digests` khi có ≥1 bài `PUBLISHED` với `editorialScore >= 4` trong 21 ngày gần nhất -> kết quả: `201` kèm `digest.status === "DRAFT"` và `sources.length` khớp số bài đủ điều kiện (tối đa 5) (`src/lib/tfes/digest.ts:69-166`).
- Gọi `POST /api/digests` khi không có bài nào đủ điều kiện -> kết quả: `400` với message "Chưa đủ bài publish điểm ≥4 trong ~3 tuần gần đây để tạo digest." (`src/lib/tfes/digest.ts:84-88`).
- Gọi `PATCH /api/digests/:id` với `{ status: "PUBLISHED" }` hai lần liên tiếp -> kết quả: `publishedAt` chỉ set ở lần đầu, giữ nguyên ở lần gọi thứ hai (`src/app/api/digests/[id]/route.ts:44-47`).
- Gọi `DELETE /api/digests/:id` với `id` ngẫu nhiên không tồn tại -> kết quả: `400` (không phải `404`) với message lỗi Prisma thô (`src/app/api/digests/[id]/route.ts:59-71`).

## Known Limitations

- Không có ownership scoping: bất kỳ user đã đăng nhập nào cũng xem/sửa/publish/xóa được digest của người khác — không có khái niệm "digest của tôi" như `Article.createdById` ở `content.articles-crud`.
- `DELETE /digests/:id` khi `id` không tồn tại trả `400` (lỗi Prisma thô) thay vì `404` nhất quán như `GET`/`PATCH` cùng file (`src/app/api/digests/[id]/route.ts:59-71`).
- `GET /digests` không có phân trang/lọc theo domain — luôn lấy 40 bản ghi gần nhất theo `createdAt desc`; digest cũ hơn không thể truy xuất qua endpoint này (`src/app/api/digests/route.ts:10-13`).
- `domain` filter không hợp lệ bị âm thầm fallback về `"engineering"` thay vì báo lỗi rõ ràng cho caller (`src/lib/tfes/domains.ts:106-108`).
- Không có cơ chế phân phối digest ra ngoài ứng dụng (email/Slack/webhook) — "publish" chỉ đổi trạng thái trong DB; xem TODO ở Business Intent.
- Độ dài/định dạng nội dung LLM sinh ra (450-700 từ, đúng cấu trúc yêu cầu) không được validate nghiêm ngặt, chỉ chặn trường hợp quá ngắn (<120 ký tự) — chất lượng/độ dài thực tế phụ thuộc hoàn toàn vào việc LLM tuân thủ prompt.

## Changelog

> Sync Gate. Changelog mới nhất phải trỏ về `workdocs/<task>/` nếu doc cập nhật từ task/bug/feature cụ thể.

| Version | Date | Workdoc | Summary | Updated By |
|---|---|---|---|---|
| v1.0.0 | 2026-08-03 | — | Tạo tài liệu feature ban đầu (kb-synthesize, onboarding) | kb-generate |
| v1.0.1 | 2026-08-03 | — | Sửa citation `_meta/manifest.yml` lệch dòng (manifest bị sửa sau khi doc này được sinh, thêm entry mới làm trôi số dòng) | kb-generate |

<!-- END: feature-content-digests -->
