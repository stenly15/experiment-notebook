"""NodeStorageRepository: one Markdown file with YAML frontmatter per experiment."""

from __future__ import annotations

import os
from contextlib import suppress
from datetime import datetime
from pathlib import Path
from typing import Any

import yaml

from .errors import NotebookError, StorageError, ValidationError
from .graph import ExperimentGraph
from .node import ExperimentNode, NodeStatus

_FENCE = "---"


class NodeStorageRepository:
    """Reads and writes the notebook folder. Knows the file format; decides nothing else."""

    def __init__(self, folder: Path) -> None:
        self._folder = Path(folder)
        self._load_issues: list[str] = []

    @property
    def folder(self) -> Path:
        return self._folder

    @property
    def load_issues(self) -> tuple[str, ...]:
        """What the last `load_graph` had to skip or could not connect."""
        return tuple(self._load_issues)

    def save(self, node: ExperimentNode) -> None:
        """Write `<node_id>.md` in one step, so a crash cannot leave half a file (P-1, P-3)."""
        target = self._folder / f"{node.node_id}.md"
        draft = self._folder / f".{node.node_id}.md.tmp"
        try:
            self._folder.mkdir(parents=True, exist_ok=True)
            draft.write_text(_to_text(node), encoding="utf-8", newline="\n")
            os.replace(draft, target)
        except OSError as error:
            with suppress(OSError):
                draft.unlink(missing_ok=True)
            raise StorageError(f"{target.name} could not be saved: {error}") from error

    def load_graph(self) -> ExperimentGraph:
        """Read every file and rebuild the graph (UC-06). Bad files are reported, not changed (P-4)."""
        self._load_issues = []
        graph = ExperimentGraph()
        for path in self._files():
            try:
                graph.add_node(_from_text(path.stem, path.read_text(encoding="utf-8-sig")))
            except (NotebookError, OSError, UnicodeDecodeError) as error:
                self._load_issues.append(f"{path.name} was skipped: {error}")
        loaded = {node.node_id for node in graph.nodes}
        for node in graph.nodes:
            for parent_id in node.parent_ids:
                if parent_id not in loaded:
                    self._load_issues.append(
                        f"{node.node_id} names the parent {parent_id}, which is not loaded."
                    )
        return graph

    def stored_ids(self) -> set[str]:
        """Ids taken on disk, including files that could not be read (INV-8)."""
        return {path.stem for path in self._files()}

    def _files(self) -> list[Path]:
        try:
            return sorted(self._folder.glob("*.md"))
        except OSError as error:
            raise StorageError(f"The folder {self._folder} cannot be read: {error}") from error


def _to_text(node: ExperimentNode) -> str:
    record: dict[str, Any] = {
        "node_id": node.node_id,
        "title": node.title,
        "status": node.status.value,
        "created_at": node.created_at.isoformat(),
        "executed_at": node.executed_at.isoformat() if node.executed_at else None,
        "labels": list(node.labels),
        "parent_ids": list(node.parent_ids),
        "parameters": node.parameters,
        "results": node.results,
    }
    if node.abandon_reason:
        record["abandon_reason"] = node.abandon_reason
    if node.abandoned_from:
        record["abandoned_from"] = node.abandoned_from.value
    if node.code_version:
        record["code_version"] = node.code_version
    header = yaml.safe_dump(record, sort_keys=False, allow_unicode=True, width=1000)
    body = f"\n{node.notes}\n" if node.notes else ""
    return f"{_FENCE}\n{header}{_FENCE}\n{body}"


def _from_text(expected_id: str, text: str) -> ExperimentNode:
    header, notes = _split(text)
    try:
        record = yaml.safe_load(header)
    except yaml.YAMLError as error:
        mark = getattr(error, "problem_mark", None)
        where = f" near line {mark.line + 2}" if mark else ""  # +2: counts from 0, after the fence
        raise ValidationError(f"the YAML frontmatter cannot be read{where}") from error
    if not isinstance(record, dict):
        raise ValidationError("the YAML frontmatter is not a list of properties")
    if record.get("node_id") != expected_id:
        raise ValidationError(f"its node_id is {record.get('node_id')!r}, not the file name")
    status = _to_status(record.get("status"))
    abandoned_from = record.get("abandoned_from")
    if abandoned_from is None and status is NodeStatus.ABANDONED:
        # Files from before reopening existed. IN_PROGRESS keeps the parameters locked.
        abandoned_from = NodeStatus.IN_PROGRESS.value
    executed_at = record.get("executed_at")
    return ExperimentNode.restore(
        node_id=expected_id,
        title=record.get("title"),
        created_at=_to_time("created_at", record.get("created_at")),
        parameters=record.get("parameters") or {},
        notes=notes,
        parent_ids=_to_tuple(record, "parent_ids"),
        status=status,
        results=record.get("results") or {},
        executed_at=None if executed_at is None else _to_time("executed_at", executed_at),
        abandon_reason=str(record.get("abandon_reason") or ""),
        abandoned_from=None if abandoned_from is None else _to_status(abandoned_from),
        labels=_to_tuple(record, "labels"),
        code_version=str(record.get("code_version") or ""),
    )


def _to_status(value: Any) -> NodeStatus:
    try:
        return NodeStatus(value)
    except ValueError:
        raise ValidationError(f"{value!r} is not a status") from None


def _to_tuple(record: dict[str, Any], name: str) -> tuple[Any, ...]:
    value = record.get(name) or []
    if not isinstance(value, list):
        raise ValidationError(f"{name} is not a list")
    return tuple(value)


def _split(text: str) -> tuple[str, str]:
    """Separate the frontmatter from the notes at the first two `---` lines."""
    first, *lines = text.split("\n")
    if first.rstrip() != _FENCE:
        raise ValidationError("it does not start with YAML frontmatter")
    for number, line in enumerate(lines):
        if line.rstrip() == _FENCE:
            notes = "\n".join(lines[number + 1 :])
            return "\n".join(lines[:number]), notes.removeprefix("\n").removesuffix("\n")
    raise ValidationError("the YAML frontmatter is not closed with ---")


def _to_time(name: str, value: Any) -> datetime:
    """Accept the quoted form that `save` writes and the bare form that people type."""
    try:
        time = datetime.fromisoformat(value.isoformat() if hasattr(value, "isoformat") else value)
    except (TypeError, ValueError):
        raise ValidationError(f"{name} is not a date and time: {value!r}") from None
    return time if time.tzinfo else time.astimezone()
