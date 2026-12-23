"""Persistence rules P-1 to P-5, and what happens with bad files."""

from __future__ import annotations

import math
import os

import pytest
import yaml

from src.domain import NodeStatus, StorageError

FIELDS = [
    "node_id", "title", "status", "created_at", "executed_at", "parameters", "results",
    "notes", "abandon_reason", "abandoned_from", "labels", "code_version", "parent_ids",
]


def snapshot(service):
    return [
        {**{f: getattr(n, f) for f in FIELDS}, "children": set(n.child_ids)} for n in service.nodes
    ]


def write(folder, name, **changes):
    record = {
        "node_id": name, "title": "Hand-written", "status": "planned",
        "created_at": "2026-01-01T10:00:00+08:00", "parent_ids": [], "parameters": {},
        "results": {}, **changes,
    }
    folder.mkdir(exist_ok=True)
    path = folder / f"{name}.md"
    path.write_text(f"---\n{yaml.safe_dump(record)}---\n", encoding="utf-8")
    return path


def test_tc06_failed_write_leaves_memory_and_disk_equal(service, folder, reopen, monkeypatch):
    node = service.plan_experiment("Run", {"lr": 0.1})
    before = (folder / "exp-001.md").read_text()

    def broken_replace(*_):
        raise OSError("disk full")

    with monkeypatch.context() as patch:
        patch.setattr(os, "replace", broken_replace)
        with pytest.raises(StorageError):
            service.start(node.node_id)
        with pytest.raises(StorageError):
            service.plan_experiment("Never stored", {})
    assert service.get_node("exp-001").status is NodeStatus.PLANNED
    assert len(service.nodes) == 1
    assert (folder / "exp-001.md").read_text() == before
    assert snapshot(service) == snapshot(reopen())
    assert [p.name for p in folder.iterdir()] == ["exp-001.md"]


def test_tc07_id_of_an_unreadable_file_is_not_reused(folder, reopen):
    folder.mkdir()
    bad = folder / "exp-001.md"
    bad.write_text("not an experiment")
    service = reopen()
    assert service.plan_experiment("New", {}).node_id == "exp-002"
    assert bad.read_text() == "not an experiment"


def test_tc07_id_of_a_deleted_parent_is_not_reused(folder, reopen):
    write(folder, "exp-001", parent_ids=["exp-007"])
    assert reopen().plan_experiment("New", {}).node_id == "exp-008"


def test_tc21_round_trip_of_all_states(service, reopen, in_state):
    nodes = [in_state(status, status.value) for status in NodeStatus]
    service.edit_notes(nodes[0].node_id, "# Heading\n\n- item")
    service.branch_experiment(nodes[2].node_id, "Child", {"opt": "adam", "sizes": [1, 2]})
    service.link_parent("exp-005", nodes[0].node_id)
    service.edit_labels("exp-005", ("best", "v2"))
    assert snapshot(reopen()) == snapshot(service)
    assert reopen().load_issues == ()


@pytest.mark.parametrize(
    "value",
    [0, -3, 1e-05, 0.1 + 0.2, True, False, None, "adam", "no", "007", "true", "0.5", "", " x ",
     "2026-01-01", "a: b # c", "漢字", "two\nlines", [1, "a", None], {"nested": [0.5]}, math.inf],
)
def test_tc21_values_keep_their_type(service, reopen, value):
    service.plan_experiment("Run", {"value": value})
    again = reopen().get_node("exp-001").parameters["value"]
    assert again == value
    assert type(again) is type(value)


def test_tc21_diverged_result_survives(service, reopen, in_state):
    node = in_state(NodeStatus.IN_PROGRESS)
    service.record_results(node.node_id, {"loss": math.nan})
    assert math.isnan(reopen().get_node(node.node_id).results["loss"])


def test_tc22_file_is_readable_markdown(service, folder):
    parent = service.plan_experiment("Baseline", {"lr": 0.1}, "Some *notes*.")
    service.branch_experiment(parent.node_id, "Child", {})
    text = (folder / "exp-001.md").read_text(encoding="utf-8")
    _, header, body = text.split("---\n")
    record = yaml.safe_load(header)
    assert (record["title"], record["status"]) == ("Baseline", "planned")
    assert record["parameters"] == {"lr": 0.1}
    assert "child" not in header
    assert body == "\nSome *notes*.\n"


@pytest.mark.parametrize(
    "notes",
    ["", "one line", "a\n---\nb\n---", "\n\nleading and trailing\n\n", "漢字 é 🙂", "---"],
)
def test_tc23_notes_come_back_unchanged(service, reopen, notes):
    service.plan_experiment("Run", {}, notes)
    assert reopen().get_node("exp-001").notes == notes


BAD_RECORDS = {
    "completed without results": {"status": "completed", "executed_at": "2026-01-02T10:00:00"},
    "completed without time": {"status": "completed", "results": {"accuracy": 1}},
    "planned with results": {"results": {"accuracy": 1}},
    "abandoned without reason": {"status": "abandoned"},
    "unknown status": {"status": "done"},
    "abandoned from a final state": {
        "status": "abandoned", "abandon_reason": "x", "abandoned_from": "completed",
    },
    "planned but abandoned from": {"abandoned_from": "planned"},
    "never started but has results": {
        "status": "abandoned", "abandon_reason": "x", "abandoned_from": "planned",
        "results": {"loss": 1},
    },
    "label with a space": {"labels": ["two words"]},
    "labels not a list": {"labels": "best"},
    "other id than the file": {"node_id": "exp-009"},
    "own parent": {"parent_ids": ["exp-002"]},
    "path as parent": {"parent_ids": ["../secret"]},
    "no title": {"title": ""},
    "no creation time": {"created_at": None},
}


@pytest.mark.parametrize("changes", BAD_RECORDS.values(), ids=BAD_RECORDS.keys())
def test_tc24_record_that_breaks_an_invariant_is_skipped(folder, reopen, changes):
    write(folder, "exp-001")
    bad = write(folder, "exp-002", **changes)
    before = bad.read_bytes()
    service = reopen()
    assert [n.node_id for n in service.nodes] == ["exp-001"]
    assert len(service.load_issues) == 1
    assert "exp-002.md" in service.load_issues[0]
    assert bad.read_bytes() == before


@pytest.mark.parametrize(
    "content",
    [b"", b"plain text", b"---\ntitle: x\n", b"---\ntitle: [\n---\n", b"---\n- a\n---\n", b"\xff\xfe\x00"],
)
def test_tc24_unreadable_file_is_skipped(folder, reopen, content):
    write(folder, "exp-001")
    (folder / "exp-002.md").write_bytes(content)
    service = reopen()
    assert [n.node_id for n in service.nodes] == ["exp-001"]
    assert len(service.load_issues) == 1


def test_tc24_cycle_in_the_files_is_not_loaded(folder, reopen):
    write(folder, "exp-001", parent_ids=["exp-003"])
    write(folder, "exp-002", parent_ids=["exp-001"])
    write(folder, "exp-003", parent_ids=["exp-002"])
    write(folder, "exp-004", parent_ids=["exp-002"])
    service = reopen()
    assert [n.node_id for n in service.nodes] == ["exp-001", "exp-002", "exp-004"]
    assert "exp-003.md was skipped" in service.load_issues[0]


def test_tc25_missing_parent_is_reported_and_kept(folder, reopen):
    write(folder, "exp-002", parent_ids=["exp-001"])
    service = reopen()
    assert "exp-001" in service.load_issues[0]
    service.edit_notes("exp-002", "changed")
    assert reopen().get_node("exp-002").parent_ids == ("exp-001",)


def test_tc24_hand_written_numbers_and_dates(folder, reopen):
    folder.mkdir()
    (folder / "exp-001.md").write_text(
        "---\nnode_id: exp-001\ntitle: By hand\nstatus: planned\n"
        "created_at: 2026-01-01 10:00:00\nparameters:\n  lr: 1e-4\n---\nNo blank line above.\n"
    )
    node = reopen().get_node("exp-001")
    assert node.parameters == {"lr": 0.0001}
    assert node.created_at.tzinfo is not None
    assert node.notes == "No blank line above."


def test_tc33_python_tags_are_not_executed(folder, reopen, tmp_path):
    folder.mkdir()
    marker = tmp_path / "executed"
    (folder / "exp-001.md").write_text(
        f"---\nnode_id: exp-001\ntitle: !!python/object/apply:os.mkdir ['{marker}']\n---\n"
    )
    service = reopen()
    assert not marker.exists()
    assert service.nodes == ()
    assert len(service.load_issues) == 1


def test_tc40_abandoned_file_without_its_earlier_state(folder, reopen):
    write(folder, "exp-001", status="abandoned", abandon_reason="Diverged", parameters={"lr": 1})
    service = reopen()
    assert service.load_issues == ()
    service.reopen("exp-001")
    node = reopen().get_node("exp-001")
    assert node.status is NodeStatus.IN_PROGRESS
    assert not node.can_edit_plan
