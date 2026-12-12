"""Path: src/gen_desk/model/source/enumerated/taxes/base.py

Historical tax assessment and fiscal valuation roll domain models.

Operational Role:
    Models county, town, and parish tax lists (real estate, personal property,
    poll, and occupation taxes) aligned with tax_assessment.schema.json,
    including guarded evolve() coercion and dictionary/JSON round-trip
    serialization.

Classes:
    AssessedProperty: Assessed acreage, livestock, improvements, and tax amounts.
    TaxAssessmentRecord: Evidentiary composite for historical tax assessment rolls.
"""

from __future__ import annotations

import dataclasses
import json
from collections.abc import Callable
from typing import Any, ClassVar, Self

from pydantic import ConfigDict, Field
from pydantic.dataclasses import dataclass

from gen_desk.core.constants import TAX_ASSESSMENT_MIN_YEAR
from gen_desk.core.enums.fiscal import TaxpayerClassification
from gen_desk.core.enums.sources import SourceRecordCategory, SourceRecordType
from gen_desk.core.errors import ModelFormatError
from gen_desk.core.introspectable import IntrospectableMixin
from gen_desk.model.atom.id import IndividualID
from gen_desk.model.base._coerce import (
    coerce_model_enum,
    coerce_optional_enum,
    coerce_optional_id,
    parse_json_payload,
)
from gen_desk.model.source.enumerated.base import (
    EnumeratedRollRecord,
    coerce_field_value,
    serialize_primitive_value,
)

__version__ = "1.0.1+build.1"

__all__ = [
    "AssessedProperty",
    "TaxAssessmentRecord",
    "TaxpayerClassification",
]

_TAX_CATEGORIES: frozenset[SourceRecordCategory] = frozenset(
    {
        SourceRecordCategory.TAX,
        SourceRecordCategory.FISCAL,
        SourceRecordCategory.CENSUS_EQUIVALENT,
    }
)

_TAX_RECORD_TYPES: frozenset[SourceRecordType] = frozenset(
    {
        SourceRecordType.REAL_ESTATE_TAX,
        SourceRecordType.PERSONAL_PROPERTY_TAX,
        SourceRecordType.POLL_TAX,
        SourceRecordType.SEPTENNIAL_CENSUS,
        SourceRecordType.OCCUPATION_TAX,
        SourceRecordType.FREEMEN_LIST,
        SourceRecordType.EXONERATION_LIST,
    }
)


# ==============================================================================
# 1. ASSESSED PROPERTY VALUE OBJECT
# ==============================================================================


@dataclass(
    repr=False,
    config=ConfigDict(frozen=True, extra="forbid", strict=True),
    kw_only=True,
)
class AssessedProperty(IntrospectableMixin):
    """Assessed acreage, livestock, industrial improvements, and tax amounts."""

    acres_seated: float | None = Field(
        default=None, ge=0.0, description="Number of seated/improved acres assessed."
    )
    acres_unseated: float | None = Field(
        default=None, ge=0.0, description="Number of unseated/unimproved acres assessed."
    )
    horses: int | None = Field(default=None, ge=0, description="Number of horses assessed.")
    cattle_or_cows: int | None = Field(
        default=None, ge=0, description="Number of cattle, oxen, or cows assessed."
    )
    mills_distilleries_taverns: str | None = Field(
        default=None,
        description="Verbatim notation of gristmills, sawmills, stills, ferries, or taverns.",
    )
    total_valuation_raw: str | None = Field(
        default=None,
        description="Verbatim assessed valuation (pounds/shillings/pence or USD).",
    )
    county_tax_amount_raw: str | None = Field(
        default=None, description="Verbatim county tax levy assessed."
    )
    state_tax_amount_raw: str | None = Field(
        default=None, description="Verbatim state or provincial tax levy assessed."
    )

    def to_dict(self) -> dict[str, Any]:
        """Serialize AssessedProperty fields to a dictionary."""
        return {
            f.name: serialize_primitive_value(getattr(self, f.name))
            for f in dataclasses.fields(self)
        }

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> Self:
        """Deserialize a dictionary payload into an immutable AssessedProperty."""
        if not isinstance(data, dict):
            raise ModelFormatError("AssessedProperty payload must be a dictionary.")
        return cls(
            **{k: v for k, v in data.items() if k in {f.name for f in dataclasses.fields(cls)}}
        )

    def to_json(self) -> str:
        """Serialize AssessedProperty to a JSON formatted string."""
        return json.dumps(self.to_dict(), ensure_ascii=False)

    @classmethod
    def from_json(cls, payload: str) -> Self:
        """Deserialize a JSON string directly into an AssessedProperty."""
        return cls.from_dict(parse_json_payload(payload, cls.__name__))

    def __repr__(self) -> str:
        return (
            f"{self.__class__.__name__}(acres_seated={self.acres_seated!r}, "
            f"acres_unseated={self.acres_unseated!r}, total_valuation_raw={self.total_valuation_raw!r})"
        )


# ==============================================================================
# 2. TAX VALIDATION & COERCION HELPERS
# ==============================================================================


def _coerce_optional_assessed_property(
    raw: AssessedProperty | dict[str, Any] | None,
) -> AssessedProperty | None:
    """Coerce an optional AssessedProperty instance or dictionary payload."""
    if raw is None or isinstance(raw, AssessedProperty):
        return raw
    return AssessedProperty.from_dict(raw)


def _validate_tax_record_fields(record: TaxAssessmentRecord) -> None:
    """Enforce tax category/type, minimum year floor, and taxpayer string hygiene."""
    cls_name = record.__class__.__name__
    if record.record_category not in record.ALLOWED_CATEGORIES:
        raise ModelFormatError(
            f"{cls_name} requires record_category in "
            f"{sorted(c.value for c in record.ALLOWED_CATEGORIES)}, got '{record.record_category.value}'."
        )
    if record.record_type not in record.ALLOWED_RECORD_TYPES:
        raise ModelFormatError(
            f"{cls_name} requires record_type in "
            f"{sorted(t.value for t in record.ALLOWED_RECORD_TYPES)}, got '{record.record_type.value}'."
        )
    if record.enumeration_year.value < TAX_ASSESSMENT_MIN_YEAR:
        raise ModelFormatError(
            f"{cls_name} enumeration_year must be {TAX_ASSESSMENT_MIN_YEAR} or later, "
            f"got {record.enumeration_year.value}."
        )
    for field_name in ("roll_locator_raw", "taxpayer_name_raw"):
        raw_val: str = getattr(record, field_name)
        cleaned = raw_val.strip()
        if not cleaned:
            raise ModelFormatError(f"{cls_name} '{field_name}' cannot be empty or whitespace.")
        if cleaned != raw_val:
            object.__setattr__(record, field_name, cleaned)


_TAX_EVOLVE_COERCERS: dict[str, Callable[[Any], Any]] = {
    "record_type": lambda v: coerce_model_enum(SourceRecordType, v, field_name="record_type"),
    "taxpayer_id": lambda v: coerce_optional_id(v, IndividualID),
    "classification": lambda v: coerce_optional_enum(
        TaxpayerClassification, v, field_name="classification"
    ),
    "assessed_property": _coerce_optional_assessed_property,
}


# ==============================================================================
# 3. TAX ASSESSMENT RECORD COMPOSITE
# ==============================================================================


@dataclass(
    repr=False,
    config=ConfigDict(frozen=True, extra="forbid", strict=True),
    kw_only=True,
)
class TaxAssessmentRecord(EnumeratedRollRecord):
    """Evidentiary composite for historical tax assessment and fiscal roll entries."""

    record_type: SourceRecordType = Field(
        default=SourceRecordType.REAL_ESTATE_TAX,
        description="Granular tax or fiscal list classification.",
    )
    roll_locator_raw: str = Field(
        ...,
        description="Verbatim page, folio, or list locator within the tax book.",
    )
    schedule_name: str | None = Field(
        default=None,
        description="Named tax schedule or rate list heading (e.g., 'Seated Land', 'Single Freemen').",
    )
    line_number: int | None = Field(
        default=None,
        ge=1,
        description="Line number on the tax roll if numbered.",
    )
    taxpayer_id: IndividualID | None = Field(
        default=None,
        description="Resolved canonical IndividualID of the assessed taxpayer.",
    )
    taxpayer_name_raw: str = Field(
        ...,
        description="Verbatim transcribed name of the taxpayer on the roll.",
    )
    classification: TaxpayerClassification | None = Field(
        default=None,
        description="Historical tax status classification (Freeholder, Tenant, Single Freeman, etc.).",
    )
    stated_occupation: str | None = Field(
        default=None,
        description="Trade, calling, or occupation recorded on the tax list.",
    )
    assessed_property: AssessedProperty | None = Field(
        default=None,
        description="Structured valuation, acreage, livestock, and tax levy details.",
    )
    tax_note: str | None = Field(
        default=None,
        description="Archival note on abatement, delinquency, transfer, or non-residency.",
    )

    ALLOWED_CATEGORIES: ClassVar[frozenset[SourceRecordCategory]] = _TAX_CATEGORIES
    ALLOWED_RECORD_TYPES: ClassVar[frozenset[SourceRecordType]] = _TAX_RECORD_TYPES

    def __post_init__(self) -> None:
        """Enforce tax category/type, year floor, and taxpayer string hygiene."""
        super().__post_init__()
        _validate_tax_record_fields(self)

    def _coerce_evolve_changes(self, changes: dict[str, Any]) -> dict[str, Any]:
        """Coerce TaxAssessmentRecord-specific fields prior to SourceRecord.evolve()."""
        resolved = super()._coerce_evolve_changes(changes)
        for key, val in list(resolved.items()):
            coercer = _TAX_EVOLVE_COERCERS.get(key)
            if coercer is not None:
                resolved[key] = coercer(val)
        return resolved

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> Self:
        """Deserialize a dictionary payload into an immutable TaxAssessmentRecord subclass."""
        kwargs = cls._parse_base_source_kwargs(data)
        base_keys = set(kwargs.keys())

        for f in dataclasses.fields(cls):
            if f.name in base_keys or f.name not in data:
                continue
            if f.name == "assessed_property":
                kwargs["assessed_property"] = _coerce_optional_assessed_property(
                    data["assessed_property"]
                )
            else:
                kwargs[f.name] = coerce_field_value(str(f.type), data[f.name])

        return cls(**kwargs)
