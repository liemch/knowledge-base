#!/usr/bin/env python3
"""
gen-knowledge.py — Update auto-managed anchor blocks in `services/<id>.md`
from the latest code scan.

It only touches text between:
  <!-- BEGIN: scan-endpoints-<service>  --> … <!-- END: scan-endpoints-<service> -->
  <!-- BEGIN: scan-grpc-<service>       --> … <!-- END: scan-grpc-<service> -->
  <!-- BEGIN: scan-workers-<service>    --> … <!-- END: scan-workers-<service> -->
  <!-- BEGIN: scan-permissions-<service>--> … <!-- END: scan-permissions-<service> -->

Free-form sections are untouched.

Usage:
    ./_meta/scripts/gen-knowledge.py --scan _meta/snapshots/latest.json
    ./_meta/scripts/gen-knowledge.py --scan ... --service orders --dry-run
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path
from typing import Iterable

# Make the kb_tools package importable when run standalone (CI lightweight jobs
# don't `pip install -e .`): add the repo root (where kb_tools/ lives) to sys.path.
sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from kb_tools.roots import kb_root

KNOWLEDGE_ROOT = kb_root(Path(__file__).resolve())
SERVICES_DIR = KNOWLEDGE_ROOT / "services"
API_CATALOG = KNOWLEDGE_ROOT / "12-api-catalog.md"


def load_scan(p: Path) -> dict:
    return json.loads(p.read_text(encoding="utf-8"))


def render_endpoints(rows: Iterable[dict]) -> str:
    rows = list(rows)
    if not rows:
        return "_no endpoints scanned_\n"
    out = ["| Method | Path | Handler | Permission | File |", "|--------|------|---------|------------|------|"]
    for r in rows:
        out.append(f"| `{r['method']}` | `{r['path']}` | `{r.get('handler', '')}` | `{r.get('permission') or '—'}` | `{r['file']}` |")
    return "\n".join(out) + "\n"


def render_grpc(rows: Iterable[dict]) -> str:
    rows = list(rows)
    if not rows:
        return "_no rpc methods scanned_\n"
    out = ["| Direction | Service | Method | File |", "|-----------|---------|--------|------|"]
    for r in rows:
        out.append(f"| {r['direction']} | `{r['service']}` | `{r['method']}` | `{r['file']}` |")
    return "\n".join(out) + "\n"


def render_workers(rows: Iterable[dict]) -> str:
    rows = list(rows)
    if not rows:
        return "_no workers scanned_\n"
    out = ["| Worker | Schedule | File |", "|--------|----------|------|"]
    for r in rows:
        out.append(f"| `{r['name']}` | `{r.get('schedule') or '—'}` | `{r['file']}` |")
    return "\n".join(out) + "\n"


def render_permissions(perms: Iterable[str]) -> str:
    perms = list(perms)
    if not perms:
        return "_no permissions scanned_\n"
    out = ["| Permission key |", "|----------------|"]
    for p in perms:
        out.append(f"| `{p}` |")
    return "\n".join(out) + "\n"


def render_routes(rows: Iterable[dict]) -> str:
    rows = list(rows)
    if not rows:
        return "_no routes scanned_\n"
    out = ["| Path | Component / Target | File |", "|------|--------------------|------|"]
    for r in rows:
        out.append(f"| `{r['path']}` | `{r.get('component', '')}` | `{r['file']}` |")
    return "\n".join(out) + "\n"


def render_state(modules: Iterable[str]) -> str:
    modules = list(modules)
    if not modules:
        return "_no state modules scanned_\n"
    out = ["| State module (BLoC/Cubit/store) |", "|---------------------------------|"]
    for s in modules:
        out.append(f"| `{s}` |")
    return "\n".join(out) + "\n"


def replace_block(text: str, anchor: str, body: str) -> tuple[str, bool]:
    pattern = re.compile(
        rf"(<!-- BEGIN: {re.escape(anchor)} -->)(.*?)(<!-- END: {re.escape(anchor)} -->)",
        re.DOTALL,
    )
    if not pattern.search(text):
        return text, False
    new = pattern.sub(lambda m: f"{m.group(1)}\n\n{body}\n{m.group(3)}", text)
    return new, True


def generated_file(service_id: str, kind: str) -> Path:
    return SERVICES_DIR / "generated" / f"{service_id}-{kind}.md"


def split_endpoints(service_id: str) -> None:
    """Move the endpoint table out of the service doc, leaving a pointer."""
    doc, out = SERVICES_DIR / f"{service_id}.md", generated_file(service_id, "endpoints")
    anchor = f"scan-endpoints-{service_id}"
    text = doc.read_text(encoding="utf-8")
    match = re.search(rf"<!-- BEGIN: {re.escape(anchor)} -->.*?<!-- END: {re.escape(anchor)} -->", text, re.DOTALL)
    if out.exists() or not match:
        return
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(
        f"# {service_id} — endpoints (generated)\n\nDo not edit. Search it, do not read it whole.\n\n{match.group(0)}\n",
        encoding="utf-8",
    )
    pointer = f"Bảng endpoint tự sinh: [`generated/{out.name}`](generated/{out.name}) — dùng grep, đừng đọc cả file."
    doc.write_text(text[: match.start()] + pointer + text[match.end():], encoding="utf-8")


def render_tables(rows: Iterable[dict]) -> str:
    out = ["| Entity | Schema | Table | Declared by | File |", "|--------|--------|-------|-------------|------|"]
    for r in sorted(rows, key=lambda r: (r["context"], r["entity"])):
        out.append(f"| `{r['entity']}` | `{r.get('schema') or '—'}` | `{r['table']}` | {r['source']} | `{r['file']}` |")
    return "\n".join(out) + "\n"


def render_topics(rows: Iterable[dict]) -> str:
    out = ["| Topic key | File |", "|-----------|------|"]
    out += [f"| `{r['key']}` | `{r['file']}` |" for r in rows]
    return "\n".join(out) + "\n"


def write_data_files(service_id: str, service_scan: dict, dry_run: bool) -> "list[str]":
    """Wholly generated table/topic references, only when the scan found any."""
    written = []
    for kind, render in (("tables", render_tables), ("topics", render_topics)):
        rows = service_scan.get(kind)
        if not rows:
            continue
        out = generated_file(service_id, kind)
        written.append(out.name)
        if not dry_run:
            out.parent.mkdir(parents=True, exist_ok=True)
            out.write_text(f"# {service_id} — {kind} (generated)\n\nDo not edit.\n\n{render(rows)}", encoding="utf-8")
    return written


def update_service_doc(service_id: str, service_scan: dict, dry_run: bool) -> str:
    f = SERVICES_DIR / f"{service_id}.md"
    if not f.exists():
        return f"⚠ missing service doc: {f.relative_to(KNOWLEDGE_ROOT).as_posix()} (copy services/_template.md first)"

    text = f.read_text(encoding="utf-8")
    changed_blocks = write_data_files(service_id, service_scan, dry_run)

    split = generated_file(service_id, "endpoints")
    if split.exists():
        anchor = f"scan-endpoints-{service_id}"
        out, did = replace_block(split.read_text(encoding="utf-8"), anchor, render_endpoints(service_scan.get("endpoints", [])))
        if did:
            changed_blocks.append(split.name)
            if not dry_run:
                split.write_text(out, encoding="utf-8")

    for anchor, body in [
        (f"scan-endpoints-{service_id}", render_endpoints(service_scan.get("endpoints", []))),
        (f"scan-grpc-{service_id}",      render_grpc(service_scan.get("rpc_methods", []))),
        (f"scan-workers-{service_id}",   render_workers(service_scan.get("workers", []))),
        (f"scan-permissions-{service_id}", render_permissions(service_scan.get("permissions", []))),
        (f"scan-routes-{service_id}",    render_routes(service_scan.get("web_routes", []))),
        (f"scan-state-{service_id}",     render_state(service_scan.get("state_modules", []))),
    ]:
        text, did = replace_block(text, anchor, body)
        if did:
            changed_blocks.append(anchor)

    if not changed_blocks:
        return f"  · {service_id}: no anchor blocks found in {f.name}"

    if not dry_run:
        f.write_text(text, encoding="utf-8")

    verb = "would update" if dry_run else "updated"
    return f"  ✓ {service_id}: {verb} {len(changed_blocks)} block(s) in {f.name}"


def render_catalog_http(scan: dict) -> str:
    rows: list[dict] = []
    for sid, svc in scan.get("services", {}).items():
        for e in svc.get("endpoints", []):
            rows.append({"service": sid, **e})
    if not rows:
        return "_no endpoints scanned_\n"
    out = ["| Service | Method | Path | Handler | Permission | File |", "|---------|--------|------|---------|------------|------|"]
    for r in rows:
        out.append(
            f"| `{r['service']}` | `{r['method']}` | `{r['path']}` | "
            f"`{r.get('handler', '')}` | `{r.get('permission') or '—'}` | `{r['file']}` |"
        )
    return "\n".join(out) + "\n"


def render_catalog_grpc(scan: dict) -> str:
    rows: list[dict] = []
    for sid, svc in scan.get("services", {}).items():
        for m in svc.get("rpc_methods", []):
            rows.append({"service": sid, **m})
    if not rows:
        return "_no rpc methods scanned_\n"
    out = ["| Service | Direction | Method | File |", "|---------|-----------|--------|------|"]
    for r in rows:
        out.append(f"| `{r['service']}` | {r['direction']} | `{r['service']}.{r['method']}` | `{r['file']}` |")
    return "\n".join(out) + "\n"


def render_catalog_events(manifest_path: Path) -> str:
    """Render the events table from _meta/manifest.yml, not the scan
    (events are declarative — they live in the manifest, not the code yet)."""
    if not manifest_path.exists():
        return "_manifest not found_\n"
    try:
        import yaml
    except ImportError:
        return "_PyYAML not installed — skip_\n"
    data = yaml.safe_load(manifest_path.read_text(encoding="utf-8")) or {}
    events = data.get("events") or []
    if not events:
        return "_no events declared in manifest_\n"
    out = ["| Event id | Kind | Producer | Consumers | Transport |", "|----------|------|----------|-----------|-----------|"]
    for e in events:
        consumers = ", ".join(e.get("consumers") or []) or "—"
        out.append(
            f"| `{e['id']}` | {e.get('kind', '—')} | `{e.get('producer', '—')}` | "
            f"{consumers} | `{e.get('transport', '—')}` |"
        )
    return "\n".join(out) + "\n"


def update_service_index(scan: dict, dry_run: bool) -> str:
    index = SERVICES_DIR / "README.md"
    if not index.exists():
        return "  · services/README.md: not present (skip)"
    out = ["| Service id | File | Language | Path |", "|------------|------|----------|------|"]
    for sid, svc in scan.get("services", {}).items():
        out.append(f"| `{sid}` | [`{sid}.md`](./{sid}.md) | {svc.get('language', '—')} | `{svc.get('path', '—')}` |")
    text, did = replace_block(index.read_text(encoding="utf-8"), "scan-service-index", "\n".join(out) + "\n")
    if not did:
        return "  · services/README.md: no service-index anchor"
    if not dry_run:
        index.write_text(text, encoding="utf-8")
    return "  ✓ services/README.md: service index"


def update_api_catalog(scan: dict, dry_run: bool) -> str:
    if not API_CATALOG.exists():
        return "  · 12-api-catalog.md: not present (skip)"
    text = API_CATALOG.read_text(encoding="utf-8")
    manifest_path = KNOWLEDGE_ROOT / "_meta" / "manifest.yml"

    changed_blocks = []
    for anchor, body in [
        ("scan-catalog-http", render_catalog_http(scan)),
        ("scan-catalog-grpc", render_catalog_grpc(scan)),
        ("scan-catalog-events", render_catalog_events(manifest_path)),
    ]:
        text, did = replace_block(text, anchor, body)
        if did:
            changed_blocks.append(anchor)

    if not changed_blocks:
        return "  · 12-api-catalog.md: no catalog anchors found"

    if not dry_run:
        API_CATALOG.write_text(text, encoding="utf-8")
    verb = "would update" if dry_run else "updated"
    return f"  ✓ 12-api-catalog.md: {verb} {len(changed_blocks)} catalog block(s)"


def main() -> int:
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--scan", type=Path, required=True, help="Path to the scan JSON")
    p.add_argument("--service", help="Only update this service")
    p.add_argument("--dry-run", action="store_true", help="Print changes without writing")
    p.add_argument(
        "--skip-catalog",
        action="store_true",
        help="Skip the project-wide 12-api-catalog.md anchors (service docs only)",
    )
    p.add_argument("--split-endpoints", action="store_true",
                   help="Move each endpoint table to services/generated/ (one-time)")
    args = p.parse_args()

    scan = load_scan(args.scan)
    services = scan.get("services", {})
    if args.service:
        services = {k: v for k, v in services.items() if k == args.service}

    if not services:
        sys.stderr.write("No services to update (check --service flag).\n")
        return 1

    sys.stderr.write(f"Updating {len(services)} service doc(s) — dry_run={args.dry_run}\n")
    for sid, svc in services.items():
        if args.split_endpoints and not args.dry_run and svc.get("endpoints"):
            split_endpoints(sid)
        sys.stderr.write(update_service_doc(sid, svc, args.dry_run) + "\n")

    if not args.service:
        sys.stderr.write(update_service_index(scan, args.dry_run) + "\n")

    if not args.skip_catalog and not args.service:
        sys.stderr.write(update_api_catalog(scan, args.dry_run) + "\n")
    return 0


if __name__ == "__main__":
    for _stream in (sys.stdout, sys.stderr):  # Windows defaults to cp1252 + CRLF
        _stream.reconfigure(encoding="utf-8", newline="\n")  # type: ignore[union-attr]
    sys.exit(main())
