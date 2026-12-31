"""``kb-graph`` — build and query the file-based KB graph (no SQL, no daemon).

Subcommands:

    kb-graph build                 (re)build _meta/graph/ from manifest + scan JSON
    kb-graph stats                 node/edge counts by type
    kb-graph search --label ...    find nodes by label/name/file/service
    kb-graph neighbors <ref>       1-hop edges of a node (--direction, --edge)
    kb-graph trace <ref> [--to X]  BFS over topology (ownership/traceability/gRPC)
    kb-graph impact --files a,b    nodes touching changed files + 1-hop blast radius
    kb-graph orphans               traceability gaps (feature/req/endpoint/service)

Output is compact text by default (path:line style, minimal tokens); pass
``--json`` on any query command for machine consumption. Query commands print a
freshness warning to stderr when the manifest changed since the graph was built.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path
from typing import Optional

import typer

from ..fsutil import use_utf8_stdio
from . import build as builder
from .model import Node
from .query import Graph

app = typer.Typer(add_completion=False, help="Build & query the file-based KB graph.")


def _load_or_die() -> Graph:
    try:
        g = Graph.load()
    except FileNotFoundError as exc:
        typer.secho(str(exc), fg=typer.colors.RED, err=True)
        raise typer.Exit(2) from exc
    warn = g.staleness()
    if warn:
        typer.secho(f"⚠ {warn}", fg=typer.colors.YELLOW, err=True)
    return g


def _split_csv(value: Optional[str]) -> Optional[set[str]]:
    if not value:
        return None
    return {v.strip() for v in value.split(",") if v.strip()}


@app.command()
def build(
    scan: Optional[Path] = typer.Option(
        None, "--scan", help="Path to scanner inventory JSON (kb-scan --json -o). "
        "If omitted, tries _meta/snapshots/latest.json (what the scan pipeline "
        "writes) then builds from the manifest alone."
    ),
) -> None:
    """(Re)build the graph files under _meta/graph/."""
    meta = builder.build_and_write(scan_path=scan)
    typer.echo(
        f"Built graph: {meta['node_count']} nodes, {meta['edge_count']} edges "
        f"(kb_commit {str(meta.get('kb_commit', 'unknown'))[:12]}, "
        f"scan_source={meta.get('scan_source') or 'none'})."
    )
    typer.echo(f"  node types: {meta['node_types']}")
    typer.echo(f"  edge types: {meta['edge_types']}")


@app.command()
def stats(json_out: bool = typer.Option(False, "--json")) -> None:
    """Node/edge counts by type."""
    g = _load_or_die()
    if json_out:
        typer.echo(json.dumps(g.meta, ensure_ascii=False, indent=2, default=str))
        return
    typer.echo(f"nodes={g.meta.get('node_count')} edges={g.meta.get('edge_count')}")
    typer.echo(f"node types: {g.meta.get('node_types')}")
    typer.echo(f"edge types: {g.meta.get('edge_types')}")
    typer.echo(f"built_at={g.meta.get('built_at')} scan_source={g.meta.get('scan_source')}")


@app.command()
def search(
    label: Optional[str] = typer.Option(None, "--label", help="Node type filter."),
    name: Optional[str] = typer.Option(None, "--name", help="Substring of name/id."),
    file: Optional[str] = typer.Option(None, "--file", help="Substring of node file."),
    service: Optional[str] = typer.Option(None, "--service", help="Owning service id."),
    json_out: bool = typer.Option(False, "--json"),
) -> None:
    """Find nodes by label/name/file/service."""
    g = _load_or_die()
    found = g.search(label=label, name=name, file=file, service=service)
    if json_out:
        typer.echo(json.dumps([n.to_dict() for n in found], ensure_ascii=False, indent=2))
        return
    if not found:
        typer.echo("(no matches)")
        return
    for n in found:
        loc = f"  [{n.file}]" if n.file else ""
        typer.echo(f"{n.id}  ({n.type}){loc}")


@app.command()
def neighbors(
    ref: str = typer.Argument(..., help="Node id or name."),
    direction: str = typer.Option("both", "--direction", help="out | in | both."),
    edge: Optional[str] = typer.Option(None, "--edge", help="Comma-separated edge types."),
    json_out: bool = typer.Option(False, "--json"),
) -> None:
    """List the 1-hop edges of a node."""
    g = _load_or_die()
    node = _resolve_one(g, ref)
    if node is None:
        return
    nbs = g.neighbors(node.id, direction=direction, edge_types=_split_csv(edge))
    if json_out:
        typer.echo(
            json.dumps(
                [
                    {"direction": nb.direction, "edge": nb.edge.to_dict(), "node": nb.node.to_dict()}
                    for nb in nbs
                ],
                ensure_ascii=False,
                indent=2,
            )
        )
        return
    typer.echo(f"{node.id}:")
    for nb in nbs:
        arrow = "──►" if nb.direction == "out" else "◄──"
        conf = "" if nb.edge.confidence == "certain" else f" ~{nb.edge.confidence}"
        typer.echo(f"  {arrow} {nb.edge.type}{conf}  {nb.node.id}")
    if not nbs:
        typer.echo("  (no neighbors)")


@app.command()
def trace(
    ref: str = typer.Argument(..., help="Start node id or name."),
    to: Optional[str] = typer.Option(None, "--to", help="Target node id or name."),
    depth: int = typer.Option(4, "--depth", help="Max hops."),
    direction: str = typer.Option("out", "--direction", help="out | in | both."),
    edge: Optional[str] = typer.Option(None, "--edge", help="Comma-separated edge types."),
    json_out: bool = typer.Option(False, "--json"),
) -> None:
    """BFS over the architecture topology (not function-level calls)."""
    g = _load_or_die()
    src = _resolve_one(g, ref)
    if src is None:
        return
    dst_id = None
    if to:
        dst = _resolve_one(g, to)
        if dst is None:
            return
        dst_id = dst.id
    paths = g.trace(
        src.id, dst_id=dst_id, depth=depth, direction=direction, edge_types=_split_csv(edge)
    )
    if json_out:
        typer.echo(json.dumps(paths, ensure_ascii=False, indent=2))
        return
    if not paths:
        typer.echo("(no paths)")
        return
    for p in paths:
        typer.echo(" → ".join(p))


@app.command()
def impact(
    files: str = typer.Option(..., "--files", help="Comma-separated changed file paths."),
    json_out: bool = typer.Option(False, "--json"),
) -> None:
    """Nodes touching changed files + their 1-hop blast radius."""
    g = _load_or_die()
    res = g.impact([f for f in files.split(",")])
    if json_out:
        typer.echo(
            json.dumps(
                {k: [n.to_dict() for n in v] for k, v in res.items()},
                ensure_ascii=False,
                indent=2,
            )
        )
        return
    typer.echo(f"matched ({len(res['matched'])}):")
    for n in res["matched"]:
        typer.echo(f"  {n.id}  [{n.file}]")
    typer.echo(f"1-hop blast radius ({len(res['neighbors'])}):")
    for n in res["neighbors"]:
        typer.echo(f"  {n.id}")


@app.command()
def orphans(json_out: bool = typer.Option(False, "--json")) -> None:
    """Traceability gaps (features/requirements/endpoints/services)."""
    g = _load_or_die()
    res = g.orphans()
    if json_out:
        typer.echo(
            json.dumps(
                {k: [n.id for n in v] for k, v in res.items()}, ensure_ascii=False, indent=2
            )
        )
        return
    total = 0
    for cat, nodes in res.items():
        typer.echo(f"{cat} ({len(nodes)}):")
        for n in nodes:
            typer.echo(f"  {n.id}")
        total += len(nodes)
    if total == 0:
        typer.echo("(no orphans — traceability clean)")


def _resolve_one(g: Graph, ref: str) -> Optional[Node]:
    matches = g.resolve(ref)
    if not matches:
        typer.secho(f"no node matches {ref!r}", fg=typer.colors.RED, err=True)
        return None
    if len(matches) > 1:
        typer.secho(f"ambiguous ref {ref!r}: {[n.id for n in matches]}", fg=typer.colors.YELLOW, err=True)
    return matches[0]


def main() -> None:
    """Console-script entrypoint (see pyproject [project.scripts])."""
    use_utf8_stdio()
    app()


if __name__ == "__main__":  # pragma: no cover
    main()
