# Playbook — Add a backend feature (entity + CRUD)

> End-to-end checklist for adding a new entity + CRUD endpoints to the `web` service.
>
> **This project is a single Next.js 16 App Router monolith — there is no Domain/Application/
> Infrastructure layering, no DI container, no repository interfaces, no permission-key registry,
> and no DTO mapping layer.** `03-conventions.md §1` documents this as the accepted, evidenced
> reality (route handlers hold both HTTP translation and business logic directly). The steps below
> describe *this* architecture, not a generic layered-service template — don't introduce a
> `*.Domain`/`*.Application`/`*.Infrastructure` split for a new feature; it would be inconsistent
> with every existing route in this codebase.

## 0. Before you start

- [ ] Confirm the entity belongs to ONE bounded context (`04-business-domain.md`) — there's only
      one service (`web`), but bounded contexts are still a real labeling convention worth keeping
      consistent (`_meta/manifest.yml#bounded_contexts`).
- [ ] Read `03-conventions.md` §1 (Layering), §3 (HTTP route prefix), §5 (Error handling) — these
      three sections are what a newcomer can't infer from a single file alone.
- [ ] Read `services/web.md` for existing patterns in the bounded context you're extending.
- [ ] If this implements a requirement, locate it in `09-requirements/backlog/REQ-NNNN-*.md` and
      capture the REQ id — but note this project has no REQs written yet as of this KB's onboarding
      (`09-requirements/backlog/` is empty scaffold), so this step is usually n/a today.

## 1. Route handler — HTTP boundary + business logic together

**Where:** `src/app/api/<resource>/route.ts` (or `src/app/api/<resource>/[id]/route.ts` for a
single-resource path). One file per URL; export one `async function GET/POST/PATCH/PUT/DELETE(...)`
per HTTP method it needs (see `_meta/stack-profiles/nextjs.md` for the Next.js App Router
route-handler convention this scanner/detector expects).

What to add, in the standard shape (`03-conventions.md §5`):

```ts
export async function POST(request: NextRequest) {
  try {
    const user = await requireUser();               // or requireAdmin()
    // ... business logic — validate body, call src/lib/<domain>/ if the logic is
    //     substantial, or write to Prisma directly if it's simple CRUD ...
    return NextResponse.json({ ...payload });
  } catch (error) {
    const res = authErrorResponse(error);
    if (res) return res;
    return NextResponse.json({ error: "Unauthorized" }, { status: 401 });
  }
}
```

- **No separate application-service/use-case layer** — the route handler itself resolves input,
  calls the auth guard, does the work, and shapes the JSON response. This is accepted for this
  codebase's size (`03-conventions.md §1`); don't retrofit a service layer for one new feature.
- **No DTO/mapping layer** — return the Prisma row (or a `select`-shaped subset) directly, unless
  the row contains something that must never leave the server (the one existing precedent is
  `publicUser()` in `src/app/api/users/route.ts:6-24`, which strips `passwordHash`).
- Auth: gate with `requireUser()` (any active user) or `requireAdmin()` (admin-only) from
  `src/lib/auth.ts`, and `assertCanAccessArticle`-style ownership checks from `src/lib/access.ts`
  if the resource has per-user ownership (see `04-business-domain.md §2` BR-001 for the existing
  pattern). There is no permission-key system to register a key into (`07-security-permissions.md
  §7`) — a route either requires no auth, `requireUser()`, or `requireAdmin()`; that's the entire
  authorization surface today.
- Route path: flat `/api/<resource>`, no version prefix, plural noun for collections, action-style
  sub-resources as a path segment disambiguated by an `action` body field for multi-verb endpoints
  (`03-conventions.md §3`).

## 2. Domain logic (only if it's substantial)

**Where:** `src/lib/<domain>/` (e.g. `src/lib/tfes/`, `src/lib/auto-write/`, `src/lib/image/`) — one
folder per capability, not per entity. Domain modules import Prisma directly via
`import { prisma } from "@/lib/db"` (`03-conventions.md §1`) — there's no domain/infra split to
preserve. Only pull logic out of the route handler into here if it's genuinely reusable or complex
enough to warrant it (e.g. a multi-step pipeline); trivial CRUD stays inline in the route handler.

## 3. Schema change (if the feature needs one)

See [`./add-migration.md`](./add-migration.md) — this project edits `prisma/schema.prisma`
directly and applies via `prisma db push`, not a generated migration file.

## 4. Frontend (if the feature needs a page)

**Where:** `src/app/<route>/page.tsx` (folder path = URL, per Next.js App Router convention) +
`src/components/*.tsx` (flat, kebab-case, NOT grouped into per-feature folders — `03-conventions.md
§1` Frontend). No central API-error interceptor exists; components `await fetch(...)` and branch on
`res.ok`/`body.error` themselves — follow that pattern rather than introducing a shared one.

## 5. Tests

**No automated test suite exists in this project** (`03-conventions.md §7`) — `find . -name
"*.test.ts*"` returns zero files, no test runner is a `package.json` dependency. The actual
regression gate today is `next build`'s TypeScript typecheck (`strict: true`) plus `eslint`. Don't
add a test file for a new feature unless the team has since decided to introduce a framework
(check `03-conventions.md §7`'s `TODO` first — if it's still open, match the codebase's current
no-test-suite reality rather than unilaterally introducing one).

## 6. Knowledge base updates (in the same PR)

- [ ] Append the feature to `_meta/manifest.yml#features` — id, `bounded_context`, `owner_service:
      web`, `endpoints`, `permissions` (leave `[]` — see §1 above), `knowledge_anchors`.
- [ ] Add `docs/features/<slug>.md` (or extend an existing one if this is a small addition to an
      existing feature) following `docs/benchmark.md`'s rubric.
- [ ] Update `services/web.md` — the `<!-- BEGIN: scan-* -->` blocks regenerate via
      `_meta/scripts/scan-code.py` (do not hand-edit them); human-maintained sections (§9-14) may
      need a note if the feature changes an external client, main flow, or edge case.
- [ ] If the feature has a non-trivial flow, add a diagram to `diagrams/<module>.md` (see
      `diagrams/editorial-workflow.md` for the existing pattern) and add a section to `05-flows.md`
      if it's a top-level user/system flow.
- [ ] If this changed an aggregate's fields or a bounded context's business rules, update
      `04-business-domain.md`.
- [ ] If from a REQ (see §0): update `09-requirements/backlog/REQ-NNNN-*.md` `status:
      in-development → done` and add the REQ id to `feature.requirement_ids` in the manifest.
- [ ] Append a line to `CHANGELOG.md [Unreleased]`.

## 7. Validate before commit

```bash
./_meta/scripts/validate-manifest.sh
npm run build   # prisma generate && prisma db push && next build — package.json:8
npm run lint    # eslint — package.json:12
```

There is no test command to run — see §5.

## 8. PR checklist

- [ ] Route handler follows the `requireUser()`/`requireAdmin()` + `authErrorResponse()` pattern
      (or documents why it's one of the two existing exceptions — `03-conventions.md §10`).
- [ ] Schema change (if any) applied via `prisma db push`, reviewed for backward compatibility
      (`add-migration.md §0`).
- [ ] No new `new PrismaClient()` call — always `import { prisma } from "@/lib/db"`.
- [ ] Knowledge base updated (§6).
- [ ] CHANGELOG updated.
