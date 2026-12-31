"""Typer console-scripts for the knowledge-base tooling.

Exposes three entrypoints, wired in ``pyproject.toml [project.scripts]``:

* ``kb-scan``         → AST/regex code scanner (this package, native)
* ``kb-diff-manifest`` → drift report (delegates to the existing script's ``main``)
* ``kb-benchmark``    → KB scorecard (delegates to the existing script's ``main``)

``kb-scan`` is implemented natively against :mod:`kb_tools.scan`. The other two
delegate to the existing ``_meta/scripts/*.py`` ``main()`` functions (loaded as
modules) so their argparse behaviour and output are byte-for-byte unchanged —
this lane intentionally does not rewrite those scripts.
"""

from __future__ import annotations

import importlib.util
import json
import sys
from pathlib import Path
from typing import Optional

import typer

from .fsutil import use_utf8_stdio
from .roots import kb_root
from .scan import pretty_print, scan_all

app = typer.Typer(add_completion=False, help="Knowledge-base scanner & tooling.")


@app.command("scan")
def scan(
    json_out: bool = typer.Option(False, "--json", help="Emit JSON to stdout."),
    output: Optional[Path] = typer.Option(None, "-o", "--output", help="Write JSON to this file."),
    service: Optional[str] = typer.Option(None, "--service", help="Scan only this service id."),
) -> None:
    """Scan source code into the knowledge-base inventory JSON."""
    result = scan_all(only_service=service)
    if output is not None:
        output.parent.mkdir(parents=True, exist_ok=True)
        output.write_text(json.dumps(result, indent=2), encoding="utf-8")
        sys.stderr.write(f"Wrote {output}\n")
        return
    if json_out:
        print(json.dumps(result, indent=2))
    else:
        pretty_print(result)


def main_scan() -> None:
    """``kb-scan`` console-script entrypoint (single-command Typer)."""
    # A single-command Typer app: invoke the command directly so usage reads
    # ``kb-scan --json`` rather than ``kb-scan scan --json``.
    use_utf8_stdio()
    typer.run(scan)


def _load_script_main(script_name: str):
    """Import a ``_meta/scripts/<name>`` module and return its ``main`` callable."""
    path = kb_root() / "_meta" / "scripts" / script_name
    spec = importlib.util.spec_from_file_location(f"_kbscript_{path.stem}", path)
    if spec is None or spec.loader is None:  # pragma: no cover
        raise RuntimeError(f"cannot load {path}")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod.main


def main_diff_manifest() -> None:
    """``kb-diff-manifest`` console-script — delegates to the existing script."""
    use_utf8_stdio()
    raise SystemExit(_load_script_main("diff-manifest.py")())


def main_benchmark() -> None:
    """``kb-benchmark`` console-script — delegates to the existing script."""
    use_utf8_stdio()
    raise SystemExit(_load_script_main("kb-benchmark.py")())


if __name__ == "__main__":
    main_scan()
