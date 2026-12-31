---
name: kb-commit
description: Create a git commit following Conventional Commits v1.0. Analyses the diff, infers type/scope/subject, optionally adds an `[AI]` tag (configurable per project), checks blockers (debug code, hardcoded secrets, SQL injection risk, PII logging), prompts for user confirmation before committing. Trigger phrases — "commit", "commit code", "tạo commit", "git commit", "commit message", "stage và commit", "/kb-commit", "commit this change". Do NOT use this skill for merge / squash commits issued by the CI server — only for local commits in a working repo.
---

## Commit — Conventional Commits

> This skill wraps a local commit flow: detect repo → analyse diff → draft commit message per Conventional Commits v1.0 (+ optional `[AI]` tag + optional `Refs: <id>` footer) → check blockers → user confirm → commit via HEREDOC.

**Reference:** Conventional Commits v1.0 → <https://www.conventionalcommits.org/en/v1.0.0/>.
If your team has its own commit-convention doc, link it from `03-conventions.md` §8.

## Per-project configuration

Adjust these per project (override here or in your `CLAUDE.md`):

| Setting | Default | Notes |
|---------|---------|-------|
| `ai_tag` | `[AI]` | Suffix appended to subject when Claude wrote the change. Set to `""` to disable. |
| `request_id_pattern` | `(REQ|JIRA|TICKET)-\\d+` | Regex extracted from branch name or user prompt for the `Refs:` footer. |
| `enforce_signed_off_by` | `false` | Set `true` if your team requires DCO `Signed-off-by`. |
| `block_at_root` | path or null | If non-null, refuse `git commit` when `git rev-parse --show-toplevel` returns this path. |

## Inputs (inferred from user prompt + git state)

- **Repo location** — must be inside a working git repo (not the configured `block_at_root`).
- **Request-ID** (optional) — extracted from:
  1. The user's prompt (e.g. "commit REQ-1042 ...").
  2. The current branch name (e.g. `feature/REQ-1042-foo` → `REQ-1042`).
  3. Ask the user if not found.
- **Type override** — if the user says "fix", "feat", "refactor" etc., honour it. Otherwise infer from the diff.
- **Scope override** — if the user names a scope, honour it. Otherwise infer from the primary touched directory / file.
- **Breaking change** — if the user says "breaking change", or the diff drops an endpoint / changes a field type → set the flag, use `!` + `BREAKING CHANGE` footer.

## Procedure (follow this order)

### Phase 1 — verify location + gather state

1. **Confirm in a git repo:**
   ```bash
   git rev-parse --show-toplevel
   ```
   If error or matches `block_at_root` → **stop**, tell the user to `cd` into the right repo.

2. **Gather context (parallel):**
   ```bash
   git status                 # untracked + modified (NEVER -uall)
   git diff --staged          # already staged
   git diff                   # unstaged
   git log -10 --oneline      # follow this repo's style
   git branch --show-current  # extract request id
   ```

### Phase 2 — infer commit fields

Map the diff to a Conventional Commits type:

| Diff signal | Type |
|-------------|------|
| Adds a new feature / endpoint / capability | `feat` |
| Fixes a bug, restores broken behaviour | `fix` |
| Pure refactor (no behaviour change) | `refactor` |
| Performance improvement | `perf` |
| Adds / fixes tests only | `test` |
| Build / CI / dependencies | `build` or `chore` |
| Documentation only | `docs` |
| Formatting only | `style` |
| Reverts a prior commit | `revert` |

Infer **scope** from the dominant directory (`controllers/`, `services/`, `web-app/<feature>/`, …). One-word lowercase.

Draft a **subject** (≤ 72 chars, imperative mood, no trailing period). Add the `ai_tag` if configured.

If breaking → append `!` after scope: `feat(orders)!: change OrderId to UUID`.

### Phase 3 — check blockers (must be clean before committing)

Scan the diff for:

- **Hardcoded secrets** — tokens, API keys, passwords, `.pem` content, private keys.
- **Debug leftovers** — `console.log`, `print(`, `dbg!`, `Debugger.Break()`, `// TODO: remove`.
- **PII logging** — `log.*\b(password|email|ssn|cc_number|token)\b`.
- **Dangerous SQL** — string concatenation into a query.
- **TODO / FIXME / XXX** in lines being added (not pre-existing).

If any found → **stop**, tell the user, do not commit. Suggest fixes.

### Phase 4 — propose + confirm

Show the user the proposed message in a fenced block:

```
feat(orders)[AI]: support partial order updates

- Add PATCH /orders/{id} handler
- Wire validation through Update DTO
- Add 3 integration tests

Refs: REQ-1042
```

Wait for explicit confirmation ("yes" / "go" / "commit it") before running `git commit`.

### Phase 5 — commit via HEREDOC

```bash
git add <specific files>     # NEVER `git add -A` or `git add .` — see safety rules
git commit -m "$(cat <<'EOF'
<subject>

<body>

Refs: <id>
EOF
)"
git status                   # verify clean
```

If the pre-commit hook fails: **DO NOT use `--amend`** to retry. Fix the issue, re-stage, create a NEW commit.

## Hard rules

- Never stage with `git add -A` / `git add .` — list files explicitly to avoid sweeping secrets in.
- Never skip hooks (`--no-verify` / `--no-gpg-sign`) unless the user explicitly says so for this run.
- Never amend a commit that wasn't authored in this session.
- Never push from this skill — `/kb-commit` ends at the local commit.
- One logical change per commit. If the diff bundles a refactor + a behaviour change, propose splitting before committing.

## Output example

User: `/kb-commit`

Skill response:
```
Repo  : /Users/me/projects/orders-api
Branch: feature/REQ-1042-partial-update
Files :
  + src/Orders.HttpApi/Controllers/OrdersController.cs     (M)
  + tests/Orders.IntegrationTests/UpdateOrderTests.cs      (A)
  + src/Orders.Application/Services/OrderAppService.cs     (M)

Blockers: none.

Proposed message:

  feat(orders)[AI]: support partial order updates

  - Add PATCH /orders/{id} handler
  - Wire validation through Update DTO
  - Add 3 integration tests

  Refs: REQ-1042

Confirm? (yes / edit / cancel)
```
