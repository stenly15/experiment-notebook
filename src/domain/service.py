"""NotebookService: one method per user action. It coordinates; the rules live elsewhere."""

from __future__ import annotations

from collections.abc import Callable
from datetime import datetime
from typing import Any

from .errors import StorageError
from .graph import ExperimentGraph
from .node import ExperimentNode, NodeStatus
from .repository import NodeStorageRepository
from .search import SearchCriteria


def _now() -> datetime:
    return datetime.now().astimezone().replace(microsecond=0)


class NotebookService:
    """The only entry point for the interface."""

    def __init__(
        self,
        repository: NodeStorageRepository,
        clock: Callable[[], datetime] = _now,
        code_version: Callable[[], str] = str,
    ) -> None:
        """`code_version` tells which code a run uses; the default, `str`, returns no version."""
        self._repository = repository
        self._clock = clock
        self._code_version = code_version
        self._graph = ExperimentGraph()

    @property
    def nodes(self) -> tuple[ExperimentNode, ...]:
        return self._graph.nodes

    @property
    def load_issues(self) -> tuple[str, ...]:
        return self._repository.load_issues

    def open(self) -> None:
        """Load the notebook from its folder (UC-06)."""
        self._graph = self._repository.load_graph()

    def get_node(self, node_id: str) -> ExperimentNode:
        """Return one experiment (UC-02, UC-06)."""
        return self._graph.get_node(node_id)

    def plan_experiment(
        self, title: str, parameters: dict[str, Any], notes: str = ""
    ) -> ExperimentNode:
        """Create a PLANNED experiment without parents (UC-01)."""
        node = ExperimentNode(self._new_id(), title, self._clock(), parameters, notes)
        self._graph.add_node(node)
        self._save(node)
        return node

    def edit_plan(self, node_id: str, title: str, parameters: dict[str, Any]) -> None:
        """Change the title and parameters of a plan (UC-01 2a)."""
        node = self.get_node(node_id)
        node.edit_plan(title, parameters)
        self._save(node)

    def edit_notes(self, node_id: str, notes: str) -> None:
        """Change the notes in any state (UC-01 2a)."""
        node = self.get_node(node_id)
        node.edit_notes(notes)
        self._save(node)

    def edit_labels(self, node_id: str, labels: tuple[str, ...]) -> None:
        """Change the labels in any state (UC-01 2a)."""
        node = self.get_node(node_id)
        node.edit_labels(labels)
        self._save(node)

    def branch_experiment(
        self, parent_id: str, title: str, overrides: dict[str, Any]
    ) -> ExperimentNode:
        """Plan a variation of an existing experiment (UC-02)."""
        parent = self.get_node(parent_id)
        child = parent.branch_child(self._new_id(), title, self._clock(), overrides)
        self._graph.add_node(child)
        self._save(child)
        return child

    def start(self, node_id: str) -> None:
        """Start a planned run and store the version of the linked code, if any (UC-03)."""
        node = self.get_node(node_id)
        node.start(self._code_version())
        self._save(node)

    def record_results(self, node_id: str, results: dict[str, Any]) -> None:
        """Store the results of a run in progress (UC-03)."""
        node = self.get_node(node_id)
        node.record_results(results)
        self._save(node)

    def complete(self, node_id: str) -> None:
        """Finish a run and freeze it (UC-03)."""
        node = self.get_node(node_id)
        node.complete(self._clock())
        self._save(node)

    def abandon(self, node_id: str, reason: str) -> None:
        """Give up a run and keep the reason (UC-04)."""
        node = self.get_node(node_id)
        node.abandon(reason)
        self._save(node)

    def reopen(self, node_id: str) -> None:
        """Take back the decision to abandon a run (UC-04 2a)."""
        node = self.get_node(node_id)
        node.reopen()
        self._save(node)

    def link_parent(self, node_id: str, parent_id: str) -> None:
        """Add another parent (UC-05)."""
        self._graph.add_link(parent_id, node_id)
        self._save(self.get_node(node_id))

    def unlink_parent(self, node_id: str, parent_id: str) -> None:
        """Remove a parent link (UC-05 1a)."""
        self._graph.remove_link(parent_id, node_id)
        self._save(self.get_node(node_id))

    def search(self, query: str) -> list[ExperimentNode]:
        """Find experiments with a typed query (UC-06)."""
        return self._graph.search(SearchCriteria.parse(query))

    def planned_backlog(self) -> list[ExperimentNode]:
        """Planned experiments, oldest first, so none is forgotten (UC-06)."""
        planned = [node for node in self.nodes if node.status is NodeStatus.PLANNED]
        return sorted(planned, key=lambda node: node.created_at)

    def _new_id(self) -> str:
        return self._graph.next_id(self._repository.stored_ids())

    def _save(self, node: ExperimentNode) -> None:
        """Save, or go back to what is on disk so that memory and files agree (UC-01 3x)."""
        try:
            self._repository.save(node)
        except StorageError:
            self._graph = self._repository.load_graph()
            raise
