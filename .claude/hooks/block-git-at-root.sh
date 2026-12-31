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

# No configured root → no-op (safe default).
if [ -z "${BLOCK_GIT_ROOT:-}" ]; then
  exit 0
fi

# Read JSON input from stdin.
INPUT=$(cat || echo '{}')

# Parse command + cwd via python (jq optional).
parse_input() {
  python3 -c "
import json, sys
try:
    data = json.loads('''$INPUT''')
    cmd = data.get('tool_input', {}).get('command', '')
    cwd = data.get('cwd', '')
    print(f'CMD={cmd!r}')
    print(f'CWD={cwd!r}')
except Exception:
    print(f'CMD=\"\"')
    print(f'CWD=\"\"')
" 2>/dev/null || true
}

eval "$(parse_input)"

# Fail-open on parse failure.
[ -z "${CMD:-}" ] && exit 0
[ -z "${CWD:-}" ] && exit 0

# Explicit bypass.
if echo "$CMD" | grep -qE '(^|\s)ALLOW_GIT_ROOT=1\b'; then
  exit 0
fi

# Only act when cwd is exactly BLOCK_GIT_ROOT.
if [ "$CWD" != "$BLOCK_GIT_ROOT" ]; then
  exit 0
fi

# Detect git command at the start of the command or after a chaining operator.
if echo "$CMD" | grep -qE '(^|[;&|]|\$\()\s*git\s'; then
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
