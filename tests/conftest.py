from __future__ import annotations

from datetime import datetime, timedelta, timezone

import pytest

from src.domain import NodeStatus, NodeStorageRepository, NotebookService

START = datetime(2026, 1, 5, 9, 0, tzinfo=timezone(timedelta(hours=8)))


class StubClock:
    """Gives a time one hour later on every call, so tests never depend on the real clock."""

    def __init__(self) -> None:
        self.now = START

    def __call__(self) -> datetime:
        self.now += timedelta(hours=1)
        return self.now


@pytest.fixture
def folder(tmp_path):
    return tmp_path / "notebook"


@pytest.fixture
def service(folder):
    service = NotebookService(NodeStorageRepository(folder), StubClock())
    service.open()
    return service


@pytest.fixture
def reopen(folder):
    """Open the same folder again, as after a restart."""

    def _reopen() -> NotebookService:
        fresh = NotebookService(NodeStorageRepository(folder), StubClock())
        fresh.open()
        return fresh

    return _reopen


@pytest.fixture
def in_state(service):
    """Create a node in the given state through the public service only."""

    def _in_state(status: NodeStatus, title: str = "Run"):
        node = service.plan_experiment(title, {"lr": 0.1, "layers": 2})
        if status in (NodeStatus.IN_PROGRESS, NodeStatus.COMPLETED):
            service.start(node.node_id)
        if status is NodeStatus.COMPLETED:
            service.record_results(node.node_id, {"accuracy": 0.8})
            service.complete(node.node_id)
        if status is NodeStatus.ABANDONED:
            service.abandon(node.node_id, "GPU broke")
        assert node.status is status
        return node

    return _in_state
