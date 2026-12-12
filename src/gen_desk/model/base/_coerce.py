"""Path: src/gen_desk/model/base/_coerce.py

Shared internal coercion and JSON parsing helpers for gen_desk.model.base.

Operational Role:
    Centralizes optional token-style string cleaning (delegating to
    gda.util.text.clean_string), uniform required/optional enum coercion
    (delegating to gda.core.enums.coerce_enum), typed AtomID/UUIDv4Str
    coercion, and deterministic JSON payload parsing for Tier 2 and Tier 3
    models without production type-ignore suppressions.

Functions:
    coerce_optional_str: Token-style string cleaner returning None on blanks.
    coerce_model_enum: Required Enum coercer with uniform ModelFormatError.
    coerce_optional_enum: Optional Enum coercer returning None when absent.
    coerce_id: Required typed AtomID/UUIDv4Str coercer.
    coerce_optional_id: Optional typed AtomID/UUIDv4Str coercer.
    parse_json_payload: Deterministic JSON parser wrapping decode errors.
"""

from __future__ import annotations

import json
from enum import Enum
from typing import Any

from gen_desk.core.enums import coerce_enum
from gen_desk.core.errors import ModelFormatError
from gen_desk.model.atom.id import AtomID, UUIDv4Str
from gen_desk.util.text import clean_string

__version__ = "1.1.1+build.1"

__all__ = [
    "coerce_id",
    "coerce_model_enum",
    "coerce_optional_enum",
    "coerce_optional_id",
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


def coerce_optional_enum[E: Enum](
    enum_cls: type[E],
    value: E | str | None,
    field_name: str,
) -> E | None:
    """Coerce an optional enum member or string token into enum_cls, or return None."""
    if value is None:
        return None
    return coerce_model_enum(enum_cls, value, field_name=field_name)


def coerce_id[TID: AtomID | UUIDv4Str](value: TID | str, id_cls: type[TID]) -> TID:
    """Coerce a required typed AtomID/UUIDv4Str instance or string token into id_cls."""
    if isinstance(value, id_cls):
        return value
    return id_cls(str(value).strip())


def coerce_optional_id[TID: AtomID | UUIDv4Str](
    value: TID | str | None,
    id_cls: type[TID],
) -> TID | None:
    """Coerce an optional typed AtomID/UUIDv4Str or string token into id_cls, or return None."""
    if value is None:
        return None
    return coerce_id(value, id_cls)


def parse_json_payload(raw_json: str, model_name: str) -> Any:
    """Parse a JSON string for a base model, raising ModelFormatError on failure."""
    try:
        return json.loads(raw_json)
    except Exception as exc:
        raise ModelFormatError(
            f"Failed to parse {model_name} JSON string: {exc}",
            error_code="ERR_MODEL_FORMAT",
        ) from exc
