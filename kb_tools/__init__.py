"""kb_tools — packaged knowledge-base tooling.

This package wraps the previously-loose `_meta/scripts/*.py` entrypoints into
importable modules with a stable public API and Typer console-scripts.

The loose `_meta/scripts/*.py` files are kept as thin shims that import from
here, so existing CI / skills that invoke `./_meta/scripts/scan-code.py` keep
working unchanged.

Primary new capability: an AST (tree-sitter) parsing layer for C# / .NET — the
language with the richest set of detectors in the original regex scanner — with
a documented regex fallback for every other language (and for C# when the
tree-sitter grammar is not installed).
"""

from __future__ import annotations

__version__ = "0.1.0"

from .roots import kb_root  # noqa: F401

__all__ = ["kb_root", "__version__"]
