"""Per-language scanners.

Two layers:

* :mod:`kb_tools.scanners.regex_scanners` — the original hand-written regex
  detectors, preserved verbatim. They remain the implementation for every
  language that has not yet been migrated to an AST grammar, and the documented
  fallback for C# when the tree-sitter grammar is unavailable.

* :mod:`kb_tools.scanners.csharp_ast` — an AST (tree-sitter) detector for C# /
  .NET, the language with the richest detector set. When the ``tree-sitter`` +
  ``tree-sitter-c-sharp`` packages are importable it replaces the regex C#
  detector; otherwise the registry transparently falls back to regex.

:data:`DETECTORS` is the dispatch table consumed by :mod:`kb_tools.scan`. Its
keys and the inventory each detector returns are identical to the original
``scan-code.py`` — the JSON output contract is unchanged.
"""

from __future__ import annotations

from . import regex_scanners as _rx

# Hybrid C# detector: prefer tree-sitter, fall back to regex when the grammar
# is not installed. The selection happens once at import time.
try:
    from .csharp_ast import TREE_SITTER_AVAILABLE as DOTNET_USES_TREE_SITTER
    from .csharp_ast import scan_dotnet_ast as _scan_dotnet
except Exception:  # pragma: no cover - exercised only when import itself fails
    _scan_dotnet = _rx.scan_dotnet
    DOTNET_USES_TREE_SITTER = False

#: language id → detector function ``(svc, root, ignore, tuning) -> ServiceInventory``
DETECTORS = {
    "dotnet": _scan_dotnet,
    "typescript-react": _rx.scan_typescript_react,
    "python": _rx.scan_python,
    "go": _rx.scan_go,
    "angular": _rx.scan_angular,
    "flutter": _rx.scan_flutter,
    "nextjs-app-router": _rx.scan_nextjs_app_router,
}

__all__ = ["DETECTORS", "DOTNET_USES_TREE_SITTER"]
