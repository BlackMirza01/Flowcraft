from __future__ import annotations

from graphlib import CycleError, TopologicalSorter
from typing import Any


class GraphValidationError(ValueError):
    pass


def _node_id(node: dict[str, Any]) -> str:
    nid = node.get("id")
    if not nid:
        raise GraphValidationError("Every node needs an id")
    return str(nid)


def build_adjacency(
    nodes: list[dict[str, Any]], edges: list[dict[str, Any]]
) -> tuple[dict[str, dict[str, Any]], dict[str, list[tuple[str, str | None]]]]:
    """Return node map and adjacency: src -> [(dst, sourceHandle)]."""
    node_map = {_node_id(n): n for n in nodes}
    if len(node_map) != len(nodes):
        raise GraphValidationError("Duplicate node ids")

    adj: dict[str, list[tuple[str, str | None]]] = {nid: [] for nid in node_map}
    for edge in edges:
        src = str(edge.get("source") or edge.get("from") or "")
        dst = str(edge.get("target") or edge.get("to") or "")
        if not src or not dst:
            raise GraphValidationError(f"Bad edge: {edge}")
        if src not in node_map or dst not in node_map:
            raise GraphValidationError(f"Edge references unknown node: {src} -> {dst}")
        handle = edge.get("sourceHandle") or edge.get("handle")
        adj[src].append((dst, str(handle) if handle is not None else None))
    return node_map, adj


def topological_order(nodes: list[dict[str, Any]], edges: list[dict[str, Any]]) -> list[str]:
    node_map, adj = build_adjacency(nodes, edges)
    sorter: TopologicalSorter[str] = TopologicalSorter()
    for nid in node_map:
        sorter.add(nid)
    for src, targets in adj.items():
        for dst, _ in targets:
            # In TopologicalSorter, add(node, *predecessors)
            sorter.add(dst, src)
    try:
        return list(sorter.static_order())
    except CycleError as exc:
        raise GraphValidationError("Workflow graph has a cycle") from exc


def validate_graph(nodes: list[dict[str, Any]], edges: list[dict[str, Any]]) -> list[str]:
    """Validate and return topo order. Raises GraphValidationError on cycles."""
    if not nodes:
        return []
    return topological_order(nodes, edges)


def reachable_via_handles(
    adj: dict[str, list[tuple[str, str | None]]],
    start: str,
    allowed_handle: str | None,
) -> set[str]:
    """Nodes reachable from start following only the chosen If-branch handle first hop."""
    first = [dst for dst, h in adj.get(start, []) if (h == allowed_handle) or (allowed_handle is None and h is None)]
    # Also accept common aliases true/false vs True/False
    if allowed_handle is not None:
        alt = allowed_handle.lower()
        first = [
            dst
            for dst, h in adj.get(start, [])
            if h is None or str(h).lower() == alt or str(h) == allowed_handle
        ]

    seen: set[str] = set()
    stack = list(first)
    while stack:
        cur = stack.pop()
        if cur in seen:
            continue
        seen.add(cur)
        for nxt, _ in adj.get(cur, []):
            if nxt not in seen:
                stack.append(nxt)
    return seen