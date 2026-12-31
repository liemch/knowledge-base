#!/usr/bin/env python3
"""
diff-manifest.py — Compare the latest code scan against `_meta/manifest.yml`.

Reports four buckets:
  - scanned but UNDOCUMENTED (in code, not in manifest)
  - documented but MISSING from code (manifest claims it; scan doesn't see it)
  - matches (sanity check)
  - notes (parse failures, missing snapshots)

Plus a "possible miss" section (issue #6): services that HAVE scan-config but
the scanner produced ZERO artifacts. These are distinguished from a genuine
"0 differences = in sync" result, because an empty scan is just as likely to be
a SILENT detector miss (wrong framework / router-var / file-naming) as a truly
empty service.

Usage:
    ./_meta/scripts/diff-manifest.py                            # text report to stdout
    ./_meta/scripts/diff-manifest.py --json -o drift.json       # JSON output
    ./_meta/scripts/diff-manifest.py --snapshot path/to/scan.json
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

try:
    import yaml
except ImportError:
    sys.stderr.write("PyYAML required: pip install pyyaml\n")
    sys.exit(2)

# Make the kb_tools package importable when run standalone (CI lightweight jobs
# don't `pip install -e .`): add the repo root (where kb_tools/ lives) to sys.path.
sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
try:
    from kb_tools.roots import kb_root
except ModuleNotFoundError:
    # Standalone / copied-out fallback: kb_tools/ isn't beside this script (e.g.
    # the benchmark integration test copies THIS file into an isolated fixture
    # that ships only the two shell-out scripts, no package). Replicate
    # kb_tools.roots.kb_root's walk-sentinel so the script still resolves its KB
    # root from __file__ instead of crashing the caller with ImportError.
    _SENTINELS = ("CLAUDE.md", "_meta/manifest.yml")

    def kb_root(start: "Path | str | None" = None) -> Path:
        here = Path(start).resolve() if start is not None else Path(__file__).resolve()
        if here.is_file():
            here = here.parent
        for candidate in (here, *here.parents):
            if all((candidate / s).exists() for s in _SENTINELS):
                return candidate
        # Legacy backstop: _meta/scripts/<this> → parents[2] is the KB root.
        return Path(__file__).resolve().parents[2]

KNOWLEDGE_ROOT = kb_root(Path(__file__).resolve())
MANIFEST = KNOWLEDGE_ROOT / "_meta" / "manifest.yml"
DEFAULT_SNAPSHOT = KNOWLEDGE_ROOT / "_meta" / "snapshots" / "latest.json"

# Marker the scanner stamps into a service's notes when it produced 0 artifacts
# despite having scan-config (kb_tools/scan.py::EMPTY_SCAN_MARKER). Kept in sync
# here so the drift report can recognise legacy snapshots that lack the
# structured `warnings`/`stats.empty` fields.
EMPTY_SCAN_MARKER = "0 results"


def load_manifest() -> dict:
    return yaml.safe_load(MANIFEST.read_text(encoding="utf-8")) or {}


def load_snapshot(p: Path) -> dict:
    if not p.exists():
        sys.stderr.write(f"No snapshot at {p}. Run: ./_meta/scripts/scan-code.py -o {p}\n")
        sys.exit(2)
    return json.loads(p.read_text(encoding="utf-8"))


def manifest_endpoints(manifest: dict) -> set[str]:
    out: set[str] = set()
    for feat in manifest.get("features", []):
        for ep in (feat.get("endpoints") or []):
            out.add(ep.strip())
    return out


def manifest_permissions(manifest: dict) -> set[str]:
    out: set[str] = set()
    for feat in manifest.get("features", []):
        for p in (feat.get("permissions") or []):
            out.add(p.strip())
    return out


def manifest_grpc(manifest: dict) -> set[str]:
    out: set[str] = set()
    for svc in manifest.get("services", []):
        for m in svc.get("grpc_methods_exposed", []) or []:
            out.add(m.strip())
        for c in svc.get("grpc_clients", []) or []:
            out.add(c.strip())
    return out


def scan_endpoints(scan: dict) -> set[str]:
    out: set[str] = set()
    for sid, s in scan.get("services", {}).items():
        for ep in (s.get("endpoints") or []):
            out.add(f"{ep['method']} {ep['path']}".strip())
    return out


def scan_permissions(scan: dict) -> set[str]:
    out: set[str] = set()
    for s in scan.get("services", {}).values():
        out.update(s.get("permissions") or [])
    return out


def scan_grpc(scan: dict) -> set[str]:
    out: set[str] = set()
    for s in scan.get("services", {}).values():
        for r in (s.get("rpc_methods") or []):
            out.add(f"{r['service']}.{r['method']}".strip())
    return out


def _claimed(manifest: dict, key: str, services: "set[str]") -> "set[tuple[str, str]]":
    """(owner, item) per feature. The owner is "" (matches any service) unless it
    names a scanned service — a KB may use module names as owners."""
    out: set[tuple[str, str]] = set()
    for feat in manifest.get("features", []):
        owner = feat.get("owner_service")
        owner = owner if owner in services else ""
        for item in feat.get(key) or []:
            out.add((owner, item.strip()))
    return out


def diff_scoped(claimed: "set[tuple[str, str]]", scanned: "set[tuple[str, str]]") -> "dict[str, list[str]]":
    """The owner only matters for a route that several services expose; otherwise
    a feature may list a route of another service (a portal listing API calls)."""
    names = [item for _, item in scanned]
    shared = {item for item in names if names.count(item) > 1}

    def label(owner: str, item: str) -> str:
        return f"{item}  [{owner}]" if owner and item in shared else item

    def covers(owner: str, item: str, service: str) -> bool:
        return item not in shared or owner in ("", service)

    matched = {(s, i) for s, i in scanned if any(x == i and covers(o, i, s) for o, x in claimed)}
    stale = {(o, i) for o, i in claimed if not any(x == i and covers(o, i, s) for s, x in scanned)}
    return {
        "in_code_not_in_manifest": sorted(label(*p) for p in scanned - matched),
        "in_manifest_not_in_code": sorted(label(*p) for p in stale),
        "matches": sorted({label(*p) for p in matched}),
    }


def possible_miss_services(scan: dict) -> list[str]:
    """Services that HAVE scan-config but produced ZERO artifacts (issue #6).

    These are "possible silent misses", NOT proof the service is empty. We read
    the scanner's structured signals first (additive, machine-readable) and fall
    back to the note marker for older snapshots:

      1. ``scan["warnings"]["empty_services"]`` — preferred top-level list.
      2. ``scan["stats"][sid]["empty"] is True`` — per-service flag.
      3. a service note containing ``EMPTY_SCAN_MARKER`` — legacy fallback.
    """
    out: set[str] = set()

    warnings = scan.get("warnings") or {}
    for sid in warnings.get("empty_services", []) or []:
        out.add(sid)

    stats = scan.get("stats") or {}
    for sid, st in stats.items():
        if isinstance(st, dict) and st.get("empty") is True:
            out.add(sid)

    for sid, svc in (scan.get("services", {}) or {}).items():
        for note in svc.get("notes", []) or []:
            if EMPTY_SCAN_MARKER in note:
                out.add(sid)
                break

    return sorted(out)


def diff(manifest: dict, scan: dict) -> dict:
    services = set(scan.get("services", {}))
    scanned_ep = {
        (sid, f"{e['method']} {e['path']}".strip())
        for sid, s in scan.get("services", {}).items() for e in s.get("endpoints") or []
    }
    scanned_perm = {(sid, p) for sid, s in scan.get("services", {}).items() for p in s.get("permissions") or []}
    claimed_perm = _claimed(manifest, "permissions", services)
    # A manifest that declares no permission at all does not track them: the
    # scanned keys are information, not drift.
    if not claimed_perm:
        scanned_perm = set()
    mgr, sgr = manifest_grpc(manifest), scan_grpc(scan)

    return {
        "endpoints": diff_scoped(_claimed(manifest, "endpoints", services), scanned_ep),
        "permissions": diff_scoped(claimed_perm, scanned_perm),
        "grpc": {
            "in_code_not_in_manifest": sorted(sgr - mgr),
            "in_manifest_not_in_code": sorted(mgr - sgr),
            "matches": sorted(sgr & mgr),
        },
        # Possible silent-miss services (issue #6) — kept SEPARATE from the
        # real drift buckets above so a human never reads "0 differences = in
        # sync" for a service the scanner may simply have missed.
        "possible_miss_services": possible_miss_services(scan),
    }


def text_report(d: dict) -> str:
    lines: list[str] = []
    for bucket in ("endpoints", "permissions", "grpc"):
        lines.append(f"── {bucket.upper()} ──")
        und = d[bucket]["in_code_not_in_manifest"]
        miss = d[bucket]["in_manifest_not_in_code"]
        matches = d[bucket]["matches"]
        lines.append(f"  undocumented (code → manifest):  {len(und)}")
        for x in und[:30]:
            lines.append(f"    + {x}")
        if len(und) > 30:
            lines.append(f"    … {len(und) - 30} more")
        lines.append(f"  stale (manifest → code):  {len(miss)}")
        for x in miss[:30]:
            lines.append(f"    - {x}")
        if len(miss) > 30:
            lines.append(f"    … {len(miss) - 30} more")
        lines.append(f"  matches: {len(matches)}")
        lines.append("")

    miss = d.get("possible_miss_services", [])
    lines.append("── POSSIBLE MISS (scanned empty) ──")
    if miss:
        lines.append(
            f"  ⚠ {len(miss)} service(s) scanned empty — possible scanner miss "
            "(NOT necessarily in sync):"
        )
        for sid in miss:
            lines.append(f"    ? {sid}  (0 artifacts — verify detector matches this codebase)")
    else:
        lines.append("  none — every configured service produced artifacts.")
    lines.append("")
    return "\n".join(lines)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--json", action="store_true", help="Emit JSON")
    parser.add_argument("-o", "--output", type=Path, help="Write JSON to this file")
    parser.add_argument("--snapshot", type=Path, default=DEFAULT_SNAPSHOT)
    args = parser.parse_args()

    manifest = load_manifest()
    scan = load_snapshot(args.snapshot)
    result = diff(manifest, scan)

    if args.output:
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(json.dumps(result, indent=2), encoding="utf-8")
        sys.stderr.write(f"Wrote {args.output}\n")
        return 0

    if args.json:
        print(json.dumps(result, indent=2))
    else:
        print(text_report(result))
    return 0


if __name__ == "__main__":
    for _stream in (sys.stdout, sys.stderr):  # Windows defaults to cp1252 + CRLF
        _stream.reconfigure(encoding="utf-8", newline="\n")  # type: ignore[union-attr]
    sys.exit(main())
