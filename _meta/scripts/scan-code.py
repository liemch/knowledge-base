#!/usr/bin/env python3
"""
scan-code.py — thin shim over the packaged scanner (``kb_tools``).

The scanner logic now lives in the importable :mod:`kb_tools` package (AST
tree-sitter layer for C#/.NET + regex fallback for other languages). This file
is kept as a shim so the historical invocation path
``./_meta/scripts/scan-code.py [--json|-o FILE|--service ID]`` — used by CI and
the repo's skills — keeps working unchanged.

If the package is not importable (e.g. not installed / not on path), the shim
prepends the knowledge-base root to ``sys.path`` so it works from a plain git
checkout with no install step.

Output contract (unchanged): a single JSON inventory consumed by
``diff-manifest.py`` and ``kb-benchmark.py``. See ``kb_tools/inventory.py``.
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

# Make `kb_tools` importable from a bare checkout (no install required).
# The package sits at <kb-root>/kb_tools; this file is <kb-root>/_meta/scripts.
_KB_ROOT = Path(__file__).resolve().parents[2]
if str(_KB_ROOT) not in sys.path:
    sys.path.insert(0, str(_KB_ROOT))

# ── Backward-compatible re-exports ───────────────────────────────────────────
# Historical callers — and the unit tests in tests/test_scan_code_units.py —
# import helper/detector functions directly off this module. The logic now lives
# in kb_tools; re-export the stable names so those imports keep resolving.
from kb_tools.fsutil import git_head, read_text, walk_files  # noqa: E402,F401
from kb_tools.scan import pretty_print, scan_all  # noqa: E402
from kb_tools.scanners.regex_scanners import (  # noqa: E402,F401
    _fl_resolve,
    _nearest_method_name,
    _ng_resolve,
    _ng_resolve_code,
    _python_nearest_def,
    _strip_ts_comments,
    _ts_nearest_method,
    scan_angular,
    scan_dotnet,
    scan_flutter,
    scan_go,
    scan_python,
    scan_typescript_react,
)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--json", action="store_true", help="Emit JSON")
    parser.add_argument("-o", "--output", type=Path, help="Write JSON to this file")
    parser.add_argument("--service", help="Scan only this service id")
    args = parser.parse_args()

    scan = scan_all(only_service=args.service)

    if args.output:
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(json.dumps(scan, indent=2), encoding="utf-8")
        sys.stderr.write(f"Wrote {args.output}\n")
        return 0

    if args.json:
        print(json.dumps(scan, indent=2))
    else:
        pretty_print(scan)
    return 0


if __name__ == "__main__":
    for _stream in (sys.stdout, sys.stderr):  # Windows defaults to cp1252 + CRLF
        _stream.reconfigure(encoding="utf-8", newline="\n")  # type: ignore[union-attr]
    sys.exit(main())
