"""
test_cli_smoke.py — direct smoke tests for the Typer console entrypoints.

Closes the coverage gap flagged in engine-graph.yml (`kb_tools/cli.py` had NO
direct test). cli.py wires three console-scripts declared in
``pyproject.toml [project.scripts]``:

    kb-scan          -> kb_tools.cli:main_scan          (native, single-command)
    kb-diff-manifest -> kb_tools.cli:main_diff_manifest (delegates to _meta/scripts)
    kb-benchmark     -> kb_tools.cli:main_benchmark     (delegates to _meta/scripts)

These tests pin: (1) the [project.scripts] declarations still point at real
callables; (2) the native `scan` command's branches (--json / -o / --service)
without needing a real KB tree (``scan_all`` is monkeypatched); (3) the two
delegating entrypoints forward to the right script's ``main`` and propagate its
exit code. No real scan / script run is performed, so the test is deterministic.
"""
from __future__ import annotations

import json
import sys
import tomllib
from pathlib import Path

import pytest
from typer.testing import CliRunner

from kb_tools import cli

REPO_ROOT = Path(__file__).resolve().parents[1]
runner = CliRunner()


def test_console_scripts_declared_and_callable():
    """The 3 [project.scripts] entrypoints exist and resolve to real callables."""
    data = tomllib.loads((REPO_ROOT / "pyproject.toml").read_text(encoding="utf-8"))
    scripts = data["project"]["scripts"]
    assert scripts == {
        "kb-scan": "kb_tools.cli:main_scan",
        "kb-diff-manifest": "kb_tools.cli:main_diff_manifest",
        "kb-benchmark": "kb_tools.cli:main_benchmark",
        "kb-graph": "kb_tools.graph.cli:main",
    }
    import importlib

    for target in scripts.values():
        module_name, attr = target.split(":", 1)
        module = importlib.import_module(module_name)
        assert callable(getattr(module, attr)), f"{target} is not callable"


def test_scan_command_exposes_options():
    """The native `scan` command still exposes --json / --output / --service.

    Asserted via the registered command's signature rather than rendered --help
    text, so the check is robust to click/typer help-rendering version drift.
    """
    import inspect

    cmd = cli.app.registered_commands[0]
    params = set(inspect.signature(cmd.callback).parameters)
    assert {"json_out", "output", "service"} <= params


def test_scan_json_emits_valid_json(monkeypatch):
    """`scan --json` prints exactly what scan_all returned, as valid JSON."""
    payload = {"services": [], "warnings": {}}
    monkeypatch.setattr(cli, "scan_all", lambda only_service=None: payload)
    result = runner.invoke(cli.app, ["--json"])
    assert result.exit_code == 0, result.output
    assert json.loads(result.output) == payload


def test_scan_writes_output_file(monkeypatch, tmp_path):
    """`scan -o FILE` writes the JSON to FILE (parent dirs created)."""
    payload = {"services": [{"id": "svc-a"}]}
    monkeypatch.setattr(cli, "scan_all", lambda only_service=None: payload)
    out = tmp_path / "nested" / "inventory.json"
    result = runner.invoke(cli.app, ["-o", str(out)])
    assert result.exit_code == 0, result.output
    assert json.loads(out.read_text(encoding="utf-8")) == payload


def test_scan_forwards_service_filter(monkeypatch):
    """`scan --service X` passes only_service=X through to scan_all."""
    seen: dict[str, object] = {}

    def fake_scan_all(only_service=None):
        seen["only_service"] = only_service
        return {"services": []}

    monkeypatch.setattr(cli, "scan_all", fake_scan_all)
    result = runner.invoke(cli.app, ["--json", "--service", "billing-svc"])
    assert result.exit_code == 0, result.output
    assert seen["only_service"] == "billing-svc"


@pytest.mark.parametrize(
    "entrypoint, script",
    [
        (cli.main_diff_manifest, "diff-manifest.py"),
        (cli.main_benchmark, "kb-benchmark.py"),
    ],
)
def test_delegating_entrypoints_forward_exit_code(monkeypatch, entrypoint, script):
    """The delegating entrypoints load the right script's main and exit with its code."""
    seen: dict[str, object] = {}

    def fake_loader(name):
        seen["name"] = name
        return lambda: 0  # stand-in for the script's main(), returns exit code 0

    monkeypatch.setattr(cli, "_load_script_main", fake_loader)
    with pytest.raises(SystemExit) as exc:
        entrypoint()
    assert exc.value.code == 0
    assert seen["name"] == script


def test_main_scan_is_single_command(monkeypatch):
    """`main_scan` runs the `scan` command directly (kb-scan --json, not kb-scan scan)."""
    payload = {"services": []}
    monkeypatch.setattr(cli, "scan_all", lambda only_service=None: payload)
    monkeypatch.setattr(sys, "argv", ["kb-scan", "--json"])
    with pytest.raises(SystemExit) as exc:
        cli.main_scan()
    assert exc.value.code == 0
