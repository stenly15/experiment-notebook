"""Draw the experiment graph as Mermaid text."""

from __future__ import annotations

from collections.abc import Collection, Sequence

from src.domain import ExperimentNode, NodeStatus, format_scalar

STATUS_STYLE = {
    NodeStatus.PLANNED: ("#ffffff", "#52627a", "stroke-dasharray:5 4"),
    NodeStatus.IN_PROGRESS: ("#ffefc2", "#a86a00", "stroke-width:1.5px"),
    NodeStatus.COMPLETED: ("#d6eee1", "#24704f", "stroke-width:1.5px"),
    NodeStatus.ABANDONED: ("#e6e8ec", "#8a929d", "stroke-width:1px"),
}


def label(status: NodeStatus) -> str:
    return status.value.replace("_", " ")


def mermaid_ids(nodes: Sequence[ExperimentNode]) -> dict[str, str]:
    """Give each node a short id that Mermaid always accepts, whatever the file is called."""
    return {node.node_id: f"n{number}" for number, node in enumerate(nodes)}


def to_mermaid(
    nodes: Sequence[ExperimentNode],
    highlighted: Collection[str] | None = None,
    selected: str | None = None,
) -> str:
    """Return a flowchart: colour shows the status, an edge shows which parameters changed.

    `highlighted` holds the ids found by a search; all other nodes are faded. None fades nothing.
    """
    ids = mermaid_ids(nodes)
    by_id = {node.node_id: node for node in nodes}
    lines = ["flowchart TD"]
    for node in nodes:
        lines.append(f'{ids[node.node_id]}["{_node_text(node)}"]:::{node.status.value}')
    for node in nodes:
        for parent_id in node.parent_ids:
            if parent_id in ids:
                changes = _changes(node, by_id[parent_id])
                arrow = f'-->|"{changes}"|' if changes else "-->"
                lines.append(f"{ids[parent_id]} {arrow} {ids[node.node_id]}")
    for status, (fill, stroke, extra) in STATUS_STYLE.items():
        lines.append(f"classDef {status.value} fill:{fill},stroke:{stroke},color:#1c2733,{extra}")
    lines.append("classDef faded opacity:0.55")
    lines.append("classDef selected stroke:#1d4ed8,stroke-width:3px,stroke-dasharray:0")
    if highlighted is not None:
        faded = [ids[n.node_id] for n in nodes if n.node_id not in highlighted]
        if faded:
            lines.append(f"class {','.join(faded)} faded")
    if selected in ids:
        lines.append(f"class {ids[selected]} selected")
    return "\n".join(lines)


def _node_text(node: ExperimentNode) -> str:
    results = [f"{name} {format_scalar(value)}" for name, value in node.results.items()][:2]
    parts = [f"<b>{_escape(node.title)}</b>", f"{_escape(node.node_id)}, {label(node.status)}"]
    return "<br/>".join(parts + [_escape(result) for result in results])


def _changes(node: ExperimentNode, parent: ExperimentNode) -> str:
    changes = [
        f"{name}: {_short(before)} → {_short(after)}"
        for name, (after, before) in node.diff_parameters(parent).items()
    ]
    if len(changes) > 2:
        changes = [*changes[:2], f"and {len(changes) - 2} more"]
    return "<br/>".join(_escape(change) for change in changes)


def _short(value: object) -> str:
    text = "not set" if value is None else format_scalar(value)
    return text if len(text) <= 18 else text[:17] + "…"


def _escape(text: str) -> str:
    """Write every character with a meaning in Mermaid or HTML as a character code."""
    return "".join(c if c.isalnum() or c in " .,→…" else f"#{ord(c)};" for c in text)
