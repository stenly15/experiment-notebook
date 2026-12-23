"""UC-03: the version of the research code is stored with a run."""

from __future__ import annotations

import subprocess

import pytest

from src.domain import (
    NodeStatus,
    NodeStorageRepository,
    NotebookService,
    StorageError,
    read_code_version,
)

from .conftest import StubClock


def git(folder, *arguments):
    identity = ["-c", "user.name=Test", "-c", "user.email=test@example.com"]
    unsigned = ["-c", "commit.gpgsign=false"]
    subprocess.run(
        ["git", "-C", str(folder), *identity, *unsigned, *arguments], check=True, capture_output=True
    )


@pytest.fixture
def code(tmp_path):
    folder = tmp_path / "code"
    folder.mkdir()
    git(folder, "init", "-b", "main")
    (folder / "train.py").write_text("print(1)\n")
    git(folder, "add", ".")
    git(folder, "commit", "-m", "First training script")
    return folder


@pytest.fixture
def linked(folder, code):
    service = NotebookService(
        NodeStorageRepository(folder), StubClock(), lambda: read_code_version(code)
    )
    service.open()
    return service


def test_tc38_start_stores_the_commit(linked, code, reopen):
    node = linked.plan_experiment("Run", {})
    assert node.code_version == ""
    linked.start(node.node_id)
    stored = node.code_version
    assert stored.endswith("First training script (main)")
    (code / "train.py").write_text("print(2)\n")
    git(code, "commit", "-am", "Second version")
    linked.abandon(node.node_id, "Wrong data")
    linked.reopen(node.node_id)
    assert reopen().get_node(node.node_id).code_version == stored
    assert linked.search("training") == [node]


def test_tc38_uncommitted_changes_are_mentioned(code):
    (code / "train.py").write_text("print(3)\n")
    assert read_code_version(code).endswith("(main, with uncommitted changes)")


def test_tc39_folder_without_git(folder, tmp_path):
    plain = tmp_path / "plain"
    plain.mkdir()
    service = NotebookService(
        NodeStorageRepository(folder), StubClock(), lambda: read_code_version(plain)
    )
    node = service.plan_experiment("Run", {})
    with pytest.raises(StorageError):
        service.start(node.node_id)
    assert node.status is NodeStatus.PLANNED


def test_tc39_no_version_without_a_linked_folder(service, in_state):
    assert in_state(NodeStatus.IN_PROGRESS).code_version == ""
