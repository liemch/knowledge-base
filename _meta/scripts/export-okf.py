#!/usr/bin/env python3
"""
export-okf.py — One-way adapter: KB Engine  ->  Open Knowledge Format bundle.

Why: the KB is intentionally opinionated (manifest index, BEGIN/END anchors,
traceability, ADR/runbook, scan pipeline) — richer than OKF for documenting a
software system. But that richness lives behind an internal engine. When you
need to feed the KB to a third-party agent/tool, share cross-org, or use a
generic OKF visualizer/enrichment pipeline, this adapter projects the engine's
content into a vendor-neutral OKF v0.1 bundle:

  - a flat directory of markdown files, each with YAML frontmatter
  - mandatory `type` on every file (file path = concept identity)
  - markdown links between concepts form the graph
  - an `index.md` (entry point) and `log.md` (export provenance)

This is ADDITIVE — the engine is untouched; OKF is just an OUTPUT format. The
KB stays the source of truth; the bundle is a derived artifact (gitignored).

Usage:
    ./_meta/scripts/export-okf.py                  # -> _meta/exports/okf/
    ./_meta/scripts/export-okf.py --out /tmp/okf   # custom destination
"""
from __future__ import annotations

import argparse
import datetime
import re
import shutil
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
from kb_tools.roots import kb_root

KNOWLEDGE_ROOT = kb_root(Path(__file__).resolve())
MANIFEST = KNOWLEDGE_ROOT / "_meta" / "manifest.yml"
DEFAULT_OUT = KNOWLEDGE_ROOT / "_meta" / "exports" / "okf"
DOC_GLOB = "[0-9][0-9]-*.md"


def load_manifest() -> dict:
    try:
        return yaml.safe_load(MANIFEST.read_text(encoding="utf-8")) or {}
    except (OSError, yaml.YAMLError):
        return {}


def read_frontmatter(path: Path) -> tuple[dict, str]:
    """Return (frontmatter_dict, body_after_frontmatter)."""
    text = path.read_text(encoding="utf-8")
    if not text.startswith("---"):
        return {}, text
    end = text.find("\n---", 3)
    if end == -1:
        return {}, text
    block = text[3:end]
    after = text[end + 4 :]
    after = after[after.find("\n") + 1 :] if "\n" in after else ""
    try:
        data = yaml.safe_load(block)
    except yaml.YAMLError:
        return {}, text
    return (data if isinstance(data, dict) else {}), after


def slugify(value: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", value.lower()).strip("-") or "concept"


def write_concept(path: Path, meta: dict, body: str) -> None:
    fm = yaml.safe_dump(meta, sort_keys=False, allow_unicode=True,
                        default_flow_style=False).rstrip("\n")
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(f"---\n{fm}\n---\n\n{body.lstrip()}", encoding="utf-8")


def export(out: Path) -> int:
    manifest = load_manifest()
    project = (manifest.get("project") or {}).get("name", "knowledge-base")
    today = datetime.date.today().isoformat()

    if out.exists():
        shutil.rmtree(out)
    out.mkdir(parents=True, exist_ok=True)

    concepts: list[tuple[str, str, str]] = []  # (type, title, relpath)

    # 1) Taxonomy docs 00-14 — already self-describing (frontmatter present).
    for doc in sorted(KNOWLEDGE_ROOT.glob(DOC_GLOB)):
        meta, body = read_frontmatter(doc)
        meta = dict(meta) if meta else {}
        meta.setdefault("type", "reference")
        meta.setdefault("title", doc.stem)
        rel = f"docs/{doc.name}"
        write_concept(out / rel, meta, body)
        concepts.append((str(meta["type"]), str(meta["title"]), rel))

    # 2) Services — projected from manifest + service docs.
    for svc in manifest.get("services", []) or []:
        sid = svc.get("id", "")
        if not sid:
            continue
        meta = {
            "type": "service",
            "title": sid,
            "description": f"Service `{sid}` ({svc.get('runtime', 'n/a')}).",
            "tags": ["service", sid],
            "runtime": svc.get("runtime", ""),
            "db_schema": svc.get("db_schema", ""),
            "updated": today,
        }
        svc_doc = KNOWLEDGE_ROOT / "services" / f"{sid}.md"
        _, body = read_frontmatter(svc_doc) if svc_doc.exists() else ({}, "")
        if not body:
            body = f"# {sid}\n\n(See `services/{sid}.md` in the source KB.)\n"
        rel = f"services/{slugify(sid)}.md"
        write_concept(out / rel, meta, body)
        concepts.append(("service", sid, rel))

    # 3) Features — one OKF concept per manifest feature (graph leaf).
    for feat in manifest.get("features", []) or []:
        fid = feat.get("id", "")
        if not fid:
            continue
        meta = {
            "type": "feature",
            "title": fid,
            "description": feat.get("description", ""),
            "tags": ["feature", feat.get("owner_service", "")],
            "owner_service": feat.get("owner_service", ""),
            "requirement_ids": feat.get("requirement_ids", []) or [],
            "updated": today,
        }
        lines = [f"# {fid}", "", feat.get("description", ""), ""]
        if feat.get("endpoints"):
            lines += ["## Endpoints", *[f"- `{e}`" for e in feat["endpoints"]], ""]
        if feat.get("owner_service"):
            lines += [f"Owned by [{feat['owner_service']}]"
                      f"(../services/{slugify(feat['owner_service'])}.md).", ""]
        rel = f"features/{slugify(fid)}.md"
        write_concept(out / rel, meta, "\n".join(lines))
        concepts.append(("feature", fid, rel))

    # 4) index.md — OKF entry point (graph of links).
    by_type: dict[str, list[tuple[str, str]]] = {}
    for ctype, title, rel in concepts:
        by_type.setdefault(ctype, []).append((title, rel))
    idx = [f"# {project} — OKF bundle", "",
           f"> Exported from the KB Engine on {today}. "
           f"{len(concepts)} concepts. Source of truth: the KB repo.", ""]
    for ctype in sorted(by_type):
        idx.append(f"## {ctype}")
        for title, rel in sorted(by_type[ctype]):
            idx.append(f"- [{title}]({rel})")
        idx.append("")
    write_concept(out / "index.md",
                  {"type": "index", "title": f"{project} OKF bundle",
                   "description": "Entry point for the exported OKF knowledge bundle.",
                   "tags": ["index"], "updated": today},
                  "\n".join(idx))

    # 5) log.md — export provenance (OKF optional convention).
    write_concept(out / "log.md",
                  {"type": "log", "title": "Export log", "updated": today},
                  f"# Export log\n\n- {today} — exported {len(concepts)} concepts "
                  f"from KB Engine via `export-okf.py`.\n")

    print(f"OKF bundle written to {out} — {len(concepts)} concepts "
          f"({len(by_type)} types) + index.md + log.md.")
    return 0


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--out", type=Path, default=DEFAULT_OUT,
                    help=f"destination directory (default: {DEFAULT_OUT})")
    args = ap.parse_args()
    return export(args.out.resolve())


if __name__ == "__main__":
    for _stream in (sys.stdout, sys.stderr):  # Windows defaults to cp1252 + CRLF
        _stream.reconfigure(encoding="utf-8", newline="\n")  # type: ignore[union-attr]
    raise SystemExit(main())
