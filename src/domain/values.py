"""Parameter and result values: reading them from text, showing them, checking them."""

from __future__ import annotations

import json
import re
from datetime import date
from typing import Any

from .errors import ValidationError

_INTEGER = re.compile(r"[+-]?(0|[1-9]\d*)")
_FLOAT = re.compile(r"[+-]?(\d+\.\d*|\.\d+|\d+(?=[eE]))([eE][+-]?\d+)?")
_SPECIAL_FLOAT = re.compile(r"[+-]?(nan|inf)", re.IGNORECASE)
# YAML 1.1 reads 1e-4 and 1.5e3 as text, although every researcher means a number.
_EXPONENT = re.compile(r"[+-]?\d+(\.\d*)?[eE][+-]?\d+")
_LABEL = re.compile(r"""[^\s,<>="']+""")
_NAME = re.compile(r"""[^\s=<>!:"']+""")


def parse_scalar(text: str) -> Any:
    """Turn typed text into a number, true/false, a list, or else plain text."""
    text = text.strip()
    if _INTEGER.fullmatch(text):
        return int(text)
    if _FLOAT.fullmatch(text) or _SPECIAL_FLOAT.fullmatch(text):
        return float(text)
    if text.lower() in ("true", "false"):
        return text.lower() == "true"
    if text.lower() == "none":
        return None
    if text[:1] in ("[", "{", '"'):
        try:
            return json.loads(text)
        except json.JSONDecodeError:
            inner = text[1:-1]
            if text.startswith("[") and text.endswith("]") and not set(inner) & set('[]{}"'):
                return [parse_scalar(item) for item in inner.split(",") if item.strip()]
    return text


def format_scalar(value: Any) -> str:
    """Show a value so that `parse_scalar` reads the same value back."""
    if value is None:
        return "none"
    if isinstance(value, bool):
        return "true" if value else "false"
    if isinstance(value, (list, dict)):
        return json.dumps(value, ensure_ascii=False)
    if isinstance(value, str):
        looks_different = "\n" in value or parse_scalar(value) != value
        return json.dumps(value, ensure_ascii=False) if looks_different else value
    return repr(value)


def clean_properties(properties: dict[str, Any]) -> dict[str, Any]:
    """Return a checked, independent copy of a parameter or result dictionary."""
    if not isinstance(properties, dict):
        raise ValidationError("Parameters and results must be name-value pairs.")
    cleaned: dict[str, Any] = {}
    for name, value in properties.items():
        if not isinstance(name, str) or not _NAME.fullmatch(name):
            raise ValidationError(
                f"'{name}' cannot be used as a name. Use one word without spaces, quotes or "
                "the signs = < > ! : (for example learning_rate)."
            )
        cleaned[name] = _clean_value(name, value)
    return cleaned


def clean_labels(labels: tuple[str, ...]) -> tuple[str, ...]:
    """Return the labels without duplicates; upper and lower case count as the same (INV-9)."""
    cleaned: dict[str, str] = {}
    for label in labels:
        if not isinstance(label, str) or not _LABEL.fullmatch(label):
            raise ValidationError(
                f"'{label}' cannot be a label. Use one word, for example best or needs-check."
            )
        cleaned.setdefault(label.casefold(), label)
    return tuple(cleaned.values())


def _clean_value(name: str, value: Any) -> Any:
    if isinstance(value, str):
        return float(value) if _EXPONENT.fullmatch(value) else value
    if value is None or isinstance(value, (bool, int, float)):
        return value
    if isinstance(value, date):
        return value.isoformat()
    if isinstance(value, (list, tuple)):
        return [_clean_value(name, item) for item in value]
    if isinstance(value, dict):
        return {str(key): _clean_value(name, item) for key, item in value.items()}
    raise ValidationError(f"The value of '{name}' cannot be stored as plain text.")
