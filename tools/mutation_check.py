"""Disable each guard in turn, in a temporary copy, and check that the tests notice.

Usage: python tools/mutation_check.py
"""

from __future__ import annotations

import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent

# Guard, file, the condition that protects it, and the condition that never fires.
MUTATIONS = [
    ("INV-1 link closes a cycle", "graph.py", "if self.would_create_cycle(parent_id, child_id):", "if False:"),
    ("INV-1 cycle in the files", "graph.py", "if node.node_id in node.parent_ids or any(", "if False and any("),
    ("INV-2 results before completing", "node.py", "if not self._results:", "if False:"),
    ("INV-2 stored without results", "node.py", "if status is NodeStatus.COMPLETED and not results:", "if False:"),
    ("INV-3 parameters locked", "node.py", "if not self.can_edit_plan:", "if False:"),
    ("INV-3 parameters are copies", "node.py", "return deepcopy(self._parameters)", "return self._parameters"),
    ("INV-4 results locked", "node.py", "if not self.can_record_results:", "if False:"),
    ("INV-5 state transitions", "node.py", "if not self.can_transition_to(target):", "if False:"),
    ("INV-5 reopen only if abandoned", "node.py", "if self._abandoned_from is None:", "if False:"),
    ("INV-5 back to the earlier state", "node.py", "self._status = self._abandoned_from", "self._status = NodeStatus.PLANNED"),
    ("INV-6 reason to abandon", "node.py", "if not reason.strip():", "if False:"),
    ("INV-7 child inherits", "node.py", "{**self.parameters, **clean_properties(overrides)}", "clean_properties(overrides)"),
    ("INV-8 ids of unreadable files", "graph.py", "set(self._nodes) | reserved", "set(self._nodes)"),
    ("INV-9 label is one word", "values.py", "if not isinstance(label, str) or not _LABEL.fullmatch(label):", "if False:"),
    ("INV-10 code version stored", "node.py", "self._code_version = code_version", "pass"),
    ("UC-01 blank title", "node.py", "if not title:", "if False:"),
    ("UC-01 parameter names", "values.py", "if not isinstance(name, str) or not _NAME.fullmatch(name):", "if False:"),
    ("P-3 return to disk state", "service.py", "self._graph = self._repository.load_graph()\n            raise", "raise"),
    ("P-5 safe YAML", "repository.py", "yaml.safe_load(header)", "yaml.unsafe_load(header)"),
]


def main() -> int:
    survived = 0
    print(f"{'Disabled guard':<36}{'Result':<12}Tests that failed")
    for name, file, guard, replacement in MUTATIONS:
        with tempfile.TemporaryDirectory() as folder:
            copy = Path(folder) / "project"
            shutil.copytree(ROOT, copy, ignore=shutil.ignore_patterns(".git", ".venv", "__pycache__"))
            target = copy / "src" / "domain" / file
            source = target.read_text(encoding="utf-8")
            if source.count(guard) != 1:
                sys.exit(f"{name}: the guard was not found exactly once in {file}")
            target.write_text(source.replace(guard, replacement), encoding="utf-8")
            run = subprocess.run(
                [sys.executable, "-m", "pytest", "-q", "-p", "no:cacheprovider"],
                cwd=copy, capture_output=True, text=True, check=False,
            )
        failed = sorted({f"TC-{n}" for n in re.findall(r"^FAILED .*?test_tc(\d+)", run.stdout, re.M)})
        survived += not failed
        print(f"{name:<36}{'caught' if failed else 'NOT CAUGHT':<12}{', '.join(failed)}")
    print(f"{len(MUTATIONS) - survived} of {len(MUTATIONS)} caught")
    return 1 if survived else 0


if __name__ == "__main__":
    sys.exit(main())
