#!/usr/bin/env bash
# doctor.sh — is this machine set up to run the KB tooling?
#
# Bash on purpose: it has to report a missing Python. Read-only.
# Exit 0 = ready (warnings allowed), 1 = something required is missing.
set -uo pipefail
export PYTHONUTF8=1

ROOT="$(cd "$(dirname "$0")/../.." && pwd)"
cd "$ROOT" || exit 1
ERRORS=0

ok()   { echo "✓ $1"; }
warn() { echo "⚠ $1"; echo "    → $2"; }
fail() { echo "✗ $1"; echo "    → $2"; ERRORS=$((ERRORS + 1)); }

echo "=== KB doctor ==="

# Run it instead of `command -v`: Windows ships a python3 stub that only opens the Store.
if python3 -c 'import sys; sys.exit(sys.version_info < (3, 12))' >/dev/null 2>&1; then
  ok "python3 $(python3 -c 'import platform; print(platform.python_version(), end="")')"
  MISSING="$(python3 -c '
import importlib.util as u
mods = ("yaml", "jsonschema", "typer", "tree_sitter", "tree_sitter_c_sharp")
print(" ".join(m for m in mods if u.find_spec(m) is None), end="")')"
  if [ -z "$MISSING" ]; then
    ok "Python packages"
  else
    fail "Missing Python packages: $MISSING" 'python3 -m pip install -e ".[dev]"'
  fi
else
  fail "python3 >= 3.12 does not run — hooks and scripts cannot work" \
    "Install Python 3.12+. On Windows also copy python.exe to python3.exe in its folder, then restart the terminal and Claude Code"
fi

# Feed each guard an event it must refuse; anything but exit 2 lets the action through.
expect_block() {
  printf '%s' "$2" | CLAUDE_PROJECT_DIR="$ROOT" bash ".claude/hooks/$1" >/dev/null 2>&1
  local code=$?
  if [ "$code" -eq 2 ]; then
    ok "Hook $1 blocks"
  else
    fail "Hook $1 does NOT block (exit $code)" "Fix python3 first, then run this again"
  fi
}
expect_block block-secret-read.sh \
  '{"tool_name":"Bash","tool_input":{"command":"cat .env.production"}}'
expect_block block-write-outside-kb.sh \
  '{"tool_name":"Write","tool_input":{"file_path":"/kb-doctor-outside/x.txt"},"cwd":"."}'

# Without symlink support git checks a link out as a text file holding its target.
BROKEN=0
while IFS= read -r link; do
  [ -L "$link" ] || BROKEN=$((BROKEN + 1))
done < <(git ls-files -s 2>/dev/null | awk '$1 == "120000"' | cut -f2)
if [ "$BROKEN" -eq 0 ]; then
  ok "Symlinks (.claude/agents, .agents/skills)"
else
  warn "$BROKEN symlinks were checked out as plain text — Claude Code cannot load the kb-* agents" \
    "Windows: turn on Developer Mode, run 'git config core.symlinks true', then check out .claude/agents and .agents again"
fi

for tool in yq ajv; do
  if command -v "$tool" >/dev/null 2>&1; then ok "$tool"; else
    warn "$tool not found (optional)" "Scripts fall back to Python or skip that check"; fi
done

echo ""
if [ "$ERRORS" -gt 0 ]; then echo "NOT READY: $ERRORS problem(s)"; exit 1; fi
echo "READY"
