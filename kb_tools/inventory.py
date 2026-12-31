"""Inventory data model — the JSON output contract of the scanner.

This shape is consumed by ``diff-manifest.py`` and ``kb-benchmark.py``. It MUST
be preserved byte-for-byte at the key level:

  service entry keys:
    id, language, path, source_commit,
    endpoints[], rpc_methods[], workers[], permissions[],
    web_routes[], state_modules[], notes[]

  endpoint:   {method, path, handler, file, permission?}
  rpc_method: {service, method, direction, file}
  worker:     {name, schedule, file}
  web_route:  {path, component, file}

These dataclasses are copied verbatim from the original ``scan-code.py`` so the
``asdict`` serialization is identical.
"""

from __future__ import annotations

from dataclasses import asdict, dataclass, field


@dataclass
class Endpoint:
    method: str
    path: str
    handler: str
    file: str
    permission: str | None = None


@dataclass
class RpcMethod:
    service: str
    method: str
    direction: str  # server | client
    file: str


@dataclass
class Worker:
    name: str
    schedule: str | None
    file: str


@dataclass
class WebRoute:
    path: str
    component: str
    file: str


@dataclass
class ServiceInventory:
    id: str
    language: str
    path: str
    source_commit: str = "unknown"
    endpoints: list[Endpoint] = field(default_factory=list)
    rpc_methods: list[RpcMethod] = field(default_factory=list)
    workers: list[Worker] = field(default_factory=list)
    permissions: list[str] = field(default_factory=list)
    web_routes: list[WebRoute] = field(default_factory=list)
    state_modules: list[str] = field(default_factory=list)
    notes: list[str] = field(default_factory=list)
    # Filled only by scan-config ``extract:`` / ``ref``; omitted from JSON when empty.
    tables: list[dict] = field(default_factory=list)
    topics: list[dict] = field(default_factory=list)
    ref: str = ""


def inv_to_dict(inv: ServiceInventory) -> dict:
    """Serialize a :class:`ServiceInventory` to the canonical JSON dict shape."""
    out = {
        "id": inv.id,
        "language": inv.language,
        "path": inv.path,
        "source_commit": inv.source_commit,
        "endpoints": [asdict(e) for e in inv.endpoints],
        "rpc_methods": [asdict(r) for r in inv.rpc_methods],
        "workers": [asdict(w) for w in inv.workers],
        "permissions": inv.permissions,
        "web_routes": [asdict(r) for r in inv.web_routes],
        "state_modules": inv.state_modules,
        "notes": inv.notes,
    }
    for key in ("tables", "topics", "ref"):
        if getattr(inv, key):
            out[key] = getattr(inv, key)
    return out
