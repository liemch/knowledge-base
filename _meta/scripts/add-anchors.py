#!/usr/bin/env python3
"""
add-anchors.py — Insert the four standard scan anchor blocks into a service doc
that's missing them.

For each service in the scan snapshot, this script ensures that `services/<id>.md`
has the four blocks:

    <!-- BEGIN: scan-endpoints-<id> -->   <!-- END: scan-endpoints-<id> -->
    <!-- BEGIN: scan-grpc-<id>      -->   <!-- END: scan-grpc-<id>      -->
    <!-- BEGIN: scan-workers-<id>   -->   <!-- END: scan-workers-<id>   -->
    <!-- BEGIN: scan-permissions-<id>-->  <!-- END: scan-permissions-<id>-->

If a block already exists, it's left alone. Missing blocks are appended to the
end of the file under a `## Auto-managed scan output` heading. This is
idempotent — safe to re-run.

Usage:
    ./_meta/scripts/add-anchors.py --scan _meta/snapshots/latest.json
    ./_meta/scripts/add-anchors.py --scan ... --dry-run
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

# Make the kb_tools package importable when run standalone (CI lightweight jobs
# don't `pip install -e .`): add the repo root (where kb_tools/ lives) to sys.path.
sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from kb_tools.roots import kb_root

KNOWLEDGE_ROOT = kb_root(Path(__file__).resolve())
SERVICES_DIR = KNOWLEDGE_ROOT / "services"

ANCHOR_KINDS = ("scan-endpoints", "scan-grpc", "scan-workers", "scan-permissions")

# Top-level (project-wide) catalog anchors that gen-knowledge populates.
# Anchored in 12-api-catalog.md.
CATALOG_ANCHORS = ("scan-catalog-http", "scan-catalog-grpc", "scan-catalog-events")


def _ensure_anchor_blocks(f: Path, entries: list[tuple[str, str]],
                          heading: str, dry_run: bool) -> list[str]:
    """Append the scan anchor block for each (anchor, section_title) in `entries`
    whose BEGIN/END markers aren't already both present in `f`, grouping any
    additions under `heading`. Returns the anchors that were (would be) added.
    Idempotent; the marker/section format is a byte-for-byte contract shared with
    gen-knowledge.py — do not alter the emitted strings."""
    text = f.read_text(encoding="utf-8")
    added: list[str] = []
    append = ""
    for anchor, section_title in entries:
        begin = f"<!-- BEGIN: {anchor} -->"
        end = f"<!-- END: {anchor} -->"
        if begin in text and end in text:
            continue
        added.append(anchor)
        append += f"\n### {section_title}\n\n{begin}\n\n_(populated by gen-knowledge.py)_\n\n{end}\n"

    if not added:
        return added

    if heading not in text:
        append = f"\n{heading}\n" + append
    if not dry_run:
        f.write_text(text + append, encoding="utf-8")
    return added


def ensure_anchors(service_id: str, dry_run: bool, extra_kinds: tuple = ()) -> str:
    f = SERVICES_DIR / f"{service_id}.md"
    if not f.exists():
        return f"⚠ missing {f.relative_to(KNOWLEDGE_ROOT).as_posix()} (copy services/_template.md first)"

    entries = [
        (f"{kind}-{service_id}", kind.replace("scan-", "").title())
        for kind in ANCHOR_KINDS + tuple(extra_kinds)
        # The endpoint table may have been moved to services/generated/.
        if not (kind == "scan-endpoints" and (SERVICES_DIR / "generated" / f"{service_id}-endpoints.md").exists())
    ]
    added = _ensure_anchor_blocks(f, entries, "## Auto-managed scan output", dry_run)
    if not added:
        return f"  · {service_id}: all anchors present"

    verb = "would add" if dry_run else "added"
    return f"  ✓ {service_id}: {verb} {len(added)} anchor(s)"


def ensure_catalog_anchors(dry_run: bool) -> str:
    """Ensure 12-api-catalog.md carries the three scan-catalog-* anchors."""
    f = KNOWLEDGE_ROOT / "12-api-catalog.md"
    if not f.exists():
        return "  · 12-api-catalog.md: not present (skip)"

    entries = [
        (anchor, anchor.replace("scan-catalog-", "").upper())
        for anchor in CATALOG_ANCHORS
    ]
    added = _ensure_anchor_blocks(f, entries, "## Auto-managed catalog output", dry_run)
    if not added:
        return "  · 12-api-catalog.md: all catalog anchors present"

    verb = "would add" if dry_run else "added"
    return f"  ✓ 12-api-catalog.md: {verb} {len(added)} catalog anchor(s)"


def main() -> int:
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--scan", type=Path, required=True, help="Scan JSON to enumerate services from")
    p.add_argument("--dry-run", action="store_true")
    p.add_argument(
        "--skip-catalog",
        action="store_true",
        help="Skip the project-wide 12-api-catalog.md anchors (service anchors only)",
    )
    args = p.parse_args()

    scan = json.loads(args.scan.read_text(encoding="utf-8"))
    svc_map = scan.get("services", {})
    services = list(svc_map.keys())
    if not services:
        sys.stderr.write("No services in scan.\n")
        return 1

    sys.stderr.write(f"Ensuring anchors in {len(services)} service doc(s) — dry_run={args.dry_run}\n")
    for sid in services:
        # Only frontend/mobile services with actual route/state data get the
        # optional anchors — keeps backend docs from sprouting empty sections.
        s = svc_map.get(sid, {})
        extra: list[str] = []
        if s.get("web_routes"):
            extra.append("scan-routes")
        if s.get("state_modules"):
            extra.append("scan-state")
        sys.stderr.write(ensure_anchors(sid, args.dry_run, tuple(extra)) + "\n")

    if not args.skip_catalog:
        sys.stderr.write(ensure_catalog_anchors(args.dry_run) + "\n")
    return 0


if __name__ == "__main__":
    for _stream in (sys.stdout, sys.stderr):  # Windows defaults to cp1252 + CRLF
        _stream.reconfigure(encoding="utf-8", newline="\n")  # type: ignore[union-attr]
    sys.exit(main())
