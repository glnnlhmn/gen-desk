"""Path: src/gen_desk/model/source/enumerated/base.py

Foundational enumerated and tabulated archival roll domain entity model.

Operational Role:
    Extends SourceRecord composite to represent systematic, tabulated archival
    rolls (census schedules, tax assessments, voter registers, and city directories).
    Enforces jurisdiction hygiene, enumeration year tracking, transcript linking,
    guarded evolve() coercion, and canonical dictionary/JSON serialization.

Classes:
    EnumeratedRollRecord: Base evidentiary composite for tabulated archival rolls.
"""

from __future__ import annotations

import dataclasses
from collections.abc import Callable
from enum import Enum
from typing import Any, Self

from pydantic import ConfigDict, Field
from pydantic.dataclasses import dataclass

from gen_desk.core.enums import coerce_enum
from gen_desk.core.enums.fiscal import (
    CitizenshipStatus,
    HomeOwnership,
    ResidentialStatus,
    TaxpayerClassification,
)
from gen_desk.core.enums.sources import SourceRecordCategory, SourceRecordType
from gen_desk.core.errors import ModelFormatError
from gen_desk.model.atom.id import (
    IndividualID,
    LocationID,
    RepositoryID,
    SourceID,
    TranscriptID,
)
from gen_desk.model.atom.urn import ArchivalURN, CensusUrn, SourceURN
from gen_desk.model.atom.year import HistoricalYear
from gen_desk.model.base._coerce import (
    coerce_id,
    coerce_optional_id,
    parse_json_payload,
)
from gen_desk.model.base.audit import AuditStamp
from gen_desk.model.base.source import SourceRecord

__version__ = "1.0.1+build.1"

__all__ = [
    "EnumeratedRollRecord",
    "coerce_field_value",
    "serialize_primitive_value",
    "validate_schedule_year_bounds",
]

_ENUM_TYPES: dict[str, type[Enum]] = {
    "SourceRecordCategory": SourceRecordCategory,
    "SourceRecordType": SourceRecordType,
    "CitizenshipStatus": CitizenshipStatus,
    "HomeOwnership": HomeOwnership,
    "ResidentialStatus": ResidentialStatus,
    "TaxpayerClassification": TaxpayerClassification,
}

_ATOM_WRAPPERS: dict[str, type[Any]] = {
    "SourceID": SourceID,
    "IndividualID": IndividualID,
    "LocationID": LocationID,
    "TranscriptID": TranscriptID,
    "RepositoryID": RepositoryID,
    "CensusUrn": CensusUrn,
    "SourceURN": SourceURN,
}


# ==============================================================================
# 1. SERIALIZATION, COERCION & VALIDATION HELPERS
# ==============================================================================


def serialize_primitive_value(val: Any) -> Any:
    """Recursively convert GDA atoms, enums, and nested containers into JSON-safe primitives."""
    if isinstance(val, Enum):
        return val.value
    if val is None or isinstance(val, (bool, int, float, str)):
        return val
    if isinstance(val, (list, tuple)):
        return [serialize_primitive_value(item) for item in val]
    if isinstance(val, dict):
        return {str(k): serialize_primitive_value(v) for k, v in val.items()}
    return str(val)


def _coerce_historical_year(raw: HistoricalYear | int) -> HistoricalYear:
    """Coerce a HistoricalYear instance or non-boolean integer year."""
    if isinstance(raw, HistoricalYear):
        return raw
    if isinstance(raw, bool) or not isinstance(raw, int):
        raise ModelFormatError(f"Invalid HistoricalYear payload: '{raw!r}'.")
    return HistoricalYear(raw)


def coerce_field_value(type_str: str, raw: Any) -> Any:
    """Coerce a raw JSON-deserialized value into the target GDA atom or enum type."""
    if raw is None:
        return None

    clean_type = type_str.replace(" | None", "").replace("Optional[", "").rstrip("]").strip()

    atom_cls = _ATOM_WRAPPERS.get(clean_type)
    if atom_cls is not None:
        return raw if isinstance(raw, atom_cls) else atom_cls(str(raw))

    if clean_type == "ArchivalURN":
        return raw if isinstance(raw, ArchivalURN) else ArchivalURN.parse(str(raw))

    if clean_type == "HistoricalYear":
        return _coerce_historical_year(raw)

    enum_cls = _ENUM_TYPES.get(clean_type)
    if enum_cls is not None:
        return coerce_enum(enum_cls, raw, field_name=clean_type)

    return raw


def validate_schedule_year_bounds(
    cls_name: str,
    year: int,
    allowed_years: frozenset[int],
) -> None:
    """Enforce allowed statutory enumeration years for a specialized schedule record."""
    if year not in allowed_years:
        raise ModelFormatError(
            f"{cls_name} enumeration_year must be in {sorted(allowed_years)}, got {year}."
        )


def _sanitize_required_roll_text(
    record: EnumeratedRollRecord,
    field_name: str,
) -> None:
    """Strip and validate a required non-blank string attribute on an enumerated roll."""
    raw_val: str = getattr(record, field_name)
    cleaned = raw_val.strip()
    if not cleaned:
        raise ModelFormatError(
            f"{record.__class__.__name__} '{field_name}' cannot be empty or whitespace.",
            details={"source_id": str(record.source_id)},
        )
    if cleaned != raw_val:
        object.__setattr__(record, field_name, cleaned)


def _sanitize_optional_roll_text(
    record: EnumeratedRollRecord,
    field_name: str,
) -> None:
    """Strip and validate an optional non-blank string attribute when present."""
    raw_val: str | None = getattr(record, field_name)
    if raw_val is None:
        return
    cleaned = raw_val.strip()
    if not cleaned:
        raise ModelFormatError(
            f"{record.__class__.__name__} '{field_name}' cannot be empty or whitespace.",
            details={"source_id": str(record.source_id)},
        )
    if cleaned != raw_val:
        object.__setattr__(record, field_name, cleaned)


_ENUMERATED_EVOLVE_COERCERS: dict[str, Callable[[Any], Any]] = {
    "enumeration_year": _coerce_historical_year,
    "jurisdiction_id": lambda v: coerce_optional_id(v, LocationID),
    "transcript_id": lambda v: coerce_optional_id(v, TranscriptID),
}


# ==============================================================================
# 2. ENUMERATED ROLL BASE RECORD
# ==============================================================================


@dataclass(
    repr=False,
    config=ConfigDict(frozen=True, extra="forbid", strict=True),
    kw_only=True,
)
class EnumeratedRollRecord(SourceRecord):
    """Base evidentiary composite for tabulated and enumerated archival rolls."""

    enumeration_year: HistoricalYear = Field(
        ...,
        description="Calendar year the enumeration, assessment, or directory canvass occurred.",
    )
    jurisdiction_raw: str = Field(
        ...,
        description="Verbatim civil jurisdiction, district, or municipality heading.",
    )
    jurisdiction_id: LocationID | None = Field(
        default=None,
        description="Resolved civil jurisdiction LocationID for the enumerated roll.",
    )
    enumerator_or_assessor_raw: str | None = Field(
        default=None,
        description="Verbatim name of the enumerator, assessor, or compiler.",
    )
    transcript_id: TranscriptID | None = Field(
        default=None,
        description="Decoupled TranscriptID linking verbatim schedule or roll transcription.",
    )

    def __post_init__(self) -> None:
        """Enforce raw jurisdiction and enumerator string hygiene."""
        super().__post_init__()
        _sanitize_required_roll_text(self, "jurisdiction_raw")
        _sanitize_optional_roll_text(self, "enumerator_or_assessor_raw")

    def _coerce_evolve_changes(self, changes: dict[str, Any]) -> dict[str, Any]:
        """Coerce EnumeratedRollRecord-specific fields prior to SourceRecord.evolve()."""
        resolved = super()._coerce_evolve_changes(changes)
        for key, val in list(resolved.items()):
            coercer = _ENUMERATED_EVOLVE_COERCERS.get(key)
            if coercer is not None:
                resolved[key] = coercer(val)
        return resolved

    def to_dict(self) -> dict[str, Any]:
        """Serialize EnumeratedRollRecord and subclass fields to a dictionary."""
        data = super().to_dict()
        for f in dataclasses.fields(self):
            if f.name not in data:
                data[f.name] = serialize_primitive_value(getattr(self, f.name))
        return data

    @classmethod
    def _parse_base_source_kwargs(cls, data: dict[str, Any]) -> dict[str, Any]:
        """Extract and coerce canonical SourceRecord header fields by delegating to SourceRecord."""
        if not isinstance(data, dict):
            raise ModelFormatError(f"{cls.__name__} payload must be a dictionary.")

        required = (
            "source_id",
            "source_urn",
            "record_category",
            "description",
            "repository_id",
            "audit",
        )
        if not all(data.get(key) for key in required):
            raise ModelFormatError(
                f"{cls.__name__} requires source_id, source_urn, record_category, "
                "description, repository_id, and audit."
            )

        audit_payload = data["audit"]
        if not isinstance(audit_payload, (AuditStamp, dict)):
            raise ModelFormatError(f"{cls.__name__} audit must be an AuditStamp or dictionary.")

        raw_urn = data["source_urn"]
        raw_cat = data["record_category"]
        return cls._normalize_base_kwargs(
            source_id=coerce_id(data["source_id"], SourceID),
            source_urn=raw_urn if isinstance(raw_urn, ArchivalURN) else str(raw_urn),
            record_category=(
                raw_cat if isinstance(raw_cat, SourceRecordCategory) else str(raw_cat)
            ),
            description=str(data["description"]),
            repository_id=coerce_id(data["repository_id"], RepositoryID),
            audit=AuditStamp.from_dict(audit_payload),
            media_ids=data.get("media_ids"),
            associated_people=data.get("associated_people"),
            tombstone=data.get("tombstone"),
        )

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> Self:
        """Deserialize a dictionary payload into an immutable EnumeratedRollRecord subclass."""
        kwargs = cls._parse_base_source_kwargs(data)
        base_keys = set(kwargs.keys())

        for f in dataclasses.fields(cls):
            if f.name in base_keys or f.name not in data:
                continue
            kwargs[f.name] = coerce_field_value(str(f.type), data[f.name])

        return cls(**kwargs)

    @classmethod
    def from_json(cls, payload: str) -> Self:
        """Deserialize a JSON string directly into an immutable roll record."""
        return cls.from_dict(parse_json_payload(payload, cls.__name__))

    def __str__(self) -> str:
        return (
            f"{self.__class__.__name__} [{self.record_category.value}] "
            f"{self.jurisdiction_raw} ({self.enumeration_year.value}) - {self.source_urn}"
        )

    def __repr__(self) -> str:
        return (
            f"{self.__class__.__name__}(source_id={self.source_id!r}, "
            f"enumeration_year={self.enumeration_year!r}, "
            f"jurisdiction_raw={self.jurisdiction_raw!r})"
        )
