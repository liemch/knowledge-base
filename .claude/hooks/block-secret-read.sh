#!/usr/bin/env bash
# PreToolUse hook — blocks Bash commands that read secret files via reader tools.
#
# PROBLEM: Claude Code's `permissions.deny` list only applies to the Read tool.
# Commands like `cat .env.production`, `python3 -c "open('.env.prod').read()"`,
# `head -5 id_rsa`, or `awk '{print}' secrets/db.key` bypass it entirely.
#
# SOLUTION: Intercept Bash PreToolUse events and reject commands that pair a
# reader verb with a secret-looking path. Conservative approach — BLOCK only
# when BOTH conditions are clearly met; FAIL-OPEN on any parse or edge-case
# uncertainty so legitimate work is never wedged.
#
# Hook input (stdin, from Claude Code):
#   {"tool_name":"Bash","tool_input":{"command":"..."},"cwd":"..."}
#
# Exit codes:
#   0  — allow
#   2  — block (stderr returned to model so it can adapt)
#
# False-positive guards:
#   - Only trips when a READER command targets a SECRET PATH.
#   - Editing this hook itself (.claude/hooks/*.sh) is always allowed.
#   - Words appearing in markdown prose or variable names do NOT trip it.
#   - Fail-open on any exception.

set -uo pipefail
export PYTHONUTF8=1  # Windows Python defaults to cp1252

INPUT=$(cat 2>/dev/null || echo '{}')

python3 - <<'PYEOF' "$INPUT"
import sys, re, json

raw = sys.argv[1] if len(sys.argv) > 1 else '{}'

try:
    data = json.loads(raw)
except Exception:
    sys.exit(0)  # fail-open: unparseable input

tool_name = data.get('tool_name', '')
if tool_name != 'Bash':
    sys.exit(0)

command = data.get('tool_input', {}).get('command', '')
if not command:
    sys.exit(0)

# ── Reader verbs ─────────────────────────────────────────────────────────────
# Shell reader commands that read file content to stdout / process it.
# NOTE: jq/yq/bat/rg/tee/find/xargs were added to close a bypass — they are in
# permissions.allow (settings.json) so they are NOT blocked by the Read-tool
# deny-list; this hook is the only layer that catches `jq . secret.json`,
# `yq '.' appsettings.Production.json`, `bat .env.production`, etc.
#   - rg = ripgrep (grep is already covered separately).
#   - tee writes secret content to a file but its arg list is still a secret path.
#   - find/xargs: a `find secrets/ ...` or `xargs cat < secrets/list` walks/feeds
#     secret paths. TRADEOFF: this could in theory trip on a benign
#     `find secrets/ -type d` listing, but the fail-open philosophy plus the
#     ALWAYS_ALLOW_PATTERNS guards (test -[efds], git status/log/diff/ls-files,
#     .claude/hooks/ self-edits) keep legitimate existence/metadata checks
#     passing. Listing a secrets/ tree is itself sensitive, so erring toward
#     block here is acceptable; switch to `test -f <path>` for existence checks.
# The leading `(?:^|[;&|(]|\$\()\s*` anchor pins each verb to command position,
# so short verbs like `rg` cannot match inside another word (e.g. "merge").
READER_PATTERN = re.compile(
    r'(?:^|[;&|(]|\$\()\s*'
    r'(?:cat|less|more|head|tail|xxd|od|strings|nl|base64|dd\s|grep|sed|awk'
    r'|jq|yq|bat|rg|tee|find|xargs)'
    r'\b',
    re.MULTILINE
)

# Python/python3 one-liners that open() a file.
PYTHON_OPEN_PATTERN = re.compile(
    r'(?:python3?)\s+(?:-[cC]|"""\s*-\s*"""|)\s*[\'"].*?open\s*\(',
    re.DOTALL
)

# Alternative: python3 -c "...open(..."
PYTHON_C_OPEN = re.compile(
    r'python3?\s+-[cC]\s+["\'].*?open\s*\(',
    re.DOTALL | re.IGNORECASE
)

def is_reader_command(cmd: str) -> bool:
    if READER_PATTERN.search(cmd):
        return True
    if PYTHON_C_OPEN.search(cmd):
        return True
    return False

# ── Secret path patterns ──────────────────────────────────────────────────────
# Mirror the patterns from permissions.deny in settings.json, translated to
# filename/path-matching regexes. Applied against every whitespace-token in
# the command that looks like a path argument.
SECRET_PATTERNS = [
    # .env variants
    re.compile(r'\.env\.prod(?:uction)?(?:\b|$)', re.IGNORECASE),
    re.compile(r'\.env\.stag(?:ing)?(?:\b|$)', re.IGNORECASE),
    # Generic secret/credential JSON files
    re.compile(r'secret[^/]*\.json$', re.IGNORECASE),
    re.compile(r'credential[^/]*\.json$', re.IGNORECASE),
    # Firebase admin SDK (specific pattern)
    re.compile(r'firebase.*admin.*sdk.*\.json$', re.IGNORECASE),
    # Key / cert material
    re.compile(r'\.pem$', re.IGNORECASE),
    re.compile(r'\.key$', re.IGNORECASE),
    re.compile(r'\.pfx$', re.IGNORECASE),
    re.compile(r'\.p12$', re.IGNORECASE),
    # SSH private keys
    re.compile(r'(?:^|/)id_rsa(?:\b|$)', re.IGNORECASE),
    re.compile(r'(?:^|/)id_ed25519(?:\b|$)', re.IGNORECASE),
    # secrets/ directory path
    re.compile(r'(?:^|/)secrets/'),
    # appsettings prod/staging
    re.compile(r'appsettings\.(?:Production|Staging)\.json$', re.IGNORECASE),
]

# ── Allow-list: never block these even if they match above ───────────────────
ALWAYS_ALLOW_PATTERNS = [
    # Editing the hook scripts themselves
    re.compile(r'\.claude/hooks/'),
    # Checking if a file EXISTS (test -f) rather than reading it
    re.compile(r'\btest\s+-[efds]\b'),
    # Git status / log / diff on secret file names (just filenames, not content)
    re.compile(r'\bgit\s+(?:status|log|diff|ls-files)\b'),
]

def path_matches_secret(token: str) -> tuple[bool, str]:
    """Return (matches, pattern_description) for the first matching secret pattern."""
    for pat in SECRET_PATTERNS:
        if pat.search(token):
            return True, pat.pattern
    return False, ''

def extract_path_tokens(cmd: str) -> list[str]:
    """
    Extract tokens from the command that could be file paths.
    We look at:
      1. Quoted strings (single/double).
      2. Unquoted tokens that contain '/' or start with '.'.
      3. The entire command (for grep patterns like: grep foo .env.production).
    """
    tokens = []
    # Quoted strings
    tokens += re.findall(r'"([^"]+)"', cmd)
    tokens += re.findall(r"'([^']+)'", cmd)
    # Unquoted path-looking tokens
    for tok in cmd.split():
        if '/' in tok or tok.startswith('.') or tok.startswith('~'):
            tokens.append(tok)
    # Include the whole command for pattern matching (e.g. grep output piped)
    tokens.append(cmd)
    return tokens

def check_always_allow(cmd: str) -> bool:
    for pat in ALWAYS_ALLOW_PATTERNS:
        if pat.search(cmd):
            return True
    return False

# ── Main check ────────────────────────────────────────────────────────────────
try:
    if check_always_allow(command):
        sys.exit(0)

    if not is_reader_command(command):
        sys.exit(0)

    tokens = extract_path_tokens(command)
    for token in tokens:
        matched, pattern = path_matches_secret(token)
        if matched:
            print(
                f"\n[BLOCKED] block-secret-read.sh\n"
                f"The command appears to READ a secret file:\n"
                f"  command : {command[:200]}\n"
                f"  matched : {token[:200]!r}\n"
                f"  pattern : {pattern}\n\n"
                f"Reading secret files via Bash reader commands bypasses the\n"
                f"permissions.deny list which only covers the Read tool.\n"
                f"If you need the VALUE of this secret, retrieve it from a\n"
                f"secrets manager or environment variable instead.\n"
                f"If you need to CHECK EXISTENCE (not read), use: test -f <path>",
                file=sys.stderr
            )
            sys.exit(2)

    sys.exit(0)

except Exception:
    # Fail-open: any unexpected error must not block the session.
    sys.exit(0)
PYEOF
