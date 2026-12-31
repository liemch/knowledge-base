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
updated: '2026-06-21'
---
# Security & Permissions — {{PROJECT_NAME}}

> Authentication, authorization, token lifecycle, secrets handling, permission tree.
>
> **Audience:** Anyone touching auth/permission code; security reviewers; whoever runs `/security-review`.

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

The system handles `{{DATA_CATEGORIES}}`. Primary threats: `{{THREAT_1}}`, `{{THREAT_2}}`, `{{THREAT_3}}`. We are NOT defending against `{{NON_GOAL_1}}` (e.g. nation-state actors, supply-chain) — those are deferred to `{{TEAM_OR_VENDOR}}`.

## 2. Authentication

### 2.1 Mechanisms

| Mechanism | Used by | Notes |
|-----------|---------|-------|
| Password + JWT | Web/mobile users | Primary path |
| `{{SSO_PROVIDER}}` (OIDC) | Internal employees | Via `{{IDP}}` |
| API key | Service-to-service from external systems | Rotated quarterly |
| OTP / 2FA | High-risk actions | `{{OTP_CHANNEL}}` (email/SMS/TOTP) |

### 2.2 Sign-in flow

```mermaid
sequenceDiagram
  participant U as User
  participant C as {{CLIENT}}
  participant G as {{GATEWAY}}
  participant A as {{AUTH_SERVICE}}
  participant I as {{IDENTITY_STORE}}

  U->>C: enter credentials
  C->>G: POST /auth/login
  G->>A: forward
  A->>I: validate
  I-->>A: ok
  A-->>C: { access_token, refresh_token }
```

Detailed sequence + alternatives belong in `diagrams/auth.md` (create when you document the flow; see `diagrams/_template.md`).

### 2.3 Account lockout

- `{{N}}` consecutive failed attempts → account locked for `{{T}}` minutes.
- Unlock: automatic timeout OR admin override via `{{ADMIN_ACTION}}`.
- Lockout events logged with `userId` (no password).

## 3. Authorization

### 3.1 Model

- **Role-based** at the coarse level (Admin, PM, Dev, …).
- **Permission-based** at the fine level — every protected action has a permission key.
- Roles are containers of permissions; users hold roles + (optionally) direct permission grants.
- **Inheritance:** none — permissions are explicit, not hierarchical.

### 3.2 Enforcement points

| Layer | How |
|-------|-----|
| HTTP | Controller attribute / decorator (`[Authorize(Permission = "{{key}}")]`) |
| Application service | Same attribute on AppService method |
| Cross-service | gRPC `IsGrantedPermission(userId, key)` against `{{AUTH_SERVICE}}` |
| UI | Hide elements user isn't granted (`<PermissionGate ...>`) — defense in depth, NOT primary check |

> The UI gate is for UX only. Every action MUST be re-checked server-side.

### 3.3 Row-level access

Some resources are visible only to specific users (e.g. `User can see their own department's projects`). Implement as a query filter in the repository, never relying on UI / controller code.

| Resource | Visibility rule | Implemented in |
|----------|-----------------|----------------|
| `{{RESOURCE_1}}` | `{{e.g. own department only, unless permission .ViewAll}}` | `{{RepositoryOrFilter}}` |

## 4. Tokens

### 4.1 Access JWT

| Field | Value |
|-------|-------|
| Algorithm | `{{ALG}}` (e.g. RS256) |
| Issuer | `{{ISSUER}}` |
| Audience | `{{AUDIENCE}}` |
| Expiration | `{{ACCESS_TTL}}` (e.g. 15 min) |
| Claims | `sub`, `roles[]`, `permissions[]`, `tenant`, `email` |
| Signing key location | `{{SECRETS_STORE}}` path `{{VAULT_PATH}}`; rotated every `{{N}}` days |

### 4.2 Refresh token

| Field | Value |
|-------|-------|
| Storage (client) | `{{CLIENT_STORAGE}}` (HttpOnly cookie or secure storage) |
| Expiration | `{{REFRESH_TTL}}` (e.g. 14 days) |
| Rotation | One-time use; new refresh issued on each refresh |
| Revocation | Server-side denylist for `{{N}}` days post-revoke |

### 4.3 Logout

- Client: clears tokens from storage.
- Server: adds refresh token to denylist; access token expires naturally.

## 5. Secrets

| Type | Where | Rotation | Owner |
|------|-------|----------|-------|
| Database passwords | `{{SECRETS_STORE}}` path `{{PATH}}` | quarterly | `{{TEAM}}` |
| Service signing keys (JWT) | `{{SECRETS_STORE}}` path `{{PATH}}` | `{{N}}` days | `{{TEAM}}` |
| External API keys | `{{SECRETS_STORE}}` path `{{PATH}}` | per vendor policy | per integration |
| Encryption keys (column-level) | `{{KMS_OR_VAULT}}` | annually | `{{TEAM}}` |

Rules:

- Never commit secrets — `.env.*`, `appsettings.{Production,Staging}.json`, vendor SDK JSONs are read-blocked at the Claude Code layer in `.claude/settings.json`.
- Local dev uses `.env.local` (committed defaults are safe placeholders only).
- Rotating a secret without notifying consumers is a P1 incident.

## 6. Data classification

> What's in the system, how sensitive it is, and what controls apply.

| Class | Examples | Encryption at rest | Encryption in transit | Logging allowed |
|-------|----------|--------------------|------------------------|-----------------|
| Public | help articles | — | TLS | yes |
| Internal | project metadata | DB-default | TLS | yes |
| Confidential | salaries, evaluations | column-level | TLS | metadata only |
| Restricted | passwords, tokens, secrets | hashed / vaulted | TLS | never |

## 7. Permission tree

> Single source of truth. When you add a permission to code, add it here in the same PR.

```
{{PROJECT_CODE}}
├── {{Service_1}}
│   ├── {{Resource_1}}
│   │   ├── View
│   │   ├── Create
│   │   ├── Update
│   │   └── Delete
│   └── {{Resource_2}}
│       ├── View
│       └── …
├── {{Service_2}}
│   └── …
└── {{Service_N}}
    └── …
```

### Permission key format

`{{ServiceShort}}.{{Resource}}.{{Action}}` — e.g. `Resource.Project.Create`.

Tier suffixes (when row-level scope applies):

| Suffix | Meaning |
|--------|---------|
| `.View` | View own |
| `.ViewByDepartment` | View own department's records |
| `.ViewAll` | View all records (broadest) |
| `.ManageEmployee` | Pairs with `.ViewByDepartment` — manage subordinates |

"Most-broad granted wins." If a user has `.View` and `.ViewAll`, they see all.

## 8. Auditing

- Every authentication event (login, refresh, failure, lockout) is logged to `{{AUDIT_TABLE_OR_STREAM}}`.
- Every permission-protected mutation is logged with: `userId, permissionKey, resourceId, before/after diff`.
- Logs are retained `{{N}}` days hot, `{{M}}` years cold.

## 9. Common pitfalls

- Returning entities that contain unauthorized fields — always map through DTO.
- Trusting `userId` from the request body — derive from the validated JWT.
- Comparing strings (permission keys) with `==` — case sensitivity has bitten us; use the constants module.
- Building permission checks inside loops — N+1; check at the boundary.

## 10. Pointers

- Auth flow diagrams: create `diagrams/auth.md` from `diagrams/_template.md`
- Identity / role / permission CRUD: create `diagrams/identity.md` from `diagrams/_template.md`
- Notification (uses signed tokens internally): create `diagrams/notification.md` from `diagrams/_template.md`
