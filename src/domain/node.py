"""ExperimentNode: one experiment and the guards of its lifecycle."""

from __future__ import annotations

import re
from copy import deepcopy
from datetime import datetime
from enum import Enum
from typing import Any

from .errors import (
    InvalidTransitionError,
    MissingReasonError,
    MissingResultsError,
    ParametersLockedError,
    ResultsLockedError,
    ValidationError,
)
from .values import clean_labels, clean_properties

_NODE_ID = re.compile(r"[A-Za-z0-9][A-Za-z0-9_-]*")


class NodeStatus(Enum):
    """States of the lifecycle in `design/05_state_diagram.puml`."""

    PLANNED = "planned"
    IN_PROGRESS = "in_progress"
    COMPLETED = "completed"
    ABANDONED = "abandoned"


_TRANSITIONS = {
    NodeStatus.PLANNED: {NodeStatus.IN_PROGRESS, NodeStatus.ABANDONED},
    NodeStatus.IN_PROGRESS: {NodeStatus.COMPLETED, NodeStatus.ABANDONED},
    NodeStatus.COMPLETED: set(),
    NodeStatus.ABANDONED: set(),
}
_CAN_BE_ABANDONED = (NodeStatus.PLANNED, NodeStatus.IN_PROGRESS)


class ExperimentNode:
    """An experiment. State changes only through the methods below, never by assignment."""

    def __init__(
        self,
        node_id: str,
        title: str,
        created_at: datetime,
        parameters: dict[str, Any],
        notes: str = "",
        parent_ids: tuple[str, ...] = (),
    ) -> None:
        """Create a PLANNED experiment without results (UC-01)."""
        for each_id in (node_id, *parent_ids):
            if not isinstance(each_id, str) or not _NODE_ID.fullmatch(each_id):
                raise ValidationError(f"'{each_id}' is not a valid experiment id.")
        self._node_id = node_id
        self._title = _clean_title(title)
        self._created_at = created_at
        self._executed_at: datetime | None = None
        self._status = NodeStatus.PLANNED
        self._parameters = clean_properties(parameters)
        self._results: dict[str, Any] = {}
        self._notes = str(notes)
        self._abandon_reason = ""
        self._abandoned_from: NodeStatus | None = None
        self._labels: tuple[str, ...] = ()
        self._code_version = ""
        self._parent_ids = list(dict.fromkeys(parent_ids))
        self._child_ids: list[str] = []

    @classmethod
    def restore(
        cls,
        node_id: str,
        title: str,
        created_at: datetime,
        parameters: dict[str, Any],
        notes: str,
        parent_ids: tuple[str, ...],
        status: NodeStatus,
        results: dict[str, Any],
        executed_at: datetime | None,
        abandon_reason: str,
        abandoned_from: NodeStatus | None,
        labels: tuple[str, ...],
        code_version: str,
    ) -> ExperimentNode:
        """Rebuild a stored experiment and refuse a record that breaks an invariant (UC-06)."""
        node = cls(node_id, title, created_at, parameters, notes, parent_ids)
        results = clean_properties(results)
        if (status is NodeStatus.ABANDONED) != (abandoned_from in _CAN_BE_ABANDONED):
            raise ValidationError(
                "abandoned_from must be planned or in_progress, for abandoned experiments only."
            )
        if NodeStatus.PLANNED in (status, abandoned_from) and results:
            raise ValidationError("An experiment that never started cannot have results.")
        if status is NodeStatus.COMPLETED and not results:
            raise ValidationError("A completed experiment must have at least one result.")
        if (status is NodeStatus.COMPLETED) != (executed_at is not None):
            raise ValidationError("executed_at must be set for completed experiments only.")
        if (status is NodeStatus.ABANDONED) != bool(abandon_reason.strip()):
            raise ValidationError("abandon_reason must be set for abandoned experiments only.")
        node._status = status
        node._results = results
        node._executed_at = executed_at
        node._abandon_reason = abandon_reason.strip()
        node._abandoned_from = abandoned_from
        node._labels = clean_labels(labels)
        node._code_version = code_version
        return node

    # Properties. Dictionaries are copies, so a caller cannot get around the guards.

    @property
    def node_id(self) -> str:
        return self._node_id

    @property
    def title(self) -> str:
        return self._title

    @property
    def created_at(self) -> datetime:
        return self._created_at

    @property
    def executed_at(self) -> datetime | None:
        return self._executed_at

    @property
    def status(self) -> NodeStatus:
        return self._status

    @property
    def parameters(self) -> dict[str, Any]:
        return deepcopy(self._parameters)

    @property
    def results(self) -> dict[str, Any]:
        return deepcopy(self._results)

    @property
    def notes(self) -> str:
        return self._notes

    @property
    def abandon_reason(self) -> str:
        return self._abandon_reason

    @property
    def abandoned_from(self) -> NodeStatus | None:
        return self._abandoned_from

    @property
    def labels(self) -> tuple[str, ...]:
        return self._labels

    @property
    def code_version(self) -> str:
        return self._code_version

    @property
    def parent_ids(self) -> tuple[str, ...]:
        return tuple(self._parent_ids)

    @property
    def child_ids(self) -> tuple[str, ...]:
        return tuple(self._child_ids)

    @property
    def can_edit_plan(self) -> bool:
        return self._status is NodeStatus.PLANNED

    @property
    def can_record_results(self) -> bool:
        return self._status is NodeStatus.IN_PROGRESS

    @property
    def can_reopen(self) -> bool:
        return self._status is NodeStatus.ABANDONED

    # Lifecycle

    def edit_plan(self, title: str, parameters: dict[str, Any]) -> None:
        """Replace the title and parameters of a plan (UC-01 2a). Guard: PLANNED only (INV-3)."""
        if not self.can_edit_plan:
            raise ParametersLockedError(
                f"The plan of {self._node_id} is locked because it is {_words(self._status)}. "
                "Branch it to try other parameters."
            )
        title, parameters = _clean_title(title), clean_properties(parameters)
        self._title, self._parameters = title, parameters

    def edit_notes(self, notes: str) -> None:
        """Replace the notes, in any state (UC-01 2a)."""
        self._notes = str(notes)

    def edit_labels(self, labels: tuple[str, ...]) -> None:
        """Replace the labels, in any state (UC-01 2a). Guard: one word each (INV-9)."""
        self._labels = clean_labels(labels)

    def start(self, code_version: str = "") -> None:
        """PLANNED -> IN_PROGRESS (UC-03). Keeps the version of the code that runs (INV-10)."""
        self._require_transition(NodeStatus.IN_PROGRESS)
        self._status = NodeStatus.IN_PROGRESS
        self._code_version = code_version

    def record_results(self, results: dict[str, Any]) -> None:
        """Replace the recorded results (UC-03). Guard: IN_PROGRESS only (INV-4)."""
        if not self.can_record_results:
            raise ResultsLockedError(
                f"Results of {self._node_id} can be recorded only while it is in progress; "
                f"it is {_words(self._status)}."
            )
        self._results = clean_properties(results)

    def complete(self, at: datetime) -> None:
        """IN_PROGRESS -> COMPLETED (UC-03). Guard: at least one result (INV-2)."""
        self._require_transition(NodeStatus.COMPLETED)
        if not self._results:
            raise MissingResultsError(
                f"Record at least one result before completing {self._node_id}."
            )
        self._status = NodeStatus.COMPLETED
        self._executed_at = at

    def abandon(self, reason: str) -> None:
        """PLANNED or IN_PROGRESS -> ABANDONED (UC-04). Guard: a written reason (INV-6)."""
        self._require_transition(NodeStatus.ABANDONED)
        if not reason.strip():
            raise MissingReasonError(f"Say why you are abandoning {self._node_id}.")
        self._abandoned_from = self._status
        self._status = NodeStatus.ABANDONED
        self._abandon_reason = reason.strip()

    def reopen(self) -> None:
        """ABANDONED -> the state it was abandoned from (UC-04 2a). Guard: ABANDONED only (INV-5).

        The old reason moves into the notes, so the history of the decision is kept.
        """
        if self._abandoned_from is None:
            raise InvalidTransitionError(
                f"{self._node_id} is {_words(self._status)}; only an abandoned experiment can be "
                "reopened."
            )
        self._notes = f"{self._notes}\n\nAbandoned earlier: {self._abandon_reason}".lstrip("\n")
        self._status = self._abandoned_from
        self._abandoned_from = None
        self._abandon_reason = ""

    def can_transition_to(self, target: NodeStatus) -> bool:
        """Tell whether starting, completing or abandoning can lead to `target` from here.

        Going back from ABANDONED is `reopen`, see `can_reopen`.
        """
        return target in _TRANSITIONS[self._status]

    def _require_transition(self, target: NodeStatus) -> None:
        if not self.can_transition_to(target):
            raise InvalidTransitionError(
                f"{self._node_id} is {_words(self._status)} and cannot become {_words(target)}."
            )

    # Lineage

    def branch_child(
        self, node_id: str, title: str, created_at: datetime, overrides: dict[str, Any]
    ) -> ExperimentNode:
        """Create a PLANNED child with this node's parameters plus the changes (UC-02, INV-7)."""
        parameters = {**self.parameters, **clean_properties(overrides)}
        return ExperimentNode(node_id, title, created_at, parameters, parent_ids=(self._node_id,))

    def diff_parameters(self, other: ExperimentNode) -> dict[str, tuple[Any, Any]]:
        """Parameters that differ, as {name: (value here, value in `other`)}; None if absent (UC-02)."""
        mine, theirs = self.parameters, other.parameters
        return {
            name: (mine.get(name), theirs.get(name))
            for name in {**mine, **theirs}
            if name not in mine or name not in theirs or mine[name] != theirs[name]
        }

    # Called by ExperimentGraph only, which checks for cycles and keeps both sides in step.

    def _attach_parent(self, parent_id: str) -> None:
        if parent_id not in self._parent_ids:
            self._parent_ids.append(parent_id)

    def _detach_parent(self, parent_id: str) -> None:
        self._parent_ids.remove(parent_id)

    def _attach_child(self, child_id: str) -> None:
        if child_id not in self._child_ids:
            self._child_ids.append(child_id)

    def _detach_child(self, child_id: str) -> None:
        self._child_ids.remove(child_id)


def _clean_title(title: str) -> str:
    title = " ".join(str(title or "").split())
    if not title:
        raise ValidationError("An experiment needs a title.")
    return title


def _words(status: NodeStatus) -> str:
    return status.value.replace("_", " ")
