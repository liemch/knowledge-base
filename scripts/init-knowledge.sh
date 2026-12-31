#!/usr/bin/env bash
#
# init-knowledge.sh — Initialize a freshly-cloned knowledge base IN PLACE.
#
# The knowledge base is created by CLONING this repo (which already carries the
# whole engine: kb_tools/, CI, _meta scripts, skills/agents). This script then
# personalizes that clone IN PLACE — it substitutes the placeholder tokens
# ({{PROJECT_NAME}}, {{PROJECT_CODE}}, …) and re-seeds the engine-version pin.
# It does NOT copy files anywhere: `git clone` already gave you a complete KB.
#
# Canonical flow for a new project:
#   git clone <this-repo> <my-project>-knowledge && cd <my-project>-knowledge
#   ./scripts/init-knowledge.sh --name "Demo Platform" --code demo   # personalize in place
#   /kb-generate     # scan the code repos -> generate docs   (in Claude Code)
#   /kb-audit        # benchmark & verify the KB              (in Claude Code)
#
# Usage:
#   ./scripts/init-knowledge.sh --name "Demo Platform" --code demo
#   ./scripts/init-knowledge.sh                      # interactive
#   ./scripts/init-knowledge.sh --dry-run            # show what would happen, don't write
#
# Flags:
#   --name <string>         Human-readable project name. Replaces {{PROJECT_NAME}}.
#   --code <string>         Short code (UPPERCASE letters/digits). Replaces {{PROJECT_CODE}}.
#   --owner-email <addr>    Maintainer email. Replaces {{OWNER_EMAIL}}.
#   --drive-folder-id <id>  Optional Drive root ID. Replaces {{DRIVE_PARENT_FOLDER_ID}}.
#   --drive-folder <name>   Optional Drive folder display name. Replaces {{DRIVE_PARENT_FOLDER}}.
#   --knowledge-repo <name> Name of this knowledge repo. Replaces {{KNOWLEDGE_REPO}}.
#   --dry-run               Print the plan, don't substitute.
#   -h | --help             Show this help.
#
# What this does, in place at the repo root:
#   - substitutes placeholder tokens across git-tracked text files (.md/.yml/
#     .yaml/.json/.sh/.py) — .git, .venv and caches are skipped automatically;
#   - seeds a per-developer CLAUDE.local.md from CLAUDE.local.example.md;
#   - re-seeds _meta/versions/kb-version.yml so the engine_version pin + history reflect
#     THIS project's init point (not upstream's);
#   - resets CHANGELOG.md to a fresh project log (drops the engine's development
#     history — kept upstream in git — so project + engine changelogs never mix).
#
# What this does NOT do:
#   - Copy the scaffold elsewhere (the clone IS the KB — run this inside it).
#   - Generate docs from code (that's /kb-generate).
#   - Initialize git (you already cloned), push, or sync to Drive.
#
# NOTE: run this in a FRESH clone. It rewrites files in place; it is not meant to
# be run inside the canonical template-development checkout.
#
set -euo pipefail
export PYTHONUTF8=1  # Windows Python defaults to cp1252

# ─── Paths ────────────────────────────────────────────────────────────────
# The KB is the repo this script lives in — we personalize it in place.
REPO_ROOT="$(cd "$(dirname "$0")/.." && pwd)"
SELF_REL="scripts/init-knowledge.sh"   # excluded from substitution (holds {{…}} keys)

# ─── Defaults ─────────────────────────────────────────────────────────────
PROJECT_NAME=""
PROJECT_CODE=""
OWNER_EMAIL=""
DRIVE_PARENT_FOLDER_ID=""
DRIVE_PARENT_FOLDER=""
KNOWLEDGE_REPO=""
DRY_RUN=0

# ─── Logging helpers ──────────────────────────────────────────────────────
log()  { printf '[kb-init] %s\n' "$*"; }
warn() { printf '[kb-init] WARN: %s\n' "$*" >&2; }
die()  { printf '[kb-init] ERROR: %s\n' "$*" >&2; exit 1; }

usage() {
  sed -n '2,45p' "$0" | sed 's/^# \{0,1\}//'
  exit 0
}

# ─── Flag parsing ─────────────────────────────────────────────────────────
while [[ $# -gt 0 ]]; do
  case "$1" in
    --name)              PROJECT_NAME="$2"; shift 2;;
    --code)              PROJECT_CODE="$2"; shift 2;;
    --owner-email)       OWNER_EMAIL="$2"; shift 2;;
    --drive-folder-id)   DRIVE_PARENT_FOLDER_ID="$2"; shift 2;;
    --drive-folder)      DRIVE_PARENT_FOLDER="$2"; shift 2;;
    --knowledge-repo)    KNOWLEDGE_REPO="$2"; shift 2;;
    --dry-run)           DRY_RUN=1; shift;;
    -h|--help)           usage;;
    *)                   die "Unknown flag: $1";;
  esac
done

# ─── Interactive prompts for missing values ───────────────────────────────
prompt_if_empty() {
  local var_name="$1" prompt="$2" default="${3:-}"
  if [[ -z "${!var_name}" ]]; then
    if [[ -n "$default" ]]; then
      read -r -p "$prompt [$default]: " value || true
      value="${value:-$default}"
    else
      read -r -p "$prompt: " value || true
    fi
    printf -v "$var_name" '%s' "$value"
  fi
}

prompt_if_empty PROJECT_NAME            "Project name"
prompt_if_empty PROJECT_CODE            "Project code (short, UPPERCASE)" "$(echo "$PROJECT_NAME" | tr '[:lower:]' '[:upper:]' | tr -cd 'A-Z0-9' | cut -c1-6)"
prompt_if_empty OWNER_EMAIL             "Maintainer email"
prompt_if_empty KNOWLEDGE_REPO          "Knowledge repo name" "$(echo "$PROJECT_NAME" | tr '[:upper:] ' '[:lower:]-' | tr -cd 'a-z0-9-')-knowledge"
prompt_if_empty DRIVE_PARENT_FOLDER     "Drive root folder display name (optional, press Enter to skip)" "—"
prompt_if_empty DRIVE_PARENT_FOLDER_ID  "Drive root folder ID (optional, press Enter to skip)" "—"

# Map "—" sentinels back to literal placeholders so unsubstituted tokens are obvious.
[[ "$DRIVE_PARENT_FOLDER"    == "—" ]] && DRIVE_PARENT_FOLDER="{{DRIVE_PARENT_FOLDER}}"
[[ "$DRIVE_PARENT_FOLDER_ID" == "—" ]] && DRIVE_PARENT_FOLDER_ID="{{DRIVE_PARENT_FOLDER_ID}}"

DATE_TODAY="$(date +%Y-%m-%d)"
# The KB lives at the repo root; code repos sit beside it (scan-config code_root).
KNOWLEDGE_BASE_DIR_RESOLVED="$REPO_ROOT"
# CODE_ROOT defaults to ".." — don't read from env (Claude Code may export the
# literal placeholder from .claude/settings.json#env into the shell).
CODE_ROOT_RESOLVED=".."

# ─── Validation ───────────────────────────────────────────────────────────
[[ -z "$PROJECT_NAME" ]] && die "PROJECT_NAME is required"
[[ -z "$PROJECT_CODE" ]] && die "PROJECT_CODE is required"

# PROJECT_CODE must be a short UPPERCASE letters/digits token (it lands in
# manifests, doc headers and IDs). A flag like `--code demo` would otherwise
# pass the presence check above and leak a lowercase code. Normalize, then
# fail loudly if nothing usable remains (e.g. only punctuation was given).
PROJECT_CODE_NORMALIZED="$(printf '%s' "$PROJECT_CODE" | tr '[:lower:]' '[:upper:]' | tr -cd 'A-Z0-9')"
if [[ -z "$PROJECT_CODE_NORMALIZED" ]]; then
  die "PROJECT_CODE '$PROJECT_CODE' has no letters/digits. Use a short UPPERCASE code, e.g. DEMO."
fi
if [[ "$PROJECT_CODE_NORMALIZED" != "$PROJECT_CODE" ]]; then
  warn "PROJECT_CODE '$PROJECT_CODE' normalized to '$PROJECT_CODE_NORMALIZED' (UPPERCASE letters/digits only)."
  PROJECT_CODE="$PROJECT_CODE_NORMALIZED"
fi

# ─── Plan summary ─────────────────────────────────────────────────────────
log "Mode         : in-place (personalize this clone)"
log "KB root      : $REPO_ROOT"
log "Project name : $PROJECT_NAME"
log "Project code : $PROJECT_CODE"
log "Owner email  : $OWNER_EMAIL"
log "Repo name    : $KNOWLEDGE_REPO"
log "Drive folder : $DRIVE_PARENT_FOLDER ($DRIVE_PARENT_FOLDER_ID)"
log "Date         : $DATE_TODAY"

if [[ $DRY_RUN -eq 1 ]]; then
  log "Dry-run: nothing written. Re-run without --dry-run to personalize in place."
  exit 0
fi

# ─── Collect the files to personalize (git-tracked text files, in place) ───
# Using `git ls-files` scopes substitution to tracked content and inherently
# skips .git/, .venv/ and gitignored caches. Fall back to `find` (with prunes)
# if this isn't a git checkout.
#
# EXCLUDED (must stay verbatim): the script itself (it holds the {{…}} mapping
# keys); `tests/` (fixtures embed literal {{PROJECT_NAME}} etc. to test the
# placeholder regex — substituting them breaks the engine's own suite in an
# initialized clone); `kb_tools/` (engine source — never personalized).
is_excluded() {
  case "$1" in
    "$SELF_REL"|tests/*|kb_tools/*) return 0 ;;
    *) return 1 ;;
  esac
}

collect_files() {
  if git -C "$REPO_ROOT" rev-parse --git-dir >/dev/null 2>&1; then
    git -C "$REPO_ROOT" ls-files -z -- \
      '*.md' '*.yml' '*.yaml' '*.json' '*.sh' '*.py' \
    | while IFS= read -r -d '' rel; do
        is_excluded "$rel" && continue
        [[ -L "$REPO_ROOT/$rel" ]] && continue   # don't follow symlinks out of tree
        printf '%s\0' "$REPO_ROOT/$rel"
      done
  else
    warn "Not a git checkout — falling back to filesystem walk (skipping caches)."
    find "$REPO_ROOT" \
      \( -name .git -o -name .venv -o -name '*.egg-info' \
         -o -name .mypy_cache -o -name .pytest_cache -o -name .ruff_cache \
         -o -name __pycache__ -o -name node_modules \
         -o -path "$REPO_ROOT/tests" -o -path "$REPO_ROOT/kb_tools" \) -prune -o \
      -type f \( -name '*.md' -o -name '*.yml' -o -name '*.yaml' \
                 -o -name '*.json' -o -name '*.sh' -o -name '*.py' \) -print0 \
    | while IFS= read -r -d '' f; do
        rel="${f#"$REPO_ROOT"/}"
        is_excluded "$rel" && continue
        printf '%s\0' "$f"
      done
  fi
}

# ─── Seed the per-developer CLAUDE.local.md from the shipped template ───────
# The live file is gitignored (may hold real Drive IDs/emails); ship the example
# and give this clone a working copy. Substitution below runs over it too.
if [[ -f "$REPO_ROOT/CLAUDE.local.example.md" && ! -f "$REPO_ROOT/CLAUDE.local.md" ]]; then
  log "seed CLAUDE.local.md from CLAUDE.local.example.md (gitignored per-developer file)"
  cp "$REPO_ROOT/CLAUDE.local.example.md" "$REPO_ROOT/CLAUDE.local.md"
fi

# ─── Substitute placeholders ──────────────────────────────────────────────
substitute() {
  local file="$1"
  # Portable (Linux + macOS): let Python do the literal replacements safely.
  python3 - "$file" <<PY
import sys, pathlib

mapping = {
    "{{PROJECT_NAME}}":            "$PROJECT_NAME",
    "{{PROJECT_CODE}}":            "$PROJECT_CODE",
    "{{PROJECT_CODE_LOWER}}":      "$(echo "$PROJECT_CODE" | tr '[:upper:]' '[:lower:]')",
    "{{PROJECT_CODE_EXAMPLE}}":    "$PROJECT_CODE",
    "{{OWNER_EMAIL}}":             "$OWNER_EMAIL",
    "{{DATE}}":                    "$DATE_TODAY",
    "{{KNOWLEDGE_REPO}}":          "$KNOWLEDGE_REPO",
    "{{KNOWLEDGE_BASE_DIR}}":      "$KNOWLEDGE_BASE_DIR_RESOLVED",
    "{{CODE_ROOT}}":               "$CODE_ROOT_RESOLVED",
    "{{DRIVE_PARENT_FOLDER}}":     "$DRIVE_PARENT_FOLDER",
    "{{DRIVE_PARENT_FOLDER_ID}}":  "$DRIVE_PARENT_FOLDER_ID",
}

p = pathlib.Path(sys.argv[1])
try:
    text = p.read_text(encoding="utf-8")
except (UnicodeDecodeError, IsADirectoryError, FileNotFoundError):
    sys.exit(0)
out = text
for k, v in mapping.items():
    out = out.replace(k, v)
if out != text:
    p.write_text(out, encoding="utf-8")
PY
}

log "Substituting placeholders in place..."
while IFS= read -r -d '' file; do
  substitute "$file"
done < <(collect_files; printf '%s\0' "$REPO_ROOT/CLAUDE.local.md")

# ─── Reset engine-version pin to THIS project's init point ─────────────────
# _meta/versions/kb-version.yml is cloned verbatim from upstream, so its history[] still
# carries upstream's init entry (old date/verdict). Re-seed it so the pin reflects
# the moment THIS project was scaffolded: engine_version = current suite_version,
# history = a single fresh `action: init` entry dated today. /kb-upgrade reads this
# pin to know "which engine version am I on" — it must be the project's own mark.
KBVER="$REPO_ROOT/_meta/versions/kb-version.yml"
KBEXP="$REPO_ROOT/_meta/benchmark/kb-expectations.yml"
if [[ -f "$KBVER" && -f "$KBEXP" ]]; then
  log "Re-seeding engine-version pin (_meta/versions/kb-version.yml) to this project's init point"
  python3 - "$KBVER" "$KBEXP" "$DATE_TODAY" <<'PY'
import re, sys, pathlib
kbver, kbexp, today = pathlib.Path(sys.argv[1]), pathlib.Path(sys.argv[2]), sys.argv[3]
m = re.search(r'^suite_version:\s*"?([^"\n]+)"?', kbexp.read_text(encoding="utf-8"), re.M)
suite = m.group(1).strip() if m else "1.0.0"
text = kbver.read_text(encoding="utf-8")
# Replace engine_version with the current suite_version.
text = re.sub(r'^engine_version:.*$', f'engine_version: "{suite}"', text, count=1, flags=re.M)
# Replace the whole history: block tail with a single fresh init entry.
text = re.sub(r'(?ms)^history:\s*\n(?:[ \t]*-.*\n?)*',
              f'history:\n  - {{ date: {today}, version: "{suite}", action: init, audit_verdict: PENDING }}\n',
              text, count=1)
kbver.write_text(text, encoding="utf-8")
print(f"  engine_version={suite}, history reset to init@{today}")
PY
fi

# ─── Remember the base this KB was cloned from ─────────────────────────────
# /kb-update merges later improvements from here, even after `origin` points to the
# project's own repo. Credentials inside the URL are dropped, never written.
KBBASE="$REPO_ROOT/_meta/config/kb-base.yml"
BASE_URL="$(git -C "$REPO_ROOT" config --get remote.origin.url 2>/dev/null | sed -E 's#://[^/@]+@#://#' || true)"
if [[ ! -f "$KBBASE" && -n "$BASE_URL" ]] && BASE_SHA="$(git -C "$REPO_ROOT" rev-parse --verify -q HEAD)"; then
  log "Recording the KB base (_meta/config/kb-base.yml)"
  mkdir -p "$(dirname "$KBBASE")"
  printf '%s\n' '# Bộ KB base mà KB này lấy công cụ về. `kb-update.py` đọc và ghi file này.' \
    "source: \"$BASE_URL\"" 'ref: main' "commit: \"$BASE_SHA\"" 'skip: []' > "$KBBASE"
fi

# ─── Reset CHANGELOG.md to THIS project's own history ──────────────────────
# CHANGELOG.md is cloned verbatim, so it still carries the ENGINE's development
# history (kb_tools/, pipeline, versions 1.x — upstream's log, not this project's).
# If left as-is, /kb-generate appends this project's doc entries ON TOP of engine
# history and the two logs get mixed forever. Reset it to a fresh project log:
# keep the preamble (before the first `## [` heading), drop the engine history,
# start a clean `[Unreleased]` with an init entry. Guarded by a marker so a re-run
# (or /kb-generate's defensive check) never wipes real project entries.
# Engine history is NOT lost — /kb-upgrade reads it from upstream git (origin/main),
# never from this local file.
CHANGELOG="$REPO_ROOT/CHANGELOG.md"
CHANGELOG_MARKER="<!-- project-changelog: reset at scaffold — engine dev history lives upstream (origin/main), not here -->"
if [[ -f "$CHANGELOG" ]]; then
  if grep -qF "$CHANGELOG_MARKER" "$CHANGELOG"; then
    log "CHANGELOG.md already project-scoped (marker present) — leaving intact"
  else
    log "Resetting CHANGELOG.md to this project's own history (engine history stays upstream)"
    python3 - "$CHANGELOG" "$PROJECT_NAME" "$DATE_TODAY" "$CHANGELOG_MARKER" <<'PY'
import sys, pathlib, re
path, project, today, marker = (pathlib.Path(sys.argv[1]), sys.argv[2], sys.argv[3], sys.argv[4])
text = path.read_text(encoding="utf-8")
# Preamble = everything before the first version heading (`## [...]`). Fall back to
# a minimal header if none is found (unexpected shape) so we never emit an empty file.
m = re.search(r'(?m)^## \[', text)
preamble = text[:m.start()].rstrip() if m else (
    "# Changelog\n\n"
    "> Change history for this knowledge base. Format: [Keep a Changelog](https://keepachangelog.com/en/1.1.0/).\n"
    "> Versioning: SemVer when the manifest schema changes; date-based for content updates.\n\n"
    "> **Commit rule:** Every PR that edits knowledge updates the `[Unreleased]` section here.\n"
    "> On release, rename `[Unreleased]` to a version + date heading."
)
fresh = (
    f"{preamble}\n\n"
    f"{marker}\n\n"
    "## [Unreleased]\n\n"
    "### Added\n"
    f"- Khởi tạo knowledge base cho {project} (scaffold từ KB-template engine). "
    "Lịch sử phát triển engine nằm ở upstream git (`origin/main`), KHÔNG trộn vào "
    "changelog của dự án này — từ đây trở đi chỉ ghi thay đổi tài liệu/tri thức của dự án.\n"
)
path.write_text(fresh, encoding="utf-8")
print(f"  CHANGELOG.md reset → project log for {project} @ {today}")
PY
  fi
fi

# ─── Post-init ────────────────────────────────────────────────────────────
log "Personalization complete."
log ""
log "Next steps:"
log "  /kb-generate     # scan your code repos and generate the docs"
log "  /kb-audit        # benchmark & verify the KB"
log "  (then) git add -A && git commit -m 'chore: init knowledge base for $PROJECT_NAME'"
log "  see agents/kb-init.md for the full walkthrough"
