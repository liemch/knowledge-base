---
stack: nextjs
language: nextjs-app-router
display: Next.js (App Router)
---

# Stack profile — Next.js (App Router)

> Read by the repo-local dev skills (`/add-feature`, `/update-feature`, `/implement-req`, `/verify`).
> Stack specifics for a Next.js App Router service; canonical flow lives in `_templates/repo-skills/`.
> Code is the source of truth — fix this profile if it drifts.

<!-- BEGIN: repo-specifics -->
- **Build:** `npm run build`
- **Test:** `npm test`
- **Lint:** `npm run lint`
- (auto-filled by `gen-repo-skills.py` from `package.json` scripts + package manager)
<!-- END: repo-specifics -->

## Verify (run before declaring a change done)

```bash
npm run lint && npm test && npm run build
```

## Layout

| Concern | Where |
|---------|-------|
| API route handlers | `src/app/api/**/route.ts` — one file per URL, exported `GET`/`POST`/`PUT`/`PATCH`/`DELETE` functions |
| Pages/screens | `src/app/**/page.tsx` — folder path *is* the URL; `[id]` = dynamic segment, `(group)` = route group (layout-only, not in the URL) |
| Layouts | `src/app/**/layout.tsx` |
| Reusable UI | `src/components/**` |
| Server-side logic / data access | `src/lib/**` (auth, db client, domain logic) — route handlers stay thin and call into here |
| Data model | `prisma/schema.prisma` (if the repo uses Prisma) |
| Types | co-located `*.types.ts`, or inline per route/component |

## Conventions

- One `route.ts` per URL; export one `async function <VERB>(request, { params })` per HTTP method it supports — do not use the `export const GET = ...` arrow form (the scanner's route-handler detector expects the `function` form).
- Route handlers stay thin: validate/auth-check, delegate to `src/lib/**`, return `NextResponse.json(...)`.
- Dynamic segments are folder names — `src/app/api/users/[id]/route.ts` serves `/api/users/:id`; params arrive as `{ params }: { params: Promise<{ id: string }> }` (await before use).
- Auth/permission checks are function calls at the top of the handler (e.g. `requireUser()`/`requireAdmin()`), not a declarative attribute — grep `src/lib/auth.ts` (or equivalent) for the actual gate names in this repo.

## How to add an endpoint / page

1. **Endpoint:** create `src/app/api/<resource>/route.ts` (or `[id]/route.ts` for a single-resource path); export the HTTP-verb function(s) needed; call into `src/lib/**` for the actual logic.
2. **Page:** create `src/app/<route>/page.tsx`; compose UI from `src/components/**`; fetch data via a Server Component `await` or a client hook, per the repo's existing pattern.
3. Add/extend Prisma models in `prisma/schema.prisma` if new persisted data is needed; run the repo's migrate script.
4. Add a test alongside the change if the repo has a test runner configured (see repo-specifics — many App Router repos ship without one; confirm before assuming Jest/Vitest).
5. `npm run lint && npm run build` (and `npm test` if configured).

## Where tests go

No test runner is assumed by default — check `package.json` `scripts.test` and `devDependencies` (Jest/Vitest/Playwright) before writing one; place new tests to match whatever convention already exists in the repo (co-located `*.test.ts(x)` is most common).

## Known scanner limitations (for whoever tunes `_meta/config/scan-config.yml`)

- Only the `export async function <VERB>(...)` route-handler form is detected; the `export const <VERB> = ...` arrow form is not (see `kb_tools/scanners/regex_scanners.py` `NEXT_ROUTE_HANDLER_RE`).
- No permission-string extraction — App Router has no standard declarative permission-attribute convention; auth is ad-hoc function calls (`requireAdmin()` etc.), which the scanner does not attempt to parse. Document the actual auth model by hand in the service doc.
- `api_dir` (default `src/app/api`) and `pages_dir` (default `src/app`) are configurable per service in `scan-config.yml` if a repo uses a non-default app directory (e.g. a `src/` root without `app/`, or a monorepo with multiple Next.js apps).
