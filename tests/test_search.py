"""UC-06: the list of planned runs, and the search bar."""

from __future__ import annotations

import pytest

from src.domain import InvalidQueryError, format_scalar, parse_scalar


@pytest.fixture
def notebook(service):
    def finish(node, **results):
        service.start(node.node_id)
        service.record_results(node.node_id, results)
        service.complete(node.node_id)

    base = service.plan_experiment("Baseline", {"lr": 0.1, "optimizer": "sgd"}, "Simple start.")
    finish(base, accuracy=0.81)
    low = service.branch_experiment(base.node_id, "Lower lr", {"lr": 0.01})
    finish(low, accuracy=0.90)
    adam = service.branch_experiment(low.node_id, "Adam", {"optimizer": "Adam", "warmup": True})
    service.start(adam.node_id)
    drop = service.branch_experiment(low.node_id, "Dropout", {"dropout": 0.3})
    service.edit_notes(drop.node_id, "Use early stopping here.")
    service.branch_experiment(adam.node_id, "High lr", {"lr": 1.0})
    service.abandon("exp-005", "Diverged at once")
    service.plan_experiment("Other idea", {"lr": "auto"})
    service.edit_labels(low.node_id, ("best", "Paper"))
    service.edit_labels(drop.node_id, ("paper", "best-guess"))
    return service


def test_tc26_backlog_is_oldest_first(notebook, service):
    assert [n.node_id for n in notebook.planned_backlog()] == ["exp-004", "exp-006"]
    service.start("exp-004")
    assert [n.node_id for n in notebook.planned_backlog()] == ["exp-006"]


@pytest.mark.parametrize(
    ("query", "expected"),
    [
        ("", "123456"),
        ("dropout", "4"),
        ("EARLY", "4"),
        ('"early stopping"', "4"),
        ('"stopping early"', ""),
        ("diverged", "5"),
        ("exp-002", "2"),
        ("status:planned", "46"),
        ("status:planned,abandoned", "456"),
        ("status:in-progress", "3"),
        ("status:completed status:in_progress", "123"),
        ("lr<0.1", "234"),
        ("lr<=0.1", "1234"),
        ("lr>=0.05 lr<0.5", "1"),
        ("lr=0.01", "234"),
        ("lr==1e-2", "234"),
        ("lr!=0.01", "156"),
        ("lr=auto", "6"),
        ("optimizer=adam", "35"),
        ("warmup=true", "35"),
        ("warmup>0", ""),
        ("accuracy>=0.9", "2"),
        ("result.accuracy>0.5", "12"),
        ("param.accuracy>0.5", ""),
        ("param.lr<0.05 status:completed accuracy>=0.9 lower", "2"),
        ("nosuch=1", ""),
    ],
)
def test_tc27_search(notebook, query, expected):
    assert "".join(n.node_id[-1] for n in notebook.search(query)) == expected


@pytest.mark.parametrize(
    ("query", "expected"),
    [
        ("label:best", "2"),
        ("label:PAPER", "24"),
        ("label:paper label:best", "2"),
        ("label:paper status:planned", "4"),
        ("label:nosuch", ""),
        ("paper", "24"),
        ("best", "24"),
    ],
)
def test_tc37_search_by_label(notebook, query, expected):
    assert "".join(n.node_id[-1] for n in notebook.search(query)) == expected


@pytest.mark.parametrize(
    "query", ["label:", "label:a,b", "status:done", "status:", "lr<", "<0.1", "lr<abc", 'lr=0.1 "open', "a:b<3"]
)
def test_tc28_malformed_query(notebook, query):
    with pytest.raises(InvalidQueryError):
        notebook.search(query)


@pytest.mark.parametrize(
    "value",
    [0, 12, -3, 0.5, 1e-05, True, None, "adam", "007", "true", "0.5", "", " x ", "a\nb",
     'say "hi"', "[draft", [1, "a"], {"k": [1.5]}],
)
def test_tc27_shown_values_can_be_typed_back(value):
    again = parse_scalar(format_scalar(value))
    assert again == value
    assert type(again) is type(value)


def test_tc27_lists_can_be_typed_without_quotes():
    assert parse_scalar("[64, 32, relu]") == [64, 32, "relu"]
