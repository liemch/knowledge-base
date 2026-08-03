"""
test_block_write_outside_kb_hook.py — PreToolUse KB-boundary write-guard.

`.claude/hooks/block-write-outside-kb.sh` enforces CLAUDE.md §6 ("Never modify
the source repo from inside this knowledge-base repo") by blocking Write/Edit/
MultiEdit whose resolved target is outside the KB root — EXCEPT:
  - paths under the KB root,
  - temp / scratchpad paths,
  - agent-context files (`CLAUDE.md` / `AGENTS.md` / anything under `.claude/`)
    anywhere in the workspace subtree (the KB's parent dir). This last carve-out
    is what lets kb-generate Bước 5.8 seed per-repo + workspace-root
    operating manuals; it is bounded to the workspace and to agent-context
    filenames so source code stays read-only.

We invoke the REAL hook as a subprocess with a synthetic workspace/KB/repo tree
on disk and the Claude Code event JSON on stdin. TMPDIR/TEMP/TMP are cleared in
the subprocess env so the pytest tmp_path fixture is NOT mistaken for a temp
allow-path (which would mask every block).
"""
from __future__ import annotations

import json
import os
import shutil
import subprocess
import tempfile
from collections.abc import Iterator
from pathlib import Path

import pytest

REPO_ROOT = Path(__file__).resolve().parents[1]
HOOK = REPO_ROOT / ".claude" / "hooks" / "block-write-outside-kb.sh"

ALLOW = 0
BLOCK = 2


@pytest.fixture
def ws() -> Iterator[Path]:
    """A workspace tree: <ws>/kb is the KB root; <ws>/repo1 is a sibling repo.

    Deliberately rooted UNDER the repo (a non-temp location) instead of pytest's
    tmp_path: the hook treats /tmp, /var/tmp and $TMPDIR as temp allow-paths, and
    on Linux CI pytest's tmp_path lives under /tmp — which would make the whole
    synthetic tree a temp path and mask every block test. A non-temp base exercises
    the real KB-boundary logic on every platform.
    """
    base = Path(tempfile.mkdtemp(prefix=".kbhook-test-", dir=REPO_ROOT))
    try:
        workspace = base / "workspace"
        kb = workspace / "kb"
        (kb / "_meta").mkdir(parents=True)
        (kb / "CLAUDE.md").write_text("# KB\n")
        (kb / "_meta" / "manifest.yml").write_text("version: 1\n")
        (kb / "services").mkdir()
        (workspace / "repo1" / "src").mkdir(parents=True)
        (base / "elsewhere").mkdir()  # outside the workspace subtree
        yield workspace
    finally:
        shutil.rmtree(base, ignore_errors=True)


def _run(
    file_path: Path, *, cwd: Path, tool: str = "Write", home: Path | None = None
) -> subprocess.CompletedProcess:
    event = {"tool_name": tool, "tool_input": {"file_path": str(file_path)}, "cwd": str(cwd)}
    env = dict(os.environ)
    for var in ("TMPDIR", "TEMP", "TMP"):
        env.pop(var, None)  # don't let the fixture path count as a temp allow-path
    if home is not None:
        env["HOME"] = str(home)  # drive os.path.expanduser('~') for the memory allow-list
    return subprocess.run(
        ["bash", str(HOOK)],
        input=json.dumps(event),
        capture_output=True,
        text=True,
        env=env,
    )


# ── MUST ALLOW ────────────────────────────────────────────────────────────────

def test_write_inside_kb_is_allowed(ws: Path):
    r = _run(ws / "kb" / "services" / "x.md", cwd=ws / "kb")
    assert r.returncode == ALLOW, r.stderr


def test_workspace_root_claude_md_is_allowed(ws: Path):
    # Bước 5.8 workspace-root operating manual.
    r = _run(ws / "CLAUDE.md", cwd=ws / "kb")
    assert r.returncode == ALLOW, r.stderr


def test_workspace_root_dotclaude_is_allowed(ws: Path):
    r = _run(ws / ".claude" / "settings.json", cwd=ws / "kb")
    assert r.returncode == ALLOW, r.stderr


def test_workspace_root_agents_md_is_allowed(ws: Path):
    r = _run(ws / "AGENTS.md", cwd=ws / "kb")
    assert r.returncode == ALLOW, r.stderr


def test_sibling_repo_claude_md_is_allowed(ws: Path):
    # Bước 5.8 per-repo operating manual.
    r = _run(ws / "repo1" / "CLAUDE.md", cwd=ws / "kb")
    assert r.returncode == ALLOW, r.stderr


def test_sibling_repo_dotclaude_is_allowed(ws: Path):
    r = _run(ws / "repo1" / ".claude" / "settings.json", cwd=ws / "kb")
    assert r.returncode == ALLOW, r.stderr


def test_non_write_tool_is_noop(ws: Path):
    # A source path that WOULD block, but under a non-write tool → no-op allow.
    r = _run(ws / "repo1" / "src" / "Program.cs", cwd=ws / "kb", tool="Read")
    assert r.returncode == ALLOW, r.stderr


# ── MUST BLOCK ────────────────────────────────────────────────────────────────

def test_sibling_repo_source_is_blocked(ws: Path):
    r = _run(ws / "repo1" / "src" / "Program.cs", cwd=ws / "kb")
    assert r.returncode == BLOCK, r.stderr
    assert "outside the Knowledge Base root" in r.stderr


def test_sibling_repo_non_context_doc_is_blocked(ws: Path):
    # A plain doc (not CLAUDE.md/AGENTS.md, not under .claude/) outside the KB.
    r = _run(ws / "repo1" / "README.md", cwd=ws / "kb")
    assert r.returncode == BLOCK, r.stderr


def test_agent_context_file_outside_workspace_is_blocked(ws: Path):
    # CLAUDE.md is agent-context, but this path is OUTSIDE the workspace subtree
    # (sibling of the workspace) → the workspace bound must still block it.
    r = _run(ws.parent / "elsewhere" / "CLAUDE.md", cwd=ws / "kb")
    assert r.returncode == BLOCK, r.stderr


# ── PROOF OF TEETH ────────────────────────────────────────────────────────────

def test_teeth_only_filename_flips_verdict(ws: Path):
    # Same directory, same workspace — only the basename differs. The carve-out
    # must gate on it: CLAUDE.md allowed, a .cs source file blocked.
    allowed = _run(ws / "repo1" / "CLAUDE.md", cwd=ws / "kb")
    blocked = _run(ws / "repo1" / "Worker.cs", cwd=ws / "kb")
    assert allowed.returncode == ALLOW, allowed.stderr
    assert blocked.returncode == BLOCK, blocked.stderr


# ── Agent memory store allow-list ─────────────────────────────────────────────
# `is_agent_memory_target` lets Claude Code write its persistent memory at
# ~/.claude/projects/<slug>/memory/ — OUTSIDE the KB by design — while staying
# bounded to a `memory` segment under ~/.claude/projects/ so it can't open up
# arbitrary writes into ~/.claude/. The fake HOME is rooted under the repo (a
# non-temp location) so it isn't swallowed by the temp allow-list, and realpath'd
# so it aligns with the hook's realpath comparison.

@pytest.fixture
def fake_home(ws: Path) -> Iterator[Path]:
    # OUTSIDE the workspace subtree: sibling of the workspace, so a non-memory
    # hit falls through to the KB-boundary block instead of the agent-context
    # carve-out (which only fires under the workspace).
    home = (ws.parent / "home").resolve()
    (home / ".claude" / "projects" / "slug" / "memory").mkdir(parents=True)
    yield home


def test_agent_memory_file_is_allowed(ws: Path, fake_home: Path):
    target = fake_home / ".claude" / "projects" / "slug" / "memory" / "MEMORY.md"
    r = _run(target, cwd=ws / "kb", home=fake_home)
    assert r.returncode == ALLOW, r.stderr


def test_agent_memory_nested_fact_file_is_allowed(ws: Path, fake_home: Path):
    target = fake_home / ".claude" / "projects" / "slug" / "memory" / "facts" / "x.md"
    r = _run(target, cwd=ws / "kb", home=fake_home)
    assert r.returncode == ALLOW, r.stderr


def test_projects_file_without_memory_segment_is_blocked(ws: Path, fake_home: Path):
    # Under ~/.claude/projects/ but NOT in a `memory` segment → not memory state.
    target = fake_home / ".claude" / "projects" / "slug" / "notes.md"
    r = _run(target, cwd=ws / "kb", home=fake_home)
    assert r.returncode == BLOCK, r.stderr


def test_claude_settings_json_is_still_blocked(ws: Path, fake_home: Path):
    # ~/.claude/settings.json is not under projects/ → the memory carve-out must
    # not widen to all of ~/.claude/.
    target = fake_home / ".claude" / "settings.json"
    r = _run(target, cwd=ws / "kb", home=fake_home)
    assert r.returncode == BLOCK, r.stderr


# ── Plan-mode store allow-list ────────────────────────────────────────────────
# `is_agent_plans_target` lets Claude Code write plan files at ~/.claude/plans/
# (plan mode / ExitPlanMode) — OUTSIDE the KB by design — while staying bounded
# strictly to the ~/.claude/plans/ subtree so it can't open up arbitrary writes
# into ~/.claude/. Same fake-HOME rationale as the memory-store tests above.

def test_agent_plans_file_is_allowed(ws: Path, fake_home: Path):
    target = fake_home / ".claude" / "plans" / "some-plan.md"
    r = _run(target, cwd=ws / "kb", home=fake_home)
    assert r.returncode == ALLOW, r.stderr


def test_agent_plans_nested_file_is_allowed(ws: Path, fake_home: Path):
    target = fake_home / ".claude" / "plans" / "sub" / "x.md"
    r = _run(target, cwd=ws / "kb", home=fake_home)
    assert r.returncode == ALLOW, r.stderr


def test_claude_dir_sibling_of_plans_is_still_blocked(ws: Path, fake_home: Path):
    # ~/.claude/planshoard/… must NOT match: the plans carve-out is bounded to the
    # exact ~/.claude/plans/ subtree, not any path prefixed with "plans".
    target = fake_home / ".claude" / "planshoard" / "x.md"
    r = _run(target, cwd=ws / "kb", home=fake_home)
    assert r.returncode == BLOCK, r.stderr
