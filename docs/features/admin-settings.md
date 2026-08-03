# Admin Settings (Auto-Write Config, TFES-Docs Override, Seed Suggestions)

> Source Commit: `liemch/contentwrite@e486c531e0ef1ade0091891ada594920de23fd1e`
> Scan Coverage: `src/app/api/settings/auto-write/route.ts, src/app/api/settings/tfes-docs/route.ts, src/app/api/settings/suggest-seeds/route.ts, src/lib/auto-write/runner.ts, src/lib/auto-write/suggest-seeds.ts, src/lib/auto-write/schedule.ts, src/lib/tfes/tfes-docs.ts, src/lib/tfes/domains.ts, src/lib/tfes/writing-prefs.ts, src/lib/tfes/pipeline-config.ts, src/lib/auth.ts, src/lib/nvidia.ts, src/lib/search.ts, scripts/sync-tfes.mjs, src/app/settings/page.tsx, src/components/tfes-docs-editor.tsx, prisma/schema.prisma (model AutoWriteConfig, model TfesDocument), vercel.json`
> Evidence: `file inspection (Read/Grep) tại commit e486c531e0ef1ade0091891ada594920de23fd1e`
> Last Audited: 2026-08-03

<!-- BEGIN: feature-admin-settings -->

## Business Intent

`admin.settings` (manifest `_meta/manifest.yml:210-229`) — bounded context `administration`, owned bởi service `web`. Đây là **một feature gộp 3 mảng cấu hình vận hành riêng biệt** thành một trang Settings duy nhất (`src/app/settings/page.tsx`), theo quyết định giữ nguyên 1 manifest feature thay vì tách 3 (xem Known Limitations):

1. **Auto-Write Config** — cấu hình bộ lịch tự động viết bài (`GET`/`PUT /settings/auto-write`): bật/tắt, lịch chạy (`daily`/`interval`), domain xoay vòng, seed topics theo domain, số bài chờ duyệt tối đa, số từ mặc định, format cần tránh, admin sở hữu bài auto-write. Đây là bảng điều khiển cho feature `content.auto-write` (`docs/features/content-auto-write.md`) — bản thân doc này không mô tả lại state machine chạy bài, chỉ mô tả nơi cấu hình nó.
2. **TFES-Docs Override** — cho phép ADMIN sửa trực tiếp một tập whitelist các file `.md` vận hành pipeline AI-TFES (prompt vận hành, domain profile, template bài viết) ngay trên UI, lưu override vào DB (`TfesDocument`) thay vì phải sửa file trên disk + deploy lại (`src/lib/tfes/tfes-docs.ts:8-23`).
3. **Seed Suggestions** — dùng Tavily web search (3 tháng gần nhất) + NVIDIA LLM để gợi ý 20–30 chủ đề đang trend cho một domain, giúp ADMIN nạp nhanh seed topics cho Auto-Write Config thay vì tự nghĩ thủ công (`src/lib/auto-write/suggest-seeds.ts:39-110`).

Giá trị nghiệp vụ chung: tập trung mọi đòn bẩy vận hành "nội dung được viết như thế nào, viết cái gì, và bằng prompt/template nào" vào một trang admin duy nhất, không cần chạm code/deploy để điều chỉnh hành vi pipeline.

Chưa có REQ/BR liên kết chính thức (dự án mới onboard) — `09-requirements/` chưa có entry trỏ tới `admin.settings`.

## Actors / Roles

| Actor / Role | Quyền / Trách nhiệm |
|---|---|
| `ADMIN` (`role=ADMIN`, `active=true`, qua `requireAdmin()`) | Duy nhất có quyền `PUT /settings/auto-write`, `GET`/`PUT /settings/tfes-docs`, `POST /settings/suggest-seeds` (`src/lib/auth.ts:115-121`) |
| User đã đăng nhập bất kỳ (`EDITOR` hoặc `ADMIN`, qua `requireUser()`) | Riêng `GET /settings/auto-write` **không** giới hạn admin — chủ ý cho Editor đọc defaults (target word count, avoid formats) khi tạo bài mới (comment "Editor cũng đọc defaults writing prefs khi tạo bài", `src/app/api/settings/auto-write/route.ts:12-13`) |
| Guest / session hết hạn / tài khoản `active=false` | `401 Unauthorized` qua `requireUser()` trước khi kiểm role (`src/lib/auth.ts:96-105`) |
| `src/app/settings/page.tsx` (UI, 881 dòng) | Consumer chính của cả 3 mảng — tự gate cả trang theo `role==="ADMIN"` phía client trước khi gọi bất kỳ API nào (`:60-63`), mount `TfesDocsEditor` và form Auto-Write + khối "✨ Trend" gọi suggest-seeds |
| `src/components/tfes-docs-editor.tsx` (UI, 275 dòng) | Consumer con của TFES-Docs Override — liệt kê, chọn, sửa, lưu/reset 1 file whitelist |
| System — `tickAutoWrite()` (`src/lib/auto-write/runner.ts:295-504`, thuộc feature `content.auto-write`) | Đọc `AutoWriteConfig` do mảng (1) ghi ra để quyết định có chạy bài mới hay không — nằm ngoài phạm vi doc này, chỉ liệt kê vì là consumer trực tiếp |

Không có hệ thống permission-key hình thức (không có concept "permission attribute") trong codebase này — phân quyền chỉ dựa trên `role` (`ADMIN`/`EDITOR`) qua `requireAdmin()`/`requireUser()`. Lưu ý lịch sử: khi mine feature này lần đầu, mô tả manifest lúc đó ghi chung chung "tất cả endpoint yêu cầu role admin", trong khi code thực tế cho `GET /settings/auto-write` dùng `requireUser()`, không phải `requireAdmin()` (`src/app/api/settings/auto-write/route.ts:13`) — drift này đã được sửa ngay trong cùng lần mine đó; mô tả manifest hiện tại (`_meta/manifest.yml:213-218`) đã phản ánh đúng ngoại lệ này.

## Main Flow

> Luồng chính minh hoạ: ADMIN mở trang Settings, sau đó rẽ vào 1 trong 3 mảng.

```mermaid
flowchart TD
    A[Mở trang /settings] --> B{requireUser OK + role client-side == ADMIN?}
    B -- Không --> E1[Redirect /login hoặc /dashboard]
    B -- Có --> C[GET /settings/auto-write để load config]
    C --> D{Người dùng chọn thao tác}
    D -- "Sửa cấu hình lịch/seed/word count" --> F1[PUT /settings/auto-write] --> G1{requireAdmin OK?}
    G1 -- Không --> H1[401/403]
    G1 -- Có --> I1[updateAutoWriteConfig: clamp field + tính lại nextRunAt] --> J1[200: config mới]
    D -- "Sửa file AI-TFES whitelist" --> F2[GET /settings/tfes-docs?path=...] --> G2{requireAdmin OK?}
    G2 -- Không --> H2[401/403]
    G2 -- Có --> I2[Đọc DB override hoặc disk] --> K2[PUT /settings/tfes-docs] --> L2[saveTfesDocument hoặc resetTfesDocument]
    D -- "Bấm nút Trend gợi ý seed" --> F3[POST /settings/suggest-seeds] --> G3{requireAdmin OK?}
    G3 -- Không --> H3[401/403]
    G3 -- Có --> I3[Tavily webSearch x3 query] --> J3{results.length >= 3?}
    J3 -- Không --> E3[400: không đủ nguồn trend]
    J3 -- Có --> K3[NVIDIA chatCompletion sinh 20-30 seed] --> L3{topics.length >= 8?}
    L3 -- Không --> E4[400: LLM trả quá ít seed]
    L3 -- Có --> M3[200: topics preview, chưa lưu] --> N3[Người dùng bấm Thêm/Thay thế rồi tự PUT auto-write để lưu]
```

## APIs / Events / Jobs

> Tiêu chí 5. Không có Kafka/event; có 1 cron job phụ thuộc gián tiếp vào output của mảng (1) (thuộc feature `content.auto-write`, liệt kê ở Dependencies).

### Auto-Write Config

| Type | Method | Path | Mục đích | Payload / Notes |
|---|---|---|---|---|
| API | `GET` | `/api/settings/auto-write` | Đọc cấu hình auto-write hiện tại (tạo record `"default"` nếu chưa có) | Role: `requireUser()` (bất kỳ user active nào) → `200 { config: AutoWriteSettings }` (`src/app/api/settings/auto-write/route.ts:10-21`; `src/lib/auto-write/runner.ts:50-65`) |
| API | `PUT` | `/api/settings/auto-write` | Cập nhật cấu hình (partial update) | Role: `requireAdmin()`. Body: `UpdateAutoWriteInput` (partial của `enabled, scheduleMode, intervalHours, preferredHour, timezone, domain, useSeedTopics, customTopics, seedTopicsEngineering, seedTopicsSoftSkills, maxPendingReview, defaultTargetWordCount, defaultAvoidFormats, ownerUserId`) → `200 { config }`; tự tính lại `nextRunAt` (`src/app/api/settings/auto-write/route.ts:23-34`; `src/lib/auto-write/runner.ts:91-161`) |

### TFES-Docs Override

| Type | Method | Path | Mục đích | Payload / Notes |
|---|---|---|---|---|
| API | `GET` | `/api/settings/tfes-docs` | Không kèm `?path=`: liệt kê toàn bộ whitelist + metadata override. Kèm `?path=`: đọc nội dung 1 file (ưu tiên DB override, fallback disk) | Role: `requireAdmin()` → `200 { documents: [...] }` hoặc `200 { document }`; path ngoài whitelist → `400` (`src/app/api/settings/tfes-docs/route.ts:10-26`; `src/lib/tfes/tfes-docs.ts:72-139`) |
| API | `PUT` | `/api/settings/tfes-docs` | Lưu override nội dung 1 file, hoặc `reset: true` để xoá override (quay về bản disk) | Role: `requireAdmin()`. Body: `{ path, content }` hoặc `{ path, reset: true }` → `200 { document }` hoặc `200 { document, reset: true }`; thiếu `path`/`content` → `400` (`src/app/api/settings/tfes-docs/route.ts:28-63`; `src/lib/tfes/tfes-docs.ts:141-187`) |

### Seed Suggestions

| Type | Method | Path | Mục đích | Payload / Notes |
|---|---|---|---|---|
| API | `POST` | `/api/settings/suggest-seeds` | Gợi ý 20–30 chủ đề trend (~3 tháng) cho 1 domain, KHÔNG tự lưu — chỉ trả preview | Role: `requireAdmin()`. Body: `{ domain?, existingSeeds? }` → `200 { domain, topics, count, searchHits, llmMs }`; `maxDuration = 120` (giây, Vercel function timeout) (`src/app/api/settings/suggest-seeds/route.ts:1-35`) |

Job phụ thuộc (ngoài phạm vi feature này — xem Dependencies): cron Vercel `0 2 * * *` UTC (`GET`/`POST /api/cron/auto-write`, `vercel.json:6-9`) đọc `AutoWriteConfig` do mảng (1) ghi ra để quyết định chạy bài mới; thuộc feature `content.auto-write`.

## Data Schema

| Entity / Table | Trường khóa / quan trọng | Quan hệ / Notes |
|---|---|---|
| `AutoWriteConfig` (singleton, `id = "default"`) | `enabled`, `scheduleMode` (`daily`\|`interval`), `intervalHours`, `preferredHour`, `timezone`, `domain` (`DomainMode`), `useSeedTopics`, `customTopics`, `seedTopicsEngineering`, `seedTopicsSoftSkills`, `maxPendingReview`, `defaultTargetWordCount`, `defaultAvoidFormats`, `ownerUserId`, `lastRunAt`/`nextRunAt`/`lastError`/`lastArticleId`/`lastDomain` (runtime status ghi bởi `content.auto-write`, không phải bởi feature này) (`prisma/schema.prisma:149-179`) | `ownerUserId` → `User` qua relation `"AutoWriteOwner"`, `onDelete: SetNull` (`prisma/schema.prisma:171`) |
| `TfesDocument` | `path` (unique, vd. `04-Domain-Profiles/engineering.md`), `content` (`@db.Text`), `updatedBy`, `createdAt`/`updatedAt` (`prisma/schema.prisma:182-190`) | Không FK — `path` chỉ hợp lệ nếu nằm trong whitelist runtime `TFES_EDITABLE_DOCS` (`src/lib/tfes/tfes-docs.ts:9-23`), không phải constraint DB |
| `User` (tham chiếu, sở hữu bởi `admin.users`) | `id`, `role` | Chỉ dùng qua `ownerUserId` (dropdown "chủ sở hữu auto-write" trong UI) và qua `requireAdmin()`/`requireUser()` cho auth — schema đầy đủ xem `docs/features/admin-users.md` |

## Dependencies

| Dependency | Loại | Mục đích | Tác động khi lỗi |
|---|---|---|---|
| PostgreSQL qua Prisma (`src/lib/db.ts`) | DB | Lưu `AutoWriteConfig`, `TfesDocument` | Bảng `TfesDocument` chưa migrate → `hydrateTfesOverrides()` nuốt lỗi khớp `/TfesDocument\|does not exist\|P2021/i`, giữ cache cũ/chỉ dùng disk (`src/lib/tfes/tfes-docs.ts:63-69`); lỗi DB khác không phải `AuthError` → rơi vào catch chung `400` |
| Tavily Search API (`TAVILY_API_KEY`) | 3rd-party | `webSearch()` lấy kết quả trend 3 tháng cho Seed Suggestions (`src/lib/search.ts:13-16`) | Thiếu key → mọi query trend throw ngay; ≥1 query lỗi được `.catch(() => [])` nuốt riêng lẻ (`src/lib/auto-write/suggest-seeds.ts:47-51`), nhưng nếu tổng kết quả `< 3` → `400` "Tavily không đủ nguồn trend" |
| NVIDIA Integrate API (`NVIDIA_API_KEY`, model mặc định `openai/gpt-oss-120b`) | 3rd-party (LLM) | `chatCompletion()` sinh danh sách seed topic từ kết quả search (`src/lib/nvidia.ts:14-27`; `src/lib/auto-write/suggest-seeds.ts:72-98`) | Thiếu key hoặc lỗi API → throw, propagate thành `400` qua catch của route |
| Filesystem `content/ai-tfes/` (đồng bộ bởi `scripts/sync-tfes.mjs` từ `../AI-TFES` ở build/dev time) | Nội bộ / build step | Nguồn "bản gốc trên disk" cho TFES-Docs Override — DB override chỉ ghi đè runtime, KHÔNG sửa file trên disk hay repo `AI-TFES` (`scripts/sync-tfes.mjs:1-17`; `src/lib/tfes/tfes-docs.ts:6,36-42`) | Nếu `../AI-TFES` không tồn tại lúc sync → script bỏ qua im lặng (`scripts/sync-tfes.mjs:9-12`); nếu file whitelist không tồn tại trên disk sau đó → `getTfesDocument` vẫn trả được nếu có override DB, ngược lại `"Không có nội dung (disk + DB đều trống)"` |
| `content.auto-write` (`src/lib/auto-write/runner.ts`, `docs/features/content-auto-write.md`) | Feature nội bộ (consumer) | Đọc toàn bộ field của `AutoWriteConfig` mỗi lần `tickAutoWrite()` chạy để quyết định domain/topic/lịch (`src/lib/auto-write/runner.ts:295-415`) | Cấu hình sai (vd. `maxPendingReview` quá thấp) không lỗi ngay ở feature này mà làm auto-write bị skip âm thầm ở feature kia |
| `src/lib/auth.ts` (`requireAdmin`, `requireUser`, `authErrorResponse`) | Nội bộ | Xác thực session + kiểm role cho cả 5 endpoint | Cookie/JWT hỏng → `401` trước khi chạm business logic của cả 3 mảng |
| `src/app/settings/page.tsx` + `src/components/tfes-docs-editor.tsx` | UI nội bộ | Giao diện admin duy nhất cho cả 3 mảng | Không ảnh hưởng API — chỉ mất kênh UI |

## Business Rules

**Auto-Write Config**

- `GET` cho phép mọi user active (`requireUser()`), không riêng admin — chủ ý để Editor đọc `defaultTargetWordCount`/`defaultAvoidFormats` khi soạn bài (`src/app/api/settings/auto-write/route.ts:12-14`); `PUT` bắt buộc `requireAdmin()` (`:25`).
- Record `AutoWriteConfig` là singleton `id="default"` — tự tạo với `nextRunAt` tính theo lịch `daily 9h Asia/Ho_Chi_Minh` nếu chưa tồn tại (`src/lib/auto-write/runner.ts:50-65`).
- `intervalHours` bị clamp về `[1, 168]`, `preferredHour` clamp `[0, 23]`, `maxPendingReview` clamp `[1, 20]`, `defaultTargetWordCount` clamp `[400, 2500]` (`MIN_TARGET_WORD_COUNT`/`MAX_TARGET_WORD_COUNT` từ `PIPELINE_CONFIG.words`, `src/lib/tfes/pipeline-config.ts:11-13`) — mọi lần `PUT` đều tính lại `nextRunAt` dựa trên lịch mới (`src/lib/auto-write/runner.ts:108-161`).
- `PUT` chỉ áp field có mặt trong body (partial update thật sự) — field không gửi giữ nguyên giá trị cũ. Riêng `lastError`: `PUT` với `enabled=false` **giữ nguyên** `lastError` cũ (no-op); mọi trường hợp khác (`enabled=true`, hoặc không gửi `enabled`) thì xoá `lastError` về `null` (`...(enabled === false ? {} : { lastError: null })`, `src/lib/auto-write/runner.ts:158`).

**TFES-Docs Override**

- Chỉ 13 file cố định trong whitelist `TFES_EDITABLE_DOCS` được phép đọc/ghi/reset (3 Prompts + 5 Domain Profiles theo `DOMAIN_IDS` + 5 Templates, `src/lib/tfes/domains.ts:3-9`) — mọi `path` khác bị từ chối ngay ở `isAllowedTfesPath()`, kể cả nếu file thật sự tồn tại trên disk (`src/lib/tfes/tfes-docs.ts:9-23,32-34`).
- Runtime pipeline ưu tiên **DB override hơn file trên disk**: `content` trả về = `row?.content ?? diskContent ?? ""` (`src/lib/tfes/tfes-docs.ts:132`); cache override trong process có TTL 30s, được force-refresh (`hydrateTfesOverrides(true)`) trước mỗi thao tác GET/PUT/reset (`:30,48-51,73,109`).
- Lưu override (`PUT` không kèm `reset`) yêu cầu nội dung sau khi chuẩn hoá `\r\n`→`\n` phải `>= 20` ký tự, nếu không `400` (`src/lib/tfes/tfes-docs.ts:149-152`).
- `reset: true` xoá hẳn record `TfesDocument` (không phải soft-delete) — nội dung quay lại đúng bản trên disk lần sync gần nhất (`src/lib/tfes/tfes-docs.ts:179-187`).

**Seed Suggestions**

- Không có bước lưu tự động — endpoint chỉ trả **preview**; người dùng phải tự bấm "Thêm"/"Thay thế" trên UI rồi gọi `PUT /settings/auto-write` để ghi vào `seedTopicsEngineering`/`seedTopicsSoftSkills`/`customTopics` (tuỳ domain) (`src/app/settings/page.tsx:248-277`).
- Lấy tối đa 18 kết quả search (dedupe theo URL) từ 3 query trend cố định theo domain (`DOMAIN_META[domain].trendQueries`, `src/lib/tfes/domains.ts:37-98`); nếu `< 3` kết quả sau dedupe → throw ngay, không gọi LLM (`src/lib/auto-write/suggest-seeds.ts:46-63`).
- Danh sách seed đang có (`existingSeeds`, tối đa 40 dòng) được đưa vào prompt để LLM **tránh trùng gần đúng**, không phải để lọc cứng phía code (`src/lib/auto-write/suggest-seeds.ts:65-69`).
- Kết quả LLM được parse theo dòng, lọc độ dài `8–120` ký tự, loại các dòng mở đầu bằng "đây/here/topic/seed/danh sách", dedupe theo lowercase, giới hạn tối đa 30 — nếu còn `< 8` dòng hợp lệ → `400` "LLM trả quá ít seed hợp lệ" (`src/lib/auto-write/suggest-seeds.ts:13-25,100-103`).

## Edge Cases & Error Handling

| Case | Hành vi mong đợi | Notes |
|---|---|---|
| Không có session / session hết hạn / `active=false` (bất kỳ endpoint nào) | `401 { error: "Unauthorized" }` | `src/lib/auth.ts:96-105` |
| Session hợp lệ, role `EDITOR`, gọi `PUT /settings/auto-write` hoặc bất kỳ endpoint tfes-docs/suggest-seeds | `403 { error: "Chỉ admin mới được thực hiện" }` | `src/lib/auth.ts:117-121` |
| `EDITOR` gọi `GET /settings/auto-write` | `200` — **được phép**, không phải lỗi (khác các endpoint còn lại) | `src/app/api/settings/auto-write/route.ts:12-14` |
| `GET`/`PUT /settings/tfes-docs` với `path` ngoài whitelist | `400 "File không nằm trong whitelist chỉnh sửa"` | `src/lib/tfes/tfes-docs.ts:106-108,146-148,180-182` |
| `PUT /settings/tfes-docs` thiếu `path` hoặc thiếu `content` (và không phải `reset`) | `400 "Thiếu path"` / `400 "Thiếu content"` | `src/app/api/settings/tfes-docs/route.ts:37-39,46-48` |
| `PUT /settings/tfes-docs` với `content` hợp lệ nhưng `< 20` ký tự sau trim | `400 "Nội dung quá ngắn — kiểm tra lại trước khi lưu"` | `src/lib/tfes/tfes-docs.ts:149-152` |
| File whitelist không tồn tại cả trên disk lẫn DB override (vd. mới thêm vào whitelist nhưng chưa sync `AI-TFES`) | `400 "Không có nội dung (disk + DB đều trống)"` | `src/lib/tfes/tfes-docs.ts:113-126` |
| Bảng `TfesDocument` chưa migrate (lỗi Prisma khớp `TfesDocument`/`does not exist`/`P2021`) | Nuốt lỗi âm thầm, tiếp tục chạy chỉ với dữ liệu disk (không trả lỗi cho client ở bước hydrate) | `src/lib/tfes/tfes-docs.ts:63-69` — có thể che giấu sự cố DB thật nếu message trùng pattern nhưng lý do khác |
| Seed Suggestions — Tavily trả `< 3` kết quả hợp lệ sau dedupe | `400 "Tavily không đủ nguồn trend (3 tháng). Kiểm tra TAVILY_API_KEY hoặc thử lại."` | `src/lib/auto-write/suggest-seeds.ts:59-63` |
| Seed Suggestions — LLM trả `< 8` dòng hợp lệ sau parse+dedupe | `400 "LLM trả quá ít seed hợp lệ — thử lại."` | `src/lib/auto-write/suggest-seeds.ts:101-103` |
| Seed Suggestions — thiếu `TAVILY_API_KEY`/`NVIDIA_API_KEY` | Throw ngay từ lib tương ứng → `400` qua catch chung của route (không phải `503`) | `src/lib/search.ts:13-16`; `src/lib/nvidia.ts:25-27` |
| Seed Suggestions — vượt quá 120s (`maxDuration`) | Vercel function timeout — không có xử lý retry/resume phía app (khác `content.auto-write` vốn có cơ chế resume) | `src/app/api/settings/suggest-seeds/route.ts:35` |
| Lỗi bất kỳ khác không phải `AuthError` (tfes-docs, suggest-seeds) | Rơi vào catch chung → `400` kèm `error.message` thật (khác `admin.users` — nơi catch chung trả `401` cứng) | `src/app/api/settings/tfes-docs/route.ts:20-25,57-62`; `src/app/api/settings/suggest-seeds/route.ts:27-32` |

## Code Map

| Area | Path / Symbol | Trách nhiệm |
|---|---|---|
| Controller / API — Auto-Write | `src/app/api/settings/auto-write/route.ts:10` (`GET`), `:23` (`PUT`) | Đọc/ghi `AutoWriteConfig` |
| Controller / API — TFES-Docs | `src/app/api/settings/tfes-docs/route.ts:10` (`GET`), `:28` (`PUT`) | Đọc/ghi/reset override file whitelist |
| Controller / API — Seed Suggestions | `src/app/api/settings/suggest-seeds/route.ts:6` (`POST`), `:35` (`maxDuration=120`) | Gợi ý seed trend qua Tavily + NVIDIA |
| Service / Logic — Auto-Write Config | `src/lib/auto-write/runner.ts:50` (`getAutoWriteConfig`), `:67` (`serializeConfig`), `:108` (`updateAutoWriteConfig`) | Đọc/serialize/clamp+update config |
| Service / Logic — TFES-Docs | `src/lib/tfes/tfes-docs.ts:32` (`isAllowedTfesPath`), `:48` (`hydrateTfesOverrides`), `:72` (`listTfesDocuments`), `:95` (`getTfesDocument`), `:141` (`saveTfesDocument`), `:179` (`resetTfesDocument`) | Whitelist guard, cache hydrate, CRUD override |
| Service / Logic — Seed Suggestions | `src/lib/auto-write/suggest-seeds.ts:40` (`suggestTrendSeedTopics`), `:13` (`parseSeedLines`), `:27` (`dedupeLines`) | Search → prompt LLM → parse/dedupe/limit |
| Domain registry | `src/lib/tfes/domains.ts:29` (`DOMAIN_META`), `:106` (`resolveDomainId`) | Nguồn `trendQueries`/`seedLabel` theo domain dùng bởi Seed Suggestions |
| Writing prefs constants | `src/lib/tfes/writing-prefs.ts:9-12` (`DEFAULT_/MIN_/MAX_TARGET_WORD_COUNT`) từ `src/lib/tfes/pipeline-config.ts:10-13` | Ràng buộc clamp cho `defaultTargetWordCount` |
| Auth | `src/lib/auth.ts:115` (`requireAdmin`), `:96` (`requireUser`), `:131` (`authErrorResponse`) | Xác thực session + kiểm role |
| Build/sync script | `scripts/sync-tfes.mjs:1-17` | Đồng bộ `../AI-TFES` → `content/ai-tfes` (nguồn disk cho TFES-Docs Override) |
| Data / Entity | `prisma/schema.prisma:149` (`AutoWriteConfig`), `:182` (`TfesDocument`) | Schema DB cho 2 mảng đầu |
| Frontend consumer (chính) | `src/app/settings/page.tsx:60-63` (gate role), `:209` (`suggestSeeds`), `:248` (`applySeedPreview`), `:279` (`onSave` PUT auto-write) | UI Auto-Write Config + Seed Suggestions |
| Frontend consumer (con) | `src/components/tfes-docs-editor.tsx:45-60` (`loadList` GET tfes-docs) | UI TFES-Docs Override, mount trong `src/app/settings/page.tsx` |
| Job phụ thuộc (ngoài scope) | `vercel.json:6-9` (cron `0 2 * * *`) → `src/app/api/cron/auto-write/route.ts` | Đọc `AutoWriteConfig`; chi tiết ở `docs/features/content-auto-write.md` |
| Service doc | `services/web.md` | Tổng quan service `web` (owner của bounded context `administration`) |

## Test / Verification

> TODO (cần Core/DEV): chưa tìm thấy automated test (unit/integration) nào cho 5 route hoặc 3 lib logic này trong phạm vi rà soát (không có file `*.test.*`/`*.spec.*` liên quan đến `settings`/`tfes-docs`/`suggest-seeds`/`auto-write` config trong repo).

- Gọi `GET /api/settings/auto-write` với session `EDITOR` hợp lệ → kết quả: `200` (không bị chặn role) — xác nhận đúng chủ ý ở `src/app/api/settings/auto-write/route.ts:12-14`.
- Gọi `PUT /api/settings/auto-write` với session `EDITOR` → kết quả: `403`, config không đổi (`src/lib/auth.ts:117-121`).
- `PUT /api/settings/tfes-docs` với `path` hợp lệ, `content` 19 ký tự sau trim → kết quả: `400 "Nội dung quá ngắn"`, không upsert (`src/lib/tfes/tfes-docs.ts:149-152`).
- `PUT /api/settings/tfes-docs` với `reset: true` trên file đang có override → kết quả: xoá record, `getTfesDocument` trả về đúng nội dung file trên disk (`src/lib/tfes/tfes-docs.ts:179-187`).
- `POST /api/settings/suggest-seeds` với domain có Tavily trả về 2 kết quả duy nhất → kết quả: `400` trước khi gọi NVIDIA (xác nhận guard `results.length < 3` chặn sớm, tiết kiệm gọi LLM) (`src/lib/auto-write/suggest-seeds.ts:59-63`).

## Known Limitations

- **Bundling 3 mảng có chủ ý:** feature này gộp 3 mảng cấu hình riêng biệt (Auto-Write Config, TFES-Docs Override, Seed Suggestions) theo quyết định người dùng giữ nguyên 1 manifest feature thay vì tách 3 — cần xem lại nếu 3 mảng này phân kỳ đáng kể về ownership/độ phức tạp trong tương lai.
- `GET /settings/auto-write` không giới hạn admin (dùng `requireUser()`), khác với 4 endpoint còn lại trong feature này (đều `requireAdmin()`) — hành vi thật (cho Editor đọc defaults) có chủ ý rõ ràng qua comment tại `src/app/api/settings/auto-write/route.ts:12-13`, không phải bug. Mô tả `_meta/manifest.yml:213-218` đã phản ánh đúng ngoại lệ này (đã sửa từ lần mine đầu tiên — xem Business Intent).
- Cache override TFES-Docs (`overrideCache`, TTL 30s) sống trong process — trên môi trường serverless nhiều instance (Vercel), 2 request có thể thấy dữ liệu lệch nhau tối đa ~30s sau khi save/reset trước khi `hydrateTfesOverrides` chạy lại (`src/lib/tfes/tfes-docs.ts:29-30,48-51`).
- Lỗi hydrate override bị nuốt dựa trên regex khớp message lỗi (`/TfesDocument|does not exist|P2021/i`) — nếu Prisma đổi format message trong tương lai, lỗi migrate thật có thể không còn được phát hiện đúng cách (`src/lib/tfes/tfes-docs.ts:63-69`).
- Whitelist `TFES_EDITABLE_DOCS` (13 file) là hardcode trong code — thêm/bớt file được phép sửa yêu cầu deploy lại, không có UI/API quản lý whitelist.
- Seed Suggestions không có cơ chế lưu lịch sử — mỗi lần gọi lại là 1 phiên search+LLM mới hoàn toàn tốn tiền/thời gian, không cache theo domain.

## Changelog

> Sync Gate. Changelog mới nhất phải trỏ về `workdocs/<task>/` nếu doc cập nhật từ task/bug/feature cụ thể.

| Version | Date | Workdoc | Summary | Updated By |
|---|---|---|---|---|
| v1.0.0 | 2026-08-03 | — | Tạo tài liệu feature ban đầu (kb-synthesize, onboarding) | kb-generate |
| v1.0.1 | 2026-08-03 | — | Sửa citation `_meta/manifest.yml` lệch dòng (manifest bị sửa sau khi doc này được sinh) + cập nhật Business Intent/Known Limitations phản ánh đúng: mô tả manifest đã được đồng bộ với hành vi thật của `GET /settings/auto-write`, không còn là gap mở | kb-generate |
| v1.0.2 | 2026-08-03 | — | Sửa 2 lỗi factual do `/kb-audit` phát hiện: (1) logic xoá `lastError` bị đảo ngược — thực tế `enabled=false` GIỮ NGUYÊN `lastError`, các trường hợp khác mới xoá (`runner.ts:158`); (2) đếm sai whitelist `TFES_EDITABLE_DOCS` — thực tế 13 file (3 Prompts + 5 Domain Profiles + 5 Templates), không phải 12 | kb-audit fix |

<!-- END: feature-admin-settings -->
