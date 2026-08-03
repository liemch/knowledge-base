---
type: security
title: Security & Permissions
description: Authentication, authorization, token lifecycle, secrets handling, and
  the permission tree.
tags:
- security
- auth
- permissions
- secrets
audience: auth/permission authors, security reviewers
updated: '2026-08-03'
---
# Security & Permissions — ContentWrite (ContentTechhub)

> Authentication, authorization, token lifecycle, secrets handling, permission tree.
>
> **Audience:** Anyone touching auth/permission code; security reviewers; whoever runs `/security-review`.
>
> **Scope note (read first):** `ContentWrite` is a single-service monolith (`web`, Next.js 16 App Router). There is **no formal permission-key catalog** in this codebase (confirmed: `grep -rn "Permission" web/src` → 0 matches, git HEAD `e486c531e0ef1ade0091891ada594920de23fd1e`). Authorization is coarse role-based (2 roles) plus one non-user bearer-token mechanism for the cron trigger. Sections below that would normally describe a permission tree instead describe this reality; do not invent a `Resource.Action` catalog that doesn't exist in code.

<!-- ─────────────────────────────────────────────────────────────────
     HOW TO FILL THIS FILE
     This file answers:
       (1) How does the system know WHO is calling?      → §2 Authentication
       (2) How does it know what they're ALLOWED to do?  → §3 Authorization
       (3) How are tokens minted, refreshed, revoked?    → §4 Tokens
       (4) Where do secrets live?                         → §5 Secrets
       (5) What sensitive data does the system handle?    → §6 Data classification
       (6) The full permission tree                       → §7 Permissions
     ───────────────────────────────────────────────────────────────── -->

## 1. Threat model (one paragraph)

The system handles: bcrypt-hashed user passwords, stateless session JWTs (cookie-borne), editorial content (article drafts/published text, some auto-generated), and outbound API keys to third-party AI services (NVIDIA NIM, Tavily, fal.ai). There is no PII beyond `User.email`/`User.name` — no customer data, no payment data. Evidenced risks worth flagging (not a formal threat model, see TODO below):

- **Shared signing secret**: `SESSION_SECRET` falls back to `ADMIN_PASSWORD` if unset, so the same secret can serve both JWT signing and the bootstrap-admin password (`web/src/lib/auth.ts:17-23`). A leak of one compromises the other.
- **No login rate-limiting / lockout**: `POST /api/auth/login` has no brute-force protection in-app (`web/src/app/api/auth/login/route.ts:9-52` — confirmed by direct read, no attempt counter or delay logic present).
- **Cron endpoint dev-mode bypass**: `/api/cron/auto-write` allows unauthenticated calls whenever `CRON_SECRET` is unset AND `NODE_ENV !== "production"` (`web/src/app/api/cron/auto-write/route.ts:6-9`) — safe only if that env combination never occurs in a reachable deployment.
- **No server-side session revocation**: sessions are stateless JWTs with a 7-day TTL; deactivating a user only blocks routes that call `requireUser()`, not routes/pages that only call `getSession()`/`verifySession()` (`web/src/lib/auth.ts:68-113`, see `docs/features/auth-session.md` Known Limitations).

> TODO (cần Core/Security): no formal threat model, compliance requirement (e.g. GDPR/PII policy), or security review cadence exists for this project yet — the above is a code-derived risk list, not a signed-off threat model. Needs Security/BA to state what's explicitly out of scope (e.g. nation-state actors, supply-chain) and set a review cadence.

## 2. Authentication

### 2.1 Mechanisms

| Mechanism | Used by | Notes |
|-----------|---------|-------|
| Password + JWT session cookie | All human users (web UI + direct API callers) | `jose` `SignJWT`/`jwtVerify`, HS256, cookie name `cth_session` (`web/src/lib/auth-cookie.ts:2`, `web/src/lib/auth.ts:1-2,42-51`) |
| `CRON_SECRET` bearer token | Vercel Cron trigger only (`GET`/`POST /api/cron/auto-write`) | **Not a user role** — a static shared-secret header check, separate from `requireUser`/`requireAdmin` (`web/src/app/api/cron/auto-write/route.ts:4-16`) |
| SSO / OIDC | Not implemented | — |
| API key (inbound, service-to-service) | Not implemented — no external caller authenticates to this app via API key | — |
| OTP / 2FA | Not implemented | — |

There is no self-service sign-up: all `EDITOR`/`ADMIN` accounts are created by an existing `ADMIN` via `POST /api/users` (see `docs/features/admin-users.md`), except the very first `ADMIN`, which is bootstrap-seeded from env (`ensureBootstrapAdmin`, `web/src/lib/auth.ts:139-185`).

### 2.2 Sign-in flow

```mermaid
sequenceDiagram
  participant U as Browser
  participant MW as Edge Middleware (src/middleware.ts)
  participant API as POST /api/auth/login
  participant DB as Postgres (User)

  U->>API: { email, password }
  API->>API: ensureBootstrapAdmin() (seed ADMIN if DB empty)
  API->>DB: findUnique({ email })
  API->>API: bcrypt compare(password, passwordHash)
  alt invalid credentials or user.active=false
    API-->>U: 401 "Email hoặc mật khẩu không đúng"
  else valid
    API->>API: SignJWT { sub, email, role, name } HS256, exp 7d
    API-->>U: Set-Cookie cth_session (httpOnly, sameSite=lax, 7d) + 200 { user }
  end
  U->>MW: subsequent requests (cookie attached)
  MW->>MW: jwtVerify(token, secret)
  MW-->>U: 401 JSON (API path) or redirect /login (page) if invalid
```

Real evidence: `web/src/app/api/auth/login/route.ts:9-52`, `web/src/lib/auth.ts:36-61,139-185`, `web/src/middleware.ts:18-56`. Full sequence + edge cases already documented in `docs/features/auth-session.md` (Main Flow, Edge Cases & Error Handling) — this diagram is a condensed pointer, not a duplicate source of truth.

### 2.3 Account lockout

> TODO (cần Core/Security): not implemented. No consecutive-failed-attempt counter, no lockout, no admin-override unlock action exists in code (verified by reading `web/src/app/api/auth/login/route.ts` in full — no such logic). Confirm with Security whether this is an accepted risk (e.g. mitigated by a WAF/reverse proxy outside this repo) or a gap to fix.

## 3. Authorization

### 3.1 Model

- **Role-based only** — exactly two roles, `ADMIN` and `EDITOR`, defined by the `UserRole` enum (`web/prisma/schema.prisma:26-29`). There is **no fine-grained permission-key system**: no `Permission.Resource.Action` string catalog, no permission table, no `[Authorize(Permission = "...")]`-style attribute. Confirmed by `grep -rn "Permission" web/src` → 0 matches.
- Enforcement is two plain async guard functions in `web/src/lib/auth.ts`:
  - `requireUser()` (`web/src/lib/auth.ts:96-113`) — any authenticated, `active=true` user (either role); re-queries the DB by `session.userId` on every call (does not trust the JWT payload's role/active alone).
  - `requireAdmin()` (`web/src/lib/auth.ts:115-121`) — calls `requireUser()` then checks `role === UserRole.ADMIN`, else throws `403`.
- A third, unrelated mechanism gates one endpoint outside the role system entirely: `authorizeCron()` bearer-token check for `CRON_SECRET` (`web/src/app/api/cron/auto-write/route.ts:4-16`) — this is a service-to-service shared secret, not a `SessionUser`/role at all.
- **Inheritance:** none — `ADMIN` is not "EDITOR + more" as a data model; each route handler independently decides whether `requireUser()` or `requireAdmin()` applies.

### 3.2 Enforcement points

| Layer | How |
|-------|-----|
| Edge Middleware (`web/src/middleware.ts:18-56`) | Verifies the session **JWT is present and valid** (signature + expiry) for every path except the whitelist below. Does **not** check role and does **not** re-query the DB for `active` — that only happens inside `requireUser()`. |
| Route handler (`src/app/api/**/route.ts`) | Each handler calls `requireUser()` or `requireAdmin()` at the top of the function body (plain function call, not a decorator/attribute) — e.g. `web/src/app/api/users/route.ts` calls `requireAdmin()`; `web/src/app/api/articles/route.ts:17` calls `requireUser()`. This is the actual authorization boundary. |
| Cross-service / gRPC | N/A — single monolith service, no internal RPC. |
| UI (client) | `src/app/settings/page.tsx:60-63` redirects non-`ADMIN` users away from the Settings page client-side — UX only, **not** a security boundary; the underlying API routes (e.g. `/api/settings/tfes-docs`) still enforce `requireAdmin()` server-side independently. |

> The UI redirect is for UX only. Every action is (and must remain) re-checked server-side via `requireUser`/`requireAdmin`.

**Public paths (no auth at all):** `web/src/middleware.ts:5-10` whitelists exactly 4 paths from the JWT check: `/login`, `/api/auth/login`, `/api/health/integrations`, `/api/cron/auto-write`. Of these, only `GET /api/health/integrations` is a genuinely open, unauthenticated API endpoint with no auth check anywhere (`web/src/app/api/health/integrations/route.ts:6-19` — no `requireUser`/`requireAdmin`/secret check at all; used for external monitoring/dashboards). `/api/auth/login` is public by necessity (that's how a session is created). `/api/cron/auto-write` is whitelisted at the middleware layer (which only knows about session cookies) but is **not actually open** — the route handler itself enforces the separate `CRON_SECRET` bearer check (`web/src/app/api/cron/auto-write/route.ts:4-16`); see §3.1.

**Endpoint → role summary** (36 endpoints total across 11 features; full per-endpoint detail lives in each feature doc, cited below — this table only summarizes at the bounded-context level per `_meta/manifest.yml#features`):

| Feature (manifest id) | Role required | Feature doc |
|---|---|---|
| `auth.session` | none (self-service: login/logout/me) | `docs/features/auth-session.md` |
| `content.articles-crud`, `content.articles-workflow`, `content.articles-hero-image` | `requireUser` (any role) + row-level ownership, see §3.3 | `docs/features/content-articles-crud.md`, `content-articles-workflow.md`, `content-articles-hero-image.md` |
| `content.digests`, `content.series` | `requireUser` (any role) | `docs/features/content-digests.md`, `content-series.md` |
| `content.editorial-memory` | `requireUser` (any role); ADMIN sees system-wide metrics, others see only their own | `docs/features/content-editorial-memory.md` |
| `content.auto-write` | `POST /auto-write/run`, `/auto-write/tick`: `requireAdmin`. `GET`/`POST /cron/auto-write`: `CRON_SECRET` bearer (not a user role) | `docs/features/content-auto-write.md` |
| `admin.users` | `requireAdmin` (all 4 endpoints) | `docs/features/admin-users.md` |
| `admin.settings` | `requireAdmin`, **except** `GET /settings/auto-write` which only needs `requireUser` | `docs/features/admin-settings.md` |
| `ops.health` | `GET /health/integrations`: none (public). `GET /health/tavily`: `requireUser`/`verifySession` (any role) | `docs/features/ops-health.md` |

### 3.3 Row-level access

Unlike a department/tenant model, the only row-level rule in this codebase is **article ownership**, implemented in `web/src/lib/access.ts`:

| Resource | Visibility rule | Implemented in |
|----------|-----------------|-----------------|
| `Article` (list) | `ADMIN` sees all articles; `EDITOR` sees only articles where `createdById === user.userId` | `editorialWhere()`, `web/src/lib/access.ts:84-87` — applied as a Prisma `where` filter, e.g. `web/src/app/api/articles/route.ts:17-20` |
| `Article` (single-resource: read/update/delete/actions/hero) | `ADMIN` can access any article; `EDITOR` only their own (`article.createdById === user.userId`), else `403 "Không có quyền với bài này"` | `canAccessArticle()` / `assertCanAccessArticle()`, `web/src/lib/access.ts:12-27` — called from `web/src/app/api/articles/[id]/route.ts:20,38,122`, `.../[id]/actions/route.ts:26`, `.../[id]/hero/route.ts:48` |
| `Article` creation quota | Per-user daily limit (`User.dailyArticleLimit`, default 3 for `EDITOR` / 20 for `ADMIN`), Vietnam-timezone day boundary | `assertCanCreateArticle()`/`getQuotaInfo()`, `web/src/lib/access.ts:45-82` |

No other resource (`Series`, `Digest`, `AutoWriteConfig`, `TfesDocument`) has a row-level ownership filter — those are `requireUser`/`requireAdmin` gated at the "any authenticated user of that role" level with no per-row restriction (confirmed: no `createdById`-style `where` filter found in their route handlers).

## 4. Tokens

### 4.1 Session JWT

| Field | Value |
|-------|-------|
| Algorithm | `HS256` (`web/src/lib/auth.ts:48`) |
| Issuer / Audience | Not set (`jose` `SignJWT` call sets no `iss`/`aud` claim — `web/src/lib/auth.ts:42-51`) |
| Expiration | `7d` (`web/src/lib/auth.ts:50`), matching cookie `maxAge: 60*60*24*7` (`web/src/lib/auth.ts:59`) |
| Claims | `sub` (userId), `email`, `role`, `name` (`web/src/lib/auth.ts:42-47`) |
| Signing key | `process.env.SESSION_SECRET`, falling back to `process.env.ADMIN_PASSWORD` if unset (`web/src/lib/auth.ts:17-23`) — see §1 for the risk this fallback introduces. No rotation mechanism in code. |

### 4.2 Refresh token

Not implemented — there is no separate refresh token. The session JWT itself lives 7 days with no renewal-before-expiry flow; the user simply re-logs-in after expiry (evidenced by absence of any `/auth/refresh` endpoint in `_meta/manifest.yml#features` or `web/src/app/api/auth/`).

### 4.3 Logout

- Client: browser drops the cookie once the server instructs deletion.
- Server: `destroySession()` deletes the `cth_session` cookie (`web/src/lib/auth.ts:63-66`, `web/src/app/api/auth/logout/route.ts`). There is **no server-side denylist/revocation** — a copy of the JWT taken before logout would still verify successfully against `jwtVerify` until its natural 7-day expiry if replayed (mitigated only for `requireUser()`-gated routes if the account is also deactivated, since that path re-queries `User.active`; not mitigated for `getSession()`/`verifySession()`-only call sites). See `docs/features/auth-session.md` § Known Limitations.

## 5. Secrets

Real env vars used by `web` (names/purpose only — no values are recorded here; see `web/.env.example` for the placeholder file, and `.env.local`/`.env` which are git-ignored and read-blocked):

| Var | Purpose | Where used |
|---|---|---|
| `DATABASE_URL` | Postgres connection string (Prisma) | `web/prisma/schema.prisma:6-8` (datasource), Prisma client init |
| `SESSION_SECRET` | HS256 signing/verification key for session JWT | `web/src/lib/auth.ts:17-23`, `web/src/middleware.ts:12-16` (duplicated, not shared import — see §1 risk) |
| `ADMIN_PASSWORD` | Password for the bootstrap first-`ADMIN` account; **also the fallback JWT secret** if `SESSION_SECRET` is unset | `web/src/lib/auth.ts:17-23,139-185` |
| `ADMIN_EMAIL` | Email for the bootstrap first-`ADMIN` account (optional, defaults to `admin@local`) | `web/src/lib/auth.ts:140` |
| `CRON_SECRET` | Bearer-token shared secret Vercel Cron sends to authorize `/api/cron/auto-write` | `web/src/app/api/cron/auto-write/route.ts:4-16`, configured schedule in `web/vercel.json` (`"path": "/api/cron/auto-write", "schedule": "0 2 * * *"`) |
| `NVIDIA_API_KEY`, `NVIDIA_BASE_URL`, `NVIDIA_MODEL`, `NVIDIA_REASONING_EFFORT`, `NVIDIA_TIMEOUT_MS`, `NVIDIA_USE_CURL` | Outbound call credentials/config to NVIDIA NIM (article writing model, health-check `pingNvidia`) | `web/src/lib/nvidia.ts`, `web/src/app/api/health/*` |
| `TAVILY_API_KEY` | Outbound call credential to Tavily web-search API (AI-TFES research step, health-check `pingTavily`) | `web/src/lib/search.ts` |
| `FAL_KEY` / `FAL_API_KEY` | Outbound call credential to fal.ai (hero image generation, e.g. Qwen-Image model) | hero image generation path |
| `HERO_STORE` | Config for where generated hero images are persisted (not a credential value itself, but treat the destination as needing its own access control — not verified further in this pass) | referenced in hero image code path |

Rules:

- Never commit secrets — `.env`, `.env.local`, `.env.production`, `.env.staging` and vendor SDK JSONs are read-blocked at the Claude Code layer in `.claude/settings.json`.
- `web/.env.example` holds non-functional placeholder values only (no real credentials) — safe to commit.
- Rotating a secret without notifying consumers is a P1 incident.

> TODO (cần Core/Security): no documented rotation cadence or secret-store (Vault/KMS) exists for this project — env vars are managed directly in Vercel project settings per the `.env.example` comments. Confirm with Security/DevOps whether a formal rotation policy is required.

## 6. Data classification

| Class | Examples | Encryption at rest | Encryption in transit | Logging allowed |
|-------|----------|--------------------|------------------------|-----------------|
| Public | Published articles/digests once `status=PUBLISHED` | DB-default (Postgres) | TLS (Vercel) | yes |
| Internal | Draft/unpublished article content, `Series`, `AutoWriteConfig`, `TfesDocument` | DB-default | TLS | yes |
| Confidential | `User.email`, `User.name` | DB-default (no column-level encryption found) | TLS | avoid logging raw email where possible |
| Restricted | `User.passwordHash` (bcrypt, 10 rounds — `web/src/lib/auth.ts:8,25-27`), session JWT/cookie value, `SESSION_SECRET`/`ADMIN_PASSWORD`/`CRON_SECRET`/API keys | hashed (password) / not-at-rest (JWT is transient) / env-managed (secrets) | TLS | never |

> TODO (cần Core/BA/Security): the classification above is inferred from the schema and code (no column-level encryption or explicit data-classification policy exists in the codebase) — needs sign-off on whether `User.email`/`name` require stricter handling (this is a Vietnamese editorial team's internal tool, not evidenced to hold customer/consumer PII, but that assumption should be confirmed).

## 7. Permissions

> This project has **no permission-key catalog** to document — see the scope note at the top of this file. What follows is the actual, complete authorization surface instead of a tree that doesn't exist in code.

### 7.1 The real model

```
ContentWrite (single service: web)
├── Role: ADMIN   — full access to every endpoint; requireAdmin() passes; requireUser() passes
├── Role: EDITOR  — passes requireUser(); fails requireAdmin() with 403; row-scoped to own Article rows (§3.3)
└── CRON_SECRET   — separate bearer-token mechanism for /api/cron/auto-write only; not a role, not a SessionUser, checked independently of requireUser/requireAdmin (web/src/app/api/cron/auto-write/route.ts:4-16)
```

There is no `.View`/`.ViewAll`/`.ManageEmployee`-style suffix system, no "most-broad-granted-wins" rule to apply, and no permission key format to define — every route handler makes a binary `requireUser()` vs `requireAdmin()` (vs, for exactly one route, `CRON_SECRET`) decision, enumerated in full in §3.2's endpoint table.

### 7.2 If a permission-key system is introduced later

> TODO (cần Core/BA): if the product grows beyond 2 roles (e.g. a third role, or per-resource grants beyond article ownership), this section is where that design should be recorded — not evidenced in code today, so nothing is invented here.

## 8. Auditing

No audit log exists for authentication or authorization events in this codebase:

- No login/logout/failure event log table or stream was found (`web/src/app/api/auth/login/route.ts`, `web/src/lib/auth.ts` — no write to any audit table on success or failure).
- No permission-protected mutation audit trail — e.g. `admin.users` actions (create/update role/reset password/soft-delete) are not logged anywhere beyond the standard `updatedAt` column (confirmed in `docs/features/admin-users.md` § Known Limitations: "Không có audit log riêng cho hành động quản trị user").

> TODO (cần Core/BA/Security): confirm whether an audit trail is required (who changed whose role/password/active-status, and login attempt history) — this is a real gap, not a doc gap.

## 9. Common pitfalls

Real, code-evidenced pitfalls in this codebase (not generic boilerplate):

- **Mislabeled error status**: several route handlers (`web/src/app/api/users/route.ts:91-95`, `web/src/app/api/users/[id]/route.ts:86-90,121-125`) catch *any* thrown error (including plain Prisma/DB errors, not just `AuthError`) and respond `401 "Unauthorized"` — a DB constraint or connection failure looks identical to an auth failure to the client. When adding new admin routes, only map `AuthError` to its own status (via `authErrorResponse`, `web/src/lib/auth.ts:131-136`) and let unexpected errors surface as `500`.
- **Duplicated `getSecret()` logic**: `web/src/middleware.ts:12-16` reimplements the same `SESSION_SECRET`/`ADMIN_PASSWORD` fallback logic as `web/src/lib/auth.ts:17-23` instead of importing it (it can't import `web/src/lib/auth.ts` directly because that file pulls in Prisma/bcrypt, which aren't Edge-runtime-safe — hence the separate edge-safe `web/src/lib/auth-cookie.ts`). If the fallback rule ever changes, both places must be updated together.
- **Trusting JWT payload over DB state**: `requireUser()` deliberately re-queries `User` by `session.userId` rather than trusting the JWT's `role`/`active` claims (`web/src/lib/auth.ts:96-113`) — any new auth helper should follow this pattern, not add a shortcut that trusts the token alone.
- **UI role gates are not security boundaries**: `src/app/settings/page.tsx:60-63`'s client-side ADMIN redirect protects UX, not the API — every new admin-only UI panel must have its backing endpoint independently call `requireAdmin()`.

## 10. Pointers

- Full endpoint-level authorization detail already documented per feature: `docs/features/auth-session.md`, `docs/features/admin-users.md`, `docs/features/admin-settings.md`, `docs/features/ops-health.md`, `docs/features/content-articles-crud.md`, `docs/features/content-articles-workflow.md`, `docs/features/content-articles-hero-image.md`, `docs/features/content-auto-write.md`, `docs/features/content-digests.md`, `docs/features/content-series.md`, `docs/features/content-editorial-memory.md`.
- Service overview: `services/web.md`.
- Manifest (endpoint ↔ role ↔ feature index): `_meta/manifest.yml#features`.
- No `diagrams/auth.md` or `diagrams/identity.md` exists yet (`diagrams/` currently only has `README.md`/`_template.md`) — create from `diagrams/_template.md` if a dedicated visual is needed; the condensed sequence in §2.2 above and the full one in `docs/features/auth-session.md` may already suffice.
