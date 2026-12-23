"""TC-30: the class diagram and the code say the same thing."""

from __future__ import annotations

import inspect
import pkgutil
from importlib import import_module

import pytest
from design_audit import UTILITIES, audit, parse_class_diagram

import src.domain as domain

DIAGRAM = parse_class_diagram()
MODULES = [
    import_module(f"src.domain.{info.name}") for info in pkgutil.iter_modules(domain.__path__)
]
CODE_CLASSES = {
    name: cls
    for module in MODULES
    for name, cls in inspect.getmembers(module, inspect.isclass)
    if cls.__module__ == module.__name__
}
MODELED = {name for name in DIAGRAM if name not in UTILITIES}


def test_tc30_design_documents_agree_with_each_other():
    assert audit() == []


def test_tc30_same_classes():
    assert set(CODE_CLASSES) == MODELED


def test_tc30_same_statuses():
    assert [s.name for s in domain.NodeStatus] == DIAGRAM["NodeStatus"]["literals"]


def test_tc30_same_errors():
    for name, entry in DIAGRAM.items():
        if entry["bases"]:
            assert [base.__name__ for base in CODE_CLASSES[name].__bases__] == entry["bases"]


def signature(function):
    """Names, types and return type as written in the source."""
    parameters = [
        p for p in inspect.signature(function).parameters.values() if p.name not in ("self", "cls")
    ]
    returns = inspect.signature(function).return_annotation
    return [p.name for p in parameters], [p.annotation for p in parameters], returns


CORE = [n for n in sorted(MODELED) if DIAGRAM[n]["methods"] or DIAGRAM[n]["attributes"]]


@pytest.mark.parametrize("name", CORE)
def test_tc30_same_methods_and_attributes(name):
    cls, entry = CODE_CLASSES[name], DIAGRAM[name]
    fields = {k: v for k, v in cls.__dict__.get("__annotations__", {}).items()}
    properties, methods = dict(fields), {}
    for member, value in cls.__dict__.items():
        if isinstance(value, property):
            properties[member] = value.fget.__annotations__["return"]
        elif isinstance(value, (classmethod, staticmethod)):
            methods[member] = value.__func__
        elif inspect.isfunction(value):
            methods[member] = value
    generated = {"__init__", "__eq__", "__hash__", "__repr__", "__setattr__", "__delattr__", "__replace__"}
    public = {
        m for m in methods if not m.startswith("_") or (m == "__init__" and m in entry["methods"])
    } - (generated if fields else set())
    modeled_private = {m for m in entry["methods"] if m.startswith("_") and m != "__init__"}
    assert public | modeled_private == set(entry["methods"])
    assert properties == entry["attributes"]
    for method, expected in entry["methods"].items():
        names, types, returns = signature(methods[method])
        assert (names, types) == (expected["params"], expected["types"]), method
        assert returns == (expected["returns"] or "None"), method


@pytest.mark.parametrize("name", sorted(UTILITIES))
def test_tc30_same_utility_functions(name):
    module = import_module(f"src.domain.{name}")
    public = {
        n for n, f in inspect.getmembers(module, inspect.isfunction)
        if f.__module__ == module.__name__ and not n.startswith("_")
    }
    assert public == set(DIAGRAM[name]["methods"])
    for function, expected in DIAGRAM[name]["methods"].items():
        assert signature(getattr(module, function)) == (
            expected["params"], expected["types"], expected["returns"]
        )
