"""Path: src/gen_desk/model/source/military/_validation.py

Shared internal validation and coercion helpers for military source records.

Operational Role:
    Centralizes MILITARY category enforcement, required/optional raw-string
    sanitization, and non-boolean HistoricalYear coercion across awards,
    casualty, draft, pension, and service source models to keep per-record
    __post_init__ validators under CC <= 10.
"""

from __future__ import annotations

from gen_desk.core.enums.sources import SourceRecordCategory
from gen_desk.core.errors import ModelFormatError
from gen_desk.model.atom.year import HistoricalYear
from gen_desk.model.base.source import SourceRecord

__version__ = "1.0.1+build.1"

__all__ = [
    "coerce_military_year",
    "coerce_optional_military_year",
    "sanitize_optional_military_fields",
    "sanitize_required_military_fields",
    "validate_military_category",
]


def validate_military_category(
    record: SourceRecord,
    expected: SourceRecordCategory = SourceRecordCategory.MILITARY,
) -> None:
    """Enforce that a military source record declares the expected category."""
    if record.record_category is not expected:
        raise ModelFormatError(
            f"{record.__class__.__name__} requires category '{expected.value}', "
            f"got '{record.record_category.value}'."
        )


def sanitize_required_military_fields(
    record: object,
    field_names: tuple[str, ...],
) -> None:
    """Strip and validate required non-blank string attributes on a frozen record."""
    cls_name = record.__class__.__name__
    for field_name in field_names:
        raw_val: str = getattr(record, field_name)
        cleaned = raw_val.strip()
        if not cleaned:
            raise ModelFormatError(f"{cls_name} '{field_name}' cannot be empty or whitespace.")
        if cleaned != raw_val:
            object.__setattr__(record, field_name, cleaned)


def sanitize_optional_military_fields(
    record: object,
    field_names: tuple[str, ...],
) -> None:
    """Strip and validate optional non-blank string attributes when present."""
    cls_name = record.__class__.__name__
    for field_name in field_names:
        raw_val: str | None = getattr(record, field_name)
        if raw_val is None:
            continue
        cleaned = raw_val.strip()
        if not cleaned:
            raise ModelFormatError(f"{cls_name} '{field_name}' cannot be empty or whitespace.")
        if cleaned != raw_val:
            object.__setattr__(record, field_name, cleaned)


def coerce_military_year(raw: HistoricalYear | int) -> HistoricalYear:
    """Coerce a HistoricalYear instance or non-boolean integer year."""
    if isinstance(raw, HistoricalYear):
        return raw
    if isinstance(raw, bool) or not isinstance(raw, int):
        raise ModelFormatError(f"Invalid HistoricalYear payload: '{raw!r}'.")
    return HistoricalYear(raw)


def coerce_optional_military_year(raw: HistoricalYear | int | None) -> HistoricalYear | None:
    """Coerce an optional HistoricalYear instance or non-boolean integer year."""
    if raw is None:
        return None
    return coerce_military_year(raw)
