"""Filesystem + git helpers shared by all scanners.

Lifted verbatim from the original ``scan-code.py`` so behaviour is identical.
"""

from __future__ import annotations

import fnmatch
import subprocess
from pathlib import Path
from typing import Iterable


def read_text(p: Path) -> str:
    try:
        return p.read_text(encoding="utf-8", errors="replace")
    except (OSError, IsADirectoryError):
        return ""


def git_head(repo_dir: Path) -> str:
    """Return the HEAD commit SHA of the git repo containing ``repo_dir``.

    Returns ``"unknown"`` when ``repo_dir`` is not a git working tree (or git is
    unavailable) so the scan never fails.
    """
    try:
        out = subprocess.run(
            ["git", "-C", str(repo_dir), "rev-parse", "HEAD"],
            capture_output=True,
            text=True,
            timeout=10,
        )
    except (OSError, subprocess.SubprocessError):
        return "unknown"
    if out.returncode != 0:
        return "unknown"
    sha = out.stdout.strip()
    return sha or "unknown"


def walk_files(root: Path, suffix: str, ignore: Iterable[str]) -> Iterable[Path]:
    for p in root.rglob(f"*{suffix}"):
        rel = str(p.relative_to(root))
        if any(fnmatch.fnmatch(rel, pat) or fnmatch.fnmatch(str(p), pat) for pat in ignore):
            continue
        yield p
