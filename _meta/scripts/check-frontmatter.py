#!/usr/bin/env python3
"""
check-frontmatter.py — Self-describing YAML frontmatter for taxonomy docs 00-14.

Why: OKF-style interop wants each knowledge file to be *self-describing* — an
agent (or an external tool) should be able to learn a file's `type`, `title`,
`description` and `tags` from a structured header WITHOUT reading the prose.
The engine docs `NN-*.md` historically started straight at `# H1` + a blockquote,
so they carried no machine-queryable metadata. This tool adds a minimal,
OKF-compatible frontmatter block (mandatory `type`, plus title/description/tags/
updated) to every root-level taxonomy doc, and gates it in CI / kb-review.

Backward-compatible: frontmatter is prepended ABOVE the existing `# H1`; the body,
anchors and links are untouched. OKF only mandates `type`; the extra keys are
allowed enrichment.

Usage:
    ./_meta/scripts/check-frontmatter.py            # CHECK (exit 1 if any doc fails)
    ./_meta/scripts/check-frontmatter.py --json     # CHECK, machine-readable report
    ./_meta/scripts/check-frontmatter.py --apply     # BACKFILL missing frontmatter
    ./_meta/scripts/check-frontmatter.py --apply --force   # also refresh `updated:`
"""
from __future__ import annotations

import argparse
import datetime
import json
import re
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

# Root-level taxonomy docs only: 00-..14-*.md. The directory taxonomies
# (09-requirements/, 10-adr/) hold per-item files that carry their own
# frontmatter and are out of scope here.
DOC_GLOB = "[0-9][0-9]-*.md"

REQUIRED_KEYS = ("type", "title", "description", "tags", "updated")
DATE_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")

# Canonical metadata for the engine's fixed taxonomy. Used by --apply to backfill;
# CHECK validates SHAPE only (presence + types), so an instance KB may freely edit
# titles/descriptions/tags without tripping the gate.
DEFAULTS: dict[str, dict] = {
    "00-glossary": {
        "type": "glossary",
        "title": "Glossary",
        "description": "Abbreviations, technical terms, and domain vocabulary used across the knowledge base.",
        "tags": ["glossary", "terminology", "acronyms", "domain-vocabulary"],
        "audience": "everyone",
    },
    "01-architecture": {
        "type": "architecture",
        "title": "Architecture",
        "description": "System view of the platform: services, their boundaries, how they talk, where data lives.",
        "tags": ["architecture", "services", "boundaries", "data-flow"],
        "audience": "engineers, integrators",
    },
    "02-tech-stack": {
        "type": "tech-stack",
        "title": "Tech Stack",
        "description": "Concrete dependency versions, why each was chosen, and known gotchas.",
        "tags": ["tech-stack", "dependencies", "versions"],
        "audience": "engineers",
    },
    "03-conventions": {
        "type": "convention",
        "title": "Coding Conventions",
        "description": "The conventions we follow when adding code; on conflict, the codebase wins.",
        "tags": ["conventions", "coding-standards", "style"],
        "audience": "anyone writing a PR",
    },
    "04-business-domain": {
        "type": "domain",
        "title": "Business Domain",
        "description": "DDD bounded contexts, aggregates, entities, value objects, and the rules that constrain them.",
        "tags": ["ddd", "bounded-context", "aggregates", "business-rules"],
        "audience": "anyone writing business logic",
    },
    "05-flows": {
        "type": "flow",
        "title": "End-to-End Flows",
        "description": "Sequence-level documentation of the major user / system flows, hop by hop.",
        "tags": ["flows", "sequences", "end-to-end"],
        "audience": "engineers debugging a scenario",
    },
    "06-integrations": {
        "type": "integration",
        "title": "External Integrations",
        "description": "Every system outside this codebase that we talk to, one section per integration.",
        "tags": ["integrations", "external-systems", "credentials"],
        "audience": "engineers integrating or rotating credentials",
    },
    "07-security-permissions": {
        "type": "security",
        "title": "Security & Permissions",
        "description": "Authentication, authorization, token lifecycle, secrets handling, and the permission tree.",
        "tags": ["security", "auth", "permissions", "secrets"],
        "audience": "auth/permission authors, security reviewers",
    },
    "08-deployment-cicd": {
        "type": "operations",
        "title": "Deployment & CI/CD",
        "description": "How the system gets from a developer's laptop to production: build, deploy, rollback.",
        "tags": ["deployment", "cicd", "rollback", "environments"],
        "audience": "anyone shipping code, on-call engineers",
    },
    "11-observability": {
        "type": "observability",
        "title": "Observability",
        "description": "Logs, metrics, traces, dashboards, alerts, and SLOs/SLIs for the platform.",
        "tags": ["observability", "logs", "metrics", "traces", "slo", "alerts"],
        "audience": "anyone instrumenting or debugging a service",
    },
    "12-api-catalog": {
        "type": "api-catalog",
        "title": "API Catalog",
        "description": "Cross-service inventory of every callable surface: HTTP endpoints, gRPC methods, async events.",
        "tags": ["api", "endpoints", "grpc", "events"],
        "audience": "integrators, API reviewers",
    },
    "13-data-dictionary": {
        "type": "data-dictionary",
        "title": "Data Dictionary",
        "description": "One row per table / collection / stream, with per-column detail and PII classification.",
        "tags": ["data", "tables", "columns", "pii"],
        "audience": "query authors, data engineers, security reviewers",
    },
    "14-events": {
        "type": "events",
        "title": "Events",
        "description": "Async event / topic catalog: producer, consumers, schema, retry / ordering semantics.",
        "tags": ["events", "topics", "async", "pubsub"],
        "audience": "event publishers/subscribers, integrators",
    },
}


def target_docs() -> list[Path]:
    return sorted(KNOWLEDGE_ROOT.glob(DOC_GLOB))


def split_frontmatter(text: str) -> tuple[dict | None, str]:
    """Return (frontmatter_dict_or_None, body). None means no frontmatter block."""
    if not text.startswith("---"):
        return None, text
    end = text.find("\n---", 3)
    if end == -1:
        return None, text
    block = text[3:end]
    # body starts after the closing '---' line
    after = text[end + 4 :]
    after = after[after.find("\n") + 1 :] if "\n" in after else ""
    try:
        data = yaml.safe_load(block)
    except yaml.YAMLError:
        return None, text
    return (data if isinstance(data, dict) else None), after


def derive_title_from_h1(body: str) -> str:
    for line in body.splitlines():
        if line.startswith("# "):
            # "# Architecture — {{PROJECT_NAME}}" -> "Architecture"
            return line[2:].split("—")[0].split(" - ")[0].strip()
    return ""


def build_frontmatter(stem: str, body: str, today: str) -> dict:
    meta = dict(DEFAULTS.get(stem, {}))
    if "title" not in meta:
        meta["title"] = derive_title_from_h1(body) or stem
    if "type" not in meta:
        meta["type"] = "reference"
    meta.setdefault("description", meta["title"])
    meta.setdefault("tags", [stem.split("-", 1)[-1]])
    meta["updated"] = today
    # stable key order for a clean, reviewable diff
    order = ["type", "title", "description", "tags", "audience", "updated"]
    return {k: meta[k] for k in order if k in meta}


def render_frontmatter(meta: dict) -> str:
    dumped = yaml.safe_dump(meta, sort_keys=False, allow_unicode=True,
                            default_flow_style=False).rstrip("\n")
    return f"---\n{dumped}\n---\n"


def validate(meta: dict | None) -> list[str]:
    """Return a list of human-readable problems; empty list == valid."""
    if meta is None:
        return ["no YAML frontmatter block (`--- … ---` at top of file)"]
    problems: list[str] = []
    for key in REQUIRED_KEYS:
        if key not in meta:
            problems.append(f"missing required key `{key}`")
    if isinstance(meta.get("type"), str) and not meta["type"].strip():
        problems.append("`type` is empty")
    if "tags" in meta and not (isinstance(meta["tags"], list) and meta["tags"]):
        problems.append("`tags` must be a non-empty list")
    upd = meta.get("updated")
    if "updated" in meta and not (isinstance(upd, str) and DATE_RE.match(upd)):
        problems.append("`updated` must be an ISO date string (YYYY-MM-DD)")
    return problems


def do_apply(force: bool) -> int:
    today = datetime.date.today().isoformat()
    changed = 0
    for path in target_docs():
        text = path.read_text(encoding="utf-8")
        meta, body = split_frontmatter(text)
        if meta is not None and not force:
            continue
        if meta is not None and force:
            meta["updated"] = today
            new_meta = {**build_frontmatter(path.stem, body, today), **meta}
            new_meta["updated"] = today
            new_text = render_frontmatter(new_meta) + body
        else:
            new_text = render_frontmatter(build_frontmatter(path.stem, body, today)) + text
        path.write_text(new_text, encoding="utf-8")
        print(f"frontmatter written: {path.relative_to(KNOWLEDGE_ROOT).as_posix()}")
        changed += 1
    print(f"\n{changed} doc(s) updated.")
    return 0


def do_check(as_json: bool) -> int:
    results: list[tuple[str, list[str]]] = []
    for path in target_docs():
        meta, _ = split_frontmatter(path.read_text(encoding="utf-8"))
        rel = path.relative_to(KNOWLEDGE_ROOT).as_posix()
        results.append((rel, validate(meta)))
    failed = sum(1 for _, problems in results if problems)
    if as_json:
        report = {
            "checked": len(results),
            "failed": failed,
            "results": [
                {"file": rel, "ok": not problems, "problems": problems}
                for rel, problems in results
            ],
        }
        print(json.dumps(report, indent=2, ensure_ascii=False))
    else:
        for rel, problems in results:
            if not problems:
                print(f"✓ {rel}")
            else:
                print(f"✗ {rel}")
                for p in problems:
                    print(f"    - {p}")
        print(f"\n{len(results) - failed}/{len(results)} docs have valid frontmatter.")
    return 1 if failed else 0


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--apply", action="store_true",
                    help="backfill frontmatter into docs that lack it")
    ap.add_argument("--force", action="store_true",
                    help="with --apply, also refresh the `updated:` field on existing docs")
    ap.add_argument("--json", action="store_true",
                    help="emit a machine-readable check report")
    args = ap.parse_args()
    if args.apply:
        return do_apply(force=args.force)
    return do_check(as_json=args.json)


if __name__ == "__main__":
    for _stream in (sys.stdout, sys.stderr):  # Windows defaults to cp1252 + CRLF
        _stream.reconfigure(encoding="utf-8", newline="\n")  # type: ignore[union-attr]
    raise SystemExit(main())
