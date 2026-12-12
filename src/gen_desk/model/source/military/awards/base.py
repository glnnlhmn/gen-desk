"""Path: src/gen_desk/model/source/military/awards/base.py

Military awards, decorations, citations, and campaign medal entity records.

Operational Role:
    Extends SourceRecord composite to represent military awards, valor decorations
    (Medal of Honor, Silver Star, Purple Heart), campaign medals, commendation
    ribbons, General Orders, citation narratives, and posthumous awards with
    guarded evolve() coercion.

Classes:
    MilitaryAwardRecord: Evidentiary military medal, decoration, or citation record.
"""

from __future__ import annotations

from collections.abc import Callable
from typing import Any, ClassVar

from pydantic import ConfigDict, Field
from pydantic.dataclasses import dataclass

from gen_desk.core.enums.military import (
    AwardScope,
    MilitaryAwardTier,
    MilitaryBranch,
)
from gen_desk.core.enums.sources import SourceRecordCategory
from gen_desk.core.errors import ModelFormatError
from gen_desk.model.atom.id import IndividualID, LocationID, TranscriptID
from gen_desk.model.atom.year import HistoricalYear
from gen_desk.model.base._coerce import coerce_id, coerce_model_enum, coerce_optional_id
from gen_desk.model.base.source import SourceRecord
from gen_desk.model.source.military._validation import (
    coerce_military_year,
    coerce_optional_military_year,
    sanitize_optional_military_fields,
    sanitize_required_military_fields,
    validate_military_category,
)

__version__ = "1.0.1+build.1"

__all__ = [
    "AwardScope",
    "MilitaryAwardRecord",
    "MilitaryAwardTier",
]

_AWARD_REQUIRED_TEXT_FIELDS: tuple[str, ...] = (
    "recipient_name_raw",
    "award_name_raw",
)

_AWARD_OPTIONAL_TEXT_FIELDS: tuple[str, ...] = (
    "general_order_raw",
    "issuing_authority_raw",
    "action_location_raw",
)

_AWARD_EVOLVE_COERCERS: dict[str, Callable[[Any], Any]] = {
    "recipient_id": lambda v: coerce_id(v, IndividualID),
    "branch": lambda v: coerce_model_enum(MilitaryBranch, v, field_name="branch"),
    "award_tier": lambda v: coerce_model_enum(MilitaryAwardTier, v, field_name="award_tier"),
    "award_scope": lambda v: coerce_model_enum(AwardScope, v, field_name="award_scope"),
    "award_year": coerce_military_year,
    "action_year": coerce_optional_military_year,
    "action_location_id": lambda v: coerce_optional_id(v, LocationID),
    "transcript_id": lambda v: coerce_optional_id(v, TranscriptID),
}


# ==============================================================================
# 1. MILITARY AWARD SOURCE RECORD
# ==============================================================================


@dataclass(
    repr=False,
    config=ConfigDict(frozen=True, extra="forbid", strict=True),
    kw_only=True,
)
class MilitaryAwardRecord(SourceRecord):
    """Evidentiary military medal, decoration, or citation award record."""

    recipient_id: IndividualID = Field(
        ...,
        description="Canonical IndividualID of the awarded servicemember.",
    )
    recipient_name_raw: str = Field(
        ...,
        description="Verbatim transcribed name of the award recipient from citation/roll.",
    )
    award_name_raw: str = Field(
        ...,
        description="Verbatim official name of the award, medal, or decoration.",
    )
    branch: MilitaryBranch = Field(
        ...,
        description="Armed branch under which the action or service was performed.",
    )
    award_tier: MilitaryAwardTier = Field(
        ...,
        description="Precedence or tier classification of the decoration.",
    )
    award_scope: AwardScope = Field(
        ...,
        description="Scope or criteria governing the award (VALOR, MERIT, CAMPAIGN, SERVICE).",
    )
    award_year: HistoricalYear = Field(
        ...,
        description="Calendar year the award was authorized, announced, or presented.",
    )
    action_year: HistoricalYear | None = Field(
        default=None,
        description="Calendar year of the heroic deed, engagement, or qualifying service.",
    )
    general_order_raw: str | None = Field(
        default=None,
        description="Verbatim General Order, Department of Defense, or Executive Order number.",
    )
    issuing_authority_raw: str | None = Field(
        default=None,
        description="Verbatim command headquarters or official issuing the decoration.",
    )
    is_posthumous: bool = Field(
        default=False,
        description="Flag indicating the award was conferred posthumously.",
    )
    action_location_raw: str | None = Field(
        default=None,
        description="Verbatim geographical location of the qualifying action or engagement.",
    )
    action_location_id: LocationID | None = Field(
        default=None,
        description="Resolved civil jurisdiction LocationID of the qualifying action.",
    )
    transcript_id: TranscriptID | None = Field(
        default=None,
        description="Decoupled TranscriptID linking full verbatim citation narrative text.",
    )

    EXPECTED_CATEGORY: ClassVar[SourceRecordCategory] = SourceRecordCategory.MILITARY

    def __post_init__(self) -> None:
        """Enforce domain category, text sanitization, and chronological order."""
        super().__post_init__()
        validate_military_category(self, self.EXPECTED_CATEGORY)
        sanitize_required_military_fields(self, _AWARD_REQUIRED_TEXT_FIELDS)
        sanitize_optional_military_fields(self, _AWARD_OPTIONAL_TEXT_FIELDS)

        if self.action_year is not None and self.award_year.value < self.action_year.value:
            raise ModelFormatError(
                f"award_year ({self.award_year.value}) cannot precede "
                f"action_year ({self.action_year.value})."
            )

    def _coerce_evolve_changes(self, changes: dict[str, Any]) -> dict[str, Any]:
        """Coerce MilitaryAwardRecord-specific fields prior to SourceRecord.evolve()."""
        resolved = super()._coerce_evolve_changes(changes)
        for key, val in list(resolved.items()):
            coercer = _AWARD_EVOLVE_COERCERS.get(key)
            if coercer is not None:
                resolved[key] = coercer(val)
        return resolved

    def __str__(self) -> str:
        post = " (Posthumous)" if self.is_posthumous else ""
        return (
            f"MilitaryAwardRecord [{self.award_tier.value}] {self.award_name_raw}{post} -> "
            f"{self.recipient_name_raw} ({self.award_year.value})"
        )

    def __repr__(self) -> str:
        return (
            f"{self.__class__.__name__}(recipient_id={self.recipient_id!r}, "
            f"award_tier={self.award_tier!r}, award_name_raw={self.award_name_raw!r}, "
            f"award_year={self.award_year!r})"
        )
