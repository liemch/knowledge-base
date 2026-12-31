#!/usr/bin/env python3
"""
manifest-patch.py — Append/update/remove ONE entry in `_meta/manifest.yml`
without ever loading the whole file into an LLM agent's context.

Problem this solves: write-path agents (kb-feature-task, kb-adr-author,
kb-runbook-author, ...) used to `Read` the entire manifest.yml before an
`Edit`, because the Edit tool requires a prior Read. As the manifest grows
with every onboarded service/feature/ADR/runbook, that Read cost grows too —
even though the agent only ever needs to add or touch ONE entry. Read-path
agents already solved the equivalent problem with `yq`/`grep` (see
agents/kb-navigator.md, agents/kb-review.md); this script is the write-side
counterpart: the agent hands over a small JSON payload on the command line
and only ever sees this script's one-line confirmation, never the manifest's
raw text.

Design notes:
  - Patches the file as TEXT (regex-located line ranges), not via
    yaml.safe_load + yaml.safe_dump of the whole document. A full round-trip
    would silently strip every hand-authored comment and section banner in
    manifest.yml (PyYAML's safe_dump has no comment-preservation, and adding
    ruamel.yaml just for this would be a new project dependency for a single
    script). Only the touched entry's own lines are ever rewritten; every
    other line — including comments — is left byte-for-byte untouched.
  - Every entry type this tool supports (services, bounded_contexts,
    features, external_dependencies, adrs, runbooks, data_entities, events)
    keys its list items by `id` as the FIRST property (manifest.schema.json),
    which is what the block-location logic anchors on.
  - Before writing, the resulting document is re-parsed and validated against
    `_meta/manifest.schema.json`. A failing validation aborts with no write —
    the file is left exactly as it was.
  - `id` is always forced to be the first key of any entry this tool writes,
    regardless of the key order in the caller's `--json` payload — the
    block-location logic (and `agents/kb-review.md`'s
    `grep -E '^\\+\\s+- id:'` new-entry gate) depends on every entry starting
    with `- id: ...`.

Known trade-offs (accepted, not bugs):
  - No `--batch` mode: N new entries need N invocations, each re-reading and
    re-validating the whole file. Fine at today's manifest size; revisit if a
    real project's manifest grows large enough to make a big onboarding batch
    noticeably slow.
  - `ID_KEYED_SECTIONS` below is a hardcoded tuple, not derived from
    `manifest.schema.json`. Adding a new id-keyed section to the schema means
    remembering to add it here too — forgetting gives a generic argparse
    "invalid choice" error, not a pointer to this comment.
  - `Bash(./_meta/scripts/*:*)` is pre-allowlisted in `.claude/settings.json`
    (predates this script). This is the first script under that path able to
    WRITE `manifest.yml`, so a write through this tool no longer gets a
    harness permission prompt — CLAUDE.md §6's "show the user + get
    confirmation before writing" rule for new features/ADRs/runbooks is
    enforced by agent instructions only, not by tooling.

Usage:
    ./_meta/scripts/manifest-patch.py append  --section features --json '{"id": "deal.create", "bounded_context": "sales-pipeline", "owner_service": "crm-service"}'
    ./_meta/scripts/manifest-patch.py update  --section features --id deal.create --json '{"description": "..."}'
    ./_meta/scripts/manifest-patch.py remove  --section adrs --id ADR-0099
    ./_meta/scripts/manifest-patch.py append  --section runbooks --json '{...}' --dry-run
    ./_meta/scripts/manifest-patch.py append  --section adrs --json '{...}' --file /tmp/manifest.yml   # tests

    # Payload contains a shell-special character (a quote/apostrophe in a
    # title is common)? Pass `--json -` and pipe it in via a quoted heredoc —
    # that sidesteps bash escaping entirely, unlike embedding JSON in argv:
    ./_meta/scripts/manifest-patch.py append --section adrs --json - <<'JSON'
    {"id": "ADR-0007", "title": "Don't share the DB across services", "status": "proposed"}
    JSON
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

try:
    import yaml
except ImportError:
    sys.stderr.write("PyYAML required: pip install pyyaml\n")
    sys.exit(2)

try:
    import jsonschema
except ImportError:
    sys.stderr.write("jsonschema required: pip install jsonschema\n")
    sys.exit(2)

# Make the kb_tools package importable when run standalone (CI lightweight
# jobs don't `pip install -e .`): add the repo root (where kb_tools/ lives) to
# sys.path. Mirrors the bootstrap in diff-manifest.py / kb-benchmark.py.
sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
try:
    from kb_tools.roots import kb_root
except ModuleNotFoundError:
    _SENTINELS = ("CLAUDE.md", "_meta/manifest.yml")

    def kb_root(start: "Path | str | None" = None) -> Path:
        here = Path(start).resolve() if start is not None else Path(__file__).resolve()
        if here.is_file():
            here = here.parent
        for candidate in (here, *here.parents):
            if all((candidate / s).exists() for s in _SENTINELS):
                return candidate
        return Path(__file__).resolve().parents[2]

KNOWLEDGE_ROOT = kb_root(Path(__file__).resolve())
MANIFEST = KNOWLEDGE_ROOT / "_meta" / "manifest.yml"
SCHEMA = KNOWLEDGE_ROOT / "_meta" / "manifest.schema.json"

# Top-level manifest keys this tool knows how to patch: every one is a list
# whose items are keyed by `id` as their first property. `diagrams` (keyed by
# `file`, not `id`) and `observability` (a nested object, not a list) are
# deliberately out of scope — no write-path agent needs them today.
ID_KEYED_SECTIONS = (
    "services",
    "bounded_contexts",
    "features",
    "external_dependencies",
    "adrs",
    "runbooks",
    "data_entities",
    "events",
)


class ManifestPatchError(Exception):
    """User-facing failure: bad/missing id, duplicate id, schema violation."""


# ---------------------------------------------------------------------------
# Text-surgery core (pure functions — unit-tested against synthetic YAML text)
# ---------------------------------------------------------------------------

def find_section_block(text: str, section: str) -> tuple[int, int, int, str, bool, str]:
    """Locate a top-level ``section:`` key's list block.

    Returns ``(header_idx, body_start, body_end, item_indent, is_empty_inline,
    header_comment)``: ``body_start``/``body_end`` are line indices spanning
    the section's list items (end-exclusive); ``item_indent`` is the leading
    whitespace of a ``- `` item line (e.g. ``"  "``); ``is_empty_inline`` is
    True when the section is currently written as ``section: []`` on one
    line; ``header_comment`` is any trailing ``  # ...`` comment on the
    header line itself (``""`` if none) — callers that rewrite the header
    line must reattach it, or it silently disappears.

    Raises ManifestPatchError if the section key isn't found at column 0
    (top-level keys only — never matches inside a comment or nested block).
    """
    lines = text.splitlines(keepends=True)
    # `(\s*\[\])?` (not a bare `\s*` before it) so a greedy leading `\s*`
    # can't swallow the whitespace that belongs to the trailing-comment group
    # when there's no `[]` at all (e.g. "runbooks:  # note").
    header_re = re.compile(rf"^{re.escape(section)}:(\s*\[\])?(\s*#.*)?$")
    for i, line in enumerate(lines):
        m = header_re.match(line.rstrip("\n"))
        if not m:
            continue
        is_empty_inline = m.group(1) is not None
        header_comment = m.group(2) or ""
        body_start = i + 1
        body_end = body_start
        for k in range(body_start, len(lines)):
            if lines[k].strip() == "":
                body_end = k + 1
                continue
            if not lines[k].startswith(" "):
                break
            body_end = k + 1
        item_indent = "  "
        for k in range(body_start, body_end):
            im = re.match(r"^(\s*)-\s", lines[k])
            if im:
                item_indent = im.group(1)
                break
        return i, body_start, body_end, item_indent, is_empty_inline, header_comment
    raise ManifestPatchError(f"section '{section}:' not found (top-level key missing)")


def _iter_items(lines: list[str], body_start: int, body_end: int, item_indent: str):
    """Yield ``(item_start, item_end, entry_id)`` for each ``- id: ...`` item."""
    item_re = re.compile(rf"^{re.escape(item_indent)}-\s+id:\s*(.+?)\s*$")
    next_item_re = re.compile(rf"^{re.escape(item_indent)}-\s")
    i = body_start
    while i < body_end:
        m = item_re.match(lines[i].rstrip("\n"))
        if not m:
            i += 1
            continue
        item_start = i
        j = i + 1
        while j < body_end and not next_item_re.match(lines[j]):
            j += 1
        entry_id = m.group(1).strip().strip("\"'")
        yield item_start, j, entry_id
        i = j


def _dump_entry_block(entry: dict, item_indent: str) -> str:
    # `_iter_items` locates an item by its `- id: ...` line, so `id` MUST be
    # the first key of every entry this tool writes — regardless of the key
    # order in the caller's JSON. Without this, an entry dumped with `id` not
    # first (a) can never be found by this tool's own later update/remove
    # calls, and (b) makes `agents/kb-review.md`'s
    # `grep -E '^\+\s+- id:'` new-entry gate silently miss it.
    ordered = {"id": entry["id"], **{k: v for k, v in entry.items() if k != "id"}}
    dumped = yaml.safe_dump([ordered], default_flow_style=False, sort_keys=False, allow_unicode=True)
    return "".join(item_indent + ln for ln in dumped.splitlines(keepends=True))


def append_entry(text: str, section: str, entry: dict) -> str:
    entry_id = entry.get("id")
    if not entry_id:
        raise ManifestPatchError("new entry JSON must include a non-empty 'id' field")
    lines = text.splitlines(keepends=True)
    header_idx, body_start, body_end, item_indent, is_empty_inline, header_comment = (
        find_section_block(text, section)
    )
    for _, _, existing_id in _iter_items(lines, body_start, body_end, item_indent):
        if existing_id == entry_id:
            raise ManifestPatchError(f"id '{entry_id}' already exists in section '{section}'")
    block = _dump_entry_block(entry, item_indent)
    if is_empty_inline:
        # This header line gains children below it, so it must end in a
        # newline regardless of whether it used to be the file's last line —
        # keep any trailing comment (`section: []  # note`) instead of
        # silently dropping it.
        lines[header_idx] = f"{section}:{header_comment}\n"
        lines.insert(header_idx + 1, block)
    else:
        lines.insert(body_end, block)
    return "".join(lines)


def _trim_trailing(lines: list[str], start: int, end: int, item_indent: str) -> int:
    """Leave blank lines and outer-level comments (next section's banner) out of an entry."""
    while end - 1 > start:
        ln = lines[end - 1]
        body = ln.strip()
        if body and not (body.startswith("#") and len(ln) - len(ln.lstrip()) <= len(item_indent)):
            break
        end -= 1
    return end


def update_entry(text: str, section: str, entry_id: str, updates: dict) -> str:
    if "id" in updates and updates["id"] != entry_id:
        raise ManifestPatchError("update payload must not change 'id'")
    lines = text.splitlines(keepends=True)
    header_idx, body_start, body_end, item_indent, _, _ = find_section_block(text, section)
    match = None
    for item_start, item_end, iid in _iter_items(lines, body_start, body_end, item_indent):
        if iid == entry_id:
            match = (item_start, item_end)
            break
    if match is None:
        raise ManifestPatchError(f"id '{entry_id}' not found in section '{section}'")
    item_start, item_end = match
    item_end = _trim_trailing(lines, item_start, item_end, item_indent)
    # update re-dumps the whole entry, which would silently drop its comments.
    unquoted = (re.sub(r'"(?:\\.|[^"\\])*"|\'[^\']*\'', '""', ln) for ln in lines[item_start:item_end])
    if any(re.search(r"(^|\s)#", ln) for ln in unquoted):
        raise ManifestPatchError(
            f"entry '{entry_id}' contains comments that 'update' would drop — edit it with Read(offset/limit)+Edit"
        )
    dedented = "".join(
        ln[len(item_indent):] if ln.startswith(item_indent) else ln
        for ln in lines[item_start:item_end]
    )
    try:
        parsed = yaml.safe_load(dedented)
    except yaml.YAMLError as exc:
        raise ManifestPatchError(f"existing entry '{entry_id}' is not valid YAML: {exc}") from exc
    if not isinstance(parsed, list) or len(parsed) != 1 or not isinstance(parsed[0], dict):
        raise ManifestPatchError(f"could not parse existing entry '{entry_id}' as a single mapping")
    obj = parsed[0]
    obj.update(updates)
    lines[item_start:item_end] = [_dump_entry_block(obj, item_indent)]
    return "".join(lines)


def remove_entry(text: str, section: str, entry_id: str) -> str:
    lines = text.splitlines(keepends=True)
    header_idx, body_start, body_end, item_indent, _, header_comment = find_section_block(text, section)
    items = list(_iter_items(lines, body_start, body_end, item_indent))
    match = next((it for it in items if it[2] == entry_id), None)
    if match is None:
        raise ManifestPatchError(f"id '{entry_id}' not found in section '{section}'")
    item_start, item_end, _ = match
    item_end = _trim_trailing(lines, item_start, item_end, item_indent)
    del lines[item_start:item_end]
    if len(items) == 1:
        # Section is now empty. A bare `section:` header with no children
        # parses to None, not [] — would fail the schema's `type: array`.
        # Collapse to the inline-empty form so the doc keeps validating,
        # keeping any trailing comment that was on the header line.
        lines[header_idx] = f"{section}: []{header_comment}\n"
    return "".join(lines)


# ---------------------------------------------------------------------------
# I/O + validation gate
# ---------------------------------------------------------------------------

def _read(file_arg: Path | None) -> str:
    path = file_arg or MANIFEST
    try:
        return path.read_text(encoding="utf-8")
    except OSError as exc:
        raise ManifestPatchError(f"cannot read '{path}': {exc}") from exc


def _load_json_arg(value: str) -> dict:
    """Parse ``--json``'s value, or read it from stdin when the value is ``-``.

    stdin (via a quoted heredoc, e.g. ``<<'JSON'``) sidesteps bash quoting
    entirely — the safer option when the payload contains a shell-special
    character such as an apostrophe in a title.
    """
    raw = sys.stdin.read() if value == "-" else value
    try:
        return json.loads(raw)
    except json.JSONDecodeError as exc:
        raise ManifestPatchError(f"--json is not valid JSON: {exc}") from exc


def _validate(new_text: str) -> dict:
    try:
        parsed = yaml.safe_load(new_text)
    except yaml.YAMLError as exc:
        raise ManifestPatchError(f"result is not valid YAML: {exc}") from exc
    schema = json.loads(SCHEMA.read_text(encoding="utf-8"))
    try:
        jsonschema.validate(instance=parsed, schema=schema)
    except jsonschema.ValidationError as exc:
        raise ManifestPatchError(f"result fails manifest.schema.json: {exc.message}") from exc
    return parsed


def _write(new_text: str, file_arg: Path | None) -> Path:
    path = file_arg or MANIFEST
    tmp = path.with_suffix(path.suffix + ".tmp")
    tmp.write_text(new_text, encoding="utf-8")
    tmp.replace(path)
    return path


# ---------------------------------------------------------------------------
# CLI
# ---------------------------------------------------------------------------

def _finish(new_text: str, args: argparse.Namespace, done_verb: str, dry_verb: str, detail: str) -> str:
    """Validate, write (unless --dry-run), and return one consistently-shaped
    status line — shared so append/update/remove never drift into different
    report formats for the same dry-run/real-write concept."""
    _validate(new_text)
    if args.dry_run:
        return f"(dry-run) would {dry_verb} {detail}"
    _write(new_text, args.file)
    return f"OK: {done_verb} {detail}"


def cmd_append(args: argparse.Namespace) -> str:
    entry = _load_json_arg(args.json)
    new_text = append_entry(_read(args.file), args.section, entry)
    return _finish(new_text, args, "appended", "append", f"{args.section}[id={entry.get('id')}]")


def cmd_update(args: argparse.Namespace) -> str:
    updates = _load_json_arg(args.json)
    new_text = update_entry(_read(args.file), args.section, args.id, updates)
    detail = f"{args.section}[id={args.id}] fields={sorted(updates.keys())}"
    return _finish(new_text, args, "updated", "update", detail)


def cmd_remove(args: argparse.Namespace) -> str:
    new_text = remove_entry(_read(args.file), args.section, args.id)
    return _finish(new_text, args, "removed", "remove", f"{args.section}[id={args.id}]")


def build_parser() -> argparse.ArgumentParser:
    parent = argparse.ArgumentParser(add_help=False)
    parent.add_argument(
        "--file", type=Path, default=None,
        help="Override manifest.yml path (default: this KB's _meta/manifest.yml)",
    )
    parent.add_argument(
        "--dry-run", action="store_true",
        help="Validate + report what would change, without writing the file",
    )

    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = parser.add_subparsers(dest="action", required=True)

    p_append = sub.add_parser("append", parents=[parent], help="Append a new entry to a manifest section")
    p_append.add_argument("--section", required=True, choices=ID_KEYED_SECTIONS)
    p_append.add_argument(
        "--json", required=True,
        help="JSON object for the new entry (must include 'id'), or '-' to read it from stdin",
    )
    p_append.set_defaults(func=cmd_append)

    p_update = sub.add_parser("update", parents=[parent], help="Merge fields into an existing entry")
    p_update.add_argument("--section", required=True, choices=ID_KEYED_SECTIONS)
    p_update.add_argument("--id", required=True)
    p_update.add_argument(
        "--json", required=True,
        help="JSON object of fields to merge in, or '-' to read it from stdin",
    )
    p_update.set_defaults(func=cmd_update)

    p_remove = sub.add_parser("remove", parents=[parent], help="Remove an entry by id")
    p_remove.add_argument("--section", required=True, choices=ID_KEYED_SECTIONS)
    p_remove.add_argument("--id", required=True)
    p_remove.set_defaults(func=cmd_remove)

    return parser


def main() -> int:
    args = build_parser().parse_args()
    try:
        print(args.func(args))
    except ManifestPatchError as exc:
        sys.stderr.write(f"✗ {exc}\n")
        return 1
    return 0


if __name__ == "__main__":
    for _stream in (sys.stdout, sys.stderr):  # Windows defaults to cp1252 + CRLF
        _stream.reconfigure(encoding="utf-8", newline="\n")  # type: ignore[union-attr]
    sys.exit(main())
