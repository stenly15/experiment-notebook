"""Convert between the text a researcher types (`name = value` lines) and a dictionary."""

from __future__ import annotations

from typing import Any

from src.domain import ValidationError, format_scalar, parse_scalar


def to_text(properties: dict[str, Any]) -> str:
    return "\n".join(f"{name} = {format_scalar(value)}" for name, value in properties.items())


def from_text(text: str) -> dict[str, Any]:
    properties: dict[str, Any] = {}
    for number, line in enumerate(text.splitlines(), 1):
        if not line.strip():
            continue
        name, equals, value = line.partition("=")
        name = name.strip()
        if not equals:
            raise ValidationError(f"Line {number}: write it as name = value.")
        if name in properties:
            raise ValidationError(f"Line {number}: {name} is already given above.")
        properties[name] = parse_scalar(value)
    return properties
