# User Administration

> Source Commit: `liemch/contentwrite@e486c531e0ef1ade0091891ada594920de23fd1e`
> Scan Coverage: `src/app/api/users/route.ts, src/app/api/users/[id]/route.ts, src/lib/auth.ts, src/components/users-admin-panel.tsx, src/app/settings/page.tsx, prisma/schema.prisma (model User, enum UserRole)`
> Evidence: `file inspection (Read/Grep) tại commit e486c531e0ef1ade0091891ada594920de23fd1e`
> Last Audited: 2026-08-03

<!-- BEGIN: feature-admin-users -->

## Business Intent

Cho phép ADMIN quản trị vòng đời tài khoản người dùng trong hệ thống: tạo tài khoản mới (không có tự đăng ký công khai), chỉnh sửa role/hạn mức bài viết mỗi ngày/trạng thái active, reset mật khẩu tạm, và vô hiệu hoá (soft-delete) tài khoản. Đây là chức năng nền tảng cho phân quyền ADMIN/EDITOR toàn hệ thống — không có cơ chế self-service signup, mọi tài khoản EDITOR đều do một ADMIN tạo thủ công qua UI này (`src/components/users-admin-panel.tsx:133`).

`admin.users` (manifest `_meta/manifest.yml:194-209`) — bounded context `administration`, owned bởi service `web`.

Chưa có REQ/BR liên kết chính thức (dự án mới onboard) — `09-requirements/` chưa có entry trỏ tới `admin.users`.

## Actors / Roles

| Actor / Role | Quyền / Trách nhiệm |
|---|---|
| `ADMIN` (user đã đăng nhập, `role=ADMIN`, `active=true`) | Duy nhất có quyền gọi cả 4 endpoint: list, create, update (role/name/active/limit/password), soft-delete user khác (`src/lib/auth.ts:115-121`). |
| `EDITOR` | Không có quyền truy cập bất kỳ endpoint nào trong nhóm này — `requireAdmin()` trả `403 "Chỉ admin mới được thực hiện"` (`src/lib/auth.ts:117-119`). |
| Guest / session hết hạn / tài khoản `active=false` | `401 Unauthorized` qua `requireUser()` trước khi kiểm tra role (`src/lib/auth.ts:96-105`). |
| `src/components/users-admin-panel.tsx` (UI) | Consumer chính — form tạo user, bảng danh sách với đổi role/hạn mức inline, nút "Reset MK" (PATCH password) và "Tắt/Bật" (PATCH active). Không có nút gọi `DELETE` (`src/components/users-admin-panel.tsx:33,54,97`). |
| `src/app/settings/page.tsx` (UI) | Consumer phụ — tự gate trang theo `role==="ADMIN"` (dòng 60), gọi `GET /users` chỉ để lọc danh sách ADMIN đang active cho dropdown "chủ sở hữu auto-write" (`src/app/settings/page.tsx:60-83,405`), không tạo/sửa/xoá user. |

Không có hệ thống permission-key hình thức (không có concept "permission attribute") trong codebase này — phân quyền chỉ dựa trên `role` (`ADMIN`/`EDITOR`) qua `requireAdmin()`.

## Main Flow

> Luồng chính minh hoạ: Admin tạo user mới (`POST /users`). Các guard tự-bảo-vệ khi update/xoá được mô tả ở phần Business Rules.

```mermaid
flowchart TD
    A[Admin submit form tạo user] --> B{requireAdmin OK?}
    B -- Không --> E1[401/403 Unauthorized]
    B -- Có --> C{email + password hợp lệ, email chưa tồn tại?}
    C -- Thiếu email/password hoặc <8 ký tự --> E2[400: Cần email/mật khẩu hoặc Mật khẩu tối thiểu 8 ký tự]
    C -- Email đã tồn tại --> E3[409: Email đã tồn tại]
    C -- Hợp lệ --> D[Xác định role EDITOR/ADMIN + default dailyArticleLimit]
    D --> F[hashPassword bcrypt 10 rounds]
    F --> G[prisma.user.create]
    G --> H[201: user + temporaryPassword]
```

## APIs / Events / Jobs

| Type | Method / Event / Job | Path / Topic | Mục đích | Payload / Notes |
|---|---|---|---|---|
| API | `GET` | `/api/users` | Liệt kê toàn bộ user (admin only) | Không có query/pagination; trả `{ users: PublicUser[] }` sắp xếp theo `role asc, email asc` (`src/app/api/users/route.ts:26-38`) |
| API | `POST` | `/api/users` | Tạo user mới | Body: `{ email, name?, password, role?, dailyArticleLimit? }` → `201 { user, temporaryPassword }` (`src/app/api/users/route.ts:40-96`) |
| API | `PATCH` | `/api/users/:id` | Cập nhật user (name/role/active/dailyArticleLimit/password) | Body: bất kỳ tập con field nào → `200 { user, temporaryPassword? }` (`src/app/api/users/[id]/route.ts:28-91`) |
| API | `DELETE` | `/api/users/:id` | Soft-delete (đặt `active=false`) | Không có body → `200 { user }` (`src/app/api/users/[id]/route.ts:94-126`) |
| API — **GAP** | `GET` | `/api/users/:id` | **Không tồn tại.** `src/app/api/users/[id]/route.ts` chỉ export `PATCH` (dòng 28) và `DELETE` (dòng 94) — đã đọc toàn bộ 127 dòng file, không có export `GET`. Gọi `GET /api/users/:id` sẽ nhận `405 Method Not Allowed` mặc định của Next.js App Router (route handler không map method này), không phải JSON lỗi tự định nghĩa của app. | Xem thêm Known Limitations |

Không có event/Kafka/cron nào phát ra từ 4 endpoint này.

## Data Schema

| Entity / Table | Trường khóa / quan trọng | Quan hệ / Notes |
|---|---|---|
| `User` | `id` (cuid, PK), `email` (unique), `name?`, `passwordHash`, `role` (`UserRole`: `ADMIN`\|`EDITOR`, default `EDITOR`), `active` (default `true`), `dailyArticleLimit` (default `3`), `createdAt`/`updatedAt` (`prisma/schema.prisma:31-45`) | 1-n `Article.createdBy` (`onDelete: SetNull`); 1-n `AutoWriteConfig.ownerUserId` qua relation `"AutoWriteOwner"` (`onDelete: SetNull`) (`prisma/schema.prisma:169-171`) |
| `UserRole` (enum) | `ADMIN`, `EDITOR` | `prisma/schema.prisma:26-29` |

## Dependencies

| Dependency | Loại | Mục đích | Tác động khi lỗi |
|---|---|---|---|
| `bcryptjs` (`hash`/`compare`, 10 rounds) | 3rd-party | Hash mật khẩu khi tạo/reset (`src/lib/auth.ts:1,8,25-27`) | Lỗi lib → create/PATCH-password throw, rơi vào catch chung → `401` (xem Known Limitations) |
| `jose` (JWT) | 3rd-party | Ký/verify session cookie mà `requireUser`/`requireAdmin` dựa vào (`src/lib/auth.ts:2,68-89`) | Cookie không hợp lệ/hết hạn → `401` trước khi chạm business logic |
| PostgreSQL qua Prisma (`src/lib/db.ts`) | DB | Lưu trữ bảng `User` | Lỗi DB (constraint, connection) không được bắt riêng — rơi vào catch chung → trả `401 "Unauthorized"` dù không phải lỗi auth (xem Known Limitations) |
| `SESSION_SECRET` / `ADMIN_PASSWORD` (env) | Config/secret | Ký JWT session (`getSecret()`); `ADMIN_PASSWORD` còn dùng để seed admin đầu tiên qua `ensureBootstrapAdmin()` (`src/lib/auth.ts:17-23,139-185`) | Thiếu biến môi trường → `getSecret()` throw ngay, mọi request (kể cả login) hỏng |
| `src/components/users-admin-panel.tsx` | UI nội bộ | Giao diện quản trị user duy nhất (create/list/patch); được mount trong `src/app/settings/page.tsx:405` | Không ảnh hưởng API — chỉ mất kênh UI |
| `src/app/settings/page.tsx` | UI nội bộ | Gate trang theo role ADMIN + đọc `GET /users` cho dropdown chủ sở hữu auto-write (`:60-83`) | Không tự tạo/sửa/xoá user, chỉ đọc |

## Business Rules

- Chỉ `ADMIN` mới gọi được cả 4 endpoint; `requireAdmin()` = `requireUser()` (401 nếu không có session hợp lệ hoặc `active=false`) + kiểm `role===ADMIN` (403 nếu không) (`src/lib/auth.ts:96-121`).
- Tạo user: `email` được trim + lowercase, bắt buộc cùng `password`; `password` tối thiểu 8 ký tự; email trùng → `409` (`src/app/api/users/route.ts:51-63`).
- Tạo user: `role` mặc định `EDITOR` trừ khi body gửi đúng chuỗi `"ADMIN"`; `dailyArticleLimit` được clamp về khoảng `[0,100]`, mặc định `20` cho ADMIN / `3` cho EDITOR nếu không truyền (`src/app/api/users/route.ts:65-71`).
- Cập nhật (PATCH): chỉ áp dụng các field có mặt trong body (`name`, `role` — chỉ nhận đúng `"ADMIN"`/`"EDITOR"`, `active`, `dailyArticleLimit` clamp `[0,100]`, `password`) — field không hợp lệ bị bỏ qua âm thầm, không báo lỗi (`src/app/api/users/[id]/route.ts:58-71`).
- **Guard tự-vô-hiệu-hoá:** admin không thể tự đặt `active=false` cho chính mình qua PATCH, và không thể tự `DELETE` chính mình (`src/app/api/users/[id]/route.ts:46-48,98-100`).
- **Guard admin cuối cùng:** admin không thể tự hạ role của chính mình xuống `EDITOR` (PATCH) nếu đang là ADMIN active duy nhất; tương tự `DELETE` chặn xoá bất kỳ ADMIN nào nếu số ADMIN active còn lại `<=1` (`src/app/api/users/[id]/route.ts:49-56,107-113`).
- `DELETE` thực chất là **soft-delete** — chỉ set `active=false`, không xoá bản ghi `User` (comment tại dòng 93, thực thi dòng 116-119) — về hành vi tương đương `PATCH {active:false}` lên user khác.
- Đổi mật khẩu (PATCH `password`, không rỗng) yêu cầu tối thiểu 8 ký tự, hash lại qua bcrypt, và mật khẩu mới được trả về **một lần** trong response (`temporaryPassword`) — không log, không lưu plaintext (`src/app/api/users/[id]/route.ts:73-79`; `src/lib/auth.ts:25-27`).
- Tài khoản ADMIN đầu tiên của hệ thống không đi qua API này — được seed từ env `ADMIN_EMAIL`/`ADMIN_PASSWORD` lúc bootstrap khi chưa có user nào, hoặc rename `admin@local` cũ (`src/lib/auth.ts:139-185`).

## Edge Cases & Error Handling

| Case | Hành vi mong đợi | Notes |
|---|---|---|
| Không có session / session hết hạn / tài khoản `active=false` | `401 { error: "Unauthorized" }` hoặc message cụ thể | `src/lib/auth.ts:96-105`, cả 4 route dùng `authErrorResponse`/fallback 401 |
| Session hợp lệ nhưng `role=EDITOR` | `403 { error: "Chỉ admin mới được thực hiện" }` | `src/lib/auth.ts:117-121` |
| POST — email đã tồn tại | `409 { error: "Email đã tồn tại" }` | `src/app/api/users/route.ts:60-63` |
| POST/PATCH — password < 8 ký tự | `400` — "Cần email và mật khẩu tạm" hoặc "Mật khẩu tối thiểu 8 ký tự" | `src/app/api/users/route.ts:53-58`; `src/app/api/users/[id]/route.ts:74-76` |
| PATCH/DELETE — id không tồn tại | `404 { error: "Not found" }` | `src/app/api/users/[id]/route.ts:41-43,102-105` |
| Admin tự đặt `active=false` cho chính mình (PATCH) | `400` — "Không thể tự vô hiệu hoá tài khoản đang dùng", không mutate | `src/app/api/users/[id]/route.ts:46-48` |
| Admin tự hạ role về EDITOR khi là ADMIN active duy nhất | `400` — "Cần ít nhất một admin active" | `src/app/api/users/[id]/route.ts:49-56` |
| Admin tự `DELETE` chính mình | `400` — "Không thể tự vô hiệu hoá" | `src/app/api/users/[id]/route.ts:98-100` |
| `DELETE` nhắm vào ADMIN active duy nhất còn lại | `400` — "Cần ít nhất một admin active" | `src/app/api/users/[id]/route.ts:107-113` |
| `GET /api/users/:id` (xem chi tiết 1 user) | Không có handler → `405 Method Not Allowed` (mặc định Next.js), không phải JSON lỗi app-defined | `src/app/api/users/[id]/route.ts` — chỉ export PATCH/DELETE, xem Known Limitations |
| Lỗi bất kỳ khác không phải `AuthError` (vd. Prisma constraint/connection lỗi) | Rơi vào catch chung → `401 { error: "Unauthorized" }` — **status code gây hiểu nhầm là lỗi auth dù không phải** | `src/app/api/users/route.ts:91-95`; `src/app/api/users/[id]/route.ts:86-90,121-125` |

## Code Map

| Area | Path / Symbol | Trách nhiệm |
|---|---|---|
| Controller / API (list, create) | `src/app/api/users/route.ts:26` (`GET`), `:40` (`POST`) | Danh sách + tạo user |
| Controller / API (update, soft-delete) | `src/app/api/users/[id]/route.ts:28` (`PATCH`), `:94` (`DELETE`) — **không có `GET`** | Sửa/soft-delete 1 user |
| Auth | `src/lib/auth.ts:115` (`requireAdmin`), `:96` (`requireUser`), `:131` (`authErrorResponse`) | Xác thực session + kiểm role ADMIN |
| Password hashing | `src/lib/auth.ts:25` (`hashPassword`), `:8` (`BCRYPT_ROUNDS=10`) | Hash mật khẩu khi create/reset |
| Bootstrap admin | `src/lib/auth.ts:139` (`ensureBootstrapAdmin`) | Seed ADMIN đầu tiên từ env, ngoài phạm vi API này |
| Data / Entity | `prisma/schema.prisma:26` (`UserRole`), `:31` (`User`) | Schema DB |
| Frontend consumer (chính) | `src/components/users-admin-panel.tsx:33` (GET), `:54` (POST), `:97` (PATCH) | UI tạo/liệt kê/sửa user; không có nút gọi DELETE |
| Frontend consumer (phụ) | `src/app/settings/page.tsx:60-83` (gate role + GET), `:405` (mount panel) | Trang settings admin-only, host `UsersAdminPanel` |
| Service doc | `services/web.md` | Tổng quan service `web` (owner của bounded context `administration`) |

## Test / Verification

> TODO (cần Core/DEV): chưa tìm thấy automated test (unit/integration) nào cho 4 route này trong phạm vi rà soát (không có file `*.test.*`/`*.spec.*` liên quan đến `users` trong repo) — cần xác nhận có test suite riêng hay không trước khi coi đây là gap thật.

- Gọi `POST /api/users` với `role=EDITOR` (không phải ADMIN) → kết quả: tài khoản mới có `role: "ADMIN"` bị ép về `EDITOR` là sai; ngược lại đúng khi gửi đúng chuỗi `"ADMIN"` (`src/app/api/users/route.ts:65`).
- Là ADMIN active duy nhất, gọi `PATCH /api/users/:selfId` với `{ active: false }` → kết quả: `400`, tài khoản không đổi (`src/app/api/users/[id]/route.ts:46-48`).
- Là 1 trong 2 ADMIN active, `DELETE` ADMIN còn lại → kết quả: `400 "Cần ít nhất một admin active"`, không soft-delete (`src/app/api/users/[id]/route.ts:107-113`).
- Gọi `GET /api/users/:id` bất kỳ → kết quả: `405` (xác nhận route thật sự thiếu handler `GET`, không phải lỗi scan).

## Known Limitations

- **Thiếu `GET /users/:id`:** `src/app/api/users/[id]/route.ts` chỉ export `PATCH` và `DELETE` (đã đọc trực tiếp toàn bộ file, 127 dòng) — không có cách nào lấy chi tiết 1 user qua id; FE hiện chỉ dựa vào `GET /users` (list đầy đủ) rồi lọc phía client (`src/components/users-admin-panel.tsx:33-40`). Đây là gap thật, không phải lỗi scanner.
- `DELETE /users/:id` không có nút gọi trong UI (`src/components/users-admin-panel.tsx` chỉ có "Reset MK" và "Tắt/Bật" qua PATCH) — endpoint tồn tại trên server nhưng chưa có entry point từ giao diện; đồng thời `DELETE` chỉ thực hiện soft-delete giống hệt `PATCH {active:false}`, nên có 2 con đường server-side dẫn tới cùng một hiệu ứng.
- Lỗi không phải `AuthError` (vd. Prisma ném lỗi constraint hoặc mất kết nối DB) bị 3 trong 4 handler nuốt và trả về `401 "Unauthorized"` — sai lệch status code, có thể gây khó debug (`src/app/api/users/route.ts:91-95`, `src/app/api/users/[id]/route.ts:86-90,121-125`).
- `GET /api/users` không phân trang/filter/search — luôn trả toàn bộ bảng `User` (`src/app/api/users/route.ts:26-38`); có thể là vấn đề hiệu năng/UX khi số user lớn.
- Không có audit log riêng cho hành động quản trị user (ai tạo/sửa/reset mật khẩu/soft-delete ai, lúc nào) trong phạm vi rà soát.

> TODO (cần Core/BA): xác nhận có cần bổ sung `GET /users/:id` và nút xoá (DELETE) trên UI hay đây là thiết kế có chủ đích (chỉ quản lý qua danh sách + PATCH).

## Changelog

> Sync Gate. Changelog mới nhất phải trỏ về `workdocs/<task>/` nếu doc cập nhật từ task/bug/feature cụ thể.

| Version | Date | Workdoc | Summary | Updated By |
|---|---|---|---|---|
| v1.0.0 | 2026-08-03 | — | Tạo tài liệu feature ban đầu (kb-synthesize, onboarding) | kb-generate |
| v1.0.1 | 2026-08-03 | — | Sửa citation `_meta/manifest.yml` lệch dòng (manifest bị sửa sau khi doc này được sinh, thêm entry mới làm trôi số dòng) | kb-generate |

<!-- END: feature-admin-users -->
