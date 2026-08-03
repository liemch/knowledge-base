# Authentication & Session

> Source Commit: `liemch/contentwrite@e486c531e0ef1ade0091891ada594920de23fd1e`
> Scan Coverage: `src/app/api/auth/login/route.ts, src/app/api/auth/logout/route.ts, src/app/api/auth/me/route.ts, src/lib/auth.ts, src/lib/auth-cookie.ts, src/middleware.ts, src/lib/access.ts (getQuotaInfo), prisma/schema.prisma (model User, enum UserRole), package.json (jose, bcryptjs)`
> Evidence: `file inspection (Read/Grep) tại commit e486c531e0ef1ade0091891ada594920de23fd1e`
> Last Audited: 2026-08-03

<!-- BEGIN: feature-auth-session -->

## Business Intent

Cho phép user (do admin cấp tài khoản) đăng nhập bằng email/mật khẩu, giữ phiên đăng nhập qua cookie JWT, tự kiểm tra danh tính hiện tại, và đăng xuất. Đây là nền tảng danh tính (`identity`) mà mọi bounded context khác (editorial-content, distribution...) dựa vào để biết "ai đang gọi API" và áp role (`ADMIN`/`EDITOR`) cho các quyết định phân quyền của chính feature đó (ví dụ `content.articles-crud` dùng `requireUser`/`role` để giới hạn quyền sở hữu bài viết). Bản thân 3 endpoint trong tài liệu này **không** có role gate — chúng chính là cơ chế tự-phục-vụ (self-service) để thiết lập/kiểm tra/hủy phiên.

`auth.session` (manifest `_meta/manifest.yml:132-145`) — bounded context `identity`, owned bởi service `web`.

Ngoài ra `POST /auth/login` còn kiêm nhiệm việc seed tài khoản admin đầu tiên của hệ thống (`ensureBootstrapAdmin`, `src/lib/auth.ts:139-185`) — chạy lại ở mỗi lần gọi login, không chỉ lúc khởi tạo app.

> TODO (cần Core/BA): xác nhận rationale tại sao bootstrap-admin lại chạy trên mọi request login (thay vì một script seed riêng biệt, vd. `scripts/seed-admin.mjs` đã có sẵn trong `package.json:15`) — code chỉ thể hiện cơ chế, không nêu lý do thiết kế.

## Actors / Roles

| Actor / Role | Quyền / Trách nhiệm |
|---|---|
| Guest / chưa đăng nhập | Gọi được `POST /auth/login` (public path, không bị middleware chặn — `src/middleware.ts:6-7`). Mọi endpoint/trang khác bị middleware chặn (`src/middleware.ts:42-48`). |
| User đã đăng nhập (`ADMIN` hoặc `EDITOR`, không phân biệt role trong 3 endpoint này) | Gọi `GET /auth/me` (xem thông tin phiên + quota) và `POST /auth/logout` (hủy phiên) — không có kiểm tra role bổ sung, chỉ cần cookie session hợp lệ (`src/app/api/auth/me/route.ts:7`, `src/lib/auth.ts:96-113`). |
| Edge Middleware (`src/middleware.ts:18-56`) | Không phải "user" nhưng là actor hệ thống: chặn mọi path (trừ whitelist) nếu thiếu cookie hoặc JWT không hợp lệ, redirect `/login` (trang) hoặc trả `401` JSON (API) — độc lập, chạy **trước** các route handler. |
| Hệ thống bootstrap (`ensureBootstrapAdmin`, chạy bên trong `POST /auth/login`) | Tự tạo user `ADMIN` đầu tiên từ env (`ADMIN_EMAIL`/`ADMIN_PASSWORD`) khi DB chưa có user nào (`src/lib/auth.ts:139-168`). |

Không có hệ thống permission-key hình thức (không có concept "permission attribute") trong codebase này — 3 endpoint của `auth.session` không gate theo `role`; `role` (`ADMIN`/`EDITOR`) chỉ được **thiết lập** ở đây (JWT payload, DB) rồi các feature khác tự áp dụng (`requireAdmin`, `src/lib/auth.ts:115-121`).

## Main Flow

```mermaid
sequenceDiagram
    participant U as Browser (user)
    participant MW as Edge Middleware
    participant API as /api/auth/*
    participant DB as Postgres (User)

    U->>API: POST /auth/login {email, password}
    API->>API: ensureBootstrapAdmin() (seed admin nếu DB rỗng)
    API->>DB: findUnique({email})
    DB-->>API: user | null
    API->>API: verifyPasswordHash (bcrypt compare)
    alt email/password sai hoặc user.active=false
        API-->>U: 401 "Email hoặc mật khẩu không đúng"
    else hợp lệ
        API->>API: createSession -> SignJWT{sub,email,role,name} HS256, exp 7d
        API-->>U: Set-Cookie cth_session (httpOnly, sameSite=lax, 7 ngày) + 200 {user}
    end

    U->>MW: GET trang bất kỳ (kèm cookie cth_session)
    MW->>MW: jwtVerify(token, secret)
    alt cookie thiếu hoặc token không hợp lệ
        MW-->>U: redirect /login?next=... (hoặc 401 JSON nếu path /api/*)
    else hợp lệ
        MW-->>U: next() — cho qua route handler / render trang
    end

    U->>API: GET /auth/me (kèm cookie)
    API->>API: requireUser() -> getSession() -> jwtVerify
    API->>DB: findUnique({id: session.userId})
    DB-->>API: user | null
    alt user không tồn tại hoặc active=false
        API-->>U: 401 "Tài khoản không còn hiệu lực"
    else hợp lệ
        API-->>U: 200 {user, quota}
    end

    U->>API: POST /auth/logout
    API->>API: destroySession() -> xóa cookie cth_session
    API-->>U: 200 {ok:true}
```

## APIs / Events / Jobs

| Type | Method / Event / Job | Path / Topic | Mục đích | Payload / Notes |
|---|---|---|---|---|
| API | `POST` | `/api/auth/login` | Đăng nhập bằng email/password, thiết lập session cookie | Body: `{ email, password }` → `200 { ok:true, user:{id,email,role,name,dailyArticleLimit} }` hoặc `401`/`400` (`src/app/api/auth/login/route.ts:9-52`). Public path — không bị middleware chặn (`src/middleware.ts:7`). |
| API | `POST` | `/api/auth/logout` | Hủy session hiện tại (xóa cookie) | Không cần body → `200 { ok:true }` luôn thành công kể cả khi không có session (`src/app/api/auth/logout/route.ts:4-7`). |
| API | `GET` | `/api/auth/me` | Lấy thông tin user hiện tại + quota tạo bài | Không cần body → `200 { user:{id,email,role,name}, quota:{limit,used,remaining} }` hoặc `401` (`src/app/api/auth/me/route.ts:5-26`, quota qua `src/lib/access.ts:62-67`). |

Không có event/Kafka/cron nào phát ra từ 3 endpoint này. Edge middleware (`src/middleware.ts`) không phải job/cron mà là request-time gate chạy trên mọi request (trừ whitelist `PUBLIC_PATHS`, `src/middleware.ts:5-10` và matcher `src/middleware.ts:58-60`).

## Data Schema

| Entity / Table | Trường khóa / quan trọng | Quan hệ / Notes |
|---|---|---|
| `User` | `id` (cuid), `email` (unique), `passwordHash` (bcrypt hash, không phải plaintext), `role` (`UserRole`: `ADMIN`/`EDITOR`, default `EDITOR`), `active` (default `true`), `dailyArticleLimit` (default `3`) (`prisma/schema.prisma:31-45`) | 1-n với `Article` (`createdBy`), 1-n với `AutoWriteConfig` (`ownedAutoWrite`) — cả hai ngoài phạm vi feature này. |

Không có bảng "Session" riêng — phiên đăng nhập là **stateless JWT** trong cookie, không lưu trong DB (`src/lib/auth.ts:36-61`). Việc "đăng xuất" chỉ xóa cookie phía client, không có cơ chế thu hồi (revoke) token phía server trước khi hết hạn (xem Known Limitations).

## Dependencies

| Dependency | Loại | Mục đích | Tác động khi lỗi |
|---|---|---|---|
| `jose` (`^6.2.5`, `package.json:24`) | 3rd-party (JWT) | `SignJWT`/`jwtVerify` — ký và xác minh session token HS256 (`src/lib/auth.ts:1-2,42-51,74`) | Token không verify được → coi như chưa đăng nhập (`getSession` trả `null`, `src/lib/auth.ts:86-88`), không throw ra ngoài. |
| `bcryptjs` (`^3.0.3`, `package.json:22`) | 3rd-party (hash) | `hash`/`compare` mật khẩu, `BCRYPT_ROUNDS=10` (`src/lib/auth.ts:1,8,25-34`) | So sánh sai/lỗi → coi như sai mật khẩu (`401`), không lộ chi tiết. |
| PostgreSQL qua Prisma (`src/lib/db.ts`) | DB | Lưu `User` (email, passwordHash, role, active, dailyArticleLimit) | Query lỗi (vd. mất kết nối) → exception không catch trong login/me route → lỗi 500 không xử lý riêng. |
| `process.env.SESSION_SECRET` (fallback `ADMIN_PASSWORD`) | Config/Secret | Khóa ký/xác minh JWT (`src/lib/auth.ts:17-23`) | Thiếu cả hai biến → `getSecret()` throw `Error` — không có try/catch bao ngoài `createSession`/`getSession`, request sẽ lỗi 500 (login) hoặc bị coi là unauthenticated ở middleware (`src/middleware.ts:12-16,30` — ở đây chỉ `return null`, không throw). |
| `process.env.ADMIN_EMAIL` / `process.env.ADMIN_PASSWORD` | Config/Secret | Seed tài khoản admin đầu tiên (`src/lib/auth.ts:139-185`) | Thiếu `ADMIN_PASSWORD` → login trả `500` với message lỗi (`src/app/api/auth/login/route.ts:12-15`, `src/lib/auth.ts:141-144`). |
| `src/middleware.ts` (Next.js Edge Middleware) | Module nội bộ | Gate mọi route (trừ `PUBLIC_PATHS`) bằng cách tự `jwtVerify` lại — **logic `getSecret()` bị lặp lại độc lập** với `src/lib/auth.ts:17-23` (`src/middleware.ts:12-16`) | Secret không khớp/đổi ở 1 nơi mà quên nơi kia → hành vi auth giữa middleware và route handler có thể lệch nhau. |
| `src/lib/access.ts:62-67` (`getQuotaInfo`) | Module nội bộ (feature khác) | `GET /auth/me` gọi để trả kèm `quota` trong response | Lỗi (vd. user bị xóa giữa chừng) → exception, không có catch riêng trong nhánh này ngoài catch chung của route (`src/app/api/auth/me/route.ts:18-25`). |

## Business Rules

- Email được chuẩn hóa (`trim().toLowerCase()`) trước khi tra cứu, cả ở login lẫn ở bootstrap-admin (`src/app/api/auth/login/route.ts:18`, `src/lib/auth.ts:140`).
- Thông báo lỗi đăng nhập dùng chung một message `"Email hoặc mật khẩu không đúng"` cho cả 2 trường hợp "không tìm thấy user" và "sai mật khẩu" (kể cả user tồn tại nhưng `active=false`) — tránh lộ thông tin user tồn tại hay không (`src/app/api/auth/login/route.ts:26-33`).
- JWT payload gồm `sub` (userId), `email`, `role`, `name`; thuật toán `HS256`; hạn `7d`; ký bằng `SESSION_SECRET` hoặc fallback `ADMIN_PASSWORD` nếu thiếu `SESSION_SECRET` (`src/lib/auth.ts:17-23,42-51`).
- Cookie `cth_session`: `httpOnly=true`, `secure` chỉ bật khi `NODE_ENV==="production"`, `sameSite="lax"`, `path="/"`, `maxAge=604800` giây (7 ngày) (`src/lib/auth.ts:54-60`, tên cookie tại `src/lib/auth-cookie.ts:2`).
- `requireUser()` (dùng bởi `GET /auth/me` và mọi route API khác trong hệ thống) **luôn re-query DB** theo `session.userId` sau khi giải mã JWT — trả `role`/`email`/`name` mới nhất từ DB, không tin tuyệt đối vào payload đã ký trước đó; nếu user đã bị xóa hoặc `active=false` thì reject dù JWT còn hạn (`src/lib/auth.ts:96-113`).
- `requireAdmin()` = `requireUser()` + kiểm tra `role === ADMIN`, nếu không thì `403` — không được 3 endpoint của `auth.session` sử dụng (chỉ dùng bởi feature khác, vd. `content.auto-write`) (`src/lib/auth.ts:115-121`).
- `ensureBootstrapAdmin()` chạy ở **mọi** lần gọi `POST /auth/login`: chỉ tạo user `ADMIN` mới nếu tổng số user trong DB bằng 0; nếu email cấu hình (`ADMIN_EMAIL`) khác `admin@local` và tồn tại user legacy `admin@local`, sẽ đổi email/password/role/active của user đó thay vì tạo user mới (migration path) (`src/lib/auth.ts:139-185`).
- Edge middleware bảo vệ mọi path trừ whitelist `PUBLIC_PATHS` (`/login`, `/api/auth/login`, `/api/health/integrations`, `/api/cron/auto-write`) và các path tĩnh `_next`/`favicon`; nếu đã authenticated mà truy cập `/login` thì tự redirect sang `/dashboard` (`src/middleware.ts:5-10,21-27,51-53`).
- `middleware.ts` chỉ xác minh JWT hợp lệ (chữ ký + hạn) — **không** re-query DB để kiểm tra `active`; việc kiểm tra `active` tại tầng DB chỉ xảy ra khi route handler gọi `requireUser()` (`src/middleware.ts:33-39` so với `src/lib/auth.ts:102-105`).

Chưa có REQ/BR liên kết chính thức (dự án mới onboard) — `09-requirements/` chưa có entry trỏ tới `auth.session`.

## Edge Cases & Error Handling

| Case | Hành vi mong đợi | Notes |
|---|---|---|
| Thiếu `email` hoặc `password` khi login | `400 { error: "Nhập email và mật khẩu" }` | `src/app/api/auth/login/route.ts:21-23` |
| Email không tồn tại, hoặc `user.active=false` | `401 { error: "Email hoặc mật khẩu không đúng" }` (message giống hệt trường hợp sai password) | `src/app/api/auth/login/route.ts:26-28` |
| Sai mật khẩu | `401 { error: "Email hoặc mật khẩu không đúng" }` | `src/app/api/auth/login/route.ts:30-33` |
| `ADMIN_PASSWORD` chưa cấu hình khi `ensureBootstrapAdmin()` chạy | `500` với message lỗi cụ thể | `src/app/api/auth/login/route.ts:10-15`, `src/lib/auth.ts:141-144` |
| Cả `SESSION_SECRET` và `ADMIN_PASSWORD` đều thiếu | `getSecret()` throw `Error` — không được catch riêng trong `createSession`/`getSession` gọi từ route → lỗi runtime không xử lý (khác message chuẩn hóa của các case khác) | `src/lib/auth.ts:17-23` |
| Gọi `/auth/me` hoặc `/auth/logout` không có cookie session | `/auth/me` → `401 { error: "Unauthorized" }`; `/auth/logout` → vẫn `200 { ok:true }` (xóa cookie không tồn tại là no-op) | `src/lib/auth.ts:70-71,98-100`, `src/app/api/auth/logout/route.ts:5-6` |
| Cookie có token nhưng JWT hết hạn hoặc chữ ký sai | `getSession()` bắt exception từ `jwtVerify`, trả `null` → cùng path `401 Unauthorized` như thiếu cookie | `src/lib/auth.ts:73-88` |
| JWT còn hạn nhưng user đã bị xóa hoặc `active=false` sau khi token phát hành | Tại route dùng `requireUser()` (vd. `/auth/me`): `401 { error: "Tài khoản không còn hiệu lực" }` — message khác với "Unauthorized" | `src/lib/auth.ts:102-105` |
| JWT còn hạn, user đã bị deactivate, nhưng trang chỉ gọi `getSession()`/`verifySession()` (không phải `requireUser()`) | Trang vẫn render bình thường (không re-check DB `active`) — chỉ API dùng `requireUser()` mới chặn | `src/app/dashboard/page.tsx:21-22` gọi `getSession` (`src/lib/auth.ts:68-89`) không re-check DB, khác với `requireUser` (`src/lib/auth.ts:96-113`) |
| Request tới path bị middleware chặn | Path bắt đầu `/api/` → `401` JSON; path trang → redirect `/login?next=<path>` | `src/middleware.ts:42-48` |
| Đã đăng nhập nhưng cố truy cập `/login` | Redirect sang `/dashboard` | `src/middleware.ts:51-53` |

## Code Map

| Area | Path / Symbol | Trách nhiệm |
|---|---|---|
| Controller / API | `src/app/api/auth/login/route.ts:9` (`POST`) | Xác thực credential, tạo session |
| Controller / API | `src/app/api/auth/logout/route.ts:4` (`POST`) | Hủy session |
| Controller / API | `src/app/api/auth/me/route.ts:5` (`GET`) | Trả thông tin user hiện tại + quota |
| Session / JWT | `src/lib/auth.ts:36` (`createSession`), `:63` (`destroySession`), `:68` (`getSession`), `:96` (`requireUser`), `:115` (`requireAdmin`), `:131` (`authErrorResponse`) | Toàn bộ logic session/JWT + chuẩn hóa lỗi auth |
| Password hashing | `src/lib/auth.ts:25` (`hashPassword`), `:29` (`verifyPasswordHash`) | Wrapper `bcryptjs` |
| Bootstrap admin | `src/lib/auth.ts:139` (`ensureBootstrapAdmin`) | Seed/migrate tài khoản admin đầu tiên |
| Cookie constant (edge-safe) | `src/lib/auth-cookie.ts:2` (`COOKIE_NAME = "cth_session"`) | Không import Prisma/bcrypt để dùng được ở Edge runtime |
| Edge middleware | `src/middleware.ts:18` (`middleware`), `:58` (`config.matcher`) | Gate toàn site trước khi vào route handler/trang |
| Quota (dependency) | `src/lib/access.ts:62` (`getQuotaInfo`) | `/auth/me` gọi để trả `quota` |
| Data / Entity | `prisma/schema.prisma:31` (`User`), `:26` (`UserRole`) | Schema DB |
| Frontend consumer | `src/app/login/login-form.tsx:22` (fetch `POST /api/auth/login`), `src/app/page.tsx:5` (`verifySession`), `src/app/dashboard/page.tsx:21` (`getSession`) | UI gọi/consume session |
| Service doc | `services/web.md` | Tổng quan service `web` (owner của bounded context `identity`) |

## Test / Verification

> TODO (cần Core/DEV): không tìm thấy test framework hay file test (`*.test.ts`/`*.spec.ts`) nào trong repo tại thời điểm rà soát — chưa có automated test cho luồng auth; cần xác nhận có test suite ở nơi khác (CI riêng?) hay đây là gap thật.

- Gọi `POST /api/auth/login` với email/password đúng của user `active=true` → kết quả: `200`, response có `user.role` đúng, và request kế tiếp kèm cookie `cth_session` truy cập được `/dashboard` (không bị middleware redirect) (`src/middleware.ts:33-39`).
- Gọi `POST /api/auth/login` với email đúng nhưng password sai, và với email không tồn tại → kết quả: cả hai đều trả `401` với message giống hệt nhau (`src/app/api/auth/login/route.ts:26-33`).
- Gọi `GET /api/auth/me` không kèm cookie → kết quả: `401 { error: "Unauthorized" }` (`src/lib/auth.ts:98-100`).
- Gọi `POST /api/auth/logout` rồi gọi lại `GET /api/auth/me` bằng cookie cũ → kết quả: cookie đã bị xóa phía client nên request sau không còn gửi cookie hợp lệ → `401` (`src/app/api/auth/logout/route.ts:5-6`).
- Deactivate một user (`active=false`) đang có JWT còn hạn, rồi gọi `GET /api/auth/me` → kết quả: `401 { error: "Tài khoản không còn hiệu lực" }` do `requireUser()` re-check DB (`src/lib/auth.ts:102-105`).

## Known Limitations

- Không có bảng "Session" trong DB — token là stateless JWT hạn 7 ngày; **không có cơ chế revoke phía server** trước khi hết hạn (đổi mật khẩu hay deactivate user không tự động vô hiệu hóa JWT đã phát hành cho các route chỉ gọi `getSession()`/`verifySession()` thay vì `requireUser()`) (`src/lib/auth.ts:68-94`).
- `src/middleware.ts:12-16` tự định nghĩa lại `getSecret()` giống hệt logic ở `src/lib/auth.ts:17-23` thay vì import dùng chung — rủi ro lệch hành vi nếu một trong hai nơi bị sửa mà quên sửa nơi còn lại.
- JWT signing secret fallback về `ADMIN_PASSWORD` nếu thiếu `SESSION_SECRET` (`src/lib/auth.ts:17-23`, `src/middleware.ts:12-16`) — dùng chung một secret cho 2 mục đích khác nhau (mật khẩu bootstrap-admin và khóa ký session) là thực hành không lý tưởng về bảo mật.
- `ensureBootstrapAdmin()` chạy lại trên **mọi** request `POST /auth/login` (không chỉ lần đầu) — tốn 1-2 query DB thừa (`findUnique` + `count`) cho mọi lần đăng nhập kể cả khi hệ thống đã có admin từ lâu (`src/lib/auth.ts:139-150`).
- Message lỗi login gộp chung "sai mật khẩu" và "tài khoản bị vô hiệu hóa" (cùng `401` cùng message) — tuy tốt cho bảo mật (chống dò user) nhưng khiến admin khó debug hộ user khi hỗ trợ qua thông báo lỗi phía client.
- Không tìm thấy rate-limiting/lockout cho `POST /auth/login` trong phạm vi rà soát (`src/app/api/auth/login/route.ts:9-52`) — có khả năng bị brute-force password nếu không có biện pháp chặn ở tầng khác (WAF/reverse proxy) mà code không thể xác nhận từ đây.
- Không có automated test cho luồng auth (xem mục Test / Verification).

## Changelog

> Sync Gate. Changelog mới nhất phải trỏ về `workdocs/<task>/` nếu doc cập nhật từ task/bug/feature cụ thể.

| Version | Date | Workdoc | Summary | Updated By |
|---|---|---|---|---|
| v1.0.0 | 2026-08-03 | — | Tạo tài liệu feature ban đầu (kb-synthesize, onboarding) | kb-generate |
| v1.0.1 | 2026-08-03 | — | Sửa citation `_meta/manifest.yml` lệch dòng (manifest bị sửa sau khi doc này được sinh, thêm entry mới làm trôi số dòng) | kb-generate |

<!-- END: feature-auth-session -->
