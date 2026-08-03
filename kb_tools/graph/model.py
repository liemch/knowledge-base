"""Graph data model — the JSONL node/edge contract.

Two record shapes, one per line in ``nodes.jsonl`` / ``edges.jsonl``:

  node:  {id, type, name, service?, file?, attrs{}}
  edge:  {src, dst, type, confidence, evidence?}

``id`` is ``"<type>:<identifier>"`` and is the primary key: building the graph
twice from the same sources yields the same ids, so nodes de-duplicate and the
JSONL is deterministic (the builder sorts before writing).

Node/edge *types* are open strings but the canonical vocabulary is enumerated
here so the builder, the query layer, and the tests share one source of truth.
"""

from __future__ import annotations

from dataclasses import dataclass, field

# ── Canonical node labels (open vocabulary; these are the ones the builder emits) ──
NODE_SERVICE = "service"
NODE_FEATURE = "feature"
NODE_BOUNDED_CONTEXT = "bounded_context"
NODE_REQUIREMENT = "requirement"
NODE_ENDPOINT = "endpoint"
NODE_RPC = "rpc"
NODE_WORKER = "worker"
NODE_WEBROUTE = "webroute"
NODE_PERMISSION = "permission"
NODE_ADR = "adr"
NODE_RUNBOOK = "runbook"
NODE_EVENT = "event"

NODE_TYPES = frozenset(
    {
        NODE_SERVICE,
        NODE_FEATURE,
        NODE_BOUNDED_CONTEXT,
        NODE_REQUIREMENT,
        NODE_ENDPOINT,
        NODE_RPC,
        NODE_WORKER,
        NODE_WEBROUTE,
        NODE_PERMISSION,
        NODE_ADR,
        NODE_RUNBOOK,
        NODE_EVENT,
    }
)

# ── Canonical edge types (direction is src -> dst; read as "src <TYPE> dst") ──
EDGE_OWNED_BY = "OWNED_BY"          # feature/bounded_context -> service
EDGE_IN_CONTEXT = "IN_CONTEXT"      # feature -> bounded_context
EDGE_IMPLEMENTS = "IMPLEMENTS"      # feature -> requirement
EDGE_EXPOSES = "EXPOSES"            # feature -> endpoint (declared surface)
EDGE_DEFINES = "DEFINES"            # service -> endpoint/rpc (found in code)
EDGE_RUNS = "RUNS"                  # service -> worker
EDGE_SERVES = "SERVES"              # service -> webroute
EDGE_REQUIRES_PERM = "REQUIRES_PERM"  # feature -> permission
EDGE_SECURED_BY = "SECURED_BY"      # endpoint -> permission
EDGE_CROSS_SERVICE_DEP = "CROSS_SERVICE_DEP"  # feature -> service
EDGE_EXPOSES_GRPC = "EXPOSES_GRPC"  # service -> rpc (server side)
EDGE_GRPC_CLIENT_OF = "GRPC_CLIENT_OF"  # service -> rpc (client side)
EDGE_CALLS = "CALLS"                # service -> service (resolved cross-service, heuristic)
EDGE_AFFECTS = "AFFECTS"            # adr -> service/feature
EDGE_FOR = "FOR"                    # runbook -> service

EDGE_TYPES = frozenset(
    {
        EDGE_OWNED_BY,
        EDGE_IN_CONTEXT,
        EDGE_IMPLEMENTS,
        EDGE_EXPOSES,
        EDGE_DEFINES,
        EDGE_RUNS,
        EDGE_SERVES,
        EDGE_REQUIRES_PERM,
        EDGE_SECURED_BY,
        EDGE_CROSS_SERVICE_DEP,
        EDGE_EXPOSES_GRPC,
        EDGE_GRPC_CLIENT_OF,
        EDGE_CALLS,
        EDGE_AFFECTS,
        EDGE_FOR,
    }
)

# Confidence levels for edges. ``heuristic`` marks edges inferred by name-matching
# (e.g. cross-service gRPC CALLS resolved by matching a client method name to a
# server method) rather than declared verbatim in the manifest.
CONF_CERTAIN = "certain"
CONF_HEURISTIC = "heuristic"


@dataclass
class Node:
    id: str
    type: str
    name: str
    service: str | None = None
    file: str | None = None
    attrs: dict[str, str] = field(default_factory=dict)

    def to_dict(self) -> dict:
        d: dict = {"id": self.id, "type": self.type, "name": self.name}
        if self.service is not None:
            d["service"] = self.service
        if self.file is not None:
            d["file"] = self.file
        if self.attrs:
            d["attrs"] = self.attrs
        return d

    @staticmethod
    def from_dict(d: dict) -> "Node":
        return Node(
            id=d["id"],
            type=d["type"],
            name=d.get("name", d["id"]),
            service=d.get("service"),
            file=d.get("file"),
            attrs=dict(d.get("attrs", {})),
        )


@dataclass
class Edge:
    src: str
    dst: str
    type: str
    confidence: str = CONF_CERTAIN
    evidence: str | None = None

    #: de-dup / sort key. Two edges are "the same" iff src+dst+type match.
    def key(self) -> tuple[str, str, str]:
        return (self.src, self.type, self.dst)

    def to_dict(self) -> dict:
        d: dict = {"src": self.src, "dst": self.dst, "type": self.type}
        if self.confidence != CONF_CERTAIN:
            d["confidence"] = self.confidence
        if self.evidence is not None:
            d["evidence"] = self.evidence
        return d

    @staticmethod
    def from_dict(d: dict) -> "Edge":
        return Edge(
            src=d["src"],
            dst=d["dst"],
            type=d["type"],
            confidence=d.get("confidence", CONF_CERTAIN),
            evidence=d.get("evidence"),
        )


def node_id(node_type: str, identifier: str) -> str:
    """Build a stable node id: ``"<type>:<identifier>"``."""
    return f"{node_type}:{identifier}"


def normalize_endpoint(raw: str) -> str:
    """Normalize an endpoint string to ``"METHOD /path"``.

    Manifest features list endpoints as ``"POST /tickets/{id}/comments"``; the
    scanner emits ``method`` + ``path`` separately. Both are folded to the same
    canonical form (upper-case method, single space) so a feature's declared
    endpoint and the scanned endpoint collapse onto one node.
    """
    parts = raw.strip().split(None, 1)
    if len(parts) == 2:
        return f"{parts[0].upper()} {parts[1]}"
    return raw.strip()
