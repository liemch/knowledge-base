"""
test_golden_fixtures.py — Golden-fixture regression tests for each language detector.

Each test:
  1. Runs the scanner's detection function against the mini-repo fixture.
  2. Normalises the output (sorts lists so order doesn't matter).
  3. Asserts byte-equality against the checked-in golden JSON.

If a scanner's output changes unexpectedly the test fails and you must either
fix the scanner bug OR, if the change is intentional, regenerate the golden
file with:

    python3 -m pytest tests/test_golden_fixtures.py -k <name> --update-golden

(--update-golden is handled below if the env var UPDATE_GOLDEN=1 is set.)
"""
from __future__ import annotations

import json
import os
from dataclasses import asdict
from pathlib import Path

import pytest

from conftest import GOLDEN_DIR, MINI_REPO_DIR, load_script

# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

scan_code = load_script("scan-code")


def _norm_endpoints(endpoints):
    """Normalise endpoint list: sort by (method, path, handler)."""
    return sorted(
        [
            {
                "method": e.method,
                "path": e.path,
                "handler": e.handler,
                "file": e.file,
                "permission": e.permission,
            }
            for e in endpoints
        ],
        key=lambda x: (x["method"], x["path"], x["handler"]),
    )


def _norm_workers(workers):
    return sorted(
        [{"name": w.name, "schedule": w.schedule, "file": w.file} for w in workers],
        key=lambda x: x["name"],
    )


def _norm_rpc(rpc_methods):
    return sorted(
        [{"service": r.service, "method": r.method, "direction": r.direction, "file": r.file}
         for r in rpc_methods],
        key=lambda x: (x["service"], x["method"]),
    )


def _norm_routes(web_routes):
    return sorted(
        [{"path": r.path, "component": r.component, "file": r.file} for r in web_routes],
        key=lambda x: x["path"],
    )


def _inv_to_norm(inv) -> dict:
    """Convert a ServiceInventory to a normalised dict for comparison."""
    return {
        "endpoints": _norm_endpoints(inv.endpoints),
        "workers": _norm_workers(inv.workers),
        "permissions": sorted(inv.permissions),
        "rpc_methods": _norm_rpc(inv.rpc_methods),
        "web_routes": _norm_routes(inv.web_routes),
        "state_modules": sorted(inv.state_modules),
    }


def _load_golden(name: str) -> dict:
    return json.loads((GOLDEN_DIR / f"{name}.json").read_text(encoding="utf-8"))


def _maybe_update_golden(name: str, actual: dict) -> None:
    """Write new golden file when UPDATE_GOLDEN=1 is set in the environment."""
    if os.environ.get("UPDATE_GOLDEN") == "1":
        path = GOLDEN_DIR / f"{name}.json"
        path.write_text(json.dumps(actual, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
        pytest.skip(f"Updated golden file: {path}")


# ---------------------------------------------------------------------------
# .NET / C# detector
# ---------------------------------------------------------------------------

class TestGoldenDotnet:
    """Golden fixture for the dotnet (C#) detector."""

    def _scan(self):
        root = MINI_REPO_DIR / "dotnet_svc"
        svc = {"id": "dotnet-svc", "path": "dotnet_svc", "route_prefix": "api/v1"}
        return scan_code.scan_dotnet(svc, root, [], {})

    def test_endpoints_golden(self):
        inv = self._scan()
        actual = _inv_to_norm(inv)
        _maybe_update_golden("dotnet_svc", actual)
        golden = _load_golden("dotnet_svc")
        assert actual["endpoints"] == golden["endpoints"], (
            "dotnet endpoint output changed — update golden or fix the scanner"
        )

    def test_workers_golden(self):
        inv = self._scan()
        actual = _inv_to_norm(inv)
        golden = _load_golden("dotnet_svc")
        assert actual["workers"] == golden["workers"]

    def test_permissions_golden(self):
        inv = self._scan()
        actual = _inv_to_norm(inv)
        golden = _load_golden("dotnet_svc")
        assert actual["permissions"] == golden["permissions"]

    def test_full_golden(self):
        """All fields match the golden file in one assertion."""
        inv = self._scan()
        actual = _inv_to_norm(inv)
        golden = _load_golden("dotnet_svc")
        assert actual == golden


# ---------------------------------------------------------------------------
# Python / FastAPI detector
# ---------------------------------------------------------------------------

class TestGoldenPython:
    """Golden fixture for the Python (FastAPI) detector."""

    def _scan(self):
        root = MINI_REPO_DIR / "python_svc"
        svc = {"id": "python-svc", "path": "python_svc", "framework": "fastapi"}
        return scan_code.scan_python(svc, root, [], {})

    def test_endpoints_golden(self):
        inv = self._scan()
        actual = _inv_to_norm(inv)
        _maybe_update_golden("python_svc", actual)
        golden = _load_golden("python_svc")
        assert actual["endpoints"] == golden["endpoints"]

    def test_celery_workers_golden(self):
        """Celery @task and @app.task decorators both produce Worker entries."""
        inv = self._scan()
        actual = _inv_to_norm(inv)
        golden = _load_golden("python_svc")
        assert actual["workers"] == golden["workers"]

    def test_full_golden(self):
        inv = self._scan()
        actual = _inv_to_norm(inv)
        golden = _load_golden("python_svc")
        assert actual == golden


# ---------------------------------------------------------------------------
# Go detector
# ---------------------------------------------------------------------------

class TestGoldenGo:
    """Golden fixture for the Go (chi/mux) detector."""

    def _scan(self):
        root = MINI_REPO_DIR / "go_svc"
        svc = {"id": "go-svc", "path": "go_svc"}
        return scan_code.scan_go(svc, root, [], {})

    def test_endpoints_golden(self):
        inv = self._scan()
        actual = _inv_to_norm(inv)
        _maybe_update_golden("go_svc", actual)
        golden = _load_golden("go_svc")
        assert actual["endpoints"] == golden["endpoints"]

    def test_full_golden(self):
        inv = self._scan()
        actual = _inv_to_norm(inv)
        golden = _load_golden("go_svc")
        assert actual == golden


# ---------------------------------------------------------------------------
# TypeScript / React detector
# ---------------------------------------------------------------------------

class TestGoldenReact:
    """Golden fixture for the TypeScript/React detector."""

    def _scan(self):
        root = MINI_REPO_DIR / "react_svc"
        svc = {
            "id": "react-svc",
            "path": "react_svc",
            "routes_glob": "src/App.tsx",
            "state_glob": "src/**/*Slice.ts",
        }
        return scan_code.scan_typescript_react(svc, root, [], {})

    def test_routes_golden(self):
        inv = self._scan()
        actual = _inv_to_norm(inv)
        _maybe_update_golden("react_svc", actual)
        golden = _load_golden("react_svc")
        assert actual["web_routes"] == golden["web_routes"]

    def test_state_modules_golden(self):
        inv = self._scan()
        actual = _inv_to_norm(inv)
        golden = _load_golden("react_svc")
        assert actual["state_modules"] == golden["state_modules"]

    def test_full_golden(self):
        inv = self._scan()
        actual = _inv_to_norm(inv)
        golden = _load_golden("react_svc")
        assert actual == golden


# ---------------------------------------------------------------------------
# Angular detector
# ---------------------------------------------------------------------------

class TestGoldenAngular:
    """Golden fixture for the Angular detector."""

    def _scan(self):
        root = MINI_REPO_DIR / "angular_svc"
        svc = {"id": "angular-svc", "path": "angular_svc"}
        return scan_code.scan_angular(svc, root, [], {})

    def test_routes_golden(self):
        inv = self._scan()
        actual = _inv_to_norm(inv)
        _maybe_update_golden("angular_svc", actual)
        golden = _load_golden("angular_svc")
        assert actual["web_routes"] == golden["web_routes"]

    def test_endpoints_golden(self):
        """Angular service HTTP calls resolve to REST paths."""
        inv = self._scan()
        actual = _inv_to_norm(inv)
        golden = _load_golden("angular_svc")
        assert actual["endpoints"] == golden["endpoints"]

    def test_permissions_golden(self):
        """Route appCode/actionCode pairs produce permission strings."""
        inv = self._scan()
        actual = _inv_to_norm(inv)
        golden = _load_golden("angular_svc")
        assert actual["permissions"] == golden["permissions"]

    def test_full_golden(self):
        inv = self._scan()
        actual = _inv_to_norm(inv)
        golden = _load_golden("angular_svc")
        assert actual == golden


# ---------------------------------------------------------------------------
# Next.js (App Router) detector
# ---------------------------------------------------------------------------

class TestGoldenNextjs:
    """Golden fixture for the Next.js (App Router) detector."""

    def _scan(self):
        root = MINI_REPO_DIR / "nextjs_svc"
        svc = {"id": "nextjs-svc", "path": "nextjs_svc"}
        return scan_code.scan_nextjs_app_router(svc, root, [], {})

    def test_endpoints_golden(self):
        """One Endpoint per exported HTTP-verb function; path derived from the folder."""
        inv = self._scan()
        actual = _inv_to_norm(inv)
        _maybe_update_golden("nextjs_svc", actual)
        golden = _load_golden("nextjs_svc")
        assert actual["endpoints"] == golden["endpoints"]

    def test_arrow_function_handler_not_detected(self):
        """Known limitation: `export const POST = async () => {...}` is not matched."""
        inv = self._scan()
        assert not any(e.file.endswith("webhooks/route.ts") for e in inv.endpoints)

    def test_routes_golden(self):
        """page.tsx folder path becomes the route; route groups `(admin)` are dropped."""
        inv = self._scan()
        actual = _inv_to_norm(inv)
        golden = _load_golden("nextjs_svc")
        assert actual["web_routes"] == golden["web_routes"]

    def test_full_golden(self):
        inv = self._scan()
        actual = _inv_to_norm(inv)
        golden = _load_golden("nextjs_svc")
        assert actual == golden


# ---------------------------------------------------------------------------
# Flutter / Dart detector
# ---------------------------------------------------------------------------

class TestGoldenFlutter:
    """Golden fixture for the Flutter/Dart detector."""

    def _scan(self):
        root = MINI_REPO_DIR / "flutter_svc"
        svc = {"id": "flutter-svc", "path": "flutter_svc"}
        return scan_code.scan_flutter(svc, root, [], {})

    def test_routes_golden(self):
        inv = self._scan()
        actual = _inv_to_norm(inv)
        _maybe_update_golden("flutter_svc", actual)
        golden = _load_golden("flutter_svc")
        assert actual["web_routes"] == golden["web_routes"]

    def test_state_bloc_cubit_golden(self):
        """BLoC and Cubit classes both appear in state_modules."""
        inv = self._scan()
        actual = _inv_to_norm(inv)
        golden = _load_golden("flutter_svc")
        assert actual["state_modules"] == golden["state_modules"]

    def test_endpoint_url_constants_golden(self):
        """Static URL constants in url.dart resolve to endpoint entries."""
        inv = self._scan()
        actual = _inv_to_norm(inv)
        golden = _load_golden("flutter_svc")
        assert actual["endpoints"] == golden["endpoints"]

    def test_full_golden(self):
        inv = self._scan()
        actual = _inv_to_norm(inv)
        golden = _load_golden("flutter_svc")
        assert actual == golden
