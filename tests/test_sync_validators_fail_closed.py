"""
test_sync_validators_fail_closed.py — Drive scope-guard validators (issue #4).

Both `_sync/drive/outbound/scripts/validate-sync-config.sh` and
`_sync/drive/inbound/scripts/validate-inbound-config.sh` previously SKIPPED the
Drive-root check when `ALLOWED_ROOT_ID` was unset (the default scaffold state),
so a fresh KB validated "clean" with the scope-guard unenforced.

Acceptance #2: an unset `ALLOWED_ROOT_ID` must now be an ERROR (non-zero exit
with a clear message), not a silent skip. We run the REAL validator scripts as
subprocesses against the repo's real config files with the env var cleared.

The scripts emit warnings about unclassified .md files and may exit non-zero
for other reasons too; we assert specifically on the fail-closed ERROR LINE so
the test pins the behaviour we changed, not incidental config state.
"""
from __future__ import annotations

import os
import subprocess
from pathlib import Path

import pytest

REPO_ROOT = Path(__file__).resolve().parents[1]

SYNC_VALIDATOR = REPO_ROOT / "_sync" / "drive" / "outbound" / "scripts" / "validate-sync-config.sh"
INBOUND_VALIDATOR = REPO_ROOT / "_sync" / "drive" / "inbound" / "scripts" / "validate-inbound-config.sh"

ERROR_LINE = "✗ ALLOWED_ROOT_ID env is not set"


def _run_validator(script: Path) -> subprocess.CompletedProcess:
    env = dict(os.environ)
    env.pop("ALLOWED_ROOT_ID", None)
    return subprocess.run(
        ["bash", str(script)],
        capture_output=True,
        text=True, encoding="utf-8",
        cwd=str(REPO_ROOT),
        env=env,
    )


@pytest.mark.parametrize(
    "script",
    [SYNC_VALIDATOR, INBOUND_VALIDATOR],
    ids=["sync-config", "inbound-config"],
)
def test_validator_fails_closed_when_allowed_root_unset(script):
    assert script.exists(), f"validator missing: {script}"
    r = _run_validator(script)
    combined = r.stdout + r.stderr
    assert r.returncode != 0, (
        f"expected non-zero exit when ALLOWED_ROOT_ID unset; got 0\n"
        f"stdout={r.stdout!r}\nstderr={r.stderr!r}"
    )
    assert ERROR_LINE in combined, (
        f"expected fail-closed error line in output.\n{combined!r}"
    )
