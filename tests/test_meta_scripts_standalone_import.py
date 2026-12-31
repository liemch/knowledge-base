"""
test_meta_scripts_standalone_import.py — regression guard for the kb_root() migration.

Every ``_meta/scripts/*.py`` that imports ``kb_tools`` must still run standalone in the
CI *lightweight* jobs that do NOT ``pip install -e .`` — the ``.kb_base`` job installs
only ``pyyaml`` + ``jsonschema`` and then runs e.g. ``python3 _meta/scripts/check-frontmatter.py``
(quick-audit), ``kb-benchmark.py`` (benchmark) and ``diff-manifest.py`` (report).

The migration replaced each script's inline ``Path(__file__).resolve().parents[2]`` root
logic with ``from kb_tools.roots import kb_root``. Run as ``python3 <script>`` with no
installed package, ``sys.path[0]`` is the script's own dir (``_meta/scripts/``), so the
``kb_tools`` package at the repo root is NOT importable and the import raised
``ModuleNotFoundError: No module named 'kb_tools'`` — turning the BLOCKING gates red.
Each script now prepends its repo root to ``sys.path`` before the import (matching the
long-standing pattern in ``scan-code.py``); this test locks that in.

Simulating "kb_tools not installed" inside the test venv (which DOES have ``-e .``):
run the script under ``python -S`` so site initialisation is skipped and the editable
install's ``.pth`` is never processed → ``kb_tools`` drops off ``sys.path``. The
wheel-installed deps (``pyyaml`` / ``jsonschema``) are re-added via ``PYTHONPATH=<purelib>``,
and the cwd is a tmp dir outside the repo so ``kb_tools`` cannot leak in. Without the
per-script bootstrap this raises ``ModuleNotFoundError``; with it, the script's own
``sys.path.insert`` makes the import succeed. (Verified to go RED if the bootstrap is removed.)
"""
from __future__ import annotations

import os
import subprocess
import sys
import sysconfig

import pytest

from conftest import SCRIPTS_DIR

# Scripts that import kb_tools at module load → must self-bootstrap sys.path.
KB_TOOLS_SCRIPTS = sorted(
    p.name
    for p in SCRIPTS_DIR.glob("*.py")
    if "kb_tools" in p.read_text(encoding="utf-8")
)


def _ci_like_env() -> dict[str, str]:
    """Env that mimics a lightweight CI job: real wheel deps reachable, but the
    editable kb_tools hidden (combined with `python -S` at the call site)."""
    env = os.environ.copy()
    env["PYTHONPATH"] = sysconfig.get_paths()["purelib"]
    env.pop("PYTHONHOME", None)
    return env


def test_glob_found_kb_tools_scripts():
    # Guard the guard: an empty list would make the parametrised test vacuously pass.
    assert KB_TOOLS_SCRIPTS, "expected at least one _meta/scripts/*.py importing kb_tools"


@pytest.mark.parametrize("script", KB_TOOLS_SCRIPTS)
def test_script_imports_without_installed_package(script: str, tmp_path):
    proc = subprocess.run(
        [sys.executable, "-S", str(SCRIPTS_DIR / script), "--help"],
        env=_ci_like_env(),
        cwd=tmp_path,  # outside the repo: kb_tools must come from the script's own bootstrap
        capture_output=True,
        text=True, encoding="utf-8",
    )
    assert "No module named 'kb_tools'" not in proc.stderr, (
        f"{script} did not self-bootstrap kb_tools (would fail in CI lightweight jobs):\n"
        f"{proc.stderr}"
    )
    # --help is handled by argparse AFTER the module-level kb_tools import + kb_root()
    # call have already run, so a clean exit proves the standalone import path works.
    assert proc.returncode == 0, f"{script} --help exited {proc.returncode}:\n{proc.stderr}"
