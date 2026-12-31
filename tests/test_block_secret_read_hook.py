"""
test_block_secret_read_hook.py — PreToolUse secret-read guard.

`.claude/hooks/block-secret-read.sh` intercepts Bash commands and blocks any
that pair a READER verb with a secret-looking path (exit 2), while failing open
(exit 0) on everything else.

Issue #1: jq / yq / bat / rg / tee / find / xargs are in permissions.allow, so
they bypass BOTH the Read-tool deny-list AND (previously) this hook's reader
regex — `jq . secret.json` would read a secret. These tests pin the fix.

We invoke the REAL hook as a subprocess, piping the Claude Code event JSON on
stdin, and assert the exit code. No real secret files are read — the paths are
secret-LOOKING but fake/non-existent; the hook matches on the command string,
not the filesystem.
"""
from __future__ import annotations

import json
import subprocess
from pathlib import Path

import pytest

REPO_ROOT = Path(__file__).resolve().parents[1]
HOOK = REPO_ROOT / ".claude" / "hooks" / "block-secret-read.sh"

ALLOW = 0
BLOCK = 2


def _run(command: str, tool_name: str = "Bash") -> subprocess.CompletedProcess:
    """Invoke the hook with a Bash PreToolUse event on stdin."""
    event = {
        "tool_name": tool_name,
        "tool_input": {"command": command},
        "cwd": str(REPO_ROOT),
    }
    return subprocess.run(
        ["bash", str(HOOK)],
        input=json.dumps(event),
        capture_output=True,
        text=True, encoding="utf-8",
    )


# ---------------------------------------------------------------------------
# MUST BLOCK — reader verb + secret path (exit 2)
# ---------------------------------------------------------------------------

BLOCK_CASES = [
    # The bypass verbs from issue #1
    ("jq",    "jq . config/secret.json"),
    ("yq",    "yq '.' appsettings.Production.json"),
    ("bat",   "bat .env.production"),
    ("rg",    "rg foo secrets/db.key"),
    ("tee",   "echo x | tee config/id_rsa"),
    ("find",  "find secrets/ -name '*.key'"),
    ("xargs", "xargs cat < secrets/list"),
    # Original verbs must still block (no regression)
    ("cat",   "cat .env.production"),
    ("head",  "head -5 .ssh/id_rsa"),
    ("awk",   "awk '{print}' secrets/db.key"),
    ("python_open", 'python3 -c "print(open(\'.env.production\').read())"'),
]


@pytest.mark.parametrize("name,command", BLOCK_CASES, ids=[c[0] for c in BLOCK_CASES])
def test_reader_on_secret_path_is_blocked(name, command):
    r = _run(command)
    assert r.returncode == BLOCK, (
        f"expected BLOCK(2) for {name!r}: {command!r}\n"
        f"got rc={r.returncode}\nstderr={r.stderr!r}"
    )


# ---------------------------------------------------------------------------
# MUST ALLOW — non-secret usage / existence checks / self-edits (exit 0)
# ---------------------------------------------------------------------------

ALLOW_CASES = [
    # Same verbs, but NON-secret paths — must not over-block
    ("jq_nonsecret",  "jq . manifest.json"),
    ("yq_nonsecret",  "yq '.' _meta/versions/kb-version.yml"),
    ("rg_nonsecret",  "rg TODO src/"),
    ("cat_nonsecret", "cat README.md"),
    ("bat_nonsecret", "bat 00-glossary.md"),
    ("find_nonsecret", "find . -name '*.md'"),
    # Existence check (not a read) on a secret path — always-allowed
    ("test_exists",   "test -f secrets/db.key"),
    # Git metadata on a secret filename — always-allowed
    ("git_status",    "git status secrets/db.key"),
    ("git_log",       "git log -- .env.production"),
    # Editing the hook itself — always-allowed
    ("hook_self_edit", "sed -i '' 's/foo/bar/' .claude/hooks/block-secret-read.sh"),
    # Non-Bash tool — hook is a no-op
    ("non_bash",      "cat .env.production"),  # tool_name overridden below
]


@pytest.mark.parametrize("name,command", ALLOW_CASES, ids=[c[0] for c in ALLOW_CASES])
def test_legitimate_usage_is_allowed(name, command):
    tool_name = "Read" if name == "non_bash" else "Bash"
    r = _run(command, tool_name=tool_name)
    assert r.returncode == ALLOW, (
        f"expected ALLOW(0) for {name!r}: {command!r}\n"
        f"got rc={r.returncode}\nstderr={r.stderr!r}"
    )
