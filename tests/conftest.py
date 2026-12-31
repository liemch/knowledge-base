"""
conftest.py — pytest configuration + module loader helpers.

The scripts under test live in `_meta/scripts/` and are NOT a Python package
(no __init__.py, not installed). We load them via `importlib.util` with the
module registered in `sys.modules` so that intra-module dataclass references
resolve correctly.

Usage in any test file:
    from conftest import load_script

    scan_code = load_script("scan-code")   # loads _meta/scripts/scan-code.py
    kb_bench  = load_script("kb-benchmark")
"""
from __future__ import annotations

import importlib.util
import sys
import tempfile
from pathlib import Path

import pytest

# Resolve paths relative to the repo root (two levels up from this file).
REPO_ROOT = Path(__file__).resolve().parents[1]
SCRIPTS_DIR = REPO_ROOT / "_meta" / "scripts"
FIXTURES_DIR = Path(__file__).resolve().parent / "fixtures"
MINI_REPO_DIR = FIXTURES_DIR / "mini_repo"
GOLDEN_DIR = FIXTURES_DIR / "golden"


def load_script(name: str):
    """
    Load a script from `_meta/scripts/<name>.py` as a module.

    The module is registered in `sys.modules` under `name` (hyphens replaced by
    underscores) so internal `@dataclass` forward references resolve correctly.
    Subsequent calls with the same name return the cached module.

    Args:
        name: Script stem without `.py` (e.g. ``"scan-code"``).

    Returns:
        The loaded module object.
    """
    # Normalise: "scan-code" → "scan_code" for sys.modules key.
    module_key = name.replace("-", "_")
    if module_key in sys.modules:
        return sys.modules[module_key]

    script_path = SCRIPTS_DIR / f"{name}.py"
    if not script_path.exists():
        raise FileNotFoundError(f"Script not found: {script_path}")

    spec = importlib.util.spec_from_file_location(module_key, script_path)
    module = importlib.util.module_from_spec(spec)
    # Register BEFORE exec so @dataclass cls.__module__ resolves correctly.
    sys.modules[module_key] = module
    spec.loader.exec_module(module)
    return module


def _can_symlink() -> bool:
    with tempfile.TemporaryDirectory() as tmp:
        try:
            (Path(tmp) / "link").symlink_to("target")
        except OSError:
            return False
    return True


# Windows without Developer Mode refuses to create symlinks.
needs_symlinks = pytest.mark.skipif(not _can_symlink(), reason="this machine cannot create symlinks")
needs_repo_symlinks = pytest.mark.skipif(
    not (REPO_ROOT / ".agents" / "skills").is_symlink(),
    reason="git checked symlinks out as text files — see _meta/scripts/doctor.sh",
)
