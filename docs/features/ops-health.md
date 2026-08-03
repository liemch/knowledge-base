# Operational Health Checks

> Source Commit: `liemch/contentwrite@e486c531e0ef1ade0091891ada594920de23fd1e`
> Scan Coverage: `src/app/api/health/integrations/route.ts, src/app/api/health/tavily/route.ts, src/lib/search.ts, src/lib/nvidia.ts, src/lib/http-client.ts, src/lib/auth.ts (verifySession/getSession), src/middleware.ts, src/app/settings/page.tsx, src/lib/tfes/workflow.ts, src/lib/auto-write/suggest-seeds.ts, _meta/manifest.yml (ops.health)`
> Evidence: `file inspection (Read/Grep) tại commit e486c531e0ef1ade0091891ada594920de23fd1e`
> Last Audited: 2026-08-03

<!-- BEGIN: feature-ops-health -->

## Business Intent

Cung cấp 2 endpoint health-check để xác nhận các tích hợp AI bên ngoài (Tavily search, NVIDIA NIM) còn "sống" — dùng cho dashboard vận hành/monitoring và cho trang Settings tự kiểm tra trước khi vận hành pipeline biên tập (`_meta/manifest.yml:230-242`). Đây không phải health-check hạ tầng chung (không kiểm tra DB, không kiểm tra session secret) — phạm vi chỉ giới hạn ở 2 dependency bên thứ ba mà luồng biên tập AI (AI-TFES, auto-write) phụ thuộc trực tiếp để tạo nội dung.

`ops.health` (manifest `_meta/manifest.yml:230-242`) — bounded context `operations`, owned bởi service `web`, `permissions: []` (không có permission-key hình thức nào gắn với feature này).

## Actors / Roles

| Actor / Role | Quyền / Trách nhiệm |
|---|---|
| Bất kỳ ai (kể cả chưa đăng nhập) | Gọi được `GET /api/health/integrations` — path này nằm trong `PUBLIC_PATHS`, middleware bỏ qua hoàn toàn kiểm tra auth (`src/middleware.ts:8`); route handler cũng không tự gọi `verifySession`/`requireUser` (`src/app/api/health/integrations/route.ts:6-19`). |
| User đã đăng nhập (`ADMIN` hoặc `EDITOR`, không phân biệt role) | Gọi được `GET /api/health/tavily` — bị chặn 2 lớp nếu chưa đăng nhập: Edge middleware (không nằm trong `PUBLIC_PATHS` nên yêu cầu cookie JWT hợp lệ, `src/middleware.ts:5-10,29-45`) và bên trong route handler còn gọi lại `verifySession()` (`src/app/api/health/tavily/route.ts:11-13`). `getSession()` chỉ trả session cho role `ADMIN`/`EDITOR` (`src/lib/auth.ts:74`) nên về bản chất là "user hợp lệ nào cũng gọi được", không riêng ADMIN. |
| Trang Settings (`src/app/settings/page.tsx`) | Consumer UI — tự redirect non-ADMIN sang `/dashboard` ở tầng client (`src/app/settings/page.tsx:60-63`) trước khi gọi `/api/health/tavily`, nhưng đây là gate của trang UI, **không phải** gate của chính API (API vẫn nhận request trực tiếp từ EDITOR nếu gọi thẳng). |
| Edge Middleware (`src/middleware.ts:18-56`) | Actor hệ thống — quyết định path nào public trước khi route handler chạy. |

Không có hệ thống permission-key hình thức nào trong codebase (đúng như manifest đã ghi `permissions: []`) — không bịa thêm.

## Main Flow

```mermaid
flowchart TD
    A0["GET /health/integrations"] --> A1["Middleware: public path, bỏ qua auth (middleware.ts:8)"]
    A1 --> A2["pingTavily() rồi pingNvidia() - tuần tự, không song song (route.ts:7-8)"]
    A2 --> A3{"tavily.ok VÀ nvidia.ok?"}
    A3 -- Có --> A4["200 { ok:true, checks }"]
    A3 -- Không --> A5["503 { ok:false, checks }"]

    B0["GET /health/tavily[?nvidia=1]"] --> B1{"Middleware: cookie JWT hợp lệ? (middleware.ts:29-45)"}
    B1 -- Không --> B2["401 Unauthorized (middleware)"]
    B1 -- Có --> B3{"verifySession() trong route handler? (tavily/route.ts:11)"}
    B3 -- Không --> B4["401 { error: Unauthorized } (route)"]
    B3 -- Có --> B5["pingTavily() - luôn chạy"]
    B5 --> B6{"?nvidia=1 ?"}
    B6 -- Không --> B7["ok = tavily.ok"]
    B6 -- Có --> B8["pingNvidia() thêm - ok = tavily.ok VÀ nvidia.ok"]
    B7 --> B9{"ok?"}
    B8 --> B9
    B9 -- Có --> B10["200 { ok, tavily, nvidia? }"]
    B9 -- Không --> B11["503 { ok:false, ... }"]
```

## APIs / Events / Jobs

| Type | Method / Event / Job | Path / Topic | Mục đích | Payload / Notes |
|---|---|---|---|---|
| API | `GET` | `/api/health/integrations` | Health check tổng quan cả Tavily lẫn NVIDIA, dùng cho dashboard vận hành/monitoring | Không cần query/body. Response: `200 { ok, checks:{ tavily:{ok,detail,ms}, nvidia:{ok,detail,ms} } }` hoặc `503` cùng shape khi 1 trong 2 fail (`route.ts:6-19`). Public — không cần auth (`middleware.ts:8`). `maxDuration=60`s (`route.ts:21`). |
| API | `GET` | `/api/health/tavily` | Health check nhanh, mặc định chỉ Tavily; `?nvidia=1` để test thêm NVIDIA (chậm hơn) | Query: `nvidia=1` optional. Response: `200 { ok, tavily:{ok,detail,ms}, nvidia?:{ok,detail,ms} }` hoặc `503`/`401` (`route.ts:10-37`). Yêu cầu session hợp lệ. `maxDuration=60`s (`route.ts:39`). |

Không có event/Kafka/cron nào phát ra từ 2 endpoint này.

## Data Schema

**Không có** — cả 2 endpoint không đọc/ghi bất kỳ bảng DB nào (không dùng Prisma). Toàn bộ dữ liệu trả về được tính tại chỗ (in-memory) từ kết quả gọi API bên thứ ba (`route.ts:6-19`, `route.ts:10-37`).

## Dependencies

| Dependency | Loại | Mục đích | Tác động khi lỗi |
|---|---|---|---|
| Tavily Search API (`https://api.tavily.com/search`) | 3rd-party | `pingTavily()` gọi **thật** — thực hiện 1 query search cơ bản (`"OpenAI API documentation"`, `depth:"basic"`, `maxResults:3`) để xác nhận `TAVILY_API_KEY` còn sống và trả kết quả, không phải chỉ kiểm tra biến môi trường có tồn tại hay không (`src/lib/search.ts:68-83`, `src/lib/search.ts:9-51`). | Lỗi HTTP hoặc timeout (45s, `search.ts:36`) → exception được `pingTavily` bắt, trả `{ok:false, error, ms}` — cả 2 endpoint trả `503` (không throw ra ngoài). |
| NVIDIA NIM API (`integrate.api.nvidia.com`, override qua `NVIDIA_BASE_URL`) | 3rd-party | `pingNvidia()` gọi **thật** `GET /models` (timeout 12s) để xác nhận `NVIDIA_API_KEY` sống, đồng thời kiểm tra model cấu hình (`NVIDIA_MODEL`, mặc định `openai/gpt-oss-120b`) có nằm trong catalog trả về hay không (`src/lib/nvidia.ts:13-19,313-364`). | Thiếu key → short-circuit `{ok:false, detail:"NVIDIA_API_KEY chưa set", ms:0}`, không gọi network (`nvidia.ts:314-317`). Lỗi HTTP/timeout/model không có trong catalog → `{ok:false, detail, ms}` — kéo `allOk=false` → `503`. |
| `process.env.TAVILY_API_KEY` | Config/Secret | Bắt buộc để `webSearch()` gọi Tavily | Thiếu → `webSearch` throw ngay `"TAVILY_API_KEY chưa được cấu hình..."` (`search.ts:13-18`), `pingTavily` bắt được, không crash route. |
| `process.env.NVIDIA_API_KEY` / `NVIDIA_BASE_URL` / `NVIDIA_MODEL` | Config/Secret | Xác thực + chọn model cho `pingNvidia()` | Thiếu `NVIDIA_API_KEY` → fail nhanh, không gọi network (`nvidia.ts:314-317`). |
| `src/lib/http-client.ts` (`postJson`, `redactSecrets`) | Module nội bộ | HTTP client dùng chung cho `webSearch()` (fetch ở production, `curl` ở `NODE_ENV=development`); mọi message lỗi đi qua `redactSecrets()` trước khi throw để không lộ `Bearer`/`nvapi-`/`tvly-`/`api_key` ra response | Lỗi network → message đã redact secret vẫn được đưa vào `detail`/`error` trả cho client gọi health-check (`http-client.ts:22-28,87-111`). |
| `src/lib/auth.ts` (`verifySession`, `getSession`) | Module nội bộ | Gate cho `/health/tavily` (route handler tự gọi thêm, độc lập với middleware) | `getSession()` throw hoặc trả `null` (token hỏng/hết hạn, hoặc role không phải `ADMIN`/`EDITOR`) → `verifySession()` trả `false` → route trả `401` (`auth.ts:68-94`). |
| `src/middleware.ts` (Edge Middleware, `PUBLIC_PATHS`) | Module nội bộ | Whitelist `/health/integrations`; mọi path khác (gồm `/health/tavily`) yêu cầu cookie JWT hợp lệ trước khi vào route handler | Thiếu/JWT sai ở path `/api/*` không whitelist → middleware tự trả `401` JSON, route handler `/health/tavily` không chạy tới (`middleware.ts:5-10,42-45`). |
| Vercel serverless function timeout | Platform | Cả 2 route khai báo `export const maxDuration = 60` | Nếu tổng thời gian ping (Tavily + NVIDIA, chạy tuần tự) vượt 60s, Vercel có thể tự cắt request trước khi route kịp trả response (`route.ts:21`, `route.ts:39`). |

## Business Rules

- `GET /health/integrations` luôn ping cả Tavily và NVIDIA, **tuần tự** (`await pingTavily()` rồi mới `await pingNvidia()`, không phải song song) — comment trong code nêu rõ mục đích là "tách timing để biết Tavily vs NVIDIA chậm chỗ nào" (`route.ts:5-8`). `ok` tổng = `tavily.ok && nvidia.ok`; HTTP status = `200` nếu cả 2 `ok`, ngược lại `503` (`route.ts:17-18`).
- `GET /health/tavily` mặc định **chỉ** ping Tavily; chỉ ping thêm NVIDIA khi query `?nvidia=1` được truyền — `ok` ban đầu = `tavily.ok`, và AND thêm `nvidia.ok` nếu có ping NVIDIA (`route.ts:15-32`).
- `pingTavily()` là một lệnh gọi mạng thật tới Tavily (`webSearch("OpenAI API documentation", {depth:"basic", maxResults:3})`), không phải kiểm tra sự tồn tại của biến môi trường — số kết quả trả về (`count`) được đưa vào `detail` (`search.ts:68-75`).
- `pingNvidia()` không chỉ kiểm tra key hợp lệ (`GET /models` trả 200) mà còn xác nhận model đang cấu hình (`NVIDIA_MODEL`) thực sự có trong danh sách model catalog trả về — key sống nhưng model không tồn tại vẫn tính là `ok:false` (`nvidia.ts:335-343`).
- `/health/tavily` được gate 2 lớp độc lập: Edge middleware (kiểm tra JWT hợp lệ, không re-check `active` trong DB) và route handler (`verifySession()` gọi lại `getSession()` — cùng logic, không thêm kiểm tra DB `active` nào khác) (`middleware.ts:29-39`, `auth.ts:92-94`).
- `/health/integrations` không có bất kỳ gate nào — public theo thiết kế (whitelist trong `middleware.ts:8`), không phân biệt role vì không kiểm tra role.

Chưa có REQ/BR liên kết chính thức (dự án mới onboard) — `09-requirements/` chưa có entry trỏ tới `ops.health`.

## Edge Cases & Error Handling

| Case | Hành vi mong đợi | Notes |
|---|---|---|
| `TAVILY_API_KEY` chưa cấu hình | `pingTavily` bắt exception → `{ok:false, error:"TAVILY_API_KEY chưa được cấu hình..."}` → cả 2 endpoint trả `503` | `search.ts:13-18,76-82` |
| `NVIDIA_API_KEY` chưa cấu hình | `pingNvidia` short-circuit ngay, không gọi network → `{ok:false, detail:"NVIDIA_API_KEY chưa set", ms:0}` | `nvidia.ts:314-317` |
| Tavily API trả lỗi HTTP hoặc timeout (>45s) | `webSearch` throw → `pingTavily` bắt, `ok:false`, message đã qua `redactSecrets` (không lộ `api_key`) | `search.ts:39-41`; `http-client.ts:22-28,108-111` |
| NVIDIA `/models` timeout (>12s) hoặc network abort | `pingNvidia` bắt `AbortError`/`TimeoutError` → `detail:"Timeout /models 12s — không tới được NVIDIA API"` | `nvidia.ts:350-358` |
| NVIDIA key hợp lệ nhưng model cấu hình không có trong catalog | `ok:false`, `detail` nêu rõ `"Key OK nhưng model … không có trong catalog"` | `nvidia.ts:337-343` |
| Gọi `/health/tavily` không có cookie session | Middleware chặn trước → `401` JSON `{error:"Unauthorized"}`, route handler không chạy tới | `middleware.ts:42-45` |
| Gọi `/health/tavily` có cookie hợp lệ | Route vẫn tự gọi lại `verifySession()` (kiểm tra thứ 2, cùng logic) | `tavily/route.ts:11-13` |
| Gọi `/health/tavily?nvidia=1` khi NVIDIA đang chậm | Có thể cộng thêm tới ~12s (timeout NVIDIA) vào tổng thời gian phản hồi — vẫn trong giới hạn `maxDuration=60`s | `route.ts:39`, `nvidia.ts:323` |

## Code Map

| Area | Path / Symbol | Trách nhiệm |
|---|---|---|
| Controller / API | `src/app/api/health/integrations/route.ts:6` (`GET`) | Health check công khai, không auth, ping Tavily rồi NVIDIA (tuần tự) |
| Controller / API | `src/app/api/health/tavily/route.ts:10` (`GET`) | Health check yêu cầu session, mặc định chỉ Tavily, opt-in NVIDIA qua `?nvidia=1` |
| Service / Logic | `src/lib/search.ts:68` (`pingTavily`), `:9` (`webSearch`) | Gọi thật Tavily Search API, đo thời gian, bắt lỗi |
| Service / Logic | `src/lib/nvidia.ts:313` (`pingNvidia`) | Kiểm tra `NVIDIA_API_KEY` + gọi thật `GET /models`, xác nhận model trong catalog |
| Service / Logic | `src/lib/http-client.ts:87` (`postJson`), `:22` (`redactSecrets`) | HTTP client dùng chung (fetch prod / curl dev) cho `webSearch`; redact secret trong lỗi |
| Auth gate | `src/lib/auth.ts:92` (`verifySession`), `:68` (`getSession`) | Kiểm tra session hợp lệ cho `/health/tavily` |
| Edge middleware | `src/middleware.ts:5` (`PUBLIC_PATHS`), `:18` (`middleware`) | Whitelist `/health/integrations`; chặn `/health/tavily` nếu thiếu cookie hợp lệ |
| Frontend consumer | `src/app/settings/page.tsx:91` (`checkIntegrations`), `:99,140` (fetch `/api/health/tavily`) | Nút "Test tích hợp" trong trang Settings (trang chỉ cho `ADMIN` vào, kiểm tra client-side tại `page.tsx:60-63`) |
| Tavily dùng ở nơi khác (không phải chỉ health-check) | `src/lib/tfes/workflow.ts:480-503` (Phase 1 research của luồng AI-TFES), `src/lib/auto-write/suggest-seeds.ts:39-61` (gợi ý seed trend) | Xác nhận Tavily = web-search API dùng thật trong luồng biên tập/research, không chỉ tồn tại để phục vụ riêng health-check |
| Data / Entity | — | Không có (xem Data Schema) |
| Service doc | `services/web.md` | Tổng quan service `web` (owner của bounded context `operations`) |

## Test / Verification

> TODO (cần Core/DEV): không tìm thấy test framework hay file test (`*.test.ts`/`*.spec.ts`) nào trong toàn repo tại thời điểm rà soát — chưa có automated test cho 2 endpoint này; cần xác nhận có test suite ở nơi khác (CI riêng?) hay đây là gap thật.

- Gọi `GET /api/health/integrations` khi cả `TAVILY_API_KEY` và `NVIDIA_API_KEY` hợp lệ -> kết quả: `200 { ok:true, checks:{ tavily:{ok:true,...}, nvidia:{ok:true,...} } }` (`route.ts:17-18`).
- Gọi `GET /api/health/integrations` khi `TAVILY_API_KEY` sai/rỗng -> kết quả: `503 { ok:false, checks:{ tavily:{ok:false, detail:"TAVILY_API_KEY chưa được cấu hình..."} } }` (`search.ts:13-18`).
- Gọi `GET /api/health/tavily` không kèm cookie session -> kết quả: `401` (chặn ở middleware, `middleware.ts:42-45`).
- Gọi `GET /api/health/tavily` có cookie hợp lệ, không query -> kết quả: response chỉ có trường `tavily`, không có `nvidia` (`route.ts:18-27`).
- Gọi `GET /api/health/tavily?nvidia=1` có cookie hợp lệ -> kết quả: response có thêm trường `nvidia`, tổng thời gian phản hồi có thể tăng thêm tới ~12s (`route.ts:29-32`, `nvidia.ts:323`).

## Known Limitations

- `GET /health/integrations` là public, không auth — bất kỳ ai (kể cả chưa đăng nhập, không thuộc hệ thống) đều thấy được trạng thái sống/chết của 2 tích hợp AI cùng message lỗi chi tiết (dù đã redact secret) — nếu endpoint bị lộ ra ngoài phạm vi mong muốn, đây là một lượng thông tin trinh sát nhẹ về cấu hình hệ thống.
- Phạm vi tên gọi "integrations" chỉ giới hạn ở Tavily + NVIDIA — không kiểm tra các dependency vận hành khác (Postgres/Prisma, `SESSION_SECRET`, v.v.) dù tên endpoint có thể gợi ý một health-check toàn diện hơn.
- `GET /health/integrations` ping Tavily rồi mới ping NVIDIA **tuần tự** (không `Promise.all`) dù comment nói mục đích là "tách timing" — tổng thời gian phản hồi = `tavily.ms + nvidia.ms` cộng lại, chậm hơn nếu chạy song song, dù vẫn nằm trong `maxDuration=60`s ở điều kiện bình thường.
- Auth cho `/health/tavily` không phân biệt role (`ADMIN` lẫn `EDITOR` đều gọi thẳng API được nếu có session hợp lệ) dù UI Settings chỉ cho `ADMIN` vào trang — không có permission-key hình thức nào trong codebase để gate chặt hơn theo role cho riêng endpoint này.
- Không có automated test cho 2 endpoint này (xem mục Test / Verification).

## Changelog

> Sync Gate. Changelog mới nhất phải trỏ về `workdocs/<task>/` nếu doc cập nhật từ task/bug/feature cụ thể.

| Version | Date | Workdoc | Summary | Updated By |
|---|---|---|---|---|
| v1.0.0 | 2026-08-03 | — | Tạo tài liệu feature ban đầu (kb-synthesize, onboarding) | kb-generate |
| v1.0.1 | 2026-08-03 | — | Sửa 2 citation `_meta/manifest.yml` lệch dòng (manifest bị sửa sau khi doc này được sinh, thêm entry mới làm trôi số dòng) | kb-generate |

<!-- END: feature-ops-health -->
