"""Path: src/gen_desk/model/source/military/pension/bounty_land.py

Federal and state military bounty land warrant application and patent records.

Operational Role:
    Extends SourceRecord composite to represent military bounty land warrant
    applications, warrant certificates, statutory acreage entitlements, and
    patent assignments under Congressional Bounty Land Acts (1850, 1852, 1855)
    with guarded evolve() coercion.

Classes:
    BountyLandWarrantRecord: Evidentiary military bounty land warrant record.
"""

from __future__ import annotations

from collections.abc import Callable
from typing import Any, ClassVar

from pydantic import ConfigDict, Field
from pydantic.dataclasses import dataclass

from gen_desk.core.constants import MAX_BOUNTY_LAND_ACREAGE
from gen_desk.core.enums.military import BountyLandAct, PensionClaimantRole
from gen_desk.core.enums.sources import SourceRecordCategory
from gen_desk.core.errors import ModelFormatError
from gen_desk.model.atom.id import IndividualID, LocationID, TranscriptID
from gen_desk.model.atom.year import HistoricalYear
from gen_desk.model.base._coerce import coerce_id, coerce_model_enum, coerce_optional_id
from gen_desk.model.base.source import SourceRecord
from gen_desk.model.source.military._validation import (
    coerce_military_year,
    sanitize_required_military_fields,
    validate_military_category,
)

__version__ = "1.0.1+build.1"

__all__ = ["BountyLandAct", "BountyLandWarrantRecord"]

_BOUNTY_REQUIRED_TEXT_FIELDS: tuple[str, ...] = (
    "veteran_name_raw",
    "warrantee_name_raw",
    "warrant_number_raw",
)

_BOUNTY_EVOLVE_COERCERS: dict[str, Callable[[Any], Any]] = {
    "veteran_id": lambda v: coerce_id(v, IndividualID),
    "warrantee_id": lambda v: coerce_id(v, IndividualID),
    "claimant_role": lambda v: coerce_model_enum(
        PensionClaimantRole, v, field_name="claimant_role"
    ),
    "bounty_act": lambda v: coerce_model_enum(BountyLandAct, v, field_name="bounty_act"),
    "warrant_year": coerce_military_year,
    "patent_location_id": lambda v: coerce_optional_id(v, LocationID),
    "assignee_id": lambda v: coerce_optional_id(v, IndividualID),
    "transcript_id": lambda v: coerce_optional_id(v, TranscriptID),
}


def _normalize_bounty_assignee(record: BountyLandWarrantRecord) -> None:
    """Enforce coherent assignee identification when warrant assignment is present."""
    if record.assignee_id is None and record.assignee_name_raw is None:
        return
    assignee_str = record.assignee_name_raw.strip() if record.assignee_name_raw else ""
    if not assignee_str and record.assignee_id is None:
        raise ModelFormatError(
            "BountyLandWarrantRecord requires non-empty assignee_name_raw "
            "or assignee_id when specifying warrant assignment."
        )
    normalized_assignee = assignee_str or None
    if normalized_assignee != record.assignee_name_raw:
        object.__setattr__(record, "assignee_name_raw", normalized_assignee)


# ==============================================================================
# 1. BOUNTY LAND WARRANT SOURCE RECORD
# ==============================================================================


@dataclass(
    repr=False,
    config=ConfigDict(frozen=True, extra="forbid", strict=True),
    kw_only=True,
)
class BountyLandWarrantRecord(SourceRecord):
    """Evidentiary military bounty land warrant application, certificate, or patent."""

    veteran_id: IndividualID = Field(
        ...,
        description="Canonical IndividualID of the veteran whose service justifies the warrant.",
    )
    veteran_name_raw: str = Field(
        ...,
        description="Verbatim transcribed name of the veteran from warrant files.",
    )
    warrantee_id: IndividualID = Field(
        ...,
        description="Canonical IndividualID of the warrantee (veteran, heir, or assignee).",
    )
    warrantee_name_raw: str = Field(
        ...,
        description="Verbatim transcribed name of the warrant recipient.",
    )
    claimant_role: PensionClaimantRole = Field(
        ...,
        description="Relationship role of the warrantee to the veteran.",
    )
    bounty_act: BountyLandAct = Field(
        ...,
        description="Statutory Congressional Act authorizing the warrant grant.",
    )
    warrant_number_raw: str = Field(
        ...,
        description="Verbatim bounty land warrant number issued by Pension/Land Office.",
    )
    acreage: int = Field(
        ...,
        ge=1,
        le=MAX_BOUNTY_LAND_ACREAGE,
        description="Number of acres granted (typically 40, 80, 120, or 160 acres).",
    )
    warrant_year: HistoricalYear = Field(
        ...,
        description="Calendar year the warrant was granted or patented.",
    )
    patent_land_office_raw: str | None = Field(
        default=None,
        description="Verbatim General Land Office (GLO) district where warrant was located.",
    )
    patent_location_id: LocationID | None = Field(
        default=None,
        description="Resolved civil jurisdiction LocationID of the patented land parcel.",
    )
    assignee_id: IndividualID | None = Field(
        default=None,
        description="Canonical IndividualID of assignee if warrant was sold or transferred.",
    )
    assignee_name_raw: str | None = Field(
        default=None,
        description="Verbatim name of assignee purchasing or locating the warrant.",
    )
    transcript_id: TranscriptID | None = Field(
        default=None,
        description="Decoupled TranscriptID linking warrant application or patent extract.",
    )

    EXPECTED_CATEGORY: ClassVar[SourceRecordCategory] = SourceRecordCategory.MILITARY

    def __post_init__(self) -> None:
        """Enforce domain category, text sanitization, and assignee coherence."""
        super().__post_init__()
        validate_military_category(self, self.EXPECTED_CATEGORY)
        sanitize_required_military_fields(self, _BOUNTY_REQUIRED_TEXT_FIELDS)
        _normalize_bounty_assignee(self)

    def _coerce_evolve_changes(self, changes: dict[str, Any]) -> dict[str, Any]:
        """Coerce BountyLandWarrantRecord-specific fields prior to SourceRecord.evolve()."""
        resolved = super()._coerce_evolve_changes(changes)
        for key, val in list(resolved.items()):
            coercer = _BOUNTY_EVOLVE_COERCERS.get(key)
            if coercer is not None:
                resolved[key] = coercer(val)
        return resolved

    def __str__(self) -> str:
        return (
            f"BountyLandWarrantRecord [{self.bounty_act.value}] Warrant#{self.warrant_number_raw} "
            f"({self.acreage} acres) - {self.warrantee_name_raw} ({self.warrant_year.value})"
        )

    def __repr__(self) -> str:
        return (
            f"{self.__class__.__name__}(veteran_id={self.veteran_id!r}, "
            f"bounty_act={self.bounty_act!r}, warrant_number_raw={self.warrant_number_raw!r}, "
            f"acreage={self.acreage!r})"
        )
