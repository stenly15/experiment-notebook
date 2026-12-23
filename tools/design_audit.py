"""Cross-check the design documents against each other.

Usage: python tools/design_audit.py
Exit code 0 means no mismatch. The parser is reused by TC-30 to compare the class diagram
with the code.
"""

from __future__ import annotations

import re
import sys
from pathlib import Path

DESIGN = Path(__file__).resolve().parent.parent / "design"
UTILITIES = {"values", "git_link"}  # modules with functions, drawn as <<utility>>


def split_args(text: str) -> list[str]:
    """Split 'a: dict[str, Any], b: str' at the commas that are not inside brackets."""
    parts, depth, current = [], 0, ""
    for char in text:
        depth += (char in "[(") - (char in "])")
        if char == "," and depth == 0:
            parts.append(current)
            current = ""
        else:
            current += char
    return [p.strip() for p in [*parts, current] if p.strip()]


def parse_class_diagram(path: Path = DESIGN / "04_class_diagram.puml") -> dict:
    """Return {class: {"kind", "bases", "attributes": {name: type}, "methods": {name: signature}}}."""
    classes: dict = {}
    current = None
    for raw in path.read_text(encoding="utf-8").splitlines():
        line = raw.strip()
        head = re.match(r"(abstract class|class|enum)\s+(\w+)", line)
        if head:
            entry = {"kind": head[1], "bases": [], "attributes": {}, "methods": {}, "literals": []}
            classes[head[2]] = entry
            current = entry if line.endswith("{") else None
            continue
        if line == "}":
            current = None
        elif current is not None and line:
            if current["kind"] == "enum":
                current["literals"].append(line)
                continue
            body = re.sub(r"\{(static|readOnly)\}", "", line.lstrip("+-~# ")).strip()
            method = re.match(r"(\w+)\((.*)\)(?::\s*(.+))?$", body)
            if method:
                current["methods"][method[1]] = {
                    "params": [a.split(":")[0].strip() for a in split_args(method[2])],
                    "types": [a.split(":", 1)[1].strip() for a in split_args(method[2])],
                    "returns": method[3],
                    "static": "{static}" in line,
                }
            else:
                name, kind = body.split(":", 1)
                current["attributes"][name.strip()] = kind.strip()
        inherit = re.match(r"(\w+)\s+<\|--\s+(\w+)", line)
        if inherit:
            classes[inherit[2]]["bases"].append(inherit[1])
    return classes


def audit() -> list[str]:
    problems: list[str] = []
    classes = parse_class_diagram()
    read = lambda name: (DESIGN / name).read_text(encoding="utf-8")
    errors = {c for c, d in classes.items() if d["bases"] == ["NotebookError"]}
    node = classes["ExperimentNode"]

    # 1. Every call in a sequence diagram exists in the class diagram, with the same parameters.
    diagram = ""
    called: set[tuple[str, str]] = set()
    for line in read("06_sequence_diagrams.puml").splitlines():
        if line.startswith("@startuml"):
            diagram = line.split()[1]
        call = re.match(r"\s*(\w+) -> (\w+) : ~?(\w+)\((.*)\)\s*$", line)
        if call and call[2] in classes:
            _, target, name, args = call.groups()
            called.add((target, name))
            method = classes[target]["methods"].get(name)
            if method is None:
                problems.append(f"{diagram}: {target}.{name}() is not in the class diagram")
            elif split_args(args) != method["params"]:
                problems.append(
                    f"{diagram}: {target}.{name}({args}) but the class diagram has "
                    f"({', '.join(method['params'])})"
                )
        for error in re.findall(r"\b\w+Error\b", line):
            if error not in errors:
                problems.append(f"{diagram}: {error} is not in the class diagram")

    # 2. Service operations that no sequence diagram shows.
    for name in classes["NotebookService"]["methods"]:
        if name != "__init__" and ("NotebookService", name) not in called:
            problems.append(f"NotebookService.{name}() appears in no sequence diagram")

    # 3. State diagram: same states as the enum, events are methods with the same parameters.
    states: set[str] = set()
    for line in read("05_state_diagram.puml").splitlines():
        arrow = re.match(r"(\S+) --> (\S+)(?: : (.*))?$", line.strip())
        if arrow:
            states |= {s for s in arrow.groups()[:2] if s != "[*]"}
            event = re.match(r"(\w+)\((.*?)\)", arrow[3] or "")
            if event and arrow[1] != "[*]":
                method = node["methods"].get(event[1])
                if method is None:
                    problems.append(f"state diagram: {event[1]}() is not a method of ExperimentNode")
                elif split_args(event[2]) != method["params"]:
                    problems.append(
                        f"state diagram: {event[1]}({event[2]}) but the class diagram has "
                        f"({', '.join(method['params'])})"
                    )
    if states != set(classes["NodeStatus"]["literals"]):
        problems.append("state diagram and NodeStatus list different states")

    # 4. CRC cards name the same core classes.
    crc = set(re.findall(r"^### (\w+)", read("03_crc_cards.md"), re.M))
    core = {c for c, d in classes.items() if d["kind"] == "class" and c not in errors} - UTILITIES
    for name in sorted(crc ^ core):
        problems.append(f"{name} is in only one of: CRC cards, class diagram")

    # 5. Every error is raised in a use case and checked by a test; no unknown errors.
    cases, plan = read("02_use_cases.md"), read("07_test_plan.md")
    for name, text in {"use cases": cases, "test plan": plan, "CRC cards": read("03_crc_cards.md")}.items():
        found = set(re.findall(r"\b[A-Z]\w+Error\b", text)) - {"NotebookError"}
        for error in sorted(errors - found):
            problems.append(f"{error} is missing from the {name}")
        for error in sorted(found - errors):
            problems.append(f"{error} is in the {name} but not in the class diagram")

    # 6. Every use case, exception flow, invariant and persistence rule has a test row.
    covered: set[str] = set()
    for row in re.findall(r"^\| (?:TC|M)-\d+ \| ([^|]+) \|", plan, re.M):
        for part in row.split(","):
            head, *flows = part.split()
            covered.add(head)
            covered |= {f"{head} {flow}" for flow in flows}
    needed = set(re.findall(r"^\| (INV-\d+|P-\d+|Q-\d+) \|", read("01_problem_brief.md"), re.M))
    use_case = ""
    for line in cases.splitlines():
        head = re.match(r"## (UC-\d+)", line)
        if head:
            use_case = head[1]
            needed.add(use_case)
        flow = re.match(r"\s*- (\d[xyz])\.|- \*\*Alternative (\d\w)", line)
        if flow:
            needed.add(f"{use_case} {flow[1] or flow[2]}")
    for item in sorted(needed - covered):
        problems.append(f"{item} has no row in the test plan")

    # 7. Every error in a use case is drawn in the sequence diagram of that use case.
    blocks = re.split(r"^@startuml ", read("06_sequence_diagrams.puml"), flags=re.M)[1:]
    drawn = {f"UC-{b[5:7]}": b for b in blocks}
    for section in re.split(r"^## ", cases, flags=re.M)[1:]:
        name = section[:5]
        for error in sorted(set(re.findall(r"\b\w+Error\b", section))):
            if error not in drawn.get(name, ""):
                problems.append(f"{name} raises {error}, but its sequence diagram does not show it")
    return problems


if __name__ == "__main__":
    found = audit()
    for number, problem in enumerate(found, 1):
        print(f"{number}. {problem}")
    print(f"{len(found)} mismatch(es)")
    sys.exit(1 if found else 0)
