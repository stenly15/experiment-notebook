"""UC-05: links between experiments, and the rule that there are no cycles."""

from __future__ import annotations

import pytest

from src.domain import CycleDetectedError, NodeNotFoundError


@pytest.fixture
def chain(service):
    """exp-001 -> exp-002 -> exp-003, plus the separate exp-004."""
    a = service.plan_experiment("A", {})
    b = service.branch_experiment(a.node_id, "B", {})
    c = service.branch_experiment(b.node_id, "C", {})
    d = service.plan_experiment("D", {})
    return a, b, c, d


def edges(service):
    down = {(n.node_id, child) for n in service.nodes for child in n.child_ids}
    up = {(parent, n.node_id) for n in service.nodes for parent in n.parent_ids}
    assert down == up, "parent and child links must agree"
    return down


def test_tc17_second_parent(service, reopen, chain):
    a, b, c, d = chain
    service.link_parent(d.node_id, c.node_id)
    service.link_parent(d.node_id, a.node_id)
    service.link_parent(d.node_id, a.node_id)  # the same link again changes nothing
    assert d.parent_ids == (c.node_id, a.node_id)
    assert edges(service) == edges(reopen())
    assert len(edges(service)) == 4


@pytest.mark.parametrize(
    ("child", "parent"), [(0, 0), (0, 1), (0, 2), (1, 2)], ids=["self", "direct", "indirect", "mid"]
)
def test_tc18_cycles_are_rejected(service, folder, chain, child, parent):
    edges_before = edges(service)
    files_before = {p.name: p.read_text() for p in folder.iterdir()}
    with pytest.raises(CycleDetectedError):
        service.link_parent(chain[child].node_id, chain[parent].node_id)
    assert edges(service) == edges_before
    assert {p.name: p.read_text() for p in folder.iterdir()} == files_before


def test_tc18_diamond_is_not_a_cycle(service, chain):
    a, b, c, d = chain
    service.link_parent(d.node_id, a.node_id)
    service.link_parent(c.node_id, d.node_id)
    assert set(c.parent_ids) == {b.node_id, d.node_id}


def test_tc19_unlink(service, reopen, chain):
    a, b, _, _ = chain
    service.unlink_parent(b.node_id, a.node_id)
    assert (b.parent_ids, a.child_ids) == ((), ())
    assert edges(service) == edges(reopen())
    service.link_parent(a.node_id, b.node_id)  # the opposite direction is now legal
    assert a.parent_ids == (b.node_id,)


def test_tc20_unknown_nodes_and_links(service, chain):
    a, b, c, _ = chain
    before = edges(service)
    for child, parent in [("exp-404", a.node_id), (a.node_id, "exp-404")]:
        with pytest.raises(NodeNotFoundError):
            service.link_parent(child, parent)
    for child, parent in [("exp-404", a.node_id), (c.node_id, a.node_id)]:
        with pytest.raises(NodeNotFoundError):
            service.unlink_parent(child, parent)
    assert edges(service) == before


def test_tc20_link_to_a_missing_file_can_be_removed(folder, chain, reopen):
    a, b, _, _ = chain
    (folder / f"{a.node_id}.md").unlink()
    service = reopen()
    service.unlink_parent(b.node_id, a.node_id)
    assert reopen().get_node(b.node_id).parent_ids == ()
