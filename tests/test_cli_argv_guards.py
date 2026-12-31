"""
test_cli_argv_guards.py — CLI input hardening for _sync/ script entrypoints.

The scripts under _sync/ are invoked as standalone CLIs by the agent/sync flow.
Each must reject missing / wrong-count / wrong-type argv with a clear `usage:`
message on stderr and exit code 2 (the Unix convention for usage errors).

These run each script as a subprocess (the real invocation path) and assert the
bad-input branch — happy-path behaviour is exercised elsewhere / by the agent.
"""
from __future__ import annotations

import subprocess
import sys
from pathlib import Path

import pytest

REPO_ROOT = Path(__file__).resolve().parents[1]

EXTRACT_UPLOAD = REPO_ROOT / "_sync" / "drive" / "outbound" / "scripts" / "extract-upload.py"
COMPUTE_HASHES = REPO_ROOT / "_sync" / "drive" / "outbound" / "scripts" / "compute-hashes.py"
SCAN_DRIVE = REPO_ROOT / "_sync" / "drive" / "inbound" / "scripts" / "scan-drive.py"


def _run(script: Path, *args: str) -> subprocess.CompletedProcess:
    return subprocess.run(
        [sys.executable, str(script), *args],
        capture_output=True,
        text=True, encoding="utf-8",
    )


# ---------------------------------------------------------------------------
# extract-upload.py — positional <index>, optional --content
# ---------------------------------------------------------------------------

def test_extract_upload_missing_index_exits_2():
    r = _run(EXTRACT_UPLOAD)
    assert r.returncode == 2
    assert "usage:" in r.stderr.lower()


def test_extract_upload_non_numeric_index_exits_2():
    r = _run(EXTRACT_UPLOAD, "notanint")
    assert r.returncode == 2
    assert "integer" in r.stderr.lower()
    assert "usage:" in r.stderr.lower()


def test_extract_upload_too_many_positionals_exits_2():
    r = _run(EXTRACT_UPLOAD, "0", "1")
    assert r.returncode == 2
    assert "usage:" in r.stderr.lower()


# ---------------------------------------------------------------------------
# compute-hashes.py — only optional --json
# ---------------------------------------------------------------------------

def test_compute_hashes_unexpected_arg_exits_2():
    r = _run(COMPUTE_HASHES, "--bogus")
    assert r.returncode == 2
    assert "usage:" in r.stderr.lower()
    assert "--bogus" in r.stderr


# ---------------------------------------------------------------------------
# scan-drive.py — only optional --json
# ---------------------------------------------------------------------------

def test_scan_drive_unexpected_arg_exits_2():
    r = _run(SCAN_DRIVE, "extra-positional")
    assert r.returncode == 2
    assert "usage:" in r.stderr.lower()
    assert "extra-positional" in r.stderr
