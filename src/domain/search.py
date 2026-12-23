"""Searching: the typed query, its conditions, and the engine that applies them."""

from __future__ import annotations

import operator as op
import re
from dataclasses import dataclass
from typing import Any

from .errors import InvalidQueryError, ValidationError
from .node import ExperimentNode, NodeStatus
from .values import clean_labels, format_scalar, parse_scalar

_COMPARE = {"<": op.lt, "<=": op.le, ">": op.gt, ">=": op.ge}
_TOKEN = re.compile(r'(?:[^\s"]|"[^"]*")+')
_CONDITION = re.compile(r"""(?:(param|result)\.)?([^\s=<>!:"']+)(<=|>=|!=|==|=|<|>)(.+)""")


@dataclass(frozen=True)
class PropertyFilter:
    """One condition on a parameter or result. `scope` is 'param', 'result' or 'any'."""

    scope: str
    key: str
    operator: str
    value: Any

    def matches(self, node: ExperimentNode) -> bool:
        """True if the node has the property and its value meets the condition (UC-06)."""
        places = {"param": [node.parameters], "result": [node.results]}.get(
            self.scope, [node.parameters, node.results]
        )
        return any(self._holds(place[self.key]) for place in places if self.key in place)

    def _holds(self, actual: Any) -> bool:
        if self.operator in _COMPARE:
            return _is_number(actual) and _COMPARE[self.operator](actual, self.value)
        return _same(actual, self.value) == (self.operator == "=")


@dataclass(frozen=True)
class SearchCriteria:
    """All conditions of one search. An empty set of criteria matches every node."""

    keywords: tuple[str, ...] = ()
    statuses: frozenset[NodeStatus] = frozenset()
    filters: tuple[PropertyFilter, ...] = ()
    labels: frozenset[str] = frozenset()

    @classmethod
    def parse(cls, query: str) -> SearchCriteria:
        """Read a typed query such as `label:best lr<=0.01 "early stopping"` (UC-06)."""
        if query.count('"') % 2:
            raise InvalidQueryError('A quotation mark (") is not closed.')
        keywords: list[str] = []
        statuses: set[NodeStatus] = set()
        filters: list[PropertyFilter] = []
        labels: set[str] = set()
        for token in _TOKEN.findall(query):
            if token.startswith('"'):
                keywords.append(token.replace('"', ""))
            elif token.lower().startswith("status:"):
                statuses |= {_parse_status(name) for name in token[7:].split(",")}
            elif token.lower().startswith("label:"):
                labels.add(_parse_label(token[6:]))
            elif re.search("[<>=]", token):
                filters.append(_parse_condition(token))
            else:
                keywords.append(token.replace('"', ""))
        words = tuple(keyword for keyword in keywords if keyword.strip())
        return cls(words, frozenset(statuses), tuple(filters), frozenset(labels))


class GraphSearchEngine:
    """Finds the nodes that meet every condition."""

    def search(
        self, nodes: tuple[ExperimentNode, ...], criteria: SearchCriteria
    ) -> list[ExperimentNode]:
        """Return the matching nodes in the order given (UC-06)."""
        return [node for node in nodes if self._matches(node, criteria)]

    def _matches(self, node: ExperimentNode, criteria: SearchCriteria) -> bool:
        if criteria.statuses and node.status not in criteria.statuses:
            return False
        if not criteria.labels <= {label.casefold() for label in node.labels}:
            return False
        if not all(condition.matches(node) for condition in criteria.filters):
            return False
        text = _full_text(node)
        return all(keyword.casefold() in text for keyword in criteria.keywords)


def _full_text(node: ExperimentNode) -> str:
    """Everything a researcher can read on a node: id, title, labels, notes, reason, code
    version, names and values.
    """
    properties = [
        f"{name} {format_scalar(value)}"
        for name, value in [*node.parameters.items(), *node.results.items()]
    ]
    parts = [node.node_id, node.title, *node.labels, node.notes, node.abandon_reason]
    parts += [node.code_version, *properties]
    return "\n".join(parts).casefold()


def _parse_status(name: str) -> NodeStatus:
    try:
        return NodeStatus(name.lower().replace("-", "_"))
    except ValueError:
        options = ", ".join(status.value for status in NodeStatus)
        raise InvalidQueryError(f"'{name}' is not a status. Use one of: {options}.") from None


def _parse_label(name: str) -> str:
    try:
        return clean_labels((name,))[0].casefold()
    except ValidationError:
        raise InvalidQueryError("Write the label after label: (for example label:best).") from None


def _parse_condition(token: str) -> PropertyFilter:
    match = _CONDITION.fullmatch(token)
    if not match:
        raise InvalidQueryError(
            f"'{token}' is not a complete condition. Write it like lr<0.01, or put it in "
            "quotation marks to search for the text."
        )
    scope, key, operator, raw = match.groups()
    value = parse_scalar(raw)
    if operator in _COMPARE and not _is_number(value):
        raise InvalidQueryError(f"'{token}' needs a number after {operator}.")
    return PropertyFilter(scope or "any", key, "=" if operator == "==" else operator, value)


def _is_number(value: Any) -> bool:
    return isinstance(value, (int, float)) and not isinstance(value, bool)


def _same(left: Any, right: Any) -> bool:
    if _is_number(left) and _is_number(right):
        return left == right
    return format_scalar(left).casefold() == format_scalar(right).casefold()
