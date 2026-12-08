"""ImpactGraph: NetworkX-backed directed dependency graph processing."""

import networkx as nx

from app.schemas.ai import AIGraphDraft
from app.schemas.api import Edge, Graph, Node
from app.schemas.validation import sanitize_id


def build_dependency_graph(
    draft_graph: AIGraphDraft,
) -> tuple[Graph, nx.DiGraph, list[str]]:
    """Build a validated NetworkX DiGraph and contract Graph from AI draft.

    - Ensures unique node and edge IDs.
    - Drops edges with missing endpoints or self-edges.
    - Deduplicates parallel (source, target) edges.
    - Preserves cycles safely (traversal uses visited sets).
    """
    warnings: list[str] = []
    nx_graph = nx.DiGraph()

    nodes: list[Node] = []
    node_id_map: dict[str, str] = {}
    used_node_ids: set[str] = set()

    for idx, raw_node in enumerate(draft_graph.nodes, start=1):
        label = raw_node.label.strip()
        description = raw_node.description.strip()
        if not label or not description:
            continue

        node_id = sanitize_id(raw_node.id, raw_node.type, idx)
        while node_id in used_node_ids:
            node_id = f"{node_id}-{idx}"
        used_node_ids.add(node_id)
        node_id_map[raw_node.id] = node_id

        node = Node(
            id=node_id,
            type=raw_node.type,
            label=label,
            description=description,
        )
        nodes.append(node)
        nx_graph.add_node(
            node_id,
            type=node.type,
            label=node.label,
            description=node.description,
        )

    edges: list[Edge] = []
    used_edge_ids: set[str] = set()
    seen_pairs: set[tuple[str, str]] = set()

    for idx, raw_edge in enumerate(draft_graph.edges, start=1):
        explanation = raw_edge.explanation.strip()
        if not explanation:
            continue

        source = node_id_map.get(raw_edge.source, raw_edge.source)
        target = node_id_map.get(raw_edge.target, raw_edge.target)

        if source not in used_node_ids or target not in used_node_ids:
            warnings.append(
                f"Removed dependency edge '{raw_edge.id}' referencing unknown node(s)."
            )
            continue

        if source == target:
            warnings.append(
                f"Removed self-referencing dependency edge on node '{source}'."
            )
            continue

        pair = (source, target)
        if pair in seen_pairs:
            warnings.append(
                f"Removed duplicate dependency edge from '{source}' to '{target}'."
            )
            continue
        seen_pairs.add(pair)

        edge_id = sanitize_id(raw_edge.id, "edge", idx)
        while edge_id in used_edge_ids:
            edge_id = f"{edge_id}-{idx}"
        used_edge_ids.add(edge_id)

        edge = Edge(
            id=edge_id,
            source=source,
            target=target,
            explanation=explanation,
        )
        edges.append(edge)
        nx_graph.add_edge(source, target, id=edge_id, explanation=explanation)

    return Graph(nodes=nodes, edges=edges), nx_graph, warnings


def count_reachable_components(
    nx_graph: nx.DiGraph, decision_node_id: str
) -> int:
    """Count distinct reachable 'component' nodes from decision_node_id.

    Uses a visited set (BFS) so cyclic graphs are handled safely.
    Excludes the starting node and any 'decision' nodes from the count.
    """
    if decision_node_id not in nx_graph:
        return 0

    visited: set[str] = {decision_node_id}
    queue: list[str] = [decision_node_id]
    reachable_components: set[str] = set()

    while queue:
        current = queue.pop(0)
        for neighbor in nx_graph.successors(current):
            if neighbor not in visited:
                visited.add(neighbor)
                queue.append(neighbor)
                if nx_graph.nodes[neighbor].get("type") == "component":
                    reachable_components.add(neighbor)

    return len(reachable_components)
