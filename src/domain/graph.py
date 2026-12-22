"""ExperimentGraph: the directed acyclic graph of experiments."""

from __future__ import annotations

import re

from .errors import CycleDetectedError, NodeNotFoundError, ValidationError
from .node import ExperimentNode
from .search import GraphSearchEngine, SearchCriteria


class ExperimentGraph:
    """Holds the nodes, owns the links between them, and never contains a cycle (INV-1)."""

    def __init__(self) -> None:
        self._nodes: dict[str, ExperimentNode] = {}
        self._search_engine = GraphSearchEngine()

    @property
    def nodes(self) -> tuple[ExperimentNode, ...]:
        return tuple(sorted(self._nodes.values(), key=lambda node: _natural(node.node_id)))

    def add_node(self, node: ExperimentNode) -> None:
        """Add a node and connect it to the parents and children already here (UC-01, UC-02, UC-06).

        A parent that is not here yet stays as a reference and is connected when it arrives.
        """
        if node.node_id in self._nodes:
            raise ValidationError(f"There is already an experiment {node.node_id}.")
        parents = [self._nodes[p] for p in node.parent_ids if p in self._nodes]
        children = [n for n in self._nodes.values() if node.node_id in n.parent_ids]
        if node.node_id in node.parent_ids or any(
            self.would_create_cycle(parent.node_id, child.node_id)
            for parent in parents
            for child in children
        ):
            raise CycleDetectedError(f"The parents of {node.node_id} would close a cycle.")
        self._nodes[node.node_id] = node
        for parent in parents:
            parent._attach_child(node.node_id)
        for child in children:
            node._attach_child(child.node_id)

    def get_node(self, node_id: str) -> ExperimentNode:
        """Look up a node, or raise NodeNotFoundError."""
        try:
            return self._nodes[node_id]
        except KeyError:
            raise NodeNotFoundError(f"There is no experiment {node_id}.") from None

    def add_link(self, parent_id: str, child_id: str) -> None:
        """Make `parent_id` a parent of `child_id` (UC-05). Guard: no cycle (INV-1)."""
        parent, child = self.get_node(parent_id), self.get_node(child_id)
        if self.would_create_cycle(parent_id, child_id):
            raise CycleDetectedError(
                f"{parent_id} cannot be a parent of {child_id}: it is {child_id} itself or "
                "comes after it, so the link would close a cycle."
            )
        child._attach_parent(parent_id)
        parent._attach_child(child_id)

    def remove_link(self, parent_id: str, child_id: str) -> None:
        """Remove a parent link, also one to a parent whose file is missing (UC-05 1a)."""
        child = self.get_node(child_id)
        if parent_id not in child.parent_ids:
            raise NodeNotFoundError(f"{parent_id} is not a parent of {child_id}.")
        child._detach_parent(parent_id)
        if parent_id in self._nodes:
            self._nodes[parent_id]._detach_child(child_id)

    def would_create_cycle(self, parent_id: str, child_id: str) -> bool:
        """True if `parent_id` is `child_id` or one of its descendants."""
        waiting, seen = [child_id], set()
        while waiting:
            current = waiting.pop()
            if current == parent_id:
                return True
            if current not in seen:
                seen.add(current)
                waiting.extend(self.get_node(current).child_ids)
        return False

    def next_id(self, reserved: set[str]) -> str:
        """Return an id that no node, stored file or parent reference uses (INV-8)."""
        used = set(self._nodes) | reserved
        for node in self._nodes.values():
            used |= set(node.parent_ids)
        numbers = [int(m[1]) for m in (re.fullmatch(r"exp-(\d+)", i) for i in used) if m]
        return f"exp-{max(numbers, default=0) + 1:03d}"

    def search(self, criteria: SearchCriteria) -> list[ExperimentNode]:
        """Return the nodes that meet all criteria (UC-06)."""
        return self._search_engine.search(self.nodes, criteria)


def _natural(node_id: str) -> list[tuple[int, int, str]]:
    """Sort key that puts exp-1000 after exp-999."""
    return [
        (0, int(part), "") if part.isdigit() else (1, 0, part)
        for part in re.split(r"(\d+)", node_id)
        if part
    ]
