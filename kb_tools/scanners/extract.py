"""Project-specific extraction driven by the ``extract:`` block of scan-config.

The patterns live in each project's ``scan-config.yml``; this module only knows
how to apply them. A service without ``extract:`` is left untouched, so the
generic detectors behave exactly as before. See ``scan-config.example.yml``.
"""

from __future__ import annotations

import re
from pathlib import Path
from typing import Iterable, Iterator

from ..fsutil import read_text, walk_files
from ..inventory import Endpoint, ServiceInventory, WebRoute, Worker
from .regex_scanners import HTTP_VERB_RE

_CONST_RE = re.compile(r'const\s+string\s+(\w+)\s*=\s*([^;]+);')
_CLASS_RE = re.compile(r'(?m)^\s*public\s+(?:(?:partial|sealed|abstract)\s+)*class\s')


def _strip_line_comments(text: str) -> str:
    return re.sub(r'(?m)^\s*//.*$', '', text)


def _resolve(expr: str, consts: dict[str, str]) -> str | None:
    """Resolve a string literal, a constant reference or an ``a + b`` chain."""
    out = []
    for part in expr.split("+"):
        part = part.strip()
        if len(part) >= 2 and part[0] == part[-1] == '"':
            out.append(part[1:-1])
            continue
        value = consts.get(part.rsplit(".", 1)[-1])
        if value is None:
            return None
        out.append(value)
    return "".join(out)


def _collect_consts(files: dict[str, str], names: Iterable[str]) -> dict[str, str]:
    """``const string`` values declared in the listed file names."""
    wanted = set(names)
    raw: dict[str, str] = {}
    for rel, text in files.items():
        if Path(rel).name in wanted:
            raw.update({m.group(1): m.group(2) for m in _CONST_RE.finditer(_strip_line_comments(text))})
    consts: dict[str, str] = {}
    for _ in range(3):  # constants may build on other constants
        for name, expr in raw.items():
            value = _resolve(expr, consts)
            if value is not None:
                consts[name] = value
    return consts


# ── permissions ────────────────────────────────────────────────────────────
def _keys_in(block: str, pattern: re.Pattern, template: str, consts: dict[str, str]) -> list[str]:
    """One key per code argument; ``pattern`` has groups ``action`` and ``codes``."""
    found = []
    for m in pattern.finditer(_strip_line_comments(block)):
        action = m.groupdict().get("action") or ""
        for arg in m.group("codes").split(","):
            code = _resolve(arg, consts) or arg.strip()
            if code:
                found.append(template.format(code=code, action=action))
    return found


def _attribute_block(text: str, pos: int) -> str:
    """Attribute and comment lines around the verb attribute found at ``pos``."""
    lines = text.splitlines()
    index = text.count("\n", 0, pos)
    while index < len(lines) - 1 and not lines[index].strip().startswith("[Http"):
        index += 1

    def is_attr(line: str) -> bool:
        s = line.strip()
        return s.startswith(("[", "//")) or s.endswith(("]", ",", ")]"))

    start = end = index
    while start > 0 and is_attr(lines[start - 1]):
        start -= 1
    while end + 1 < len(lines) and is_attr(lines[end + 1]) and " class " not in lines[end + 1]:
        end += 1
    return "\n".join(lines[start:end + 1])


def _permissions(inv: ServiceInventory, files: dict[str, str], spec: dict) -> None:
    pattern = re.compile(spec["attribute_regex"])
    template = spec.get("format", "{code}:{action}")
    consts = _collect_consts(files, spec.get("constant_files", []))
    by_file: dict[str, list[Endpoint]] = {}
    for endpoint in inv.endpoints:
        by_file.setdefault(endpoint.file, []).append(endpoint)

    keys: set[str] = set()
    for rel, text in files.items():
        keys.update(_keys_in(text, pattern, template, consts))
        endpoints = by_file.get(rel)
        if not endpoints:
            continue
        class_at = _CLASS_RE.search(text)
        class_level = _keys_in(text[:class_at.start()], pattern, template, consts) if class_at else []
        for endpoint, verb in _pair(endpoints, text):
            found = class_level + _keys_in(_attribute_block(text, verb.start()), pattern, template, consts)
            if found:
                endpoint.permission = ", ".join(sorted(set(found)))
    inv.permissions = sorted(keys)


def _pair(endpoints: list[Endpoint], text: str) -> "Iterator[tuple[Endpoint, re.Match]]":
    """Match endpoints to verb attributes by method and route, in source order.

    The detector may skip an attribute (e.g. code under ``#if``), so counting is not enough.
    """
    verbs = list(HTTP_VERB_RE.finditer(text))
    start = 0
    last: "tuple[str, int] | None" = None  # (handler, verb index)

    def fits(endpoint: Endpoint, verb: re.Match) -> bool:
        route = (verb.group(2) or "").strip("/")
        return verb.group(1).upper() == endpoint.method and endpoint.path.endswith(route)

    for endpoint in endpoints:
        # A controller with several [Route]s yields several endpoints per attribute.
        if last and last[0] == endpoint.handler and fits(endpoint, verbs[last[1]]):
            yield endpoint, verbs[last[1]]
            continue
        for i in range(start, len(verbs)):
            if fits(endpoint, verbs[i]):
                yield endpoint, verbs[i]
                start, last = i + 1, (endpoint.handler, i)
                break


# ── scheduled jobs ─────────────────────────────────────────────────────────
def _jobs(inv: ServiceInventory, files: dict[str, str], specs: list[dict]) -> None:
    """Each pattern has groups ``name`` and ``cron``, optionally ``handler``."""
    for spec in specs:
        pattern = re.compile(spec["regex"])
        for rel, text in files.items():
            for m in pattern.finditer(_strip_line_comments(text)):
                handler = m.groupdict().get("handler")
                name = f"{m.group('name')} ({handler})" if handler else m.group("name")
                # A class record without schedule is superseded by the scheduled job.
                inv.workers = [w for w in inv.workers if w.name != handler or w.schedule]
                inv.workers.append(Worker(name=name, schedule=m.group("cron"), file=rel))


# ── EF Core table mapping ──────────────────────────────────────────────────
_DBSET_RE = re.compile(r'\bDbSet<(\w+)>\s+(\w+)')
_SCHEMA_RE = re.compile(r'HasDefaultSchema\(\s*([\w."]+)\s*\)')
_USING_RE = re.compile(r'(?m)^\s*using\s+([\w.]+)\s*;')
_NAMESPACE_RE = re.compile(r'(?m)^\s*namespace\s+([\w.]+)')
_TABLE_ATTR_RE = re.compile(
    r'\[Table\(\s*"(\w+)"(?:\s*,\s*Schema\s*=\s*("?[\w.]+"?))?\s*\)\]'
    r'(?:\s*\[[^\n]*\])*\s*public\s+(?:(?:partial|sealed|abstract)\s+)*class\s+(\w+)'
)
_FLUENT_RE = re.compile(
    r'IEntityTypeConfiguration<(\w+)>(?:(?!IEntityTypeConfiguration).)*?\.ToTable\(\s*"(\w+)"(?:\s*,\s*("?[\w.]+"?))?',
    re.DOTALL,
)


def _tables(root: Path, files: dict[str, str], spec: dict) -> list[dict]:
    consts = _collect_consts(files, spec.get("constant_files", []))

    def schema_of(token: str | None) -> str | None:
        if not token:
            return None
        return token.strip('"') if token.startswith('"') else consts.get(token.rsplit(".", 1)[-1], token)

    attrs: dict[str, list[tuple[str, str | None, str, str]]] = {}
    fluent: dict[str, tuple[str, str | None, str]] = {}
    for rel, text in files.items():
        code = _strip_line_comments(text)
        namespace = _NAMESPACE_RE.search(code)
        for m in _TABLE_ATTR_RE.finditer(code):
            attrs.setdefault(m.group(3), []).append(
                (m.group(1), schema_of(m.group(2)), rel, namespace.group(1) if namespace else "")
            )
        for m in _FLUENT_RE.finditer(code):
            fluent[m.group(1)] = (m.group(2), schema_of(m.group(3)), rel)

    rows = []
    # Read contexts directly: they are commonly ignored for endpoint scanning.
    for context in sorted(root.glob(spec.get("context_glob", "**/*DbContext.cs"))):
        text = _strip_line_comments(read_text(context))
        usings = set(_USING_RE.findall(text))
        default = _SCHEMA_RE.search(text)
        for m in _DBSET_RE.finditer(text):
            entity, dbset = m.groups()
            candidates = attrs.get(entity, [])
            if len(candidates) > 1:  # same class name in several namespaces
                candidates = [c for c in candidates if c[3] in usings] or candidates
            if entity in fluent:
                table, schema, rel = fluent[entity]
                source = "fluent"
            elif candidates:
                table, schema, rel = candidates[0][:3]
                source = "attribute"
            else:  # EF convention: the DbSet property name
                table, schema, rel = dbset, None, context.relative_to(root).as_posix()
                source = "dbset-name"
            rows.append({
                "entity": entity, "schema": schema or schema_of(default.group(1) if default else None),
                "table": table, "source": source, "context": context.stem, "file": rel,
            })
    return rows


# ── message topics ─────────────────────────────────────────────────────────
def _topics(files: dict[str, str], patterns: list[str]) -> list[dict]:
    """Each pattern has a group ``key``."""
    compiled = [re.compile(p) for p in patterns]
    seen: dict[tuple[str, str], None] = {}
    for rel, text in sorted(files.items()):
        code = _strip_line_comments(text)
        for pattern in compiled:
            for m in pattern.finditer(code):
                seen[(m.group("key"), rel)] = None
    return [{"key": key, "file": rel} for key, rel in seen]


# ── react-router object routes ─────────────────────────────────────────────
_TS_TOKEN_RE = re.compile(
    r'//[^\n]*|/\*.*?\*/|"(?:\\.|[^"\\\n])*"|\'(?:\\.|[^\'\\\n])*\'|`(?:\\.|[^`\\])*`|[{}]',
    re.DOTALL,
)


def _objects(text: str) -> list[tuple[int, int, int | None]]:
    """All ``{...}`` spans as (start, end, parent_index); braces in strings ignored."""
    spans: list[list] = []
    stack: list[int] = []
    for m in _TS_TOKEN_RE.finditer(text):
        if m.group(0) == "{":
            spans.append([m.start(), None, stack[-1] if stack else None])
            stack.append(len(spans) - 1)
        elif m.group(0) == "}" and stack:
            spans[stack.pop()][1] = m.end()
    return [(s, e if e is not None else len(text), p) for s, e, p in spans]


def parse_routes(text: str, rel: str, wrappers: Iterable[str] = ()) -> list[WebRoute]:
    skip = {"Suspense", "Fragment", "ErrorBoundary", *wrappers}
    spans = _objects(text)
    children: dict[int, list[int]] = {}
    for i, (_, _, parent) in enumerate(spans):
        if parent is not None:
            children.setdefault(parent, []).append(i)

    def own_text(i: int) -> str:
        start, end, _ = spans[i]
        out, cursor = [], start + 1
        for c in children.get(i, []):
            out.append(text[cursor:spans[c][0]])
            cursor = spans[c][1]
        out.append(text[cursor:end - 1])
        return "{}".join(out)

    own = [own_text(i) for i in range(len(spans))]
    paths: dict[int, str] = {}
    for i, body in enumerate(own):
        m = re.search(r'(?:^|[,\n])\s*path\s*:\s*["\']([^"\']*)["\']', body)
        if m:
            paths[i] = m.group(1)

    routes: dict[str, WebRoute] = {}
    for i, path in paths.items():
        has_element = re.search(r'\belement\s*:', own[i])
        if re.search(r'\bchildren\s*:', own[i]) and not has_element:
            continue  # pure grouping node
        chain, node = [path], spans[i][2]
        while node is not None:
            if node in paths:
                chain.append(paths[node])
            node = spans[node][2]
        full = "/" + "/".join(p.strip("/") for p in reversed(chain) if p.strip("/"))
        start, end, _ = spans[i]
        body = text[start:end]
        element = re.search(r'\belement\s*:', body)
        tags = re.findall(r'<([A-Z]\w*)', body[element.end():]) if element else []
        component = next((t for t in tags if t not in skip), "?")
        routes.setdefault(full, WebRoute(path=full, component=component, file=rel))
    return list(routes.values())


def _web_routes(inv: ServiceInventory, root: Path, spec: dict) -> None:
    seen: dict[str, WebRoute] = {}
    for path in sorted(root.glob(spec["glob"])):
        rel = path.relative_to(root).as_posix()
        if "__tests__" in rel:
            continue
        for route in parse_routes(read_text(path), rel, spec.get("wrappers", [])):
            seen.setdefault(route.path, route)
    inv.web_routes = sorted(seen.values(), key=lambda r: r.path)


def apply_extract(inv: ServiceInventory, root: Path, ignore: Iterable[str], spec: dict) -> None:
    """Apply every configured extractor to ``inv``."""
    if {"permissions", "jobs", "tables", "topics"} & spec.keys():
        files = {p.relative_to(root).as_posix(): read_text(p) for p in walk_files(root, ".cs", ignore)}
        if "permissions" in spec:
            _permissions(inv, files, spec["permissions"])
        if "jobs" in spec:
            _jobs(inv, files, spec["jobs"])
        if "tables" in spec:
            inv.tables = _tables(root, files, spec["tables"])
        if "topics" in spec:
            inv.topics = _topics(files, spec["topics"])
    if "web_routes" in spec:
        _web_routes(inv, root, spec["web_routes"])
