"""
test_block_drive_out_of_scope_hook.py — PreToolUse Drive scope-guard.

`.claude/hooks/block-drive-out-of-scope.sh` intercepts MCP Google Drive tool
calls (`mcp__claude_ai_Google_Drive__*`) and enforces the whitelist/blacklist
documented in CLAUDE.local.md "Google Drive MCP — scope guard" (issue #4).

Unlike the Bash secret-read hook (fail-open), this hook FAILS CLOSED: with no
`ALLOWED_ROOT_ID` configured, every Drive tool is blocked — "no scope" must
never mean "whole-Drive access".

We invoke the REAL hook as a subprocess, piping the Claude Code event JSON on
stdin, with `ALLOWED_ROOT_ID` set via the subprocess env. No real Drive calls
are made — the hook decides purely from the event JSON + env.
"""
from __future__ import annotations

import json
import os
import subprocess
from pathlib import Path

import pytest

REPO_ROOT = Path(__file__).resolve().parents[1]
HOOK = REPO_ROOT / ".claude" / "hooks" / "block-drive-out-of-scope.sh"

ALLOW = 0
BLOCK = 2

FAKE_ROOT = "FAKE_ROOT_123"
DRIVE = "mcp__claude_ai_Google_Drive__"


def _run(
    tool: str,
    tool_input: dict,
    *,
    allowed_root: str | None = FAKE_ROOT,
    full_tool_name: str | None = None,
) -> subprocess.CompletedProcess:
    """Invoke the hook with an MCP Drive PreToolUse event on stdin.

    `allowed_root=None` clears ALLOWED_ROOT_ID from the subprocess env.
    `full_tool_name` overrides the tool_name (for the non-Drive no-op case).
    """
    tool_name = full_tool_name if full_tool_name is not None else DRIVE + tool
    event = {
        "tool_name": tool_name,
        "tool_input": tool_input,
        "cwd": str(REPO_ROOT),
    }
    env = dict(os.environ)
    env.pop("ALLOWED_ROOT_ID", None)
    if allowed_root is not None:
        env["ALLOWED_ROOT_ID"] = allowed_root
    return subprocess.run(
        ["bash", str(HOOK)],
        input=json.dumps(event),
        capture_output=True,
        text=True, encoding="utf-8",
        env=env,
    )


# ---------------------------------------------------------------------------
# MUST BLOCK (exit 2)
# ---------------------------------------------------------------------------

def test_fail_closed_when_allowed_root_unset():
    # Any Drive tool, even an otherwise-fine read, blocks with no scope set.
    r = _run("read_file_content", {"fileId": "abc"}, allowed_root=None)
    assert r.returncode == BLOCK, r.stderr
    assert "ALLOWED_ROOT_ID" in r.stderr


def test_fail_closed_unset_even_for_in_scope_search():
    r = _run(
        "search_files",
        {"query": f"'{FAKE_ROOT}' in parents"},
        allowed_root=None,
    )
    assert r.returncode == BLOCK, r.stderr


@pytest.mark.parametrize("tool", ["list_recent_files", "get_file_permissions"])
def test_blacklisted_tools_always_block(tool):
    r = _run(tool, {})
    assert r.returncode == BLOCK, r.stderr


def test_search_without_allowed_root_parent_is_blocked():
    r = _run("search_files", {"query": "name = 'foo' and trashed = false"})
    assert r.returncode == BLOCK, r.stderr


def test_search_owner_me_is_blocked():
    r = _run("search_files", {"query": "'me' in owners"})
    assert r.returncode == BLOCK, r.stderr


def test_create_file_outside_root_is_blocked():
    r = _run("create_file", {"name": "x.md", "parents": ["SOME_OTHER_FOLDER"]})
    assert r.returncode == BLOCK, r.stderr


def test_create_file_with_no_parent_is_blocked_fail_closed():
    # Ambiguous destination → fail closed.
    r = _run("create_file", {"name": "x.md"})
    assert r.returncode == BLOCK, r.stderr


def test_copy_file_outside_root_is_blocked():
    r = _run("copy_file", {"fileId": "abc", "parentId": "OTHER"})
    assert r.returncode == BLOCK, r.stderr


def test_read_with_parent_hint_outside_root_is_blocked():
    r = _run("get_file_metadata", {"fileId": "abc", "parentId": "OTHER"})
    assert r.returncode == BLOCK, r.stderr


# ---------------------------------------------------------------------------
# MUST ALLOW (exit 0)
# ---------------------------------------------------------------------------

def test_search_with_allowed_root_in_parents_is_allowed():
    # kb-sync-knowledge style: "'<id>' in parents"
    r = _run("search_files", {"query": f"'{FAKE_ROOT}' in parents and trashed = false"})
    assert r.returncode == ALLOW, r.stderr


def test_search_with_parentid_equals_allowed_root_is_allowed():
    r = _run("search_files", {"query": f"parentId = '{FAKE_ROOT}'"})
    assert r.returncode == ALLOW, r.stderr


def test_read_file_content_with_scope_set_is_allowed():
    # fileId reads: hook can't resolve parent chain offline; allowed once scope set.
    r = _run("read_file_content", {"fileId": "abc"})
    assert r.returncode == ALLOW, r.stderr


def test_get_file_metadata_with_scope_set_is_allowed():
    r = _run("get_file_metadata", {"fileId": "abc"})
    assert r.returncode == ALLOW, r.stderr


def test_download_file_content_with_scope_set_is_allowed():
    r = _run("download_file_content", {"fileId": "abc"})
    assert r.returncode == ALLOW, r.stderr


def test_create_file_into_allowed_root_is_allowed():
    # kb-sync-drive style: parents: ["<ALLOWED_ROOT_ID>"]
    r = _run(
        "create_file",
        {"name": "knowledge-from-code", "parents": [FAKE_ROOT]},
    )
    assert r.returncode == ALLOW, r.stderr


def test_copy_file_into_allowed_root_is_allowed():
    r = _run("copy_file", {"fileId": "abc", "parentId": FAKE_ROOT})
    assert r.returncode == ALLOW, r.stderr


def test_non_drive_tool_is_noop():
    # Defensive: a non-Drive tool name is a no-op exit 0 even with no scope.
    r = _run(
        "irrelevant",
        {"command": "rm -rf /"},
        allowed_root=None,
        full_tool_name="Bash",
    )
    assert r.returncode == ALLOW, r.stderr


# ---------------------------------------------------------------------------
# PROOF OF TEETH — the in-scope search must NOT just pass for any input;
# flipping the parent id off ALLOWED_ROOT must flip the verdict to BLOCK.
# ---------------------------------------------------------------------------

def test_teeth_search_scope_is_what_gates():
    in_scope = _run("search_files", {"query": f"'{FAKE_ROOT}' in parents"})
    out_scope = _run("search_files", {"query": "'WRONG_ID' in parents"})
    assert in_scope.returncode == ALLOW, in_scope.stderr
    assert out_scope.returncode == BLOCK, out_scope.stderr
