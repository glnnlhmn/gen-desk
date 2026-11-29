"""Path: src/gda/model/base/_coerce.py

Shared internal coercion and JSON parsing helpers for gda.model.base.

Operational Role:
    Centralizes optional token-style string cleaning (delegating to
    gda.util.text.clean_string), uniform enum coercion (delegating to
    gda.core.enums.coerce_enum), and deterministic JSON payload parsing
    for Tier 1/2 composite value objects.
"""

from __future__ import annotations

import json
from enum import Enum
from typing import Any

from gda.core.enums import coerce_enum
from gda.core.errors import ModelFormatError
from gda.util.text import clean_string

__version__ = "1.0.0+build.1"

__all__ = [
    "coerce_model_enum",
    "coerce_optional_str",
    "parse_json_payload",
]


def coerce_optional_str(value: Any) -> str | None:
    """Trim a string in token style, returning None for None, blanks, or non-strings."""
    return clean_string(value, output_style="token")


def coerce_model_enum[E: Enum](
    enum_cls: type[E],
    value: E | str,
    field_name: str,
) -> E:
    """Coerce an enum member or string token into enum_cls with consistent ModelFormatError."""
    if not isinstance(value, (enum_cls, str)):
        raise ModelFormatError(
            f"Invalid {enum_cls.__name__} type: expected {enum_cls.__name__} or str, "
            f"got {type(value).__name__}.",
            error_code="ERR_MODEL_FORMAT",
            details={field_name: repr(value)},
        )
    try:
        return coerce_enum(enum_cls, value, field_name=field_name)
    except ModelFormatError as err:
        raise ModelFormatError(
            f"Invalid {enum_cls.__name__} value: '{value}'.",
            error_code="ERR_MODEL_FORMAT",
            details={field_name: str(value)},
        ) from err


def parse_json_payload(raw_json: str, model_name: str) -> Any:
    """Parse a JSON string for a base model, raising ModelFormatError on failure."""
    try:
        return json.loads(raw_json)
    except Exception as exc:
        raise ModelFormatError(
            f"Failed to parse {model_name} JSON string: {exc}",
            error_code="ERR_MODEL_FORMAT",
        ) from exc
