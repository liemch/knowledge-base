# Admin Settings (Auto-Write Config, TFES-Docs Override, Seed Suggestions)

> Source Commit: `liemch/contentwrite@550a4c69ef426c252663b0507fcc91ac1d6e624c`
> Scan Coverage: `src/app/api/settings/auto-write/route.ts, src/app/api/settings/tfes-docs/route.ts, src/app/api/settings/suggest-seeds/route.ts, src/app/api/settings/article-shapes/route.ts, src/lib/auto-write/runner.ts, src/lib/auto-write/suggest-seeds.ts, src/lib/auto-write/schedule.ts, src/lib/tfes/tfes-docs.ts, src/lib/tfes/domains.ts, src/lib/tfes/writing-prefs.ts, src/lib/tfes/pipeline-config.ts, src/lib/tfes/article-shape-manager.ts, src/lib/tfes/article-shapes.ts, src/lib/auth.ts, src/lib/nvidia.ts, src/lib/search.ts, scripts/sync-tfes.mjs, src/app/settings/page.tsx, src/components/tfes-docs-editor.tsx, src/components/article-shape-manager.tsx, prisma/schema.prisma (model AutoWriteConfig, model TfesDocument, model ArticleShapeProfile), vercel.json`
> Evidence: `file inspection (Read/Grep) tại commit 550a4c69ef426c252663b0507fcc91ac1d6e624c`
> Last Audited: 2026-08-04

<!-- BEGIN: feature-admin-settings -->

## Business Intent

`admin.settings` (manifest `_meta/manifest.yml:213-236`) — bounded context `administration`, owned bởi service `web`. Đây là **một feature gộp 4 mảng cấu hình vận hành riêng biệt** thành một trang Settings duy nhất (`src/app/settings/page.tsx`), theo quyết định giữ nguyên 1 manifest feature thay vì tách nhỏ (`_meta/manifest.yml:220-221` "Giu nguyen 1 feature (khong tach nho theo quyet dinh user)") — quyết định này được giữ nguyên (KHÔNG tách feature riêng) ngay cả khi mảng thứ 4 (Article Shape Management) được bổ sung; xem thêm Known Limitations:

1. **Auto-Write Config** — cấu hình bộ lịch tự động viết bài (`GET`/`PUT /settings/auto-write`): bật/tắt, lịch chạy (`daily`/`interval`), domain xoay vòng, seed topics theo domain, số bài chờ duyệt tối đa, số từ mặc định, format cần tránh, admin sở hữu bài auto-write. Đây là bảng điều khiển cho feature `content.auto-write` (`docs/features/content-auto-write.md`) — bản thân doc này không mô tả lại state machine chạy bài, chỉ mô tả nơi cấu hình nó.
2. **TFES-Docs Override** — cho phép ADMIN sửa trực tiếp một tập whitelist các file `.md` vận hành pipeline AI-TFES (prompt vận hành, domain profile, template bài viết) ngay trên UI, lưu override vào DB (`TfesDocument`) thay vì phải sửa file trên disk + deploy lại (`src/lib/tfes/tfes-docs.ts:8-23`).
3. **Seed Suggestions** — dùng Tavily web search (3 tháng gần nhất) + NVIDIA LLM để gợi ý 20–30 chủ đề đang trend cho một domain, giúp ADMIN nạp nhanh seed topics cho Auto-Write Config thay vì tự nghĩ thủ công (`src/lib/auto-write/suggest-seeds.ts:39-110`).
4. **Article Shape Management** — quản lý 9 "khung bài" (article shape) cố định trong hằng số `ARTICLE_SHAPES` (paradox-deepdive, failure-postmortem, debate-two-sides, narrative-case, question-led, field-note, adr, internal-brief, thread-qa — `src/lib/tfes/article-shapes.ts:8-16,33`), mỗi khung định nghĩa nhịp kể chuyện (`beats`, `opening`, `ending`, `discussion`). ADMIN xem/sửa từng profile (trọng số chọn `weight`, số bài "nghỉ" `cooldownArticles`, danh sách format/domain/insight-kind tương thích) qua `GET`/`PUT /settings/article-shapes` (`src/app/api/settings/article-shapes/route.ts`). Runtime pipeline biên tập — `selectArticleShape()`, gọi bởi feature `content.articles-workflow` ở bước "decision" (`src/lib/tfes/workflow.ts:793-799`) — đọc các profile này để chọn có trọng số 1 khung cho mỗi bài mới, tránh mọi bài viết theo cùng "công thức công nghiệp" (`src/lib/tfes/article-shape-manager.ts:132-191`). Đây là bảng điều khiển cho một phần hành vi của `content.articles-workflow`, tương tự cách mảng (1) là bảng điều khiển cho `content.auto-write` — bản thân doc này chỉ mô tả nơi cấu hình, không mô tả lại state machine biên tập.

Giá trị nghiệp vụ chung: tập trung mọi đòn bẩy vận hành "nội dung được viết như thế nào, viết cái gì, bằng prompt/template nào, và theo khung bài (shape) nào" vào một trang admin duy nhất, không cần chạm code/deploy để điều chỉnh hành vi pipeline.

Chưa có REQ/BR liên kết chính thức (dự án mới onboard) — `09-requirements/` chưa có entry trỏ tới `admin.settings`.

## Actors / Roles

| Actor / Role | Quyền / Trách nhiệm |
|---|---|
| `ADMIN` (`role=ADMIN`, `active=true`, qua `requireAdmin()`) | Duy nhất có quyền `PUT /settings/auto-write`, `GET`/`PUT /settings/tfes-docs`, `POST /settings/suggest-seeds`, `GET`/`PUT /settings/article-shapes` (`src/lib/auth.ts:115-121`) |
| User đã đăng nhập bất kỳ (`EDITOR` hoặc `ADMIN`, qua `requireUser()`) | Riêng `GET /settings/auto-write` **không** giới hạn admin — chủ ý cho Editor đọc defaults (target word count, avoid formats) khi tạo bài mới (comment "Editor cũng đọc defaults writing prefs khi tạo bài", `src/app/api/settings/auto-write/route.ts:12-13`). `GET /settings/article-shapes` KHÔNG có ngoại lệ tương tự — vẫn đòi `requireAdmin()` (`src/app/api/settings/article-shapes/route.ts:11`) |
| Guest / session hết hạn / tài khoản `active=false` | `401 Unauthorized` qua `requireUser()` trước khi kiểm role (`src/lib/auth.ts:96-105`) |
| `src/app/settings/page.tsx` (UI, 885 dòng) | Consumer chính của cả 4 mảng — tự gate cả trang theo `role==="ADMIN"` phía client trước khi gọi bất kỳ API nào (`:60-63`), mount `TfesDocsEditor`, `ArticleShapeManager` (`:413`) và form Auto-Write + khối "✨ Trend" gọi suggest-seeds |
| `src/components/tfes-docs-editor.tsx` (UI, 275 dòng) | Consumer con của TFES-Docs Override — liệt kê, chọn, sửa, lưu/reset 1 file whitelist |
| `src/components/article-shape-manager.tsx` (UI, 116 dòng) | Consumer con của Article Shape Management — liệt kê, sửa từng field (`weight`, `cooldownArticles`, `active`, danh sách CSV format/domain/insight-kind, các trường trong `definition`), lưu qua `PUT` từng shape một (`:15-41`) |
| System — `tickAutoWrite()` (`src/lib/auto-write/runner.ts:295-504`, thuộc feature `content.auto-write`) | Đọc `AutoWriteConfig` do mảng (1) ghi ra để quyết định có chạy bài mới hay không — nằm ngoài phạm vi doc này, chỉ liệt kê vì là consumer trực tiếp |
| System — `selectArticleShape()` (`src/lib/tfes/article-shape-manager.ts:132-191`, gọi từ `src/lib/tfes/workflow.ts:793-799` thuộc feature `content.articles-workflow`) | Đọc toàn bộ `ArticleShapeProfile` đang `active` do mảng (4) ghi ra để chọn khung bài cho mỗi `Article` ở bước "decision" — nằm ngoài phạm vi doc này, chỉ liệt kê vì là consumer trực tiếp |

Không có hệ thống permission-key hình thức (không có concept "permission attribute") trong codebase này — phân quyền chỉ dựa trên `role` (`ADMIN`/`EDITOR`) qua `requireAdmin()`/`requireUser()`. Lưu ý lịch sử: khi mine feature này lần đầu, mô tả manifest lúc đó ghi chung chung "tất cả endpoint yêu cầu role admin", trong khi code thực tế cho `GET /settings/auto-write` dùng `requireUser()`, không phải `requireAdmin()` (`src/app/api/settings/auto-write/route.ts:13`) — drift này đã được sửa ngay trong cùng lần mine đó; mô tả manifest hiện tại (`_meta/manifest.yml:213-218`) đã phản ánh đúng ngoại lệ này.

## Main Flow

> Luồng chính minh hoạ: ADMIN mở trang Settings, sau đó rẽ vào 1 trong 4 mảng (mảng thứ 4, Article Shape Management, không có trong sơ đồ dưới — thao tác đơn giản là `GET`/`PUT /settings/article-shapes` cùng gate `requireAdmin()` như 3 nhánh admin còn lại, xem APIs / Events / Jobs).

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

### Article Shape Management

| Type | Method | Path | Mục đích | Payload / Notes |
|---|---|---|---|---|
| API | `GET` | `/api/settings/article-shapes` | Đọc toàn bộ danh sách shape profile (tự seed 9 profile mặc định vào DB nếu bảng đang rỗng) | Role: `requireAdmin()` (không có ngoại lệ cho Editor, khác `GET /settings/auto-write`) → `200 { shapes: ShapeProfileView[] }` (`src/app/api/settings/article-shapes/route.ts:9-18`; `src/lib/tfes/article-shape-manager.ts:73-104`) |
| API | `PUT` | `/api/settings/article-shapes` | Tạo mới hoặc cập nhật 1 shape profile (upsert theo `id`) | Role: `requireAdmin()`. Body: `{ shape: ShapeProfileView }` → `200 { shape }`; thiếu `shape` → `400 "Thiếu shape"` (`src/app/api/settings/article-shapes/route.ts:20-32`; `src/lib/tfes/article-shape-manager.ts:193-234`) |

Job phụ thuộc (ngoài phạm vi feature này — xem Dependencies): cron Vercel `0 2 * * *` UTC (`GET`/`POST /api/cron/auto-write`, `vercel.json:6-9`) đọc `AutoWriteConfig` do mảng (1) ghi ra để quyết định chạy bài mới; thuộc feature `content.auto-write`. Tương tự, `selectArticleShape()` (`src/lib/tfes/article-shape-manager.ts:132-191`, thuộc feature `content.articles-workflow`) đọc `ArticleShapeProfile` do mảng (4) ghi ra ở mỗi bước "decision" của state-machine biên tập — không phải job định kỳ, mà là lời gọi hàm trực tiếp trong request xử lý workflow.

## Data Schema

| Entity / Table | Trường khóa / quan trọng | Quan hệ / Notes |
|---|---|---|
| `AutoWriteConfig` (singleton, `id = "default"`) | `enabled`, `scheduleMode` (`daily`\|`interval`), `intervalHours`, `preferredHour`, `timezone`, `domain` (`DomainMode`), `useSeedTopics`, `customTopics`, `seedTopicsEngineering`, `seedTopicsSoftSkills`, `maxPendingReview`, `defaultTargetWordCount`, `defaultAvoidFormats`, `ownerUserId`, `lastRunAt`/`nextRunAt`/`lastError`/`lastArticleId`/`lastDomain` (runtime status ghi bởi `content.auto-write`, không phải bởi feature này) (`prisma/schema.prisma:149-179`) | `ownerUserId` → `User` qua relation `"AutoWriteOwner"`, `onDelete: SetNull` (`prisma/schema.prisma:171`) |
| `TfesDocument` | `path` (unique, vd. `04-Domain-Profiles/engineering.md`), `content` (`@db.Text`), `updatedBy`, `createdAt`/`updatedAt` (`prisma/schema.prisma:182-190`) | Không FK — `path` chỉ hợp lệ nếu nằm trong whitelist runtime `TFES_EDITABLE_DOCS` (`src/lib/tfes/tfes-docs.ts:9-23`), không phải constraint DB |
| `ArticleShapeProfile` (`id` = slug cố định theo `ArticleShapeId`, vd. `paradox-deepdive`) | `version`, `labelVi`, `fit` (`@db.Text`), `definitionJson` (`Json` — snapshot đầy đủ `ArticleShape`: `beats`/`headingHints`/`opening`/`ending`/`recommendations`/`discussion`/`draftHint`), `active`, `weight` (mặc định `10`), `cooldownArticles` (mặc định `4`), `compatibleFormats`/`domains`/`insightKinds` (chuỗi CSV, `"*"` = mọi giá trị), `updatedBy`, `createdAt`/`updatedAt`, index `[active, updatedAt]` (`prisma/schema.prisma:300-317`) | Không FK — tự seed 9 hàng mặc định từ hằng số code `ARTICLE_SHAPES` (`src/lib/tfes/article-shapes.ts:33`) lần đầu `listShapeProfiles()` chạy và bảng rỗng, dùng `skipDuplicates: true` nên an toàn gọi lặp lại (`ensureDefaultShapeProfiles`, `src/lib/tfes/article-shape-manager.ts:73-95`) |
| `Article` (tham chiếu, sở hữu bởi `content.articles-workflow`) | `articleShapeId`, `articleShapeVersion`, `articleShapeSnapshot` (`@db.Text`), `openingPattern`, `narrativePattern` (`prisma/schema.prisma:99-104`) | KHÔNG FK tới `ArticleShapeProfile` — đây là **snapshot bất biến** ghi 1 lần khi `selectArticleShape()` chọn khung cho bài (bước "decision"), tách khỏi cấu hình sống để sửa profile sau đó không ảnh hưởng bài đã chọn shape; schema đầy đủ xem `docs/features/content-articles-workflow.md` |
| `User` (tham chiếu, sở hữu bởi `admin.users`) | `id`, `email`, `role` | Chỉ dùng qua `ownerUserId` (dropdown "chủ sở hữu auto-write" trong UI), `updatedBy` (ghi nhận admin vừa sửa — lưu ý 2 mảng ghi khác kiểu: `TfesDocument.updatedBy` lưu `user.email`, `src/app/api/settings/tfes-docs/route.ts:53`; `ArticleShapeProfile.updatedBy` lưu `user.id` qua `admin.userId`, `src/app/api/settings/article-shapes/route.ts:25`) và qua `requireAdmin()`/`requireUser()` cho auth — schema đầy đủ xem `docs/features/admin-users.md` |

## Dependencies

| Dependency | Loại | Mục đích | Tác động khi lỗi |
|---|---|---|---|
| PostgreSQL qua Prisma (`src/lib/db.ts`) | DB | Lưu `AutoWriteConfig`, `TfesDocument`, `ArticleShapeProfile` | Bảng `TfesDocument` chưa migrate → `hydrateTfesOverrides()` nuốt lỗi khớp `/TfesDocument\|does not exist\|P2021/i`, giữ cache cũ/chỉ dùng disk (`src/lib/tfes/tfes-docs.ts:63-69`); lỗi bất kỳ khi đọc `ArticleShapeProfile` (bảng chưa migrate hoặc lỗi DB khác) → `listShapeProfiles()` nuốt lỗi, fallback 9 profile mặc định in-memory, KHÔNG trả lỗi cho client (`src/lib/tfes/article-shape-manager.ts:97-104`); lỗi DB khác không phải `AuthError` → rơi vào catch chung `400` |
| Tavily Search API (`TAVILY_API_KEY`) | 3rd-party | `webSearch()` lấy kết quả trend 3 tháng cho Seed Suggestions (`src/lib/search.ts:13-16`) | Thiếu key → mọi query trend throw ngay; ≥1 query lỗi được `.catch(() => [])` nuốt riêng lẻ (`src/lib/auto-write/suggest-seeds.ts:47-51`), nhưng nếu tổng kết quả `< 3` → `400` "Tavily không đủ nguồn trend" |
| NVIDIA Integrate API (`NVIDIA_API_KEY`, model mặc định `openai/gpt-oss-120b`) | 3rd-party (LLM) | `chatCompletion()` sinh danh sách seed topic từ kết quả search (`src/lib/nvidia.ts:14-27`; `src/lib/auto-write/suggest-seeds.ts:72-98`) | Thiếu key hoặc lỗi API → throw, propagate thành `400` qua catch của route |
| Filesystem `content/ai-tfes/` (đồng bộ bởi `scripts/sync-tfes.mjs` từ `../AI-TFES` ở build/dev time) | Nội bộ / build step | Nguồn "bản gốc trên disk" cho TFES-Docs Override — DB override chỉ ghi đè runtime, KHÔNG sửa file trên disk hay repo `AI-TFES` (`scripts/sync-tfes.mjs:1-17`; `src/lib/tfes/tfes-docs.ts:6,36-42`) | Nếu `../AI-TFES` không tồn tại lúc sync → script bỏ qua im lặng (`scripts/sync-tfes.mjs:9-12`); nếu file whitelist không tồn tại trên disk sau đó → `getTfesDocument` vẫn trả được nếu có override DB, ngược lại `"Không có nội dung (disk + DB đều trống)"` |
| `content.auto-write` (`src/lib/auto-write/runner.ts`, `docs/features/content-auto-write.md`) | Feature nội bộ (consumer) | Đọc toàn bộ field của `AutoWriteConfig` mỗi lần `tickAutoWrite()` chạy để quyết định domain/topic/lịch (`src/lib/auto-write/runner.ts:295-415`) | Cấu hình sai (vd. `maxPendingReview` quá thấp) không lỗi ngay ở feature này mà làm auto-write bị skip âm thầm ở feature kia |
| `content.articles-workflow` (`src/lib/tfes/workflow.ts:793-799` gọi `selectArticleShape()`, `docs/features/content-articles-workflow.md`) | Feature nội bộ (consumer) | Đọc toàn bộ `ArticleShapeProfile` đang `active` do mảng (4) ghi ra, chấm điểm chọn 1 khung bài cho mỗi `Article` ở bước "decision" (`src/lib/tfes/article-shape-manager.ts:132-191`) | Cấu hình sai (vd. tắt hết `active`, hoặc không profile nào khớp `compatibleFormats`/`domains` của bài) không lỗi ngay ở feature này — `selectArticleShape()` tự fallback dùng thẳng 9 profile mặc định code-level nếu `candidates.length === 0` (`:156`), nên hành vi lệch chỉ thấy được ở kết quả bài viết bên feature kia |
| `src/lib/tfes/publish-formats.ts` (`resolvePublishFormat`, thuộc feature `content.articles-workflow`) | Nội bộ (dependency ngược — mảng (4) gọi vào module của feature khác) | `selectArticleShape()` dùng để tra `lockShape` theo `publishFormat` hiện tại của bài, ép cứng đúng 1 shape cho các format phi-blog (vd. `postmortem` → `failure-postmortem`) (`src/lib/tfes/article-shape-manager.ts:4,146-149`; `src/lib/tfes/publish-formats.ts:92`) | Format không cấu hình `lockShape` (vd. `blog`) → bỏ qua, chạy tiếp thuật toán chấm điểm bình thường; không phải lỗi |
| `src/lib/auth.ts` (`requireAdmin`, `requireUser`, `authErrorResponse`) | Nội bộ | Xác thực session + kiểm role cho cả 7 endpoint | Cookie/JWT hỏng → `401` trước khi chạm business logic của cả 4 mảng |
| `src/app/settings/page.tsx` + `src/components/tfes-docs-editor.tsx` + `src/components/article-shape-manager.tsx` | UI nội bộ | Giao diện admin duy nhất cho cả 4 mảng | Không ảnh hưởng API — chỉ mất kênh UI |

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

**Article Shape Management**

- `GET` VÀ `PUT` đều bắt buộc `requireAdmin()` — khác Auto-Write Config, không có ngoại lệ cho Editor đọc (`src/app/api/settings/article-shapes/route.ts:11,22`).
- `listShapeProfiles()` tự seed 9 profile mặc định từ `ARTICLE_SHAPES` vào bảng nếu đang rỗng (`ensureDefaultShapeProfiles`, dùng `skipDuplicates: true` nên an toàn gọi lặp lại nhiều lần), rồi đọc DB sắp theo `id` tăng dần; **bất kỳ lỗi nào** trong toàn bộ quá trình (kể cả bảng chưa migrate) → nuốt lỗi, trả về 9 profile mặc định thuần in-memory (không phải `400`) (`src/lib/tfes/article-shape-manager.ts:97-104`).
- `PUT` (`updateShapeProfile`) validate trước khi upsert: `id` không được rỗng sau trim; `definition.beats` phải có ít nhất 1 phần tử; `weight` phải trong `[0, 100]`; `cooldownArticles` phải trong `[0, 50]` — vi phạm bất kỳ điều nào → throw ngay, không chạm DB (`src/lib/tfes/article-shape-manager.ts:197-202`).
- `PUT` là **upsert theo `id`** (không phải create-only) — gọi với `id` đã tồn tại ghi đè toàn bộ field kể cả `definitionJson`; không có version/optimistic-lock giữa 2 admin sửa đồng thời (`src/lib/tfes/article-shape-manager.ts:203-232`).
- `selectArticleShape()` (dùng bởi `content.articles-workflow`, nằm ngoài các endpoint của feature này nhưng đọc trực tiếp dữ liệu do feature này quản lý) chỉ xét profile đang `active=true`; nếu `publishFormat` hiện tại của bài có `lockShape` cấu hình sẵn (`resolvePublishFormat()`) thì khoá cứng đúng 1 shape đó, bỏ qua toàn bộ logic chấm điểm còn lại (`src/lib/tfes/article-shape-manager.ts:145-149`).
- Khi không bị khoá format: lọc profile theo `compatibleFormats`/`domains` khớp CSV (`"*"` = khớp mọi giá trị, `csvMatches()`); nếu **không profile active nào khớp cả 2 điều kiện** → bỏ qua toàn bộ cấu hình đã lưu trong DB, dùng thẳng 9 profile mặc định code-level (`defaultProfile()` trên `ARTICLE_SHAPES`) làm pool ứng viên (`src/lib/tfes/article-shape-manager.ts:150-156`).
- Thuật toán chấm điểm (khi có ≥1 ứng viên hợp lệ): `weight` + `30` nếu khớp `insightKinds` suy từ topic/insight-gate của bài, trừ `100` nếu shape đang trong "cooldown window" (`cooldownArticles` bài gần nhất theo `domain`), trừ `5 × số lần đã dùng` trong 30 bài gần nhất, trừ `8 × số lần trùng opening pattern` trong 8 bài gần nhất, cộng nhiễu xác định (hash FNV-1a theo `articleId:shapeId`, không phải `Math.random()`) để phá hoà điểm nhưng vẫn **ổn định** — cùng 1 bài chạy lại luôn ra cùng 1 kết quả (`src/lib/tfes/article-shape-manager.ts:106-130,163-183`); truy vấn lịch sử 30 bài gần nhất theo `domain` nếu lỗi DB thì `.catch(() => [])` — coi như không có lịch sử, không throw (`:157-162`).

## Edge Cases & Error Handling

| Case | Hành vi mong đợi | Notes |
|---|---|---|
| Không có session / session hết hạn / `active=false` (bất kỳ endpoint nào) | `401 { error: "Unauthorized" }` | `src/lib/auth.ts:96-105` |
| Session hợp lệ, role `EDITOR`, gọi `PUT /settings/auto-write` hoặc bất kỳ endpoint tfes-docs/suggest-seeds/article-shapes | `403 { error: "Chỉ admin mới được thực hiện" }` | `src/lib/auth.ts:117-121` |
| `EDITOR` gọi `GET /settings/auto-write` | `200` — **được phép**, không phải lỗi (khác các endpoint còn lại) | `src/app/api/settings/auto-write/route.ts:12-14` |
| `EDITOR` gọi `GET /settings/article-shapes` (KHÔNG có ngoại lệ như `GET /settings/auto-write`) | `403 { error: "Chỉ admin mới được thực hiện" }` | `src/app/api/settings/article-shapes/route.ts:11` |
| `GET`/`PUT /settings/tfes-docs` với `path` ngoài whitelist | `400 "File không nằm trong whitelist chỉnh sửa"` | `src/lib/tfes/tfes-docs.ts:106-108,146-148,180-182` |
| `PUT /settings/tfes-docs` thiếu `path` hoặc thiếu `content` (và không phải `reset`) | `400 "Thiếu path"` / `400 "Thiếu content"` | `src/app/api/settings/tfes-docs/route.ts:37-39,46-48` |
| `PUT /settings/tfes-docs` với `content` hợp lệ nhưng `< 20` ký tự sau trim | `400 "Nội dung quá ngắn — kiểm tra lại trước khi lưu"` | `src/lib/tfes/tfes-docs.ts:149-152` |
| File whitelist không tồn tại cả trên disk lẫn DB override (vd. mới thêm vào whitelist nhưng chưa sync `AI-TFES`) | `400 "Không có nội dung (disk + DB đều trống)"` | `src/lib/tfes/tfes-docs.ts:113-126` |
| Bảng `TfesDocument` chưa migrate (lỗi Prisma khớp `TfesDocument`/`does not exist`/`P2021`) | Nuốt lỗi âm thầm, tiếp tục chạy chỉ với dữ liệu disk (không trả lỗi cho client ở bước hydrate) | `src/lib/tfes/tfes-docs.ts:63-69` — có thể che giấu sự cố DB thật nếu message trùng pattern nhưng lý do khác |
| Seed Suggestions — Tavily trả `< 3` kết quả hợp lệ sau dedupe | `400 "Tavily không đủ nguồn trend (3 tháng). Kiểm tra TAVILY_API_KEY hoặc thử lại."` | `src/lib/auto-write/suggest-seeds.ts:59-63` |
| Seed Suggestions — LLM trả `< 8` dòng hợp lệ sau parse+dedupe | `400 "LLM trả quá ít seed hợp lệ — thử lại."` | `src/lib/auto-write/suggest-seeds.ts:101-103` |
| Seed Suggestions — thiếu `TAVILY_API_KEY`/`NVIDIA_API_KEY` | Throw ngay từ lib tương ứng → `400` qua catch chung của route (không phải `503`) | `src/lib/search.ts:13-16`; `src/lib/nvidia.ts:25-27` |
| Seed Suggestions — vượt quá 120s (`maxDuration`) | Vercel function timeout — không có xử lý retry/resume phía app (khác `content.auto-write` vốn có cơ chế resume) | `src/app/api/settings/suggest-seeds/route.ts:35` |
| `PUT /settings/article-shapes` thiếu `shape` trong body | `400 "Thiếu shape"` | `src/app/api/settings/article-shapes/route.ts:24` |
| `PUT /settings/article-shapes` với `shape.id` rỗng, `definition.beats` rỗng, `weight` ngoài `[0, 100]`, hoặc `cooldownArticles` ngoài `[0, 50]` | `400` kèm message tương ứng ("Shape id không được trống" / "Shape cần ít nhất một story beat" / "Weight phải từ 0–100" / "Cooldown phải từ 0–50 bài"), không upsert | `src/lib/tfes/article-shape-manager.ts:197-202` |
| `GET /settings/article-shapes` khi bảng `ArticleShapeProfile` lỗi/chưa migrate | Nuốt lỗi âm thầm, trả về 9 profile mặc định in-memory thay vì báo lỗi cho client | `src/lib/tfes/article-shape-manager.ts:97-104` — cùng kiểu "nuốt lỗi âm thầm" như hydrate của TFES-Docs, nhưng ở đây bắt luôn mọi lỗi (không lọc theo pattern message) |
| `selectArticleShape()` khi không profile `active` nào khớp cả `compatibleFormats` lẫn `domains` của bài hiện tại | Bỏ qua toàn bộ cấu hình DB đã lưu, dùng thẳng 9 profile mặc định code-level làm ứng viên | `src/lib/tfes/article-shape-manager.ts:156` |
| `selectArticleShape()` khi query lịch sử 30 bài gần nhất (`recent`) lỗi DB | Nuốt lỗi, coi như không có lịch sử (`[]`) — không throw, không ảnh hưởng việc chọn shape | `src/lib/tfes/article-shape-manager.ts:157-162` |
| Lỗi bất kỳ khác không phải `AuthError` (tfes-docs, suggest-seeds, article-shapes) | Rơi vào catch chung → `400` kèm `error.message` thật (khác `admin.users` — nơi catch chung trả `401` cứng) | `src/app/api/settings/tfes-docs/route.ts:20-25,57-62`; `src/app/api/settings/suggest-seeds/route.ts:27-32`; `src/app/api/settings/article-shapes/route.ts:13-17,27-31` |

## Code Map

| Area | Path / Symbol | Trách nhiệm |
|---|---|---|
| Controller / API — Auto-Write | `src/app/api/settings/auto-write/route.ts:10` (`GET`), `:23` (`PUT`) | Đọc/ghi `AutoWriteConfig` |
| Controller / API — TFES-Docs | `src/app/api/settings/tfes-docs/route.ts:10` (`GET`), `:28` (`PUT`) | Đọc/ghi/reset override file whitelist |
| Controller / API — Seed Suggestions | `src/app/api/settings/suggest-seeds/route.ts:6` (`POST`), `:35` (`maxDuration=120`) | Gợi ý seed trend qua Tavily + NVIDIA |
| Controller / API — Article Shapes | `src/app/api/settings/article-shapes/route.ts:9` (`GET`), `:20` (`PUT`) | Đọc/ghi (upsert) `ArticleShapeProfile` |
| Service / Logic — Auto-Write Config | `src/lib/auto-write/runner.ts:50` (`getAutoWriteConfig`), `:67` (`serializeConfig`), `:108` (`updateAutoWriteConfig`) | Đọc/serialize/clamp+update config |
| Service / Logic — TFES-Docs | `src/lib/tfes/tfes-docs.ts:32` (`isAllowedTfesPath`), `:48` (`hydrateTfesOverrides`), `:72` (`listTfesDocuments`), `:95` (`getTfesDocument`), `:141` (`saveTfesDocument`), `:179` (`resetTfesDocument`) | Whitelist guard, cache hydrate, CRUD override |
| Service / Logic — Seed Suggestions | `src/lib/auto-write/suggest-seeds.ts:40` (`suggestTrendSeedTopics`), `:13` (`parseSeedLines`), `:27` (`dedupeLines`) | Search → prompt LLM → parse/dedupe/limit |
| Service / Logic — Article Shape Manager | `src/lib/tfes/article-shape-manager.ts:73` (`ensureDefaultShapeProfiles`), `:97` (`listShapeProfiles`), `:132` (`selectArticleShape`), `:193` (`updateShapeProfile`) | Seed mặc định, CRUD profile (admin), thuật toán chọn khung bài có trọng số (dùng bởi `content.articles-workflow`) |
| Domain registry | `src/lib/tfes/domains.ts:29` (`DOMAIN_META`), `:106` (`resolveDomainId`) | Nguồn `trendQueries`/`seedLabel` theo domain dùng bởi Seed Suggestions |
| Article shape constants | `src/lib/tfes/article-shapes.ts:8-16` (`ArticleShapeId`), `:33` (`ARTICLE_SHAPES`, 9 khung mặc định) | Định nghĩa `beats`/`opening`/`ending`/`discussion` cho từng khung — nguồn seed mặc định của `ArticleShapeProfile` |
| Writing prefs constants | `src/lib/tfes/writing-prefs.ts:9-12` (`DEFAULT_/MIN_/MAX_TARGET_WORD_COUNT`) từ `src/lib/tfes/pipeline-config.ts:10-13` | Ràng buộc clamp cho `defaultTargetWordCount` |
| Auth | `src/lib/auth.ts:115` (`requireAdmin`), `:96` (`requireUser`), `:131` (`authErrorResponse`) | Xác thực session + kiểm role |
| Build/sync script | `scripts/sync-tfes.mjs:1-17` | Đồng bộ `../AI-TFES` → `content/ai-tfes` (nguồn disk cho TFES-Docs Override) |
| Data / Entity | `prisma/schema.prisma:149` (`AutoWriteConfig`), `:182` (`TfesDocument`), `:300` (`ArticleShapeProfile`) | Schema DB cho cả 3 mảng có bảng riêng (Seed Suggestions không có bảng) |
| Frontend consumer (chính) | `src/app/settings/page.tsx:60-63` (gate role), `:209` (`suggestSeeds`), `:248` (`applySeedPreview`), `:279` (`onSave` PUT auto-write), `:413` (mount `ArticleShapeManager`) | UI Auto-Write Config + Seed Suggestions, mount điểm cho 2 UI con |
| Frontend consumer (con) | `src/components/tfes-docs-editor.tsx:45-60` (`loadList` GET tfes-docs) | UI TFES-Docs Override, mount trong `src/app/settings/page.tsx` |
| Frontend consumer (con) | `src/components/article-shape-manager.tsx:8-23` (load GET article-shapes), `:35-54` (`save`, PUT 1 shape) | UI Article Shape Management, mount trong `src/app/settings/page.tsx:413` |
| Job phụ thuộc (ngoài scope) | `vercel.json:6-9` (cron `0 2 * * *`) → `src/app/api/cron/auto-write/route.ts` | Đọc `AutoWriteConfig`; chi tiết ở `docs/features/content-auto-write.md` |
| Consumer phụ thuộc (ngoài scope) | `src/lib/tfes/workflow.ts:793-799` (bước "decision", gọi `selectArticleShape`) | Đọc `ArticleShapeProfile`; chi tiết ở `docs/features/content-articles-workflow.md` |
| Service doc | `services/web.md` | Tổng quan service `web` (owner của bounded context `administration`) |

## Test / Verification

> TODO (cần Core/DEV): chưa tìm thấy automated test (unit/integration) nào cho 7 route hoặc 4 lib logic này trong phạm vi rà soát (không có file `*.test.*`/`*.spec.*` liên quan đến `settings`/`tfes-docs`/`suggest-seeds`/`auto-write`/`article-shape` config trong repo).

- Gọi `GET /api/settings/auto-write` với session `EDITOR` hợp lệ → kết quả: `200` (không bị chặn role) — xác nhận đúng chủ ý ở `src/app/api/settings/auto-write/route.ts:12-14`.
- Gọi `PUT /api/settings/auto-write` với session `EDITOR` → kết quả: `403`, config không đổi (`src/lib/auth.ts:117-121`).
- `PUT /api/settings/tfes-docs` với `path` hợp lệ, `content` 19 ký tự sau trim → kết quả: `400 "Nội dung quá ngắn"`, không upsert (`src/lib/tfes/tfes-docs.ts:149-152`).
- `PUT /api/settings/tfes-docs` với `reset: true` trên file đang có override → kết quả: xoá record, `getTfesDocument` trả về đúng nội dung file trên disk (`src/lib/tfes/tfes-docs.ts:179-187`).
- `POST /api/settings/suggest-seeds` với domain có Tavily trả về 2 kết quả duy nhất → kết quả: `400` trước khi gọi NVIDIA (xác nhận guard `results.length < 3` chặn sớm, tiết kiệm gọi LLM) (`src/lib/auto-write/suggest-seeds.ts:59-63`).
- Gọi `GET /api/settings/article-shapes` với session `EDITOR` hợp lệ → kết quả kỳ vọng: `403` (khác hẳn `GET /settings/auto-write`, xác nhận endpoint này KHÔNG có ngoại lệ Editor) (`src/app/api/settings/article-shapes/route.ts:11`).
- `PUT /api/settings/article-shapes` với `shape.weight = 150` (ngoài `[0, 100]`) → kết quả: `400 "Weight phải từ 0–100"`, không upsert (`src/lib/tfes/article-shape-manager.ts:199`).

## Known Limitations

- **Bundling 4 mảng có chủ ý:** feature này gộp 4 mảng cấu hình riêng biệt (Auto-Write Config, TFES-Docs Override, Seed Suggestions, Article Shape Management) theo quyết định người dùng giữ nguyên 1 manifest feature thay vì tách nhỏ — quyết định được giữ nguyên khi mảng thứ 4 được thêm vào; cần xem lại nếu các mảng này phân kỳ đáng kể về ownership/độ phức tạp trong tương lai.
- `GET /settings/auto-write` không giới hạn admin (dùng `requireUser()`), khác với 6 endpoint còn lại trong feature này (đều `requireAdmin()`, bao gồm cả `GET /settings/article-shapes`) — hành vi thật (cho Editor đọc defaults) có chủ ý rõ ràng qua comment tại `src/app/api/settings/auto-write/route.ts:12-13`, không phải bug. Mô tả `_meta/manifest.yml:216-223` đã phản ánh đúng ngoại lệ này (đã sửa từ lần mine đầu tiên — xem Business Intent).
- Cache override TFES-Docs (`overrideCache`, TTL 30s) sống trong process — trên môi trường serverless nhiều instance (Vercel), 2 request có thể thấy dữ liệu lệch nhau tối đa ~30s sau khi save/reset trước khi `hydrateTfesOverrides` chạy lại (`src/lib/tfes/tfes-docs.ts:29-30,48-51`).
- Lỗi hydrate override bị nuốt dựa trên regex khớp message lỗi (`/TfesDocument|does not exist|P2021/i`) — nếu Prisma đổi format message trong tương lai, lỗi migrate thật có thể không còn được phát hiện đúng cách (`src/lib/tfes/tfes-docs.ts:63-69`).
- Whitelist `TFES_EDITABLE_DOCS` (13 file) là hardcode trong code — thêm/bớt file được phép sửa yêu cầu deploy lại, không có UI/API quản lý whitelist.
- Seed Suggestions không có cơ chế lưu lịch sử — mỗi lần gọi lại là 1 phiên search+LLM mới hoàn toàn tốn tiền/thời gian, không cache theo domain.
- `listShapeProfiles()` nuốt **mọi** lỗi khi đọc `ArticleShapeProfile` (không lọc theo pattern message như hydrate của TFES-Docs) rồi fallback về 9 profile mặc định in-memory — có thể che giấu sự cố DB thật (không chỉ riêng "bảng chưa migrate") mà client không có cách nào phát hiện (`src/lib/tfes/article-shape-manager.ts:97-104`).
- `PUT /settings/article-shapes` là upsert không version/optimistic-lock — 2 admin sửa đồng thời cùng 1 shape thì người lưu sau ghi đè hoàn toàn người lưu trước (kể cả `definitionJson`), không có cảnh báo xung đột (`src/lib/tfes/article-shape-manager.ts:203-232`).

## Changelog

> Sync Gate. Changelog mới nhất phải trỏ về `workdocs/<task>/` nếu doc cập nhật từ task/bug/feature cụ thể.

| Version | Date | Workdoc | Summary | Updated By |
|---|---|---|---|---|
| v1.0.0 | 2026-08-03 | — | Tạo tài liệu feature ban đầu (kb-synthesize, onboarding) | kb-generate |
| v1.0.1 | 2026-08-03 | — | Sửa citation `_meta/manifest.yml` lệch dòng (manifest bị sửa sau khi doc này được sinh) + cập nhật Business Intent/Known Limitations phản ánh đúng: mô tả manifest đã được đồng bộ với hành vi thật của `GET /settings/auto-write`, không còn là gap mở | kb-generate |
| v1.0.2 | 2026-08-03 | — | Sửa 2 lỗi factual do `/kb-audit` phát hiện: (1) logic xoá `lastError` bị đảo ngược — thực tế `enabled=false` GIỮ NGUYÊN `lastError`, các trường hợp khác mới xoá (`runner.ts:158`); (2) đếm sai whitelist `TFES_EDITABLE_DOCS` — thực tế 13 file (3 Prompts + 5 Domain Profiles + 5 Templates), không phải 12 | kb-audit fix |
| v1.1.0 | 2026-08-04 | — | Đồng bộ theo commit `550a4c69ef42` (từ `e486c531e0ef`): thêm mảng thứ 4 **Article Shape Management** vào feature này (giữ nguyên 1 manifest feature theo quyết định user — không tách feature riêng) — 2 endpoint mới `GET`/`PUT /settings/article-shapes` (`src/app/api/settings/article-shapes/route.ts`, cả 2 đều `requireAdmin()`, không có ngoại lệ Editor), logic quản lý + thuật toán chọn khung bài có trọng số tại `src/lib/tfes/article-shape-manager.ts`, model DB mới `ArticleShapeProfile` (`prisma/schema.prisma:300-317`, tự seed 9 khung mặc định từ `ARTICLE_SHAPES`). Cập nhật Business Intent, Actors/Roles, Main Flow (chú thích), APIs/Events/Jobs, Data Schema, Dependencies, Business Rules, Edge Cases, Code Map, Test/Verification, Known Limitations cho phù hợp | kb-generate |

<!-- END: feature-admin-settings -->
