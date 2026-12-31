"""Filesystem + git helpers shared by all scanners.

Lifted verbatim from the original ``scan-code.py`` so behaviour is identical.
"""

from __future__ import annotations

import fnmatch
import subprocess
import sys
import tarfile
import tempfile
from contextlib import contextmanager
from pathlib import Path
from typing import Iterable, Iterator


def use_utf8_stdio() -> None:
    """Emit UTF-8 with LF everywhere (Windows defaults to cp1252 + CRLF)."""
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8", newline="\n")


def read_text(p: Path) -> str:
    try:
        return p.read_text(encoding="utf-8", errors="replace")
    except (OSError, IsADirectoryError):
        return ""


def _skip_unsafe(member: tarfile.TarInfo, dest: str) -> "tarfile.TarInfo | None":
    """``data`` filter that drops unsafe members (e.g. links leaving the repo)."""
    try:
        return tarfile.data_filter(member, dest)
    except tarfile.FilterError:
        return None


@contextmanager
def checkout_ref(repo_dir: Path, ref: str) -> "Iterator[tuple[Path, str]]":
    """Export ``ref`` of the repo to a temp dir; yield (dir, commit sha).

    The repo's working tree and branches are not touched. Raises ``ValueError``
    when ``ref`` does not resolve, so a typo never scans the wrong code.
    """
    rev = git_head(repo_dir, ref)
    if rev == "unknown":
        raise ValueError(f"ref '{ref}' not found in {repo_dir}")
    with tempfile.TemporaryDirectory(prefix="kb-scan-") as tmp:
        archive = Path(tmp) / "src.tar"
        subprocess.run(
            ["git", "-C", str(repo_dir), "archive", "-o", str(archive), rev],
            check=True, capture_output=True, timeout=600,
        )
        target = Path(tmp) / "src"
        with tarfile.open(archive) as tar:
            tar.extractall(target, filter=_skip_unsafe)
        yield target, rev


def git_head(repo_dir: Path, ref: str = "HEAD") -> str:
    """Return the HEAD commit SHA of the git repo containing ``repo_dir``.

    Returns ``"unknown"`` when ``repo_dir`` is not a git working tree (or git is
    unavailable) so the scan never fails.
    """
    try:
        out = subprocess.run(
            ["git", "-C", str(repo_dir), "rev-parse", "--verify", "--quiet", f"{ref}^{{commit}}"],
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
        rel = p.relative_to(root).as_posix()
        if any(fnmatch.fnmatch(rel, pat) or fnmatch.fnmatch(str(p), pat) for pat in ignore):
            continue
        yield p
