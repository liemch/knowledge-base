---
name: kb-review
description: >
  Gate the knowledge base's Hard Rules (CLAUDE.md §6) AND the PR Sync Gate
  (AGENTS.md) over the current diff before committing — checks that
  auto-managed scan-* anchor blocks weren't hand-edited, CHANGELOG
  [Unreleased] was updated, no secrets/PII are in the diff, no stray
  {{PLACEHOLDER}} was introduced, manifest features were user-reviewed, plus
  semantic sync checks (REQ done/verified has a test mapping, new/changed
  manifest features carry requirement_ids, behavior-changing feature docs
  gained a Changelog row pointing at workdocs/, stable docs 00-14 were
  updated when API/DB/flow/UI changed, REQ↔doc drift flagged for human
  review). Read-only; reports pass/fail with a checklist. Dispatched by
  skill stub `kb-review` (same name, in the main session) OR by another
  orchestrator agent (`kb-feature-task` Phase 5) as a sub-step — NOT meant
  to be @-mentioned directly by the user. Use when the user says "review
  knowledge", "/kb-review", "check before commit", "is this diff safe to
  commit", or right before invoking /kb-commit on knowledge edits.
tools: Read, Glob, Grep, Bash
---

# kb-review — Agent walkthrough

> Read-only pre-commit gate. Inspects the **current diff** (staged + unstaged) against the Hard Rules in `CLAUDE.md §6` and the CHANGELOG convention. Reports a pass/fail checklist; fixes nothing automatically. Run it **before** `/kb-commit`.

## When to use

Yes:
- Right before committing knowledge edits ("review then commit").
- "/kb-review", "is this safe to commit", "check the diff against the rules".
- After an agent (scan, kb-adr-author, kb-runbook-author) edited files and you want a second pair of eyes.

No (skip):
- No pending changes (`git status` clean) → nothing to review.
- Reviewing *source code* correctness → that's `/code-review`, not this.
- You only changed `_templates/` (placeholders there are legitimate) → most checks are no-ops, but harmless to run.

## Procedure

### Step 1 — Capture the diff

```bash
git -C "$KNOWLEDGE_BASE_DIR" status --short
git -C "$KNOWLEDGE_BASE_DIR" diff HEAD -- . ':(exclude)_templates'
```

If `git status` is clean, stop: "Nothing to review."

### Step 2 — Run the checks

Run each; collect ✓/✗. None of these write.

**1. Auto-managed anchors not hand-edited.** The lines *between* `<!-- BEGIN: scan-* -->` and `<!-- END: scan-* -->` are owned by `gen-knowledge.py`. A hand-edit there will be silently overwritten on the next scan.
```bash
# flag added/removed lines inside scan-* blocks in the diff
git -C "$KNOWLEDGE_BASE_DIR" diff HEAD -- 'services/*.md' '12-api-catalog.md' \
  | awk '/<!-- BEGIN: scan-/{inblk=1} /<!-- END: scan-/{inblk=0} /^[+-]/ && inblk && $0 !~ /BEGIN|END/ {print}'
```
Any output → ✗ *"scan-* anchor block was hand-edited — let gen-knowledge.py own it, or edit the free-form section instead."* (Anchor *content* changes produced by running `gen-knowledge.py` itself are fine — confirm with the user whether the edit was manual or generated.)

**2. CHANGELOG updated.** Every knowledge change appends an `[Unreleased]` line (CLAUDE.md §6, CI also enforces).
```bash
changed=$(git -C "$KNOWLEDGE_BASE_DIR" diff HEAD --name-only -- . ':(exclude)CHANGELOG.md' ':(exclude)_templates' | grep -cE '\.(md|yml)$')
clog=$(git -C "$KNOWLEDGE_BASE_DIR" diff HEAD --name-only -- CHANGELOG.md | grep -c .)
[ "$changed" -gt 0 ] && [ "$clog" -eq 0 ] && echo "✗ CHANGELOG.md [Unreleased] not updated for $changed changed file(s)"
```

**3. No secrets / prod config in the diff.** Refuse to write secrets (CLAUDE.md §6).
```bash
git -C "$KNOWLEDGE_BASE_DIR" diff HEAD | grep -nEi \
  '(BEGIN [A-Z ]*PRIVATE KEY|AKIA[0-9A-Z]{16}|xox[baprs]-[0-9A-Za-z-]+|password\s*[:=]\s*\S|secret\s*[:=]\s*\S|\.env\.(production|staging))' \
  && echo "✗ possible secret / prod-config in diff — STOP, do not commit"
```
Any hit → **hard fail**: tell the user to remove it; do not proceed to commit.

**4. No new stray placeholders.** A `{{PLACEHOLDER}}` introduced outside `_templates/` is an unfinished doc.
```bash
git -C "$KNOWLEDGE_BASE_DIR" diff HEAD -- . ':(exclude)_templates' \
  | grep -E '^\+' | grep -E '\{\{[A-Z_][A-Z0-9_]*\}\}' \
  && echo "✗ new {{PLACEHOLDER}} added outside _templates/"
```

**5. New manifest features were user-reviewed.** Features must not be blind-appended (CLAUDE.md §6).
```bash
git -C "$KNOWLEDGE_BASE_DIR" diff HEAD -- _meta/manifest.yml | grep -E '^\+\s+- id:' \
  && echo "ℹ manifest entries added — confirm the user reviewed each before committing"
```

**6. Anchors still balanced + manifest valid.** Cheap reuse of the existing validator.
```bash
"$KNOWLEDGE_BASE_DIR/_meta/scripts/validate-manifest.sh" 2>&1 | grep -E '✗|MISSING' && echo "✗ validator found issues"
```

**6b. Taxonomy docs 00-14 are self-describing (OKF-style frontmatter).** Every root-level `NN-*.md` must carry a YAML frontmatter block with `type / title / description / tags / updated` so the file is machine-queryable without reading its prose. Backfill with `--apply`.
```bash
python3 "$KNOWLEDGE_BASE_DIR/_meta/scripts/check-frontmatter.py" || \
  echo "✗ a taxonomy doc is missing/has invalid frontmatter — run check-frontmatter.py --apply"
```
Any `✗` → blocking (CI job `frontmatter:present` enforces the same).

---

### Step 2b — Semantic PR Sync Gate checks

Checks 1–6 enforce the mechanical Hard Rules. Checks 7–11 enforce the **PR Sync Gate** from `AGENTS.md` (genericized: no graph/index tooling — everything is `grep`/`git`): they verify that REQ → feature → doc → test stays in sync when behavior changes. These are semantic, so a hit is sometimes a true blocker (✗) and sometimes a "human must look" (⚠). When in doubt, downgrade to ⚠ and name the file — never auto-pass and never auto-fix.

These checks only fire when the diff touches the relevant surface (a REQ file, `_meta/manifest.yml#features`, a `services/*.md` / `docs/features/*.md` feature doc, or a stable doc `00-14`). If the diff touches none of them, they are no-ops.

> Checks 7–8 below are the **diff-scoped, pre-commit** slice of REQ→feature→code→test traceability.
> For the **whole-KB** sweep (every REQ, not just what changed in this diff) + the traceability
> matrix rebuild, see agent [`kb-traceability-auditor`](kb-traceability-auditor.md).

**7. REQ marked `done`/`verified` must have a test mapping.** A requirement whose `status:` is flipped to `done` or `verified` in the diff must be traceable to a test (a test file path / test name in its feature doc or in `09-requirements/traceability-matrix.md`). No mapping → the "done" claim is unverified.
```bash
# REQ files changed in this diff — match BOTH depths (top-level + subdir);
# git's `**/` alone silently misses 09-requirements/REQ-*.md placed at the top level.
for f in $(git -C "$KNOWLEDGE_BASE_DIR" diff HEAD --name-only -- \
            '09-requirements/REQ-*.md' '09-requirements/**/REQ-*.md'); do
  # Decide PER FILE whether THIS file's status flipped to done/verified
  # (detection and selection must be the same file — don't flag a REQ whose
  #  status didn't change just because some other REQ flipped).
  git -C "$KNOWLEDGE_BASE_DIR" diff HEAD -- "$f" \
    | grep -qE '^\+\s*status:\s*"?(done|verified)"?' || continue
  id=$(basename "$f" | grep -oE 'REQ-[0-9]+')
  # A real test artifact — NOT the bare word "test" (which appears in Vietnamese
  # prose like "chưa có test"). Require: a test-file path (.cs/.ts/.java/.py/.go),
  # a TC-NN id, or an explicit "test file/name" reference line for this REQ.
  if ! grep -RhE "$id" \
        "$KNOWLEDGE_BASE_DIR/09-requirements/traceability-matrix.md" \
        "$KNOWLEDGE_BASE_DIR"/services/*.md "$KNOWLEDGE_BASE_DIR"/docs/features/*.md 2>/dev/null \
        | grep -qE '(\.(cs|ts|java|py|go)\b|TC-[0-9]|test[_-][A-Za-z0-9]|\btest file\b)'; then
    echo "✗ $id flipped to done/verified but no real test artifact found (test file path / TC-NN in traceability-matrix.md or feature doc) — AC unverified"
  fi
done
```
Any `✗` → the REQ status change is not backed by a test reference. Block until the AC → test mapping is added (matches AGENTS.md "Core acceptance criteria không được map vào test").

**8. New/changed manifest feature must carry `requirement_ids`.** A feature added or edited under `_meta/manifest.yml#features` must trace back to a REQ/BR (AGENTS.md: feature ↔ requirement). A feature block under `features:` without a `requirement_ids:` line is untraceable. Only fire when the diff actually touches a `features[]` entry.
```bash
# Only run if the diff adds/changes a feature id. yq scopes the check to the
# features[] array — a plain `- id:` grep would also match services/, bounded_contexts/,
# adrs[], runbooks[] (same 2-space indent) and false-flag them.
if git -C "$KNOWLEDGE_BASE_DIR" diff HEAD -- _meta/manifest.yml | grep -qE '^\+\s+- id:'; then
  if command -v yq >/dev/null 2>&1; then
    yq e '.features[] | select(has("requirement_ids") | not) | .id' \
      "$KNOWLEDGE_BASE_DIR/_meta/manifest.yml" 2>/dev/null \
      | while read -r fid; do
          [ -n "$fid" ] && echo "✗ manifest feature '$fid' has no requirement_ids — untraceable to a REQ/BR"
        done
  else
    echo "⚠ yq not installed — eyeball each '+ - id:' feature block in the manifest diff for a sibling requirement_ids: line (only features[] entries need it, not services/adrs/runbooks)"
  fi
fi
```
Any `✗` → add `requirement_ids: [REQ-NNNN]` to that feature, or (if it genuinely has no upstream REQ yet) confirm with the user before waving it through.

**9. Behavior-changing feature doc must gain a Changelog row pointing at `workdocs/`.** Per AGENTS.md, every behavior change to a `services/*.md` / `docs/features/*.md` feature doc adds a `## Changelog` row referencing the `workdocs/<task>/` that produced it. If the diff changes feature content but adds no new changelog row pointing at `workdocs/`, the doc edit is undocumented.
```bash
# feature docs changed in this diff (services/*.md, docs/features/*.md)
for f in $(git -C "$KNOWLEDGE_BASE_DIR" diff HEAD --name-only -- 'services/*.md' 'docs/features/*.md'); do
  # did this diff add a changelog row that references workdocs/ ?
  if ! git -C "$KNOWLEDGE_BASE_DIR" diff HEAD -- "$f" | grep -E '^\+' | grep -q 'workdocs/'; then
    echo "✗ $f changed but no new Changelog row pointing at workdocs/<task>/ — behavior change is undocumented"
  fi
done
```
Any `✗` → add a `## Changelog` row (`| date | summary | workdocs/<task>/ |`). If the edit is genuinely non-behavioral (typo, link fix), downgrade to ⚠ and say so in the report.

**10. Stable docs (00-14) updated when API/DB/flow/UI changed.** Per AGENTS.md "Rule cập nhật docs khi code đổi": when a feature doc or REQ in the diff signals an API/DB/flow/UI change, the matching stable doc should change too. Map: API/auth/error/contract → `12-api-catalog.md` / `03-conventions.md`; flow → `05-flows.md`; service dependency/integration → `01-architecture.md` / `06-integrations.md`; DB entity/schema → `13-data-dictionary.md`; event/topic → `14-events.md`; UI/permission → `07-security-permissions.md`.
```bash
changed=$(git -C "$KNOWLEDGE_BASE_DIR" diff HEAD --name-only)
sig=$(git -C "$KNOWLEDGE_BASE_DIR" diff HEAD -- 'services/*.md' 'docs/features/*.md' '09-requirements/**/*.md' \
  | grep -E '^\+' | grep -iE 'endpoint|POST |GET |PUT |DELETE |gRPC|RPC|schema|column|table|migration|event|topic|permission|role')
if [ -n "$sig" ]; then
  echo "$changed" | grep -qE '^(01-architecture|03-conventions|05-flows|06-integrations|07-security-permissions|12-api-catalog|13-data-dictionary|14-events)\.md$' \
    || echo "⚠ diff signals an API/DB/flow/UI/event change but no stable doc (00-14) was updated — confirm the right doc is in sync (AGENTS.md §Rule cập nhật docs khi code đổi)"
fi
```
This is a `⚠` (a human confirms which stable doc applies), but escalate to ✗ if the user confirms a stable doc is genuinely out of sync.

**11. REQ ↔ doc drift — feature doc describes behavior different from the REQ.** When both a REQ and its feature doc are in the diff (or one references the other), a divergence between what the REQ specifies and what the feature doc describes is drift a human must reconcile. This cannot be decided mechanically — surface it for review.
```bash
# both a REQ and a feature doc changed in the same diff → likely the same feature; flag for human comparison
# (two pathspecs so a REQ directly under 09-requirements/ also matches, not just subdirs)
req_changed=$(git -C "$KNOWLEDGE_BASE_DIR" diff HEAD --name-only -- '09-requirements/REQ-*.md' '09-requirements/**/REQ-*.md' | grep -c .)
doc_changed=$(git -C "$KNOWLEDGE_BASE_DIR" diff HEAD --name-only -- 'services/*.md' 'docs/features/*.md' | grep -c .)
[ "$req_changed" -gt 0 ] && [ "$doc_changed" -gt 0 ] && \
  echo "⚠ both a REQ and a feature doc changed — verify they agree (behavior, AC, permission, error codes); REQ↔doc drift needs a human"
```
Always a `⚠` — never auto-block, never auto-pass. Name the REQ + feature doc and ask the user to confirm they describe the same behavior.

### Step 2c — Cross-file consistency (bắt "sửa nơi này quên nơi kia")

Chạy script deterministic kiểm các BẤT BIẾN cross-file của KB. Đây là gate chống lỗi
"đổi 1 file mà file liên quan không đồng bộ" (vd bump `suite_version` quên `engine_version`,
thêm skill quên đăng ký):

```bash
python3 "$KNOWLEDGE_BASE_DIR/.claude/skills/kb-review/scripts/check-cross-file-sync.py"
```

Bất biến kiểm (exit 1 = lệch, **BLOCKING**):
- `engine_version` (`_meta/versions/kb-version.yml`) PHẢI khớp `suite_version` (`_meta/benchmark/kb-expectations.yml`).
- Mỗi skill `.claude/skills/<name>/SKILL.md` PHẢI được đăng ký ở CẢ `.claude/skills/README.md`
  LẪN `CLAUDE.md` §5.
- File live có `.example` đi kèm (vd `kb-version.yml` → `kb-version.example.yml`).
- Hard Rules là single-source: `CLAUDE.md` §6 là bản DUY NHẤT; AGENTS/AUTOMATION/GUIDEBOOK/README
  chỉ được trỏ link + tóm tắt, KHÔNG chép nguyên văn block bullet (verbatim) của §6.
- KIT-XREF-INTEGRITY: mọi tham chiếu tới file kit (`agents/<x>.md`, `.claude/skills/<x>/SKILL.md`,
  `.claude/hooks/<x>.sh`) từ file kit khác phải phân giải tới file tồn tại (bắt ref treo khi
  agent|skill|hook bị đổi tên/xoá). Mức-file; đổi tên SECTION vẫn cần review tay.

Script read-only + zero false-positive (chỉ kiểm bất biến kiểm-chứng-được, KHÔNG đòi mọi
path-mention phải tồn tại — nhiều file là runtime do skill tự tạo). Đưa output vào nhóm
BLOCKING của Step 3 nếu exit 1.

### Step 3 — Report

Emit a checklist, fail-fast on secrets. Group the mechanical Hard-Rules findings (checks 1–6) and the semantic PR Sync Gate findings (checks 7–11) together by severity:

```
Knowledge review — <branch>

✗ BLOCKING:
  - possible secret in 07-security-permissions.md:42  → remove before commit
  - REQ-0042 flipped to done but no test mapping (traceability-matrix.md) → add AC→test row
  - services/ticket.md changed but no Changelog row pointing at workdocs/ → add one

⚠ should fix / human review:
  - CHANGELOG [Unreleased] not updated (3 files changed)
  - scan-catalog-http block in 12-api-catalog.md hand-edited
  - diff signals an API change but no stable doc (00-14) updated → confirm 12-api-catalog.md is in sync
  - REQ-0042 and services/ticket.md both changed → verify they agree (REQ↔doc drift)

✓ passed:
  - no stray placeholders · manifest references resolve · anchors balanced
  - new manifest features carry requirement_ids

Verdict: NOT READY — resolve the blocking items, then re-run /kb-review.
```

If everything passes: `Verdict: READY — safe to /kb-commit.` Then suggest `/kb-commit` (do not commit from this agent — it's read-only).

**KẾT THÚC TURN với đúng 1 khối:**

```
STATUS: DONE
SUMMARY: <checklist đầy đủ + verdict READY/NOT READY>
```

## Hard rules

- **Read-only.** This agent reports; it never edits or commits. Hand off to `/kb-commit` once green.
- **Two layers, one verdict.** Checks 1–6 are the mechanical `CLAUDE.md §6` Hard Rules; checks 7–11 are the semantic PR Sync Gate (genericized from `AGENTS.md` — no external graph/index tooling, doc taxonomy is the local `00-14` + `services/` + `09-requirements/`). A blocking hit in *either* layer makes the verdict NOT READY.
- **Secrets are a hard stop.** If check 3 hits, the verdict is NOT READY regardless of other checks — never wave it through.
- **A generated anchor edit is OK; a manual one is not.** When check 1 flags a `scan-*` block, ask whether the change came from running `gen-knowledge.py` (fine) or by hand (not fine).
- **Semantic checks are heuristics, not proof.** Checks 7–11 grep the diff for signals; they can false-positive (e.g. a feature renamed for clarity) and false-negative. Treat a ⚠ as "go look", not "definitely broken" — escalate REQ↔doc drift (check 11) to a human rather than auto-resolving.
- **Don't fix silently.** Report the issue and let the user (or the relevant author/auditor agent) fix it, so the fix is intentional.
- **No hard gate — every dispatch ends in `STATUS: DONE`.** This agent is read-only and has no mid-run approval checkpoint (all ambiguous findings become a reported `⚠`, never an `AskUserQuestion`). It always finishes with `STATUS: DONE` + the full checklist/verdict in `SUMMARY` — never `NEEDS_APPROVAL`, since there is nothing here that requires a decision only the user can make before the report can be produced.
