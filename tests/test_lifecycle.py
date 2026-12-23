"""UC-01 to UC-04: planning, branching and the state machine."""

from __future__ import annotations

import pytest

from src.domain import (
    InvalidTransitionError,
    MissingReasonError,
    MissingResultsError,
    NodeNotFoundError,
    NodeStatus,
    ParametersLockedError,
    ResultsLockedError,
    ValidationError,
)

from .conftest import START

S = NodeStatus


def test_tc01_plan_creates_a_stored_planned_node(service, folder):
    node = service.plan_experiment("Baseline", {"lr": 0.1}, "first try")
    assert (node.node_id, node.status, node.results) == ("exp-001", S.PLANNED, {})
    assert node.created_at > START
    assert node.executed_at is None
    assert (folder / "exp-001.md").is_file()
    assert service.plan_experiment("Second", {}).node_id == "exp-002"


def test_tc02_edit_plan_is_saved(service, reopen):
    node = service.plan_experiment("Baseline", {"lr": 0.1, "seed": 1})
    service.edit_plan(node.node_id, "Better name", {"lr": 0.2})
    again = reopen().get_node(node.node_id)
    assert (again.title, again.parameters) == ("Better name", {"lr": 0.2})


@pytest.mark.parametrize("title", ["", "   ", "\n"])
def test_tc03_blank_title_is_rejected(service, folder, title):
    with pytest.raises(ValidationError):
        service.plan_experiment(title, {})
    assert service.nodes == ()
    assert not folder.exists()


@pytest.mark.parametrize("name", ["", "two words", "a=b", "a<b", 'quo"te', 3])
def test_tc03_unusable_parameter_name_is_rejected(service, folder, name):
    with pytest.raises(ValidationError):
        service.plan_experiment("Run", {name: 1})
    assert not folder.exists()


def test_tc03_failed_edit_changes_nothing(service):
    node = service.plan_experiment("Run", {"lr": 0.1})
    with pytest.raises(ValidationError):
        service.edit_plan(node.node_id, "New title", {"bad name": 1})
    assert (node.title, node.parameters) == ("Run", {"lr": 0.1})


@pytest.mark.parametrize("status", [S.IN_PROGRESS, S.COMPLETED, S.ABANDONED])
def test_tc04_plan_is_locked_after_planned(service, in_state, status):
    node = in_state(status)
    assert not node.can_edit_plan
    with pytest.raises(ParametersLockedError):
        service.edit_plan(node.node_id, "Changed", {"lr": 9})
    assert (node.title, node.parameters) == ("Run", {"lr": 0.1, "layers": 2})


def test_tc05_returned_dictionaries_cannot_change_the_node(service, in_state):
    node = in_state(S.COMPLETED)
    node.parameters["lr"] = 9
    node.results["accuracy"] = 1.0
    assert (node.parameters["lr"], node.results["accuracy"]) == (0.1, 0.8)
    given = {"sizes": [1, 2]}
    planned = service.plan_experiment("List", given)
    given["sizes"].append(3)
    planned.parameters["sizes"].append(4)
    assert planned.parameters == {"sizes": [1, 2]}
    with pytest.raises(AttributeError):
        node.status = S.PLANNED


def test_tc08_branch_inherits_and_overrides(service):
    parent = service.plan_experiment("Baseline", {"lr": 0.1, "seed": 1})
    service.start(parent.node_id)
    service.record_results(parent.node_id, {"accuracy": 0.8})
    service.complete(parent.node_id)
    child = service.branch_experiment(parent.node_id, "Lower lr", {"lr": 0.01})
    assert child.parameters == {"lr": 0.01, "seed": 1}
    assert (child.status, child.results) == (S.PLANNED, {})
    assert child.parent_ids == (parent.node_id,)
    assert parent.child_ids == (child.node_id,)
    assert parent.parameters == {"lr": 0.1, "seed": 1}
    assert child.diff_parameters(parent) == {"lr": (0.01, 0.1)}


@pytest.mark.parametrize("status", list(S))
def test_tc09_branch_from_any_state(service, in_state, status):
    child = service.branch_experiment(in_state(status).node_id, "Variation", {})
    assert child.status is S.PLANNED


def test_tc10_branch_errors_create_nothing(service):
    with pytest.raises(NodeNotFoundError):
        service.branch_experiment("exp-404", "Child", {})
    parent = service.plan_experiment("Baseline", {})
    with pytest.raises(ValidationError):
        service.branch_experiment(parent.node_id, " ", {})
    with pytest.raises(ValidationError):
        service.branch_experiment(parent.node_id, "Child", {"bad name": 1})
    assert service.nodes == (parent,)
    assert parent.child_ids == ()


def test_tc11_run_from_plan_to_completed(service):
    node = service.plan_experiment("Run", {"lr": 0.1})
    service.start(node.node_id)
    assert node.status is S.IN_PROGRESS
    service.record_results(node.node_id, {"accuracy": 0.7})
    service.record_results(node.node_id, {"accuracy": 0.8, "loss": 0.4})
    service.complete(node.node_id)
    assert node.status is S.COMPLETED
    assert node.executed_at > node.created_at
    assert node.results == {"accuracy": 0.8, "loss": 0.4}


ACTIONS = {
    "start": lambda service, node_id: service.start(node_id),
    "complete": lambda service, node_id: service.complete(node_id),
    "abandon": lambda service, node_id: service.abandon(node_id, "a reason"),
    "reopen": lambda service, node_id: service.reopen(node_id),
}
LEGAL = {
    (S.PLANNED, "start"),
    (S.PLANNED, "abandon"),
    (S.IN_PROGRESS, "complete"),
    (S.IN_PROGRESS, "abandon"),
    (S.ABANDONED, "reopen"),
}
ILLEGAL = [(status, action) for status in S for action in ACTIONS if (status, action) not in LEGAL]


@pytest.mark.parametrize(("status", "action"), ILLEGAL)
def test_tc12_every_illegal_transition_is_refused(service, in_state, status, action):
    node = in_state(status)
    before = (node.executed_at, node.abandon_reason, node.results)
    with pytest.raises(InvalidTransitionError):
        ACTIONS[action](service, node.node_id)
    assert node.status is status
    assert (node.executed_at, node.abandon_reason, node.results) == before


@pytest.mark.parametrize("status", [S.PLANNED, S.COMPLETED, S.ABANDONED])
def test_tc13_results_only_while_in_progress(service, in_state, status):
    node = in_state(status)
    before = node.results
    assert not node.can_record_results
    with pytest.raises(ResultsLockedError):
        service.record_results(node.node_id, {"accuracy": 1.0})
    assert node.results == before


def test_tc14_complete_needs_a_result(service, in_state):
    node = in_state(S.IN_PROGRESS)
    with pytest.raises(MissingResultsError):
        service.complete(node.node_id)
    assert (node.status, node.executed_at) == (S.IN_PROGRESS, None)


@pytest.mark.parametrize("status", [S.PLANNED, S.IN_PROGRESS])
def test_tc15_abandon_keeps_reason_and_partial_results(service, reopen, in_state, status):
    node = in_state(status)
    if status is S.IN_PROGRESS:
        service.record_results(node.node_id, {"loss": 2.5})
    partial = node.results
    service.abandon(node.node_id, "  diverged  ")
    again = reopen().get_node(node.node_id)
    assert (again.status, again.abandon_reason) == (S.ABANDONED, "diverged")
    assert again.results == partial
    assert again.executed_at is None


@pytest.mark.parametrize("reason", ["", "  \n"])
def test_tc16_abandon_needs_a_reason(service, in_state, reason):
    node = in_state(S.IN_PROGRESS)
    with pytest.raises(MissingReasonError):
        service.abandon(node.node_id, reason)
    assert node.status is S.IN_PROGRESS


@pytest.mark.parametrize("status", list(S))
def test_tc29_notes_can_be_edited_in_any_state(service, reopen, in_state, status):
    node = in_state(status)
    service.edit_notes(node.node_id, "Later insight")
    assert reopen().get_node(node.node_id).notes == "Later insight"


@pytest.mark.parametrize("status", [S.PLANNED, S.IN_PROGRESS])
def test_tc34_reopen_returns_to_the_earlier_state(service, reopen, in_state, status):
    node = in_state(status)
    service.edit_notes(node.node_id, "My notes")
    if status is S.IN_PROGRESS:
        service.record_results(node.node_id, {"loss": 2.5})
    results = node.results
    service.abandon(node.node_id, "No GPU")
    assert node.abandoned_from is status
    after_restart = reopen()
    after_restart.reopen(node.node_id)
    again = reopen().get_node(node.node_id)
    assert (again.status, again.results) == (status, results)
    assert (again.abandon_reason, again.abandoned_from, again.can_reopen) == ("", None, False)
    assert again.notes == "My notes\n\nAbandoned earlier: No GPU"


@pytest.mark.parametrize("status", [S.PLANNED, S.IN_PROGRESS, S.COMPLETED])
def test_tc35_only_an_abandoned_run_can_be_reopened(service, in_state, status):
    node = in_state(status)
    assert not node.can_reopen
    with pytest.raises(InvalidTransitionError):
        service.reopen(node.node_id)
    assert (node.status, node.notes) == (status, "")


def test_tc35_reopening_does_not_unlock_parameters(service, in_state):
    node = in_state(S.IN_PROGRESS)
    service.abandon(node.node_id, "No GPU")
    service.reopen(node.node_id)
    with pytest.raises(ParametersLockedError):
        service.edit_plan(node.node_id, "Changed", {"lr": 9})
    service.record_results(node.node_id, {"accuracy": 0.9})
    service.complete(node.node_id)
    assert node.status is S.COMPLETED


@pytest.mark.parametrize("status", list(S))
def test_tc36_labels_in_any_state(service, reopen, in_state, status):
    node = in_state(status)
    service.edit_labels(node.node_id, ("best", "v2", "Best"))
    assert reopen().get_node(node.node_id).labels == ("best", "v2")


@pytest.mark.parametrize("label", ["", "two words", "a,b", "a=b", 'quo"te', 3])
def test_tc36_a_label_is_one_word(service, in_state, label):
    node = in_state(S.PLANNED)
    service.edit_labels(node.node_id, ("best",))
    with pytest.raises(ValidationError):
        service.edit_labels(node.node_id, ("other", label))
    assert node.labels == ("best",)
