"""TC-31 and TC-32: the interface stays thin, and the graph text is safe and complete."""

from __future__ import annotations

import ast
import re
from pathlib import Path

import pytest

from src.domain import NodeStatus, ValidationError
from src.ui.app import host
from src.ui.forms import from_text, to_labels, to_text
from src.ui.mermaid_view import to_mermaid

ROOT = Path(__file__).resolve().parent.parent
UI_FILES = sorted((ROOT / "src" / "ui").glob("*.py"))
CHANGES_A_NODE = {
    "edit_plan", "edit_notes", "start", "record_results", "complete", "abandon", "branch_child",
    "restore", "add_node", "add_link", "remove_link", "save", "reopen", "edit_labels",
}


@pytest.mark.parametrize("path", UI_FILES, ids=lambda p: p.name)
def test_tc31_ui_changes_nodes_only_through_the_service(path):
    tree = ast.parse(path.read_text(encoding="utf-8"))
    for item in ast.walk(tree):
        if isinstance(item, ast.Import):
            assert not {a.name.split(".")[0] for a in item.names} & {"yaml", "os", "shutil", "io"}
        if isinstance(item, ast.ImportFrom):
            assert item.module.split(".")[0] not in {"yaml", "os", "shutil", "io"}
            assert not item.module.startswith("src.domain."), "use the public domain package"
        if isinstance(item, ast.Call):
            called = item.func
            if isinstance(called, ast.Name):
                assert called.id not in {"open", "ExperimentGraph", "GraphSearchEngine"}
            if isinstance(called, ast.Attribute):
                assert called.attr not in {"write_text", "read_text", "unlink"}
                assert not called.attr.startswith(("_attach", "_detach"))
                if called.attr in CHANGES_A_NODE:
                    assert ast.unparse(called.value) == "self.service", ast.unparse(item)
        if isinstance(item, (ast.Assign, ast.AugAssign)):
            targets = item.targets if isinstance(item, ast.Assign) else [item.target]
            for target in targets:
                assert not ast.unparse(target).startswith("node."), ast.unparse(item)


def test_tc31_domain_does_not_know_the_interface():
    for path in (ROOT / "src" / "domain").glob("*.py"):
        text = path.read_text(encoding="utf-8")
        assert "nicegui" not in text
        assert "src.ui" not in text


def test_tc32_graph_text_has_every_node_edge_and_status(service, in_state):
    for status in NodeStatus:
        in_state(status)
    service.branch_experiment("exp-003", "Child", {"lr": 0.01})
    text = to_mermaid(service.nodes, highlighted=["exp-001"], selected="exp-005")
    assert text.startswith("flowchart TD")
    for number, node in enumerate(service.nodes):
        assert re.search(rf'^n{number}\[".*"\]:::{node.status.value}$', text, re.M)
    assert re.search(r"^n2 -->\|.*0\.1 → 0\.01.*\| n4$", text, re.M)
    assert "class n1,n2,n3,n4 faded" in text
    assert "class n4 selected" in text


def test_tc32_awkward_titles_are_escaped(service):
    service.plan_experiment('end "]; click <script>alert(1)</script> #35; 漢字', {})
    line = to_mermaid(service.nodes).splitlines()[1]
    inner = line.removeprefix('n0["<b>').removesuffix('"]:::planned').split("</b>")[0]
    assert not set(inner) & set('"<>[]()')
    assert "漢字" in inner


def test_tc32_missing_parent_draws_no_edge(service, folder, reopen):
    service.plan_experiment("A", {})
    service.branch_experiment("exp-001", "B", {})
    (folder / "exp-001.md").unlink()
    assert "-->" not in to_mermaid(reopen().nodes)


def test_tc32_form_text_round_trip():
    values = {"lr": 1e-05, "name": "a = b", "on": True, "sizes": [1, 2], "id": "007"}
    assert from_text(to_text(values)) == values
    assert from_text("\n lr=0.1 \n\n") == {"lr": 0.1}
    for bad in ("lr 0.1", "lr = 1\nlr = 2"):
        with pytest.raises(ValidationError):
            from_text(bad)


def test_tc36_labels_are_typed_as_words():
    assert to_labels(" best, needs-check  v2 ") == ("best", "needs-check", "v2")
    assert to_labels("  ") == ()


def test_tc41_open_to_the_network_only_on_request():
    assert host(network=False) == "127.0.0.1"
    assert host(network=True) == "0.0.0.0"


def test_every_row_of_the_test_plan_has_a_test():
    plan = (ROOT / "design" / "07_test_plan.md").read_text(encoding="utf-8")
    planned = set(re.findall(r"^\| TC-(\d+) \|", plan, re.M))
    code = "".join(p.read_text(encoding="utf-8") for p in (ROOT / "tests").glob("test_*.py"))
    assert set(re.findall(r"def test_tc(\d+)_", code)) == planned
