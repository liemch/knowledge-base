---
type: flow
title: End-to-End Flows
description: Sequence-level documentation of the major user / system flows, hop by
  hop.
tags:
- flows
- sequences
- end-to-end
audience: engineers debugging a scenario
updated: '2026-08-03'
---
# End-to-End Flows — ContentWrite (ContentTechhub)

> Sequence-level documentation of the major user / system flows. Each flow walks from the entry point (HTTP request, cron, event) through every service it touches.
>
> **Audience:** Engineers debugging a specific scenario. When something breaks, this file should let you find the failing hop in under five minutes.
>
> **Scope note (read first):** `ContentWrite` is a single-service monolith (`web`) — every flow below is entirely in-process (HTTP handler → `src/lib/**` → Prisma → Postgres, plus outbound calls to NVIDIA NIM/Tavily/fal.ai). There is no gateway, no event bus, and no notification system, so the generic template's "Notification dispatch" and "Background sync" flow shapes don't have a real analog here — the closest thing to a background job is the scheduled Auto-Write cron trigger, covered as Flow 3.

<!-- ─────────────────────────────────────────────────────────────────
     HOW TO FILL THIS FILE
     Each flow is a section. For every flow:
       1. State the trigger (who/what starts it).
       2. List the steps as a numbered sequence.
       3. Show the Mermaid sequence diagram (or text equivalent).
       4. Call out the side effects (DB writes, events, notifications).
       5. Link to the entry-point file in code.

     Granularity tip: each flow should fit in one screen. If it doesn't,
     split it into sub-flows (Auth → "login", "refresh", "logout").
     ───────────────────────────────────────────────────────────────── -->

## Index of flows

| # | Flow | Trigger | Owning service(s) |
|---|------|---------|--------------------|
| 1 | [Authentication](#1-authentication) | User submits login credentials | `web` (`identity`) |
| 2 | [Editorial workflow — run one step](#2-editorial-workflow--run-one-step) | Editor/Admin clicks "advance", or the auto-write scheduler | `web` (`editorial-content`) |
| 3 | [Auto-write scheduled trigger](#3-auto-write-scheduled-trigger) | Vercel Cron (`0 2 * * *` UTC) | `web` (`editorial-content`, `administration`) |

---

## 1. Authentication

<!-- BEGIN: flow-auth -->

**Trigger:** User posts credentials to `POST /api/auth/login`.
**Entry point:** `web/src/app/api/auth/login/route.ts`

### Steps

1. Client POSTs `/api/auth/login` with `{email, password}`.
2. Route calls `ensureBootstrapAdmin()` (seeds an initial `ADMIN` if the `User` table is empty), then looks up the user by (lower-cased) email.
3. Rejects with `401` if the user doesn't exist, is disabled (`active=false`), or the bcrypt password check fails.
4. On success, `createSession()` signs a JWT (`HS256`, 7-day expiry, claims `{sub, email, role, name}`) and sets it as an httpOnly, `sameSite=lax` cookie (`cth_session`).
5. Every subsequent request carries that cookie; Edge Middleware verifies it (`jwtVerify`) before letting the request through to a route handler or page.
6. `GET /api/auth/me` re-validates the session against the DB (not just the JWT claims) and returns the current user + quota; `POST /api/auth/logout` clears the cookie.

### Sequence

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

*(Reused verbatim from `docs/features/auth-session.md` Main Flow — that doc is the source of truth; update there first if this ever changes.)*

### Side effects

- Sets/clears the `cth_session` cookie — no DB row is written for a session (stateless JWT, no session table).
- No login-attempt/audit table exists — see `07-security-permissions.md §8` (Auditing) for the confirmed gap.

### Failure modes

| Symptom | Likely cause |
|---------|--------------|
| `401` immediately on login | Wrong email/password, or account `active=false` |
| `401`/redirect on every page after a while | Cookie expired (7-day JWT `exp`) or `SESSION_SECRET` rotated server-side, invalidating all existing tokens |
| `500` on first-ever login | `ensureBootstrapAdmin()` failed (e.g. `ADMIN_PASSWORD` env var missing) — see `web/src/app/api/auth/login/route.ts:11-14` |

<!-- END: flow-auth -->

---

## 2. Editorial workflow — run one step

<!-- BEGIN: flow-editorial-workflow-step -->

**Trigger:** Editor/Admin clicks "advance" on an article in the UI (`POST /articles/:id/actions {action: "run-step"}`), or the auto-write scheduler calls the same state-machine function internally (Flow 3).
**Entry point:** `web/src/app/api/articles/[id]/actions/route.ts` → `runWorkflowStep()` (`web/src/lib/tfes/workflow.ts`)

### Steps

1. Route authenticates (`requireUser()`) and authorizes (`assertCanAccessArticle` — owner or `ADMIN`), then loads the `Article`.
2. `runWorkflowStep(article)` runs **exactly one** step of the AI-TFES pipeline, branching on `Article.currentStep`:
   - `RESEARCH` → calls Tavily (web search) to build a research brief.
   - `INSIGHT` / `WRITE` / `FINALIZE` → calls NVIDIA NIM (chat-completions) to synthesize/draft/finalize.
3. The step's output is persisted onto the `Article` row (one `String? @db.Text` field per stage — `researchBrief`/`insightGate`/`draft12`/`factCheck`/`knowledgeRecord`/`cleanPublish`), along with the updated `status`/`currentStep`.
4. Response returns the updated `Article` to the caller.

### Sequence

```mermaid
sequenceDiagram
  participant User as Editor/Admin (browser)
  participant Route as POST /articles/:id/actions
  participant WF as workflow.ts (runWorkflowStep)
  participant NIM as NVIDIA NIM (chat)
  participant Tavily as Tavily (web search)
  participant DB as PostgreSQL (Prisma)

  User->>Route: POST { action: "run-step" }
  Route->>Route: requireUser() + assertCanAccessArticle
  Route->>DB: findUnique(Article)
  Route->>WF: runWorkflowStep(article)
  alt WorkflowStep == RESEARCH
    WF->>Tavily: web search query
    Tavily-->>WF: search results
  end
  WF->>NIM: chat-completions (insight/write/finalize prompt)
  NIM-->>WF: generated content
  WF->>DB: persist updated Article (status/step/artifacts)
  WF-->>Route: updated Article
  Route-->>User: 200 { article }
```

*(Reused verbatim from `diagrams/editorial-workflow.md` §1 — that file also has the full `ArticleStatus`/`WorkflowStep` state diagram; see `04-business-domain.md §2` for the condensed state machine and `docs/features/content-articles-workflow.md` for the full Business Rules/Edge Cases.)*

### Side effects

- Writes one `Article` row per call (no separate event/audit row).
- No event/message is emitted anywhere — the only observable side effect is the DB write plus whatever `status`/`currentStep` the response shows.

### Failure modes

| Symptom | Likely cause |
|---------|--------------|
| `403` on `run-step` | Article's `status = PUBLISHED` (hard-blocked) — `workflow.ts:446-450`; `FAILED` articles are explicitly allowed to retry, this is not a bug |
| `Article.status` becomes `FAILED` | Unrecoverable error, or Insight-Gate score under threshold with retry budget exhausted (`workflow.ts` L598-613) |
| Step silently doesn't advance (`RUNNING` → `RUNNING` on the same step) | Recoverable timeout/quality issue — the article stays `RUNNING` and is retried on the next `run-step` call, per `04-business-domain.md §2` lifecycle notes |

<!-- END: flow-editorial-workflow-step -->

---

## 3. Auto-write scheduled trigger

<!-- BEGIN: flow-auto-write-cron -->

**Trigger:** Vercel Cron, `0 2 * * *` UTC (`web/vercel.json:5-9`) — no user interaction.
**Entry point:** `web/src/app/api/cron/auto-write/route.ts`

### Steps

1. Vercel Cron calls `GET /cron/auto-write` with an `Authorization: Bearer <CRON_SECRET>` header (or `x-vercel-cron: 1`); `authorizeCron()` rejects any other caller with `401` in production.
2. On success, the route calls `tickAutoWrite({force: false})` (`web/src/lib/auto-write/runner.ts`), which loads the singleton `AutoWriteConfig` row.
3. If `enabled=false` or it's not yet `nextRunAt`, it returns `{ran: false, skipped: ...}` immediately — no article is touched.
4. Otherwise it either resumes an existing `source: "auto"` article stuck in `DRAFT`/`RUNNING`, or creates a new one (picking a domain + a fresh topic), then runs **exactly one** step via the same `runWorkflowStep()` used by Flow 2.
5. `AutoWriteConfig` is updated (`lastRunAt`/`nextRunAt`/`lastArticleId`/`lastDomain`/`lastError`) regardless of outcome.

### Sequence

```mermaid
sequenceDiagram
  participant Cron as Vercel Cron (0 2 * * * UTC)
  participant Route as GET /cron/auto-write
  participant Runner as runner.ts (tickAutoWrite)
  participant WF as workflow.ts (runWorkflowStep)
  participant DB as PostgreSQL (Prisma)

  Cron->>Route: GET /cron/auto-write (Bearer CRON_SECRET)
  Route->>Route: authorizeCron(request)
  alt bearer invalid/missing (production)
    Route-->>Cron: 401 Unauthorized
  else authorized
    Route->>Runner: tickAutoWrite({force:false})
    Runner->>DB: load AutoWriteConfig (singleton "default")
    alt disabled OR chưa đến nextRunAt
      Runner-->>Route: {ran:false, skipped}
    else đến giờ chạy
      Runner->>DB: tìm Article auto DRAFT/RUNNING resume được, hoặc tạo mới
      Runner->>WF: runWorkflowStep(article) — đúng 1 bước
      WF-->>Runner: Article đã cập nhật (status/step)
      Runner->>DB: update AutoWriteConfig (lastRunAt/nextRunAt/lastArticleId/lastError)
      Runner-->>Route: AutoWriteRunResult
    end
    Route-->>Cron: 200 {result}
  end
```

*(Condensed from the full flowchart in `docs/features/content-auto-write.md` Main Flow, which also covers the `POST /auto-write/run`/`/tick` manual-trigger variants — same `tickAutoWrite()` function, different `force` flag and auth mechanism (`requireAdmin()` instead of `CRON_SECRET`).)*

### Side effects

- Updates the singleton `AutoWriteConfig` row every call (even a skipped one records nothing — only a successful/attempted tick updates `lastRunAt` etc.).
- May create or update one `Article` row (`source: "auto"`).
- No event/notification is emitted — this is the closest thing to a "background job" in this codebase, and it's an HTTP-triggered scheduled call, not a queue/worker.

### Failure modes

| Symptom | Likely cause |
|---------|--------------|
| `401 Unauthorized` from the cron endpoint | `CRON_SECRET` env var mismatch between Vercel's cron config and the app, or `NODE_ENV=production` without `CRON_SECRET` set at all (hard-blocks in prod) — `web/src/app/api/cron/auto-write/route.ts:6-16` |
| Auto-write never seems to run even though `enabled=true` | Check `AutoWriteConfig.nextRunAt` — `isDue()` gates on it (`web/src/lib/auto-write/schedule.ts:140-143`); also check `maxPendingReview` isn't already reached (§ Business rules `BR-005` in `04-business-domain.md`) |
| Article stuck in `RUNNING` past the auto-write flow | `runWorkflowStep` only advances one step per tick — a multi-step pipeline (RESEARCH→INSIGHT→WRITE→FINALIZE) takes multiple daily ticks to complete unless force-run manually via `/auto-write/run` |

<!-- END: flow-auto-write-cron -->

---

## Conventions

- Every flow has an anchor `<!-- BEGIN/END: flow-<slug> -->` so it can be referenced from `_meta/manifest.yml`.
- Mermaid diagrams are preferred over ASCII because they render inline in GitLab.
- When a flow gets complicated enough to warrant its own page, move it to `diagrams/<flow>.md` and leave a short summary + link here (Flow 2 already does this — the full state machine lives in `diagrams/editorial-workflow.md`).
