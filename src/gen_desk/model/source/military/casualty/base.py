"""Path: src/gen_desk/model/source/military/casualty/base.py

Foundational military casualty domain entity model.

Operational Role:
    Extends SourceRecord composite to represent military casualty reports,
    hospital registers, notification telegrams, and historical casualty rolls
    across conflicts, branches, and theaters of operations with guarded
    evolve() coercion.

Classes:
    MilitaryCasualtyRecord: Evidentiary military casualty notification or report.
"""

from __future__ import annotations

from collections.abc import Callable
from typing import Any, ClassVar

from pydantic import ConfigDict, Field
from pydantic.dataclasses import dataclass

from gen_desk.core.enums.military import (
    CasualtyCategory,
    IntermentCemeteryType,
    MilitaryBranch,
    PowCampType,
)
from gen_desk.core.enums.sources import SourceRecordCategory
from gen_desk.model.atom.id import IndividualID, LocationID, TranscriptID
from gen_desk.model.atom.year import HistoricalYear
from gen_desk.model.base._coerce import coerce_id, coerce_model_enum, coerce_optional_id
from gen_desk.model.base.source import SourceRecord
from gen_desk.model.source.military._validation import (
    coerce_military_year,
    sanitize_optional_military_fields,
    sanitize_required_military_fields,
    validate_military_category,
)

__version__ = "1.0.1+build.1"

__all__ = [
    "CasualtyCategory",
    "IntermentCemeteryType",
    "MilitaryCasualtyRecord",
    "PowCampType",
]

_CASUALTY_REQUIRED_TEXT_FIELDS: tuple[str, ...] = (
    "servicemember_name_raw",
    "unit_designation_raw",
    "rank_raw",
)

_CASUALTY_OPTIONAL_TEXT_FIELDS: tuple[str, ...] = (
    "service_number_raw",
    "casualty_location_raw",
)

_CASUALTY_EVOLVE_COERCERS: dict[str, Callable[[Any], Any]] = {
    "servicemember_id": lambda v: coerce_id(v, IndividualID),
    "branch": lambda v: coerce_model_enum(MilitaryBranch, v, field_name="branch"),
    "casualty_category": lambda v: coerce_model_enum(
        CasualtyCategory, v, field_name="casualty_category"
    ),
    "casualty_year": coerce_military_year,
    "casualty_location_id": lambda v: coerce_optional_id(v, LocationID),
    "transcript_id": lambda v: coerce_optional_id(v, TranscriptID),
}


# ==============================================================================
# 1. MILITARY CASUALTY SOURCE RECORD
# ==============================================================================


@dataclass(
    repr=False,
    config=ConfigDict(frozen=True, extra="forbid", strict=True),
    kw_only=True,
)
class MilitaryCasualtyRecord(SourceRecord):
    """Evidentiary military casualty notification or report entry."""

    servicemember_id: IndividualID = Field(
        ...,
        description="Canonical IndividualID of the affected servicemember.",
    )
    servicemember_name_raw: str = Field(
        ...,
        description="Verbatim transcribed name of the casualty from the report.",
    )
    branch: MilitaryBranch = Field(
        ...,
        description="Armed branch in which the casualty occurred.",
    )
    casualty_category: CasualtyCategory = Field(
        ...,
        description="Primary casualty classification (e.g. KILLED_IN_ACTION, WOUNDED).",
    )
    casualty_year: HistoricalYear = Field(
        ...,
        description="Calendar year the casualty event occurred.",
    )
    unit_designation_raw: str = Field(
        ...,
        description="Verbatim military unit, ship, or squadron to which servicemember was attached.",
    )
    rank_raw: str = Field(
        ...,
        description="Verbatim military rank or rating held at time of casualty.",
    )
    service_number_raw: str | None = Field(
        default=None,
        description="Military serial or service number if recorded on report.",
    )
    theater_of_operations_raw: str | None = Field(
        default=None,
        description="Verbatim theater of war or operational area (e.g. European Theater, PTO).",
    )
    casualty_location_raw: str | None = Field(
        default=None,
        description="Verbatim geographical location, sector, or grid of casualty event.",
    )
    casualty_location_id: LocationID | None = Field(
        default=None,
        description="Resolved civil jurisdiction LocationID of casualty event.",
    )
    transcript_id: TranscriptID | None = Field(
        default=None,
        description="Decoupled TranscriptID linking casualty telegram or narrative extract.",
    )

    EXPECTED_CATEGORY: ClassVar[SourceRecordCategory] = SourceRecordCategory.MILITARY

    def __post_init__(self) -> None:
        """Enforce domain category and raw string sanitation."""
        super().__post_init__()
        validate_military_category(self, self.EXPECTED_CATEGORY)
        sanitize_required_military_fields(self, _CASUALTY_REQUIRED_TEXT_FIELDS)
        sanitize_optional_military_fields(self, _CASUALTY_OPTIONAL_TEXT_FIELDS)

    def _coerce_evolve_changes(self, changes: dict[str, Any]) -> dict[str, Any]:
        """Coerce MilitaryCasualtyRecord-specific fields prior to SourceRecord.evolve()."""
        resolved = super()._coerce_evolve_changes(changes)
        for key, val in list(resolved.items()):
            coercer = _CASUALTY_EVOLVE_COERCERS.get(key)
            if coercer is not None:
                resolved[key] = coercer(val)
        return resolved

    def __str__(self) -> str:
        return (
            f"MilitaryCasualtyRecord [{self.casualty_category.value}] {self.rank_raw} "
            f"{self.servicemember_name_raw} - {self.unit_designation_raw} "
            f"({self.casualty_year.value})"
        )

    def __repr__(self) -> str:
        return (
            f"{self.__class__.__name__}(servicemember_id={self.servicemember_id!r}, "
            f"casualty_category={self.casualty_category!r}, casualty_year={self.casualty_year!r})"
        )
