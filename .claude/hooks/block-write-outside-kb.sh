#!/usr/bin/env bash
# PreToolUse hook — blocks Write/Edit/MultiEdit operations outside the KB root.
#
# PROBLEM: CLAUDE.md §6 says "Never modify the source repo from inside this
# knowledge-base repo." This is currently pure prose — nothing enforces it.
# An agent could accidentally call Write with an absolute path pointing at the
# source code repo, violating the lane model.
#
# SOLUTION: For every Write/Edit/MultiEdit call, resolve the target path and
# confirm it lives under the KB root (or an allowed temp/scratch directory).
# Block with exit 2 otherwise.
#
# KB ROOT DETECTION (in order):
#   1. Walk up from `cwd` looking for a directory that has BOTH `CLAUDE.md`
#      AND `_meta/manifest.yml` — that is the KB root.
#   2. Fall back to `git rev-parse --show-toplevel`.
#   3. Fall back to `cwd` itself (fail-open if git also unavailable).
#
# ALWAYS ALLOW:
#   - Paths under the KB root.
#   - Paths under $TMPDIR, /tmp, /private/tmp.
#   - Any path containing `/scratchpad` (per-session scratchpad convention).
#   - The agent memory store: a `memory` segment under `~/.claude/projects/`
#     (Claude Code persistent memory — never source code or KB docs).
#   - The plan-mode store: anything under `~/.claude/plans/`
#     (Claude Code plan files — never source code or KB docs).
#   - Absolute path is a symlink whose realpath is inside KB root or temp.
#   - Agent-context files (`CLAUDE.md`, `CLAUDE.local.md`, `AGENTS.md`, anything
#     under a `.claude/` dir) ANYWHERE in the workspace subtree (the KB's parent
#     directory = scan-config `code_root`). These are the sanctioned outputs of
#     kb-generate Bước 5.8 — per-repo + workspace-root operating manuals
#     that point back at the KB. They are never source code, so the lane model
#     ("source repo stays read-only") still holds; bounding to the KB parent
#     stops a stray `CLAUDE.md` write landing at an arbitrary disk location.
#
# FAIL-OPEN on any parse error or exception so no legitimate KB work is wedged.
#
# Hook input (stdin, from Claude Code):
#   {"tool_name":"Write","tool_input":{"file_path":"/abs/path"},"cwd":"..."}
#   {"tool_name":"Edit","tool_input":{"file_path":"/abs/path"},"cwd":"..."}
#   {"tool_name":"MultiEdit","tool_input":{"file_path":"/abs/path"},"cwd":"..."}
#
# Exit codes:
#   0  — allow
#   2  — block (stderr returned to model so it can adapt)

set -uo pipefail

INPUT=$(cat 2>/dev/null || echo '{}')

python3 - <<'PYEOF' "$INPUT"
import sys, os, json, subprocess

raw = sys.argv[1] if len(sys.argv) > 1 else '{}'

try:
    data = json.loads(raw)
except Exception:
    sys.exit(0)  # fail-open

tool_name = data.get('tool_name', '')
if tool_name not in ('Write', 'Edit', 'MultiEdit'):
    sys.exit(0)

file_path = data.get('tool_input', {}).get('file_path', '')
cwd = data.get('cwd', '')

if not file_path:
    sys.exit(0)  # no path to check — fail-open

# ── Resolve absolute path ─────────────────────────────────────────────────────
def resolve_path(fp: str, base: str) -> str:
    """Return normalised absolute path."""
    if not os.path.isabs(fp):
        fp = os.path.join(base or os.getcwd(), fp)
    # Resolve symlinks if the path exists; otherwise just normalise.
    try:
        return os.path.realpath(fp)
    except Exception:
        return os.path.normpath(fp)

target = resolve_path(file_path, cwd)

# ── Temp / scratchpad allow-list ─────────────────────────────────────────────
import tempfile

def _real(p: str) -> str:
    try:
        return os.path.realpath(p)
    except Exception:
        return os.path.normpath(p)

# Collect all candidate temp roots: env var + Python's gettempdir() (which
# follows macOS's per-user /var/folders/…/T dir) + well-known Unix paths.
# Also resolve symlinks so /tmp → /private/tmp comparisons work on macOS.
_temp_roots = set()
for _candidate in (
    os.environ.get('TMPDIR', ''),
    tempfile.gettempdir(),
    '/tmp',
    '/private/tmp',
    '/var/tmp',
):
    if _candidate:
        _temp_roots.add(_real(_candidate))

def is_temp_or_scratchpad(path: str) -> bool:
    real_path = _real(path)
    for root in _temp_roots:
        norm_root = root.rstrip(os.sep)
        if real_path == norm_root or real_path.startswith(norm_root + os.sep):
            return True
    if '/scratchpad' in path or '/scratchpad' in real_path:
        return True
    return False

if is_temp_or_scratchpad(target):
    sys.exit(0)

# ── Agent memory store allow-list ─────────────────────────────────────────────
# The agent's persistent memory lives at ~/.claude/projects/<slug>/memory/ —
# OUTSIDE the KB by design (it is Claude Code state, never source code or KB
# docs). MEMORY.md + the per-fact files are the sanctioned memory outputs, so a
# Write there must not trip the KB-boundary rule. Bounded to a `memory` segment
# under ~/.claude/projects/ so it can't allow arbitrary writes into ~/.claude/.
def is_agent_memory_target(path: str) -> bool:
    proj_root = os.path.join(os.path.expanduser('~'), '.claude', 'projects')
    real = _real(path)
    if not (real == proj_root or real.startswith(proj_root + os.sep)):
        return False
    return 'memory' in real.split(os.sep)

if is_agent_memory_target(target):
    sys.exit(0)

# ── Plan-mode store allow-list ────────────────────────────────────────────────
# Claude Code writes plan files to ~/.claude/plans/ (plan mode / ExitPlanMode).
# Like the memory store, this is Claude Code state that lives OUTSIDE the KB by
# design — never source code or KB docs — so a Write there must not trip the
# KB-boundary rule. Bounded strictly to the ~/.claude/plans/ subtree.
def is_agent_plans_target(path: str) -> bool:
    plans_root = os.path.join(os.path.expanduser('~'), '.claude', 'plans')
    real = _real(path)
    return real == plans_root or real.startswith(plans_root + os.sep)

if is_agent_plans_target(target):
    sys.exit(0)

# ── Detect KB root ─────────────────────────────────────────────────────────────
def find_kb_root_by_sentinels(start: str) -> str | None:
    """Walk upward from start to find the directory with CLAUDE.md + _meta/manifest.yml."""
    current = os.path.normpath(start)
    while True:
        has_claude = os.path.isfile(os.path.join(current, 'CLAUDE.md'))
        has_manifest = os.path.isfile(os.path.join(current, '_meta', 'manifest.yml'))
        if has_claude and has_manifest:
            return current
        parent = os.path.dirname(current)
        if parent == current:
            break
        current = parent
    return None

def find_kb_root_by_git(start: str) -> str | None:
    """Fall back to git rev-parse."""
    try:
        result = subprocess.run(
            ['git', 'rev-parse', '--show-toplevel'],
            capture_output=True, text=True, cwd=start or '/', timeout=5
        )
        if result.returncode == 0:
            return result.stdout.strip()
    except Exception:
        pass
    return None

kb_root = None

# Try sentinel walk from cwd
if cwd:
    kb_root = find_kb_root_by_sentinels(cwd)

# Try sentinel walk from file_path's directory
if not kb_root and file_path:
    fp_dir = os.path.dirname(resolve_path(file_path, cwd))
    kb_root = find_kb_root_by_sentinels(fp_dir)

# Fall back to git
if not kb_root:
    kb_root = find_kb_root_by_git(cwd or '.')

# Last resort: use cwd as KB root (fail-open)
if not kb_root:
    kb_root = cwd or '.'

try:
    kb_root_norm = os.path.realpath(kb_root)
except Exception:
    kb_root_norm = os.path.normpath(kb_root)

# ── Check target is under KB root ─────────────────────────────────────────────
kb_prefix = kb_root_norm.rstrip(os.sep) + os.sep

def is_under_kb(path: str) -> bool:
    norm = path.rstrip(os.sep)
    return norm == kb_root_norm or path.startswith(kb_prefix)

if is_under_kb(target):
    sys.exit(0)

# ── Agent-context exception (kb-generate Bước 5.8) ──────────────────────
# Bước 5.8 is the ONE pipeline phase that writes OUTSIDE the KB: it seeds agent
# operating-manuals (`CLAUDE.md` / `AGENTS.md` / `.claude/**`) at the workspace
# root (the KB's parent dir = scan-config `code_root`) and in each sibling source
# repo, all pointing back at the KB. Those are agent context, never source code,
# so permitting them keeps the lane model intact while letting 5.8 work. Bounded
# to the workspace subtree (KB parent) so it can't seed files at arbitrary paths.
def is_agent_context_target(path: str) -> bool:
    if os.path.basename(path) in ('CLAUDE.md', 'CLAUDE.local.md', 'AGENTS.md'):
        return True
    return '.claude' in path.split(os.sep)  # any file inside a `.claude/` dir

workspace_root = os.path.dirname(kb_root_norm)
ws_prefix = workspace_root.rstrip(os.sep) + os.sep

def is_under_workspace(path: str) -> bool:
    norm = path.rstrip(os.sep)
    return norm == workspace_root or path.startswith(ws_prefix)

if is_agent_context_target(target) and is_under_workspace(target):
    sys.exit(0)

# ── Block ─────────────────────────────────────────────────────────────────────
print(
    f"\n[BLOCKED] block-write-outside-kb.sh\n"
    f"Write/Edit target is outside the Knowledge Base root.\n\n"
    f"  tool      : {tool_name}\n"
    f"  target    : {file_path}\n"
    f"  resolved  : {target}\n"
    f"  KB root   : {kb_root_norm}\n\n"
    f"CLAUDE.md §6: \"Never modify the source repo from inside this\n"
    f"knowledge-base repo.\" The KB boundary is enforced by this hook.\n\n"
    f"If you need to write a temporary file, use $TMPDIR or a path\n"
    f"containing '/scratchpad' — those are always allowed.\n"
    f"If this target IS inside the KB and the detection is wrong,\n"
    f"check that CLAUDE.md and _meta/manifest.yml exist at the KB root.",
    file=sys.stderr
)
sys.exit(2)
PYEOF
