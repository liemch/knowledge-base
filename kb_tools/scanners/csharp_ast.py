"""C# / .NET detector built on the tree-sitter AST.

This is the AST replacement for the regex C# detector in
:mod:`kb_tools.scanners.regex_scanners`. It is the language with the richest
detector set in the original scanner (endpoints, gRPC server+client, workers,
permissions), which is why it was chosen as the first migration target.

What is AST-based here (robust to whitespace, attribute ordering, multi-line
signatures, comments):

* **Controllers + endpoints** — class with a ``[ApiController]`` / ``Controller``
  marker, a class-level ``[Route("…")]``, and ``[HttpGet/Post/Put/Delete/Patch]``
  method attributes. The handler name is the enclosing ``method_declaration``
  identifier (exact, not "nearest within 400 chars").
* **Workers** — a ``class_declaration`` whose ``base_list`` names a configured
  worker marker (e.g. ``BackgroundService``).
* **gRPC server methods** — ``public override async Task<…> Method(…)`` taken
  from real method modifiers + return type in the AST.

What stays regex-shaped (documented, deliberate): the **permission constants**
and the **gRPC client** detection. Both are intrinsically string/textual in the
original contract — the client pattern keys off a literal ``new XRequest(``
argument. Re-implementing them on the AST would change which strings match and
therefore break the output contract, so they are reused verbatim from the regex
detector and applied to the same files. The route-prefix assembly logic is also
preserved byte-for-byte so endpoint paths are identical to the regex scanner.

Permissions are harvested two ways from permission files: (1) full dotted string
literals via ``perm_re``, and (2) *composed* constants (``Base + ".Action"``)
resolved by :func:`regex_scanners.resolve_permission_constants` — a
framework-neutral resolver (ABP is the common example) without which the scanner
emits 0 keys for any composed-constant file (see that function's docstring).

Known limitation — generic gRPC methods: a method-level type parameter such as
``public override async Task<Foo> Bar<T>(...)`` is detected by this AST path
(the return-type ``generic_name`` node starts with ``Task<``) but **missed by
the regex path**, which requires the name token to be immediately followed by
``(``.  In practice, proto-generated gRPC base-class overrides are never generic
at the method level, so this gap does not affect real services.  If it ever
matters, extend ``_GRPC_SERVER_SIG_RE`` in ``regex_scanners.py`` to accept an
optional ``<[^>]*>`` after the method name — and verify no ReDoS is introduced.

If ``tree-sitter`` / ``tree-sitter-c-sharp`` are not importable, this module
sets :data:`TREE_SITTER_AVAILABLE = False` and the scanner registry falls back
to the regex C# detector — nothing regresses.
"""

from __future__ import annotations

import re
from pathlib import Path
from typing import Iterable

from ..fsutil import read_text, walk_files
from ..inventory import Endpoint, RpcMethod, ServiceInventory, Worker
from . import regex_scanners as _rx

try:
    import tree_sitter_c_sharp as _tscs
    from tree_sitter import Language, Parser

    _CS_LANGUAGE: "Language | None" = Language(_tscs.language())
    TREE_SITTER_AVAILABLE = True
except Exception:  # pragma: no cover - depends on environment
    _CS_LANGUAGE = None
    TREE_SITTER_AVAILABLE = False


_HTTP_VERB_ATTRS = {
    "HttpGet": "GET",
    "HttpPost": "POST",
    "HttpPut": "PUT",
    "HttpDelete": "DELETE",
    "HttpPatch": "PATCH",
}


def _new_parser() -> "Parser":
    return Parser(_CS_LANGUAGE)


def _text(node, src: bytes) -> str:
    return src[node.start_byte:node.end_byte].decode("utf-8", "replace")


def _child_named(node, type_name: str):
    for c in node.named_children:
        if c.type == type_name:
            return c
    return None


def _all_descendants(node, type_name: str):
    """Return all descendant nodes of *type_name* in document (source) order.

    Uses an explicit stack with reversed-children to give pre-order DFS, which
    visits nodes in the same left-to-right, top-to-bottom order they appear in
    the source file — matching the order a text-based finditer would produce.
    """
    out = []
    stack = list(reversed(node.children))
    while stack:
        n = stack.pop()
        if n.type == type_name:
            out.append(n)
        stack.extend(reversed(n.children))
    return out


def _attribute_name(attr_node, src: bytes) -> str:
    """The attribute's identifier, e.g. ``HttpGet`` from ``[HttpGet("x")]``."""
    name_node = attr_node.child_by_field_name("name")
    if name_node is not None:
        return _text(name_node, src)
    ident = _child_named(attr_node, "identifier") or _child_named(attr_node, "qualified_name")
    return _text(ident, src) if ident is not None else ""


def _attribute_first_string_arg(attr_node, src: bytes) -> str | None:
    """First string-literal argument of an attribute, unquoted. ``None`` if absent."""
    arglist = _child_named(attr_node, "attribute_argument_list")
    if arglist is None:
        return None
    for sl in _all_descendants(arglist, "string_literal"):
        raw = _text(sl, src)
        return raw.strip('@$').strip('"')
    return None


def _iter_attributes(node):
    """Yield every ``attribute`` node inside the ``attribute_list`` children of node."""
    for al in node.children:
        if al.type == "attribute_list":
            for a in al.named_children:
                if a.type == "attribute":
                    yield a


def _class_route_paths(class_node, src: bytes) -> list[str]:
    """Every class-level ``[Route("…")]`` template — a controller may declare several."""
    paths = [
        val for attr in _iter_attributes(class_node)
        if _attribute_name(attr, src) == "Route"
        and (val := _attribute_first_string_arg(attr, src)) is not None
    ]
    return paths or [""]


_TYPE_NODE_TYPES = {
    "generic_name", "predefined_type", "identifier", "qualified_name",
    "nullable_type", "array_type", "tuple_type",
}


def _method_return_type(method_node):
    """The return-type node of a ``method_declaration``.

    This grammar exposes no ``type`` field, so we take the first type-shaped
    named child that appears after the modifiers and before the method-name
    identifier / parameter list.
    """
    for c in method_node.named_children:
        if c.type in ("modifier", "attribute_list"):
            continue
        if c.type in _TYPE_NODE_TYPES:
            return c
        if c.type in ("parameter_list", "block", "arrow_expression_clause"):
            break
    return None


def _class_base_names(class_node, src: bytes) -> list[str]:
    base = _child_named(class_node, "base_list")
    if base is None:
        return []
    return [_text(c, src) for c in base.named_children]


def _assemble_route(route_prefix: str, ctrl_path: str, sub: str) -> str:
    """Endpoint path assembly — preserved byte-for-byte from the regex scanner."""
    effective_ctrl = ctrl_path
    if effective_ctrl.startswith("/") or (
        route_prefix and effective_ctrl.startswith(route_prefix.strip("/"))
    ):
        prefix_part = ""
    else:
        prefix_part = route_prefix
    full = "/".join(p.strip("/") for p in [prefix_part, effective_ctrl, sub] if p)
    if full and not full.startswith("/"):
        full = "/" + full
    return full or "/"


def _scan_controller(class_node, src: bytes, route_prefix: str, rel: str,
                     inv: ServiceInventory) -> None:
    ctrl_paths = _class_route_paths(class_node, src)
    body = _child_named(class_node, "declaration_list")
    if body is None:
        return
    for method in body.named_children:
        if method.type != "method_declaration":
            continue
        for attr in _iter_attributes(method):
            verb = _HTTP_VERB_ATTRS.get(_attribute_name(attr, src))
            if verb is None:
                continue
            sub = _attribute_first_string_arg(attr, src) or ""
            for ctrl_path in ctrl_paths:
                full = _assemble_route(route_prefix, ctrl_path, sub)
                name_node = method.child_by_field_name("name")
                handler = _text(name_node, src) if name_node is not None else "?"
                inv.endpoints.append(Endpoint(method=verb, path=full, handler=handler, file=rel))


def _scan_workers(class_node, src: bytes, worker_markers, rel: str,
                  cs_stem: str, inv: ServiceInventory, text: str) -> None:
    bases = _class_base_names(class_node, src)
    if not any(any(marker in b for marker in worker_markers) for b in bases):
        return
    name_node = class_node.child_by_field_name("name")
    name = _text(name_node, src) if name_node is not None else cs_stem
    # Cron schedule is a string literal in config-shaped text — reuse the
    # original regex over the whole file (same contract).
    cron = re.search(r'"(?:CronSchedule|Cron)"\s*[:,=]\s*"([^"]+)"', text) or re.search(
        r'cron:\s*"([^"]+)"', text, re.IGNORECASE
    )
    inv.workers.append(Worker(name=name, schedule=cron.group(1) if cron else None, file=rel))


def _scan_grpc_server(class_node, src: bytes, rel: str, cs_stem: str,
                      inv: ServiceInventory) -> None:
    """``public override async Task<…> Method(…)`` — gRPC server overrides."""
    body = _child_named(class_node, "declaration_list")
    if body is None:
        return
    for method in body.named_children:
        if method.type != "method_declaration":
            continue
        mods = {_text(c, src) for c in method.children if c.type == "modifier"}
        if not {"public", "override", "async"}.issubset(mods):
            continue
        # Return type is the first type node that appears before the method-name
        # identifier (this grammar version exposes no "type" field). Require a
        # generic ``Task<…>`` return — matches the regex contract.
        ret = _method_return_type(method)
        if ret is None or ret.type != "generic_name":
            continue
        if not _text(ret, src).startswith("Task<"):
            continue
        name_node = method.child_by_field_name("name")
        if name_node is None:
            continue
        inv.rpc_methods.append(
            RpcMethod(service=cs_stem, method=_text(name_node, src), direction="server", file=rel)
        )


def scan_dotnet_ast(svc: dict, root: Path, ignore: Iterable[str], tuning: dict) -> ServiceInventory:
    """AST-backed C# scanner. Falls back to regex if tree-sitter is unavailable."""
    if not TREE_SITTER_AVAILABLE:
        return _rx.scan_dotnet(svc, root, ignore, tuning)

    inv = ServiceInventory(id=svc["id"], language="dotnet", path=svc["path"])
    route_prefix = svc.get("route_prefix") or _rx._detect_dotnet_route_prefix(root)
    perm_re = re.compile(
        tuning.get("permission_key_pattern", _rx.PERMISSION_DECL_RE_DEFAULT.pattern)
    )
    worker_markers = tuning.get("worker_markers", ["BackgroundService", "IBackgroundJob"])
    parser = _new_parser()

    for cs in walk_files(root, ".cs", ignore):
        text = read_text(cs)
        src = text.encode("utf-8", "replace")
        rel = cs.relative_to(root).as_posix()
        tree = parser.parse(src)
        classes = _all_descendants(tree.root_node, "class_declaration")

        for class_node in classes:
            name_node = class_node.child_by_field_name("name")
            class_name = _text(name_node, src) if name_node is not None else ""
            is_controller = "Controller" in cs.name and (
                "[ApiController]" in text or "ControllerBase" in text
            )
            if is_controller and class_name:
                _scan_controller(class_node, src, route_prefix, rel, inv)
            _scan_workers(class_node, src, worker_markers, rel, cs.stem, inv, text)
            _scan_grpc_server(class_node, src, rel, cs.stem, inv)

        # Permissions: dotted string-literal constants in permission files.
        # Kept textual on purpose — see module docstring.
        if "PermissionDefinitionProvider" in text or "_Permissions" in cs.name or "Permissions.cs" in cs.name:
            inv.permissions.extend(perm_re.findall(_rx.strip_comments(text)))
            # Composed constants (Base + ".Action") the literal regex can't see.
            inv.permissions.extend(_rx.resolve_permission_constants(text))

        # gRPC client calls: ``.XAsync(... new YRequest(`` — keyed off a literal
        # constructor argument; kept textual to preserve the contract.
        for grpc in re.finditer(r'\.(\w+)Async\s*\(.*new\s+\w+Request\(', text):
            inv.rpc_methods.append(
                RpcMethod(service=cs.stem, method=grpc.group(1), direction="client", file=rel)
            )

    inv.permissions = sorted(set(inv.permissions))
    return inv
