"""Regex-based language detectors.

These are the ORIGINAL hand-written detectors from ``_meta/scripts/scan-code.py``,
moved verbatim into the package. They are:

* the fallback C# detector (used when the tree-sitter grammar is unavailable),
  exposed as :func:`scan_dotnet`;
* the sole implementation for every language not yet migrated to AST:
  typescript-react, python, go, angular, flutter, nextjs-app-router.

Each detector returns a :class:`kb_tools.inventory.ServiceInventory` with the
exact same shape the JSON contract requires.
"""

from __future__ import annotations

import fnmatch
import re
from pathlib import Path
from typing import Iterable

from ..fsutil import read_text, walk_files
from ..inventory import Endpoint, RpcMethod, ServiceInventory, WebRoute, Worker

# ── .NET (regex fallback) ────────────────────────────────────────────────────
ATTR_ROUTE_RE = re.compile(r'\[Route\(\s*(?:nameof\([^)]+\)|"([^"]+)"|\$"([^"]+)")\s*\)\]')
HTTP_VERB_RE = re.compile(
    r'\[Http(Get|Post|Put|Delete|Patch)(?:\(\s*"([^"]*)"\s*\))?\]'
)
PERMISSION_DECL_RE_DEFAULT = re.compile(r'"([A-Z][A-Za-z0-9]+(?:\.[A-Za-z0-9]+)+)"')

# Composed string constants — a general C# idiom, NOT framework-specific.
# Permission keys are frequently *composed* from other constants instead of
# written as one string literal. ABP/.NET is the most common example:
#     public const string GroupName = "CrmSaleManagement";
#     public static class Opportunity {
#         public const string Default = GroupName + ".Opportunity";
#         public const string View    = Default + ".View";   // → CrmSaleManagement.Opportunity.View
#     }
# but ANY C# project that builds keys with ``Base + ".Action"`` benefits, and
# projects that use plain string literals are unaffected — those are still
# caught by ``PERMISSION_DECL_RE_DEFAULT`` and also resolve here to the identical
# value (deduplicated downstream). ``PERMISSION_DECL_RE_DEFAULT`` alone (literal
# only) would emit 0 keys from a composed-constant file.
#
# ``resolve_permission_constants`` walks ``const string NAME = <rhs>;`` decls in
# source order, resolving ``+``-chains of string literals + previously-seen
# constants, then returns the *leaf* keys only. A leaf is a constant whose name
# is never referenced as a base by another declaration — this drops the
# intermediate roots (``GroupName``, ``Default``, …) WITHOUT any framework
# hard-coding or magic dot-count, so it holds for any nesting depth and any
# group-name shape. Leaves are further required to have a permission shape
# (dotted word segments — rejects URLs, paths, version strings).
#
# Comment-aware: block comments are stripped and ``//``-disabled declarations
# are ignored, so commented-out permissions are not harvested.
#
# Known limitation: a referenced constant (e.g. ``GroupName``) defined in a
# *different* file leaves its ``+`` term unresolvable, so that declaration is
# skipped — the same nested/cross-file boundary already noted for route perms.
_CONST_STRING_DECL_RE = re.compile(r'\bconst\s+string\s+(\w+)\s*=\s*([^;]+);')
_STR_LITERAL_RE = re.compile(r'^[@$]*"((?:[^"\\]|\\.)*)"$')
_BLOCK_COMMENT_RE = re.compile(r'/\*.*?\*/', re.DOTALL)
# Permission-shaped value: word segments joined by dots, at least one dot.
_PERMISSION_SHAPE_RE = re.compile(r'[A-Za-z][A-Za-z0-9]*(?:\.[A-Za-z0-9]+)+')


def _resolve_const_rhs(rhs: str, symbols: "dict[str, str]", referenced: "set[str]") -> "str | None":
    """Resolve a ``const string`` right-hand side to its value, or ``None``.

    Handles a top-level ``+`` chain of string literals and identifiers. Every
    identifier term is recorded in *referenced* (it is being used as a base),
    which lets the caller distinguish leaves from intermediate roots. Returns
    ``None`` if any term is unresolvable (unknown/cross-file symbol,
    ``nameof(...)``, method call, interpolation hole).
    """
    parts = []
    for term in (t.strip() for t in rhs.split("+")):
        lit = _STR_LITERAL_RE.match(term)
        if lit is not None:
            parts.append(lit.group(1))
        elif re.fullmatch(r"\w+", term):
            referenced.add(term)
            if term not in symbols:
                return None
            parts.append(symbols[term])
        else:
            return None
    return "".join(parts)


def resolve_permission_constants(text: str) -> "list[str]":
    """Resolve composed C# permission constants in *text* to their leaf keys.

    Framework-neutral (see module comment above). Returns permission-shaped leaf
    values in source order; the caller deduplicates.
    """
    text = _BLOCK_COMMENT_RE.sub("", text)
    symbols: "dict[str, str]" = {}
    order: "list[tuple[str, str]]" = []  # (name, value) in source order
    referenced: "set[str]" = set()       # names used as a base on some RHS
    for m in _CONST_STRING_DECL_RE.finditer(text):
        line_start = text.rfind("\n", 0, m.start()) + 1
        if "//" in text[line_start:m.start()]:  # commented-out declaration
            continue
        name = m.group(1)
        value = _resolve_const_rhs(m.group(2).strip(), symbols, referenced)
        if value is None:
            continue
        symbols[name] = value
        order.append((name, value))
    return [
        value for name, value in order
        if name not in referenced and _PERMISSION_SHAPE_RE.fullmatch(value)
    ]

# Worker: match a class whose base-list contains the worker marker — avoids
# false positives from markers that appear only in comments or using directives.
# Group 1 = class name, group 2 = the full base-list text (up to the opening {).
_WORKER_CLASS_RE = re.compile(
    r'\bclass\s+([A-Z][A-Za-z0-9_]+)\b[^:{]*:\s*([^{]+?)\s*(?:\{|$)',
    re.MULTILINE,
)

# gRPC server override: three required modifiers in ANY order before the return
# type, plus a Task<…> return at arbitrary generic nesting depth.
#
# Return-type matching mirrors the AST semantics exactly: the tree-sitter path
# checks that the return-type node text starts with "Task<" — depth-unlimited.
# We mirror that here with `Task<[^;{(]+>`: after "Task<" consume any chars that
# are not a statement terminator, block opener, or parameter-list opener, then
# require a closing ">" immediately before whitespace + the method name.
# `[^;{(]+` is a simple negated-class with no internal alternation or nesting,
# so it is O(n) for the return-type portion.  This correctly handles:
#   Task<Foo>                          — simple generic
#   Task<List<Foo>>                    — one level of nesting
#   Task<Dictionary<string, List<X>>> — two levels of nesting
#   Task<A<B<C>>>                      — arbitrary depth
# and does NOT match Task (non-generic), ValueTask<…>, or any non-Task type.
#
# Backtracking bound: the modifier-prefix group uses `{2,6}` rather than `{2,}`
# (unbounded).  C# allows at most ~6 modifiers on a method declaration; the
# unbounded version causes O(n²) catastrophic backtracking on a long run of
# modifier-like tokens not followed by `Task<…>(` (measured: >1 s on 6 000
# tokens).  Capping at 6 keeps worst-case linear: the engine gives up after
# consuming at most 6 tokens from any start position, then advances one char.
#
# Known limitation (AST↔regex parity): a generic method (method-level type
# parameter, e.g. `Task<Foo> Bar<T>(...)`) is detected by the AST path
# (which checks only the return-type node) but missed by this regex (which
# requires `(\w+)\s*\(` — no `<T>` between the name and `(`).  In practice,
# proto-generated gRPC base-class overrides are never generic at the method
# level, so this gap does not affect real services.  Do not "fix" this without
# also adding a `<[^>]*>` after `(\w+)` in the regex AND verifying no ReDoS
# is introduced — and flag it to engine-architect first.
#
# Group 1 = concatenated modifier tokens (split to check as a set).
# Group 2 = method name.
_GRPC_SERVER_SIG_RE = re.compile(
    r'\b((?:(?:public|private|protected|internal|override|async|virtual|sealed|abstract)\s+){2,6})'
    r'Task<[^;{(]+>\s+(\w+)\s*\(',
)


def scan_dotnet(svc: dict, root: Path, ignore: Iterable[str], tuning: dict) -> ServiceInventory:
    inv = ServiceInventory(id=svc["id"], language="dotnet", path=svc["path"])
    route_prefix = svc.get("route_prefix") or _detect_dotnet_route_prefix(root)
    perm_re = re.compile(tuning.get("permission_key_pattern", PERMISSION_DECL_RE_DEFAULT.pattern))
    worker_markers = tuning.get("worker_markers", ["BackgroundService", "IBackgroundJob"])

    for cs in walk_files(root, ".cs", ignore):
        text = read_text(cs)
        rel = str(cs.relative_to(root))

        if "Controller" in cs.name and ("[ApiController]" in text or "ControllerBase" in text):
            controller_route = ATTR_ROUTE_RE.search(text)
            ctrl_path = ""
            if controller_route:
                ctrl_path = controller_route.group(1) or controller_route.group(2) or ""
            for m in HTTP_VERB_RE.finditer(text):
                verb = m.group(1).upper()
                sub = m.group(2) or ""
                effective_ctrl = ctrl_path
                if effective_ctrl.startswith("/") or (route_prefix and effective_ctrl.startswith(route_prefix.strip("/"))):
                    prefix_part = ""
                else:
                    prefix_part = route_prefix
                full = "/".join(p.strip("/") for p in [prefix_part, effective_ctrl, sub] if p)
                if full and not full.startswith("/"):
                    full = "/" + full
                handler = _nearest_method_name(text, m.end())
                inv.endpoints.append(Endpoint(method=verb, path=full or "/", handler=handler, file=rel))

        # Worker detection: one Worker record per class that declares a worker
        # marker in its base-list (not just anywhere in the file text, so that
        # markers in comments or using directives are ignored).
        cron = re.search(r'"(?:CronSchedule|Cron)"\s*[:,=]\s*"([^"]+)"', text) or re.search(
            r'cron:\s*"([^"]+)"', text, re.IGNORECASE
        )
        for cm in _WORKER_CLASS_RE.finditer(text):
            class_name, base_list = cm.group(1), cm.group(2)
            if any(marker in base_list for marker in worker_markers):
                inv.workers.append(Worker(
                    name=class_name,
                    schedule=cron.group(1) if cron else None,
                    file=rel,
                ))

        if "PermissionDefinitionProvider" in text or "_Permissions" in cs.name or "Permissions.cs" in cs.name:
            inv.permissions.extend(perm_re.findall(text))
            # Composed constants (Base + ".Action") the literal regex can't see.
            inv.permissions.extend(resolve_permission_constants(text))

        # gRPC server: accept modifiers in any order, nested generic return types.
        for grpc in _GRPC_SERVER_SIG_RE.finditer(text):
            mods = set(grpc.group(1).split())
            if {"public", "override", "async"}.issubset(mods):
                inv.rpc_methods.append(
                    RpcMethod(service=cs.stem, method=grpc.group(2), direction="server", file=rel)
                )
        for grpc in re.finditer(r'\.(\w+)Async\s*\(.*new\s+\w+Request\(', text):
            inv.rpc_methods.append(RpcMethod(service=cs.stem, method=grpc.group(1), direction="client", file=rel))

    inv.permissions = sorted(set(inv.permissions))
    return inv


def _detect_dotnet_route_prefix(root: Path) -> str:
    for f in root.rglob("*SettingNames.cs"):
        m = re.search(r'DefaultRoute\s*=\s*"([^"]+)"', read_text(f))
        if m:
            return m.group(1)
    return ""


def _nearest_method_name(text: str, after_pos: int) -> str:
    rest = text[after_pos: after_pos + 400]
    m = re.search(r'(?:public|private|internal|protected)\s+(?:async\s+)?[\w<>?,\s]+?\s+(\w+)\s*\(', rest)
    return m.group(1) if m else "?"


# ── TypeScript / React ─────────────────────────────────────────────────────
TS_ROUTE_RE = re.compile(r'<Route\s+path=[\'"]([^\'"]+)[\'"][^>]*element=\{<(\w+)')
TS_SLICE_RE_DEFAULT = re.compile(r'createSlice\(\{\s*name:\s*[\'"]([^\'"]+)[\'"]')


def scan_typescript_react(svc: dict, root: Path, ignore: Iterable[str], tuning: dict) -> ServiceInventory:
    inv = ServiceInventory(id=svc["id"], language="typescript-react", path=svc["path"])
    slice_re = re.compile(tuning.get("state_pattern", TS_SLICE_RE_DEFAULT.pattern))

    routes_glob = svc.get("routes_glob", "src/App.tsx")
    for candidate in root.glob(routes_glob):
        text = read_text(candidate)
        rel = str(candidate.relative_to(root))
        for m in TS_ROUTE_RE.finditer(text):
            inv.web_routes.append(WebRoute(path=m.group(1), component=m.group(2), file=rel))

    state_glob = svc.get("state_glob", "src/**/*Slice.ts")
    for f in root.glob(state_glob):
        if any(fnmatch.fnmatch(str(f.relative_to(root)), pat) for pat in ignore):
            continue
        text = read_text(f)
        for m in slice_re.finditer(text):
            inv.state_modules.append(m.group(1))

    inv.state_modules = sorted(set(inv.state_modules))
    return inv


# ── Python ─────────────────────────────────────────────────────────────────
PY_FASTAPI_RE = re.compile(r'@\w*\.(get|post|put|delete|patch)\(\s*[\'"]([^\'"]+)[\'"]')
PY_FLASK_RE = re.compile(r'@\w*\.route\(\s*[\'"]([^\'"]+)[\'"].*methods=\[([^\]]*)\]')
PY_DRF_RE = re.compile(r'path\(\s*[\'"]([^\'"]+)[\'"]')
PY_CELERY_RE = re.compile(r'@(?:\w+\.)?(?:task|app\.task)\s*(?:\([^)]*\))?\s*\n\s*def\s+(\w+)')


def scan_python(svc: dict, root: Path, ignore: Iterable[str], tuning: dict) -> ServiceInventory:
    inv = ServiceInventory(id=svc["id"], language="python", path=svc["path"])
    framework = svc.get("framework", "fastapi")

    for py in walk_files(root, ".py", ignore):
        text = read_text(py)
        rel = str(py.relative_to(root))

        if framework in ("fastapi",):
            for m in PY_FASTAPI_RE.finditer(text):
                handler = _python_nearest_def(text, m.end())
                inv.endpoints.append(Endpoint(method=m.group(1).upper(), path=m.group(2), handler=handler, file=rel))
        elif framework == "flask":
            for m in PY_FLASK_RE.finditer(text):
                methods = re.findall(r'[\'"]([A-Z]+)[\'"]', m.group(2)) or ["GET"]
                for verb in methods:
                    handler = _python_nearest_def(text, m.end())
                    inv.endpoints.append(Endpoint(method=verb, path=m.group(1), handler=handler, file=rel))
        elif framework == "django-rest":
            for m in PY_DRF_RE.finditer(text):
                inv.endpoints.append(Endpoint(method="*", path=m.group(1), handler="?", file=rel))

        for m in PY_CELERY_RE.finditer(text):
            inv.workers.append(Worker(name=m.group(1), schedule=None, file=rel))

    return inv


def _python_nearest_def(text: str, after_pos: int) -> str:
    rest = text[after_pos: after_pos + 400]
    m = re.search(r'def\s+(\w+)\s*\(', rest)
    return m.group(1) if m else "?"


# ── Go ─────────────────────────────────────────────────────────────────────
GO_HANDLE_RE = re.compile(
    r'(?:r|router|mux|m)\.(Get|Post|Put|Delete|Patch|HandleFunc)\(\s*"([^"]+)"\s*,\s*(\w+)'
)


def scan_go(svc: dict, root: Path, ignore: Iterable[str], tuning: dict) -> ServiceInventory:
    inv = ServiceInventory(id=svc["id"], language="go", path=svc["path"])
    globs = svc.get("router_globs", ["**/*.go"])
    for g in globs:
        for gofile in root.glob(g):
            if any(fnmatch.fnmatch(str(gofile.relative_to(root)), pat) for pat in ignore):
                continue
            text = read_text(gofile)
            rel = str(gofile.relative_to(root))
            for m in GO_HANDLE_RE.finditer(text):
                verb = m.group(1).upper()
                if verb == "HANDLEFUNC":
                    verb = "*"
                inv.endpoints.append(Endpoint(method=verb, path=m.group(2), handler=m.group(3), file=rel))
    return inv


# ── Angular ──────────────────────────────────────────────────────────────
NG_LAZY_CONST_RE = re.compile(
    r'const\s+(\w+)\s*=\s*\(\)\s*=>\s*import\(\s*[\'"]([^\'"]+)[\'"]\s*\)'
    r'\s*\.then\(\s*\(?\s*\w+\s*\)?\s*=>\s*\w+\.(\w+)'
)
NG_PATH_RE = re.compile(r'\bpath:\s*[\'"]([^\'"]*)[\'"]')
NG_COMPONENT_RE = re.compile(r'\bcomponent:\s*(\w+)')
NG_LOADCHILDREN_RE = re.compile(r'\bloadChildren:\s*([\w()=>.\'"/ ]+)')
NG_REDIRECT_RE = re.compile(r'\bredirectTo:\s*[\'"]([^\'"]*)[\'"]')
NG_APPCODE_RE = re.compile(r'\bappCode:\s*[\'"]?([A-Za-z0-9_.]+)')
NG_ACTIONCODE_RE = re.compile(r'\bactionCode:\s*[\'"]?([A-Za-z0-9_.]+)')
NG_GUARD_RE = re.compile(r'export\s+class\s+(\w+Guard)\s+implements\s+(?:CanActivate|CanLoad)')
NG_INJECTABLE_RE = re.compile(r'@Injectable\(')
NG_ASSIGN_RE = re.compile(
    r'(?:(?:private|public|readonly|protected|export|const|let|var|static)\s+)*'
    r'(\w+)\s*=\s*(`[^`]*`|\'[^\']*\'|"[^"]*")'
)
NG_CALL_RE = re.compile(
    r'(?:baseApiService|this\.http)\.'
    r'(get|post|put|patch|delete|getBlob|callPriorityApi(?:Get|Post|Put|Patch|Delete))'
    r'\s*(?:<[^>(]*>)?\s*\(\s*(`[^`]*`|\'[^\']*\'|"[^"]*"|\w+)'
)


def _strip_ts_comments(text: str) -> str:
    text = re.sub(r'/\*.*?\*/', '', text, flags=re.DOTALL)
    text = re.sub(r'(?<!:)//[^\n]*', '', text)
    return text


def _ng_resolve(token: str, consts: dict) -> str:
    if token in consts:
        token = consts[token]
    s = token.strip('`\'"')

    def repl(m: re.Match) -> str:
        name = m.group(1)
        if name in consts:
            return consts[name].strip('`\'"')
        return ":param"

    s = re.sub(r'\$\{\s*(?:this\.)?(\w+)\s*\}', repl, s)
    return s


def _match_brace(text: str, open_idx: int, limit: int | None = None) -> int:
    """Chỉ số của `}` khớp với `{` tại open_idx; trả len(text) nếu không khớp.
    Có `limit` thì chỉ quét tối đa `limit` ký tự kể từ open_idx."""
    stop = len(text) if limit is None else min(len(text), open_idx + limit)
    depth = 0
    for j in range(open_idx, stop):
        if text[j] == "{":
            depth += 1
        elif text[j] == "}":
            depth -= 1
            if depth == 0:
                return j
    return len(text)


def _ng_collect_perm_consts(root: Path, ignore: Iterable[str]) -> dict:
    table: dict[str, str] = {}
    decl_re = re.compile(r'export\s+const\s+(\w+)\s*=\s*\{')
    leaf_re = re.compile(r'(\w+)\s*:\s*[\'"]([^\'"]+)[\'"]')
    nested_re = re.compile(r'(\w+)\s*:\s*\{')
    for ts in walk_files(root, ".ts", ignore):
        text = read_text(ts)
        if "export const" not in text:
            continue
        for dm in decl_re.finditer(text):
            name = dm.group(1)
            i = dm.end() - 1
            end = _match_brace(text, i, 8000)
            body = text[i + 1:end]
            for lm in leaf_re.finditer(body):
                table[f"{name}.{lm.group(1)}"] = lm.group(2)
            for nm in nested_re.finditer(body):
                sub = nm.group(1)
                k = nm.end() - 1
                e2 = _match_brace(body, k)
                for lm in leaf_re.finditer(body[k + 1:e2]):
                    table[f"{name}.{sub}.{lm.group(1)}"] = lm.group(2)
    return table


def _ng_resolve_code(token: str, perm_consts: dict) -> str:
    token = token.strip()
    if token in perm_consts:
        return perm_consts[token]
    if "." in token and token[:1].islower():
        return token.rsplit(".", 1)[-1]
    return token


def scan_angular(svc: dict, root: Path, ignore: Iterable[str], tuning: dict) -> ServiceInventory:
    inv = ServiceInventory(id=svc["id"], language="angular", path=svc["path"])
    routing_glob = svc.get("routing_glob", "**/*-routing.module.ts")
    service_glob = svc.get("service_glob", "**/*.service.ts")
    perms: set[str] = set()
    guard_count = 0
    injectable_count = 0
    unresolved = 0
    perm_consts = _ng_collect_perm_consts(root, ignore)

    for rf in root.glob(routing_glob):
        rel = str(rf.relative_to(root))
        if any(fnmatch.fnmatch(rel, pat) or fnmatch.fnmatch(str(rf), pat) for pat in ignore):
            continue
        text = _strip_ts_comments(read_text(rf))
        lazy = {m.group(1): (m.group(2), m.group(3)) for m in NG_LAZY_CONST_RE.finditer(text)}
        guard_count += len(NG_GUARD_RE.findall(text))

        for m in NG_PATH_RE.finditer(text):
            p = m.group(1)
            window = text[m.end(): m.end() + 240]
            comp = NG_COMPONENT_RE.search(window)
            lazy_m = NG_LOADCHILDREN_RE.search(window)
            redirect = NG_REDIRECT_RE.search(window)
            target = ""
            if comp:
                target = comp.group(1)
            elif lazy_m:
                ref = lazy_m.group(1).strip().strip(",")
                if ref in lazy:
                    target = f"lazy:{lazy[ref][1]}"
                else:
                    target = "lazy"
            elif redirect:
                target = f"redirect:{redirect.group(1) or '/'}"
            inv.web_routes.append(WebRoute(path=p or "/", component=target or "?", file=rel))
            app = NG_APPCODE_RE.search(window)
            act = NG_ACTIONCODE_RE.search(window)
            if app:
                app_code = _ng_resolve_code(app.group(1), perm_consts)
                if act:
                    perms.add(f"{app_code}.{_ng_resolve_code(act.group(1), perm_consts)}")
                else:
                    perms.add(app_code)

    for sf in root.glob(service_glob):
        rel = str(sf.relative_to(root))
        if any(fnmatch.fnmatch(rel, pat) or fnmatch.fnmatch(str(sf), pat) for pat in ignore):
            continue
        text = read_text(sf)
        injectable_count += len(NG_INJECTABLE_RE.findall(text))
        consts = {name: val for name, val in NG_ASSIGN_RE.findall(text)}
        for m in NG_CALL_RE.finditer(text):
            verb = m.group(1)
            verb = re.sub(r'^callPriorityApi', '', verb).upper() or "GET"
            path = _ng_resolve(m.group(2), consts)
            if "api/" not in path.lower() or "${" in path:
                unresolved += 1
                continue
            handler = _ts_nearest_method(text, m.start())
            inv.endpoints.append(Endpoint(method=verb, path=path, handler=handler, file=rel))

    clean = {p for p in perms
             if not re.search(r'(?:^|\.)[Pp]ermissions?(?:\.|$)|PERMISSIONS', p)}
    leaked = len(perms) - len(clean)
    inv.permissions = sorted(clean)
    if leaked:
        inv.notes.append(f"{leaked} route permission ref(s) unresolved (nested/cross-file const)")
    if injectable_count:
        inv.notes.append(f"{injectable_count} @Injectable service class(es)")
    if guard_count:
        inv.notes.append(f"{guard_count} CanActivate/CanLoad guard(s)")
    if unresolved:
        inv.notes.append(f"{unresolved} HTTP call(s) with unresolvable endpoint (dynamic)")
    return inv


def _ts_nearest_method(text: str, before_pos: int) -> str:
    head = text[max(0, before_pos - 600): before_pos]
    matches = list(re.finditer(r'(\w+)\s*\([^)]*\)\s*[:{]', head))
    return matches[-1].group(1) if matches else "?"


# ── Flutter / Dart ─────────────────────────────────────────────────────────
FL_ROUTE_CONST_RE = re.compile(r'static\s+const\s+String\s+(\w+)\s*=\s*"([^"]*)"')
FL_CASE_RE = re.compile(r'\bcase\s+(\w+)\s*:')
FL_BUILDER_RE = re.compile(r'builder:\s*\(\s*_\s*\)\s*=>\s*(?:const\s+)?(\w+)\(')
FL_STATE_RE = re.compile(r'class\s+(\w+)(?:<[^>]*>)?\s+extends\s+(?:Base)?(Bloc|Cubit)\b')
FL_CONST_STR_RE = re.compile(r'static\s+const\s+(?:String\s+)?(\w+)\s*=\s*[\'"]([^\'"]*)[\'"]')


def _fl_resolve(value: str, consts: dict) -> str:
    def repl(m: re.Match) -> str:
        name = m.group(1) or m.group(2)
        return consts.get(name, ":param")

    prev = None
    while prev != value:
        prev = value
        value = re.sub(r'\$\{(\w+)\}|\$(\w+)', repl, value)
    return value


def scan_flutter(svc: dict, root: Path, ignore: Iterable[str], tuning: dict) -> ServiceInventory:
    inv = ServiceInventory(id=svc["id"], language="flutter", path=svc["path"])
    route_file = svc.get("route_file", "lib/route/page_routes.dart")
    state_seen: set[str] = set()
    func_endpoints = 0

    rf = root / route_file
    if rf.exists():
        rel = str(rf.relative_to(root))
        text = read_text(rf)
        names = {m.group(1): m.group(2) for m in FL_ROUTE_CONST_RE.finditer(text)}
        for m in FL_CASE_RE.finditer(text):
            const = m.group(1)
            if const not in names:
                continue
            b = FL_BUILDER_RE.search(text, m.end(), m.end() + 400)
            widget = b.group(1) if b else "?"
            inv.web_routes.append(WebRoute(path=names[const], component=widget, file=rel))

    for dart in walk_files(root, ".dart", ignore):
        text = read_text(dart)
        rel = str(dart.relative_to(root))

        for m in FL_STATE_RE.finditer(text):
            name = m.group(1)
            if name not in state_seen:
                state_seen.add(name)
                inv.state_modules.append(name)

        low = dart.name.lower()
        is_url_file = ("url" in low or "/repos/" in rel.replace("\\", "/")
                       or rel.replace("\\", "/").endswith("core/src/url.dart"))
        if is_url_file:
            consts = {m.group(1): m.group(2) for m in FL_CONST_STR_RE.finditer(text)}
            for name, raw in consts.items():
                resolved = _fl_resolve(raw, consts)
                if resolved.startswith("/") or "api/" in resolved.lower():
                    inv.endpoints.append(
                        Endpoint(method="*", path=resolved, handler=name, file=rel)
                    )
            func_endpoints += len(re.findall(r'static\s+String\s+\w+\([^)]*\)\s*=>', text))

    inv.state_modules = sorted(set(inv.state_modules))
    if func_endpoints:
        inv.notes.append(f"{func_endpoints} parameterized endpoint builder(s) (method, not parsed)")
    return inv


# ── Next.js (App Router) ─────────────────────────────────────────────────────
# App Router is file-system routing: the URL is the DIRECTORY a file lives in
# (relative to the api/pages root), not a path literal written in the code. So
# unlike every other detector above (which all match a path *string* in the
# source), this one derives the path from the folder structure instead.
#
# Route Handlers (api/**/route.ts): one Endpoint per HTTP-verb function the
# file exports — `export async function GET(...)`, `POST`, `PUT`, `PATCH`,
# `DELETE`, `HEAD`, `OPTIONS`.
#
# Known limitation: the arrow-function form (`export const GET = async () =>
# {...}`) is not matched — real-world App Router codebases overwhelmingly use
# the `function` form (it's what `create-next-app` scaffolds), so this is not
# expected to cause silent misses in practice. Add an alternation for it here
# if a codebase turns up using that style.
NEXT_ROUTE_HANDLER_RE = re.compile(
    r'^export\s+async\s+function\s+(GET|POST|PUT|DELETE|PATCH|HEAD|OPTIONS)\s*\(',
    re.MULTILINE,
)

# A folder segment is either a route group `(name)` (layout-only, contributes
# NOTHING to the URL — dropped), a catch-all `[...slug]` / optional catch-all
# `[[...slug]]` (-> `:slug*`), a plain dynamic segment `[id]` (-> `:id`), or a
# literal segment (kept as-is).
_NEXT_ROUTE_GROUP_RE = re.compile(r'^\(.+\)$')
_NEXT_DYNAMIC_SEG_RE = re.compile(r'^\[(\.\.\.)?(\w+)\]$|^\[\[(\.\.\.)?(\w+)\]\]$')


def _next_path_from_dir(rel_dir: str) -> str:
    """POSIX-separated folder path (no leading/trailing slash) -> URL path.

    "users/[id]" -> "/users/:id"; "(admin)/users" -> "/users" (route groups
    are layout-only); "" (file sits at the root) -> "/".
    """
    segments = []
    for seg in rel_dir.split("/"):
        if not seg or _NEXT_ROUTE_GROUP_RE.match(seg):
            continue
        m = _NEXT_DYNAMIC_SEG_RE.match(seg)
        if m:
            name = m.group(2) or m.group(4)
            catch_all = m.group(1) or m.group(3)
            segments.append(f":{name}*" if catch_all else f":{name}")
        else:
            segments.append(seg)
    return "/" + "/".join(segments) if segments else "/"


def _next_rel_dir(file_path: Path, sub_root: Path) -> str:
    rel_dir = str(file_path.parent.relative_to(sub_root)).replace("\\", "/")
    return "" if rel_dir == "." else rel_dir


def scan_nextjs_app_router(svc: dict, root: Path, ignore: Iterable[str], tuning: dict) -> ServiceInventory:
    inv = ServiceInventory(id=svc["id"], language="nextjs-app-router", path=svc["path"])

    api_dir = root / svc.get("api_dir", "src/app/api")
    if api_dir.exists():
        for rf in api_dir.rglob("route.ts"):
            rel = str(rf.relative_to(root))
            if any(fnmatch.fnmatch(rel, pat) for pat in ignore):
                continue
            path = _next_path_from_dir(_next_rel_dir(rf, api_dir))
            text = read_text(rf)
            for m in NEXT_ROUTE_HANDLER_RE.finditer(text):
                verb = m.group(1)
                inv.endpoints.append(Endpoint(method=verb, path=path, handler=verb, file=rel))

    pages_dir = root / svc.get("pages_dir", "src/app")
    if pages_dir.exists():
        for pf in pages_dir.rglob("page.tsx"):
            if api_dir.exists() and api_dir in pf.parents:
                continue
            rel = str(pf.relative_to(root))
            if any(fnmatch.fnmatch(rel, pat) for pat in ignore):
                continue
            path = _next_path_from_dir(_next_rel_dir(pf, pages_dir))
            inv.web_routes.append(WebRoute(path=path, component="page", file=rel))

    return inv
