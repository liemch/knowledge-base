#!/usr/bin/env bash
# PreToolUse hook — refuses `git` commands run at a configured non-repo root.
#
# Use case: a monorepo workspace root that has NO `.git` of its own. Each subproject
# below it is its own repo. Running `git` at the workspace root will either:
#   - fail with "fatal: not a git repository"
#   - or worse: walk up to a parent `.git` and commit into the wrong place.
#
# Configure the root with the BLOCK_GIT_ROOT env var (set via .claude/settings.json#env
# or your shell). If BLOCK_GIT_ROOT is empty, the hook is a no-op.
#
# Hook input (stdin, from Claude Code):
#   {"tool_name": "Bash", "tool_input": {"command": "..."}, "cwd": "/path"}
#
# Exit codes:
#   0  — allow
#   2  — block (stderr is sent back to the model so it can adapt)
#   !0 — error (the run continues, error is logged)
#
# Bypass: prefix the command with `ALLOW_GIT_ROOT=1` (e.g. to initialise a new repo).

set -euo pipefail
export PYTHONUTF8=1  # Windows Python defaults to cp1252

# No configured root → no-op (safe default).
if [ -z "${BLOCK_GIT_ROOT:-}" ]; then
  exit 0
fi

# Read JSON input from stdin.
INPUT=$(cat || echo '{}')

# Parse command + cwd via python (jq optional). Values come back NUL-separated and are
# only ever read into variables — never eval'd, so `$(...)`/quotes inside the command
# are not executed or mangled by this hook.
CMD=""
CWD=""
{ IFS= read -r -d '' CMD; IFS= read -r -d '' CWD; } < <(
  printf '%s' "$INPUT" | python3 -c '
import json, sys
try:
    data = json.load(sys.stdin)
    cmd = str(data.get("tool_input", {}).get("command", "") or "")
    cwd = str(data.get("cwd", "") or "")
except Exception:
    cmd = cwd = ""
sys.stdout.write(cmd.replace("\0", "") + "\0" + cwd.replace("\0", "") + "\0")
' 2>/dev/null
) || true

# Fail-open on parse failure.
[ -z "$CMD" ] && exit 0
[ -z "$CWD" ] && exit 0

# Explicit bypass.
if grep -qE '(^|\s)ALLOW_GIT_ROOT=1\b' <<<"$CMD"; then
  exit 0
fi

# Only act when cwd is exactly BLOCK_GIT_ROOT.
if [ "$CWD" != "$BLOCK_GIT_ROOT" ]; then
  exit 0
fi

# Detect git command at the start of the command or after a chaining operator.
if grep -qE '(^|[;&|]|\$\()\s*git\s' <<<"$CMD"; then
  cat <<EOF >&2
❌ BLOCKED: \`git\` invoked at workspace root \`$BLOCK_GIT_ROOT\`.

This directory has been configured (via BLOCK_GIT_ROOT) as a non-repo workspace
root. \`cd\` into the relevant subproject and run \`git\` from there.

If you really do need to run \`git\` here (e.g. to initialise a new repo at this
path), prefix the command with:

    ALLOW_GIT_ROOT=1 git <command>

See .claude/README.md § hooks.
EOF
  exit 2
fi

exit 0
