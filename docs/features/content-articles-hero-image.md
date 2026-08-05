# Article Hero Image Management

> Source Commit: `liemch/contentwrite@550a4c69ef426c252663b0507fcc91ac1d6e624c`
> Scan Coverage: `src/app/api/articles/[id]/hero/route.ts`, `src/lib/image/hero.ts`, `src/lib/image/hero-prompt.ts`, `src/lib/image/gallery.ts`, `src/lib/image/suggest-briefs.ts`, `src/lib/nvidia.ts`, `src/lib/tfes/tfes-docs.ts`, `src/lib/access.ts`, `src/lib/auth.ts`, `src/components/article-image-studio.tsx`, `prisma/schema.prisma` (Article model), `prisma/sql/20260801_add_article_gallery_json.sql`
> Evidence: file inspection at `git rev-parse HEAD` = `550a4c69ef426c252663b0507fcc91ac1d6e624c` (repo root `liemch2/web`)
> Last Audited: 2026-08-04

<!-- BEGIN: feature-content-articles-hero-image -->

## Business Intent

Lets an editorial user attach illustration images (one "hero" cover image + up to 4 inline images) to an article without leaving the editor. It closes the loop from "article has text but no visuals" to "publish-ready with hero + inline art": an LLM proposes image briefs grounded in the article's actual thesis via a two-pass draft-then-critique flow (`src/lib/image/suggest-briefs.ts:54-165`), the user edits the proposed English prompt, then a text-to-image model renders it and the result is spliced back into the clean-publish markdown automatically (`src/lib/image/gallery.ts:96-157`). Value: removes the manual stock-photo hunt and keeps illustrations thematically anchored to the article instead of generic stock filler (explicit anti-cliché rule at `src/lib/image/suggest-briefs.ts:88`).

## Actors / Roles

| Actor / Role | Quyền / Trách nhiệm |
|---|---|
| Logged-in user (`requireUser()`, role `ADMIN` or `EDITOR` — `src/lib/auth.ts:96-113`, `prisma/schema.prisma:26-29`) | Must have a valid session; inactive users are rejected (`src/lib/auth.ts:103`) |
| Article owner (`EDITOR` role) | Can only act on hero/gallery of articles where `article.createdById === user.userId` (`src/lib/access.ts:12-27`) |
| `ADMIN` role | Bypasses ownership check, can act on any article (`src/lib/access.ts:16`) |
| NVIDIA NIM chat endpoint (external system) | Generates the image-brief JSON for the `suggest` action (`src/lib/nvidia.ts:266-310`) |
| NVIDIA FLUX.1-dev / fal.ai Qwen-Image (external systems) | Render the actual pixels for the `generate` action (`src/lib/image/hero.ts:116-238`) |

> No formal permission-key/RBAC system exists in this codebase (confirmed by reading `src/lib/access.ts` and `src/lib/auth.ts` in full) — access control here is just "authenticated" + "own article or admin".

## Main Flow

```mermaid
flowchart TD
    A[POST /articles/:id/hero] --> B{requireUser session valid?}
    B -- no --> E1[401 Unauthorized]
    B -- yes --> C[Load article by id]
    C -- not found --> E2[404 Not found]
    C -- found --> D{assertCanAccessArticle owner/admin?}
    D -- no --> E3[403 Không có quyền với bài này]
    D -- yes --> F{action}
    F -- suggest --> G1[hydrateTfesOverrides + suggestImageBriefs: article-map draft pass, then LLM visual-grounding critique pass]
    G1 --> H1[Return ephemeral slots JSON, no DB write]
    F -- remove --> G2[Filter gallery by imageId, re-inject markdown]
    G2 --> H2[prisma.article.update gallery + hero fields]
    F -- apply --> G3[Re-inject existing gallery into cleanPublish only]
    G3 --> H3[prisma.article.update cleanPublish]
    F -- generate --> G4{model flux/qwen valid and content present?}
    G4 -- no --> E4[400 validation error]
    G4 -- yes --> I[generateHeroImage: resolve prompt/alt, call FLUX or Qwen]
    I -- image call fails/blocked --> E5[400 with provider error message]
    I -- ok --> J[Merge new image into gallery, cap at MAX_ARTICLE_IMAGES]
    J --> K[injectGalleryIntoCleanPublish]
    K --> H4[prisma.article.update gallery + hero + cleanPublish]
    H1 --> Z[200 JSON response]
    H2 --> Z
    H3 --> Z
    H4 --> Z
```

## APIs / Events / Jobs

| Type | Method / Event / Job | Path / Topic | Mục đích | Payload / Notes |
|---|---|---|---|---|
| API | `POST` | `/articles/:id/hero` (`src/app/api/articles/[id]/hero/route.ts:21`) | `action: "suggest"` — propose 1–5 image briefs from article thesis | Body `{ action: "suggest", count? }` (default `count=3`, `route.ts:54`); response `{ slots: ImageBriefSlot[] }` (`route.ts:63`); not persisted |
| API | `POST` | `/articles/:id/hero` | `action: "generate"` — render + persist a hero or inline image | Body `{ action: "generate", model: "flux"\|"qwen", prompt?, alt?, conceptVi?, role?, afterHeadingIndex? }` (`route.ts:132-142`); response `{ article, hero, gallery, image }` (`route.ts:186`) |
| API | `POST` | `/articles/:id/hero` | `action: "remove"` — drop one image from the gallery | Body `{ action: "remove", imageId }`, 400 if `imageId` missing (`route.ts:67-69`); response `{ article, gallery }` |
| API | `POST` | `/articles/:id/hero` | `action: "apply"` — re-render existing gallery markers into `cleanPublish` without changing images | Body `{ action: "apply" }`; response `{ article, gallery }`; no caller found in current frontend (`src/components/article-image-studio.tsx`, grep confirms no `"apply"` usage outside the route) |
| External call | `POST` | `https://ai.api.nvidia.com/v1/genai/black-forest-labs/flux.1-dev` | FLUX.1-dev image render (default/first model option) | Called via `curl` subprocess, not the `openai` SDK (`src/lib/image/hero.ts:116-207`); requires `NVIDIA_API_KEY` |
| External call | `POST` | `https://fal.run/fal-ai/qwen-image` | Qwen-Image render (alt model) | Called via `curl` subprocess (`src/lib/image/hero.ts:209-238`); requires `FAL_KEY` / `FAL_API_KEY` |
| External call | `POST` | `{NVIDIA_BASE_URL}/chat/completions` (default `https://integrate.api.nvidia.com/v1`) | LLM call backing the `suggest` action's brief generation | Uses `openai` npm SDK (`^7.1.0`, `package.json:26`) pointed at NVIDIA NIM's OpenAI-compatible endpoint, model `openai/gpt-oss-120b` by default (`src/lib/nvidia.ts:13-36, 226-259`) |

`maxDuration = 180` is set for this route (`route.ts:195`), i.e. Vercel serverless function may run up to 180s — needed because `generate` synchronously waits on the image-render call.

## Data Schema

| Entity / Table | Trường khóa / quan trọng | Quan hệ / Notes |
|---|---|---|
| `Article` (`prisma/schema.prisma:47-100`) | `heroImageUrl`, `heroImageModel`, `heroImageAlt`, `heroPromptUsed` (String/Text, denormalized "current hero" snapshot) | Kept in sync with the first `role: "hero"` entry of `galleryJson` on every write path (`route.ts:73-83, 168-176`) |
| `Article.galleryJson` (Text, added by `prisma/sql/20260801_add_article_gallery_json.sql`) | JSON-encoded `GalleryImage[]`, capped at `MAX_ARTICLE_IMAGES = 5` (`src/lib/image/gallery.ts:3, 30-45`) | Parsed/serialized only through `parseGalleryJson`/`serializeGallery`; not a relational table — no FK, no Prisma model of its own |
| `Article.cleanPublish` (Text) | Markdown body; images are spliced in as `<!--pd-img:<id>-->\n![alt](url)` markers (`src/lib/image/gallery.ts:85-90, 96-157`) | Regenerated from `galleryJson` on every hero/gallery mutation — `cleanPublish` is a derived view, `galleryJson` is the source of truth for images |
| `Article.heroBrief` (Text) | Freeform brief text; rewritten with the new concept/prompt/alt when a `role: "hero"` image is generated with a `conceptVi` (`route.ts:177-183`) | Also read as a fallback prompt source when generating without an override (`src/lib/image/hero-prompt.ts:123-160`) |
| `Article.createdById` → `User.id` | FK, nullable (`prisma/schema.prisma:90-91`) | Drives the ownership check in `assertCanAccessArticle` (`src/lib/access.ts:12-27`) |

No dedicated `GalleryImage`/`HeroImage` DB table exists — the gallery is a JSON blob on `Article`, not a normalized entity.

## Dependencies

| Dependency | Loại | Mục đích | Tác động khi lỗi |
|---|---|---|---|
| NVIDIA FLUX.1-dev API (`ai.api.nvidia.com`) | 3rd-party (image generation) | Renders the actual image bytes for `model: "flux"` | Non-2xx or missing `NVIDIA_API_KEY` → thrown `Error`, caught by the route's top-level `try/catch` (`route.ts:22, 187-191`) and returned as `400 { error: message }`; a filtered/NSFW/empty-image result triggers one automatic retry with a generic topic-anchored fallback prompt before failing (`src/lib/image/hero.ts:187-206`) |
| fal.ai Qwen-Image API (`fal.run`) | 3rd-party (image generation) | Renders the actual image bytes for `model: "qwen"` | Missing `FAL_KEY`/`FAL_API_KEY`, non-2xx, or empty result URL → thrown `Error` → same top-level `catch` → `400`; no retry logic (unlike FLUX) (`src/lib/image/hero.ts:209-238`) |
| NVIDIA NIM chat-completions API, accessed via the `openai` npm SDK (`^7.1.0`, `package.json:26`) | 3rd-party (LLM / text, OpenAI-compatible API — **not** the actual pixel-generation call) | Powers the `suggest` action: produces the JSON list of image briefs (`promptEn`/`altVi`/`conceptVi`) that the user then edits and sends to `generate` — now issued as two sequential LLM calls per request: a draft pass grounded on a per-section article map, then a "visual grounding check" critique/rewrite pass (`src/lib/image/suggest-briefs.ts:54-165`, `src/lib/nvidia.ts:226-259`) | `chatCompletion()` retries transient 429/5xx/empty-content errors up to 2x with backoff, but timeouts are rethrown immediately (`src/lib/nvidia.ts:266-287`); on any unrecoverable failure of the first draft pass, `suggestImageBriefs` still falls back to a deterministic single-slot brief built from `extractArticleThesis()` rather than surfacing a raw LLM error (`src/lib/image/suggest-briefs.ts:144-156`); if only the second critique pass fails (e.g. timeout), the first-pass draft slots are silently kept instead (`src/lib/image/suggest-briefs.ts:138-142`) — so this dependency degrades gracefully at both stages instead of failing the request |
| Local disk / `public/generated/heroes/` (non-Vercel only) | Storage | Persists generated JPEGs to disk when not running on Vercel (`src/lib/image/hero.ts:262-278`) | Write failure silently falls back to embedding the image as a `data:` URL directly in the DB field instead of a file path (`src/lib/image/hero.ts:274-277`) |
| Prisma / Postgres (`Article` table) | DB | Persists gallery JSON, hero snapshot fields, and `cleanPublish` | Not caught specially — a `prisma.article.update` failure bubbles up to the generic `catch` and returns `400` with the error message (`route.ts:187-191`) |

## Business Rules

- Max 5 images per article, hero included: `MAX_ARTICLE_IMAGES = 5` (`src/lib/image/gallery.ts:3`); both `resolveGallery`/`parseGalleryJson` and every gallery-mutation path in the route slice to this cap (`src/lib/image/gallery.ts:37, 44`; `route.ts:157-163`).
- A `generate` request for `role: "inline"` is rejected with `400` once the gallery already has `MAX_ARTICLE_IMAGES` images and a hero exists (`route.ts:122-130`); generating a new **hero** is always allowed — it replaces the existing hero rather than adding to the count (`route.ts:156-160`).
- `generate` requires `model` to be exactly `"flux"` or `"qwen"`, else `400 "model phải là flux hoặc qwen"` (`route.ts:99-102`).
- `generate` requires at least one content anchor to build a prompt from — `heroBrief`, `cleanPublish`, `topic`, or an explicit `prompt` override — else `400` (`route.ts:104-117`).
- `remove` requires `imageId`, else `400 "Thiếu imageId"` (`route.ts:67-69`).
- On `remove`/`generate`, the denormalized `heroImage*` fields on `Article` are always resynced from the first `role: "hero"` gallery entry (or `null`/first-remaining image if no hero) so they never drift from `galleryJson` (`route.ts:73-83, 168-176`).
- Every gallery mutation regenerates `cleanPublish` by stripping old `<!--pd-img:*-->` markers and re-inserting the current gallery (`injectGalleryIntoCleanPublish`, `src/lib/image/gallery.ts:96-157`) — `cleanPublish` image placement is never hand-edited, only derived.
- Image-brief prompts from `suggestImageBriefs` are constrained against generic-stock clichés by an explicit ban list in the LLM instruction, now extended to also ban generic stock-tech objects (robot/server/chip/dashboard) unless the article's domain is actually about them (`src/lib/image/suggest-briefs.ts:87-88`), and the first suggested slot is always forced to `role: "hero"` (`src/lib/image/suggest-briefs.ts:158-162`).
- `suggestImageBriefs` now grounds its draft against a structured per-section "article map" (opening → each `##` section → ending takeaway) built by the new `extractArticleVisualContext` (`src/lib/image/hero-prompt.ts:46-88`), replacing the previous raw-clipped-excerpt context; inline briefs must anchor to a specific, distinct section via `afterHeadingIndex`, and the hero brief must express the article's central conflict/takeaway rather than just the title's nouns (`src/lib/image/suggest-briefs.ts:84-90`).
- After the first draft pass, `suggestImageBriefs` runs a second "visual grounding check" LLM pass that critiques/rewrites the candidate slots against the same anchoring rules; the rewritten slots are adopted only if the critique pass returns the same slot count, otherwise the original draft is kept unchanged (`src/lib/image/suggest-briefs.ts:109-143`).
- FLUX prompts are sanitized/grounded via `sanitizeFluxPrompt`/`resolveHeroPrompt`, which strip markdown, forbidden "no text/watermark/logo" phrasing, and generic-cliché text before falling back to a topic-anchored template (`src/lib/image/hero-prompt.ts:94-121, 201-214`).

> No linked REQ/BR document exists yet for this feature in `09-requirements/`. > TODO (cần Core/BA): xác nhận có cần tạo REQ/BR chính thức cho tính năng quản lý hero/gallery ảnh hay không.

## Edge Cases & Error Handling

| Case | Hành vi mong đợi | Notes |
|---|---|---|
| No session / expired cookie | `401 Unauthorized` via `AuthError` → `authErrorResponse` (`src/lib/auth.ts:96-100, 131-136`; `route.ts:188-189`) | Also covers a deactivated user (`user.active === false`, `src/lib/auth.ts:103`) |
| Article not found | `404 { error: "Not found" }` (`route.ts:45-47`) | Checked before the ownership check |
| Editor requests a hero action on another user's article | `403 "Không có quyền với bài này"` (`src/lib/access.ts:20-27`) | Admin bypasses this |
| `generate` with invalid/missing `model` | `400 "model phải là flux hoặc qwen"` (`route.ts:99-102`) | |
| `generate` with no content to ground a prompt | `400` with a Vietnamese hint to run Finalize / "Gợi ý từ bài" first (`route.ts:104-117`) | |
| Gallery already at cap and generating another inline image | `400 "Tối đa 5 ảnh / bài..."` (`route.ts:122-130`) | Hero regeneration is exempt |
| FLUX returns an all-black / near-empty image or a safety-filter rejection | Automatically retried once with a generic topic-anchored fallback prompt (`src/lib/image/hero.ts:187-206`); if the retry also fails, a descriptive `Error` is thrown ("FLUX trả ảnh rỗng/đen sau 2 lần...") | Detected via a crude byte-entropy heuristic, `isLikelyEmptyOrBlackImage` (`src/lib/image/hero.ts:42-52`) |
| `NVIDIA_API_KEY` unset | `Error("NVIDIA_API_KEY chưa được cấu hình")` thrown before any HTTP call, surfaces as `400` (`src/lib/image/hero.ts:117-118`) | Applies to both FLUX image gen and the NVIDIA chat-completions call used by `suggest` |
| `FAL_KEY`/`FAL_API_KEY` unset | `Error` thrown before any HTTP call for `model: "qwen"`, surfaces as `400` (`src/lib/image/hero.ts:211-215`) | |
| Image provider network failure / non-2xx | Route-level `catch` converts any thrown `Error` to `400 { error: message }` (`route.ts:187-191`); no automatic rollback needed since `prisma.article.update` hasn't run yet at that point | No retry for Qwen path; FLUX has the one black-image retry described above |
| Disk write fails on non-Vercel deploy | Silently falls back to a `data:` base64 URL stored directly in the DB text field (`src/lib/image/hero.ts:274-277`) | `data:` URLs are deliberately excluded from being spliced into `cleanPublish` markdown (`src/lib/image/gallery.ts:107, 122-126, 140`) — they stay attached to the gallery record only |
| `suggest` draft LLM call fails or returns unparseable JSON | Falls back to one deterministic thesis-anchored slot instead of erroring (`src/lib/image/suggest-briefs.ts:144-156`) | Request still returns `200` with `slots` |
| `suggest` visual-grounding critique pass (second LLM call) times out or errors | First-pass draft slots are used as-is; the critique failure is swallowed, not surfaced to the caller (`src/lib/image/suggest-briefs.ts:138-142`) | Only reachable when the first pass already produced ≥1 slot |
| `apply` action | Re-splices existing gallery into `cleanPublish` with no image change; only reachable by calling the API directly since no frontend code currently invokes it | > TODO (cần Core/BA): xác nhận `apply` có còn được UI nào khác dùng, hay là dead code cần dọn |

## Code Map

| Area | Path / Symbol | Trách nhiệm |
|---|---|---|
| Controller / API | `src/app/api/articles/[id]/hero/route.ts` — `POST` | Auth + ownership guard, action dispatch (`suggest`/`generate`/`remove`/`apply`), DB persistence, response shaping |
| Service / Logic | `src/lib/image/hero.ts` — `generateHeroImage`, `generateWithFlux`, `generateWithQwen`, `saveHeroImage` | Prompt resolution, calling the FLUX/Qwen image providers, saving the resulting image (disk or data URL) |
| Service / Logic | `src/lib/image/hero-prompt.ts` — `resolveHeroPrompt`, `sanitizeFluxPrompt`, `extractArticleThesis`, `extractArticleVisualContext` | Grounds/sanitizes the English image prompt and Vietnamese alt text against the article's real thesis; `extractArticleVisualContext` (new, `src/lib/image/hero-prompt.ts:46-88`) builds a per-section "article map" (opening → each `##` section → ending takeaway) consumed by `suggestImageBriefs` |
| Service / Logic | `src/lib/image/gallery.ts` — `resolveGallery`, `serializeGallery`, `injectGalleryIntoCleanPublish`, `MAX_ARTICLE_IMAGES` | Gallery model, the 5-image cap, and markdown splice/strip logic |
| Service / Logic | `src/lib/image/suggest-briefs.ts` — `suggestImageBriefs` | LLM-backed image-brief suggestion for the `suggest` action: draft pass grounded on the `extractArticleVisualContext` article map, then a second "visual grounding check" critique/rewrite pass, with a deterministic thesis-anchored fallback (`src/lib/image/suggest-briefs.ts:54-165`) |
| Service / Logic | `src/lib/nvidia.ts` — `chatCompletion`, `getClient` | `openai` SDK client wired to the NVIDIA NIM OpenAI-compatible chat endpoint; retry/timeout handling |
| Service / Logic | `src/lib/tfes/tfes-docs.ts` — `hydrateTfesOverrides` | Refreshes cached prompt/template overrides (used before `suggest` builds its system prompt) |
| Auth / Access | `src/lib/auth.ts` — `requireUser`; `src/lib/access.ts` — `assertCanAccessArticle` | Session validation and article-ownership authorization |
| Data / Entity | `prisma/schema.prisma` (`Article` model, lines 47-100); `prisma/sql/20260801_add_article_gallery_json.sql` | `galleryJson`/hero snapshot fields/`cleanPublish` storage |
| Frontend caller | `src/components/article-image-studio.tsx` | Client UI driving `suggest`/`generate`/`remove` (no current caller for `apply`) |
| Service doc | `services/web.md` | > TODO (cần Core/BA): confirm this path/anchor once the `web` service doc's hero/gallery section is filled in — not authored by this pass |

## Test / Verification

- Log in as an `EDITOR`, open an article you created, click "Gợi ý từ bài" (suggest) → expect: `slots` array returned, no DB write; request still succeeds `200` if the first draft LLM call fails entirely (deterministic fallback slot), and still succeeds with the draft's own slots if only the second visual-grounding critique call fails.
- Generate a hero image with `model: "flux"` → expect: `article.heroImageUrl`/`heroImageModel`/`heroImageAlt`/`heroPromptUsed` updated, `cleanPublish` contains a `<!--pd-img:...-->` marker, response `image.role === "hero"`.
- Generate 5 inline images then attempt a 6th `generate` with `role: "inline"` → expect: `400 "Tối đa 5 ảnh / bài..."`.
- Attempt any hero action on an article created by a different `EDITOR` user → expect: `403`.
- Call the route with an unauthenticated request (no session cookie) → expect: `401`.
- `remove` without `imageId` → expect: `400 "Thiếu imageId"`.
- > TODO (cần Core/BA): no automated test file was found under this scan coverage for `src/app/api/articles/[id]/hero/route.ts` — confirm whether integration tests exist elsewhere in the repo or need to be added.

## Known Limitations

- `apply` action has no current frontend caller (verified by `grep` over `src/components/article-image-studio.tsx` and the rest of `src/`) — likely leftover from an earlier UI flow.
- Image persistence on Vercel is a base64 `data:` URL stored inline in the Postgres `Text` column (`heroImageUrl`/`galleryJson`), not object storage — this can bloat row size for large images and was chosen only because `public/` isn't writable/persistent on Vercel serverless (`src/lib/image/hero.ts:258-264`).
- The black/empty-image detector (`isLikelyEmptyOrBlackImage`) is a heuristic byte-sampling check, not true image analysis — could false-positive/negative on legitimately dark or minimal images (`src/lib/image/hero.ts:41-52`).
- No formal permission-key/RBAC system — authorization is limited to "authenticated" + "own article or admin"; there is no per-action fine-grained permission (e.g. no separate "can generate images" permission distinct from "can edit article").
- Both external image providers are called via raw `curl` subprocess rather than an SDK (`postJsonCurl`, `src/lib/image/hero.ts:54-114`), which differs from the `openai`-SDK-based path used for the `suggest` action's chat call.

## Changelog

| Version | Date | Workdoc | Summary | Updated By |
|---|---|---|---|---|
| v1.0.0 | 2026-08-03 | — | Tạo tài liệu feature ban đầu (kb-synthesize, onboarding) | kb-generate |
| v1.0.1 | 2026-08-04 | — | Re-synced `e486c531`→`550a4c69` (no API surface change). `suggest` action now grounds briefs on a per-section "article map" (new `extractArticleVisualContext`, `src/lib/image/hero-prompt.ts:46-88`) instead of a raw clipped excerpt, and runs a second LLM "visual grounding check" critique/rewrite pass (`src/lib/image/suggest-briefs.ts:109-143`) before returning slots. Updated Main Flow, Business Rules, Dependencies, Edge Cases, Code Map, Test/Verification, and shifted all `hero-prompt.ts` line citations (+45 lines from the new function). | kb-generate |

<!-- END: feature-content-articles-hero-image -->
