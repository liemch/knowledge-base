"""Scan orchestration — config loading, dispatch, JSON assembly.

This is the packaged equivalent of the original ``scan-code.py`` ``scan_all`` /
config / stats logic. The emitted JSON is byte-compatible with the original
contract consumed by ``diff-manifest.py`` and ``kb-benchmark.py``.
"""

from __future__ import annotations

import sys
from datetime import datetime, timezone
from pathlib import Path

try:
    import yaml
except ImportError:  # pragma: no cover
    sys.stderr.write("PyYAML required: pip install pyyaml\n")
    raise

from .fsutil import checkout_ref, git_head
from .inventory import ServiceInventory, inv_to_dict
from .roots import kb_root
from .scanners import DETECTORS
from .scanners.extract import apply_extract

# Stable, greppable marker for the "configured-but-empty" silent-miss warning.
# The drift report (``diff-manifest.py``) and the tests key off this token,
# so keep it stable. See GitLab issue #6.
EMPTY_SCAN_MARKER = "0 results"

def _is_empty_inventory(inv: ServiceInventory) -> bool:
    """True when a configured service produced NO primary artifacts at all.

    These are the artifact lists that count as "the scanner found something". If
    ALL of them are empty for a service that HAS scan-config, the scan may be a
    SILENT MISS (wrong framework / router-var / file-naming for the regex
    detector) rather than a genuinely empty service.
    """
    return not (
        inv.endpoints
        or inv.rpc_methods
        or inv.workers
        or inv.web_routes
        or inv.permissions
        or inv.state_modules
    )


def _empty_scan_note(svc_id: str, lang: str | None) -> str:
    """Build the stable, actionable silent-miss note (contains EMPTY_SCAN_MARKER)."""
    return (
        f"⚠ {EMPTY_SCAN_MARKER} — service '{svc_id}' ({lang}) has scan-config "
        "but the scanner found no endpoints/rpc/workers/routes/permissions. "
        "This may be a SILENT MISS (wrong framework/router-var/file-naming for the "
        "regex detector), not a genuinely empty service. "
        "Verify the detector matches this codebase."
    )


def config_path(root: Path | None = None) -> Path:
    return (root or kb_root()) / "_meta" / "config" / "scan-config.yml"


def example_path(root: Path | None = None) -> Path:
    return (root or kb_root()) / "_meta" / "config" / "scan-config.example.yml"


def load_config(root: Path | None = None) -> dict:
    root = root or kb_root()
    cfg_path = config_path(root)
    if not cfg_path.exists():
        ex = example_path(root)
        sys.stderr.write(
            f"No {cfg_path.name} found. Copy {ex.name} and edit:\n"
            f"  cp {ex.relative_to(root).as_posix()} {cfg_path.relative_to(root).as_posix()}\n"
        )
        sys.exit(2)
    return yaml.safe_load(cfg_path.read_text(encoding="utf-8"))


def scan_all(only_service: str | None = None, root: Path | None = None) -> dict:
    root = root or kb_root()
    cfg = load_config(root)
    code_root_cfg = cfg.get("code_root", "..")
    code_root = (root / code_root_cfg).resolve()
    ignore = cfg.get("ignore", [])
    detector_tuning = cfg.get("detectors", {})

    # If the configured code_root doesn't exist, EVERY service path below is
    # "missing" and the scan returns 0 results — the classic wrong-code_root
    # silent failure. Surface the real cause ONCE, pointing at the config key,
    # instead of N confusing per-service "path missing" lines. stderr only; the
    # JSON contract (and the EMPTY_SCAN_MARKER note) is untouched.
    if not code_root.exists():
        sys.stderr.write(
            f"⚠ code_root does not exist: {code_root}\n"
            f"  Check 'code_root' in {config_path(root).name} (currently "
            f"{code_root_cfg!r}); it is resolved relative to the KB root, which "
            "normally sits beside the repos it scans.\n"
        )

    configured = [
        svc
        for svc in cfg.get("services", [])
        if not (only_service and svc["id"] != only_service)
    ]
    services_out: dict[str, dict] = {}
    empty_services: list[str] = []
    for svc in configured:
        lang = svc.get("language")
        if lang not in DETECTORS:
            sys.stderr.write(f"⚠ unknown language '{lang}' for service '{svc['id']}' — skipping\n")
            continue
        svc_root = code_root / svc["path"]
        if not svc_root.exists():
            sys.stderr.write(f"⚠ service path missing: {svc_root} — skipping\n")
            continue
        tuning = detector_tuning.get(lang, {})
        ref = svc.get("ref") or cfg.get("scan_ref")

        def scan_tree(tree: Path) -> ServiceInventory:
            found = DETECTORS[lang](svc, tree, ignore, tuning)
            if svc.get("extract"):
                apply_extract(found, tree, ignore, svc["extract"])
            return found

        if ref:
            try:
                with checkout_ref(svc_root, ref) as (tree, rev):
                    inv = scan_tree(tree)
            except ValueError as exc:
                sys.stderr.write(f"⚠ {exc} — skipping service '{svc['id']}'\n")
                continue
            inv.source_commit, inv.ref = rev, ref
        else:
            inv = scan_tree(svc_root)
            inv.source_commit = git_head(svc_root)
        # Configured-but-empty detection (issue #6): the service is declared in
        # scan-config (we are iterating cfg["services"]), yet the detector found
        # no primary artifacts. Flag a possible SILENT MISS. This is appended
        # CENTRALLY here — NOT inside the detector functions — so detector
        # outputs (and their golden fixtures) stay unchanged.
        if _is_empty_inventory(inv):
            inv.notes.append(_empty_scan_note(svc["id"], lang))
            empty_services.append(svc["id"])
            sys.stderr.write(_empty_scan_note(svc["id"], lang) + "\n")
        services_out[svc["id"]] = inv_to_dict(inv)

    # Aggregate hint: if EVERY configured service ended up skipped or empty,
    # nothing was found at all. The most common root cause is a misconfigured
    # code_root (wrong relative path), not N genuinely empty services — say so
    # once. stderr only; does not reuse the per-service EMPTY_SCAN_MARKER token.
    produced = [sid for sid in services_out if sid not in empty_services]
    if configured and not produced:
        sys.stderr.write(
            f"⚠ scan found NOTHING across all {len(configured)} configured "
            f"service(s). If you expected results, verify 'code_root' in "
            f"{config_path(root).name} (resolved to {code_root}) points at the "
            "repo(s) being scanned.\n"
        )

    return {
        "scanned_at": datetime.now(timezone.utc).isoformat(),
        "code_root": str(code_root),
        "services": services_out,
        "stats": _stats(services_out),
        # Top-level machine-readable signal for the drift report: the list of
        # services that scanned empty (possible silent miss). Additive key —
        # existing consumers (kb-benchmark.py, diff-manifest.py) ignore it.
        "warnings": {"empty_services": sorted(empty_services)},
    }


def _stats(services: dict[str, dict]) -> dict:
    out = {}
    for sid, s in services.items():
        out[sid] = {
            "endpoints": len(s["endpoints"]),
            "rpc": len(s["rpc_methods"]),
            "workers": len(s["workers"]),
            "permissions": len(s["permissions"]),
            "web_routes": len(s["web_routes"]),
            # Additive per-service flag (issue #6): True when the service is
            # configured but produced zero primary artifacts.
            "empty": (
                len(s["endpoints"])
                + len(s["rpc_methods"])
                + len(s["workers"])
                + len(s["permissions"])
                + len(s["web_routes"])
                + len(s["state_modules"])
            )
            == 0,
        }
    return out


def pretty_print(scan: dict) -> None:
    print(f"Scanned at: {scan['scanned_at']}")
    print(f"Code root : {scan['code_root']}")
    print()
    for sid, s in scan["services"].items():
        print(f"── {sid}  ({s['language']}) ──────────────────")
        st = scan["stats"][sid]
        print(f"  endpoints   : {st['endpoints']}")
        print(f"  rpc methods : {st['rpc']}")
        print(f"  workers     : {st['workers']}")
        print(f"  permissions : {st['permissions']}")
        print(f"  web routes  : {st['web_routes']}")
        print()
