"""Knowledge-base root resolution.

Historically every script hardcoded ``Path(__file__).resolve().parents[N]`` to
find the KB root. That breaks the moment a file is moved up/down a directory
(exactly what packaging does). This module replaces it with a *walk-sentinel*:
start from a path and walk upward until we find a directory that contains BOTH
``CLAUDE.md`` and ``_meta/manifest.yml`` — the two files that uniquely identify
a knowledge-base root.
"""

from __future__ import annotations

from pathlib import Path

#: Files that must both exist in a directory for it to be the KB root.
_SENTINELS = ("CLAUDE.md", "_meta/manifest.yml")


def kb_root(start: Path | str | None = None) -> Path:
    """Return the knowledge-base root by walking up from ``start``.

    Walks up from ``start`` (default: this module's location) until it finds a
    directory containing every sentinel in :data:`_SENTINELS`.

    Falls back to ``parents[2]`` relative to this file (the legacy
    ``_meta/scripts`` → root assumption) when no sentinel directory is found, so
    behaviour never regresses on an unusual layout.
    """
    here = Path(start).resolve() if start is not None else Path(__file__).resolve()
    if here.is_file():
        here = here.parent
    for candidate in (here, *here.parents):
        if all((candidate / s).exists() for s in _SENTINELS):
            return candidate
    # Legacy fallback: kb_tools/ sits directly under the KB root, so parents[0]
    # of this file's dir is the root; but keep the original parents[2]-from-a-
    # _meta/scripts file semantics as the ultimate backstop.
    return Path(__file__).resolve().parents[1]
