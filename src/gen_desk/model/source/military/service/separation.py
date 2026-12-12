"""Path: src/gen_desk/model/source/military/service/separation.py

Discharge separation certificates and release records (DD-214, WD AGO).

Operational Role:
    Extends MilitaryServiceRecord to represent evidentiary discharge certificates,
    separation reports (DD Form 214, DD Form 215, WD AGO 53-55, NAVPERS 553),
    service characterizations, separation codes, and terminal pay notations.
"""

from __future__ import annotations

from pydantic import ConfigDict, Field
from pydantic.dataclasses import dataclass

from gen_desk.core.constants import MAX_FOREIGN_SERVICE_MONTHS
from gen_desk.core.enums.military import SeparationFormType
from gen_desk.core.errors import ModelFormatError
from gen_desk.model.atom.id import LocationID
from gen_desk.model.source.military.service.base import MilitaryServiceRecord

__version__ = "1.0.1+build.1"

__all__ = [
    "SeparationDischargeRecord",
    "SeparationFormType",
]


@dataclass(
    repr=False,
    config=ConfigDict(frozen=True, extra="forbid", strict=True),
    kw_only=True,
)
class SeparationDischargeRecord(MilitaryServiceRecord):
    """Evidentiary military discharge, release, or certificate of separation."""

    form_type: SeparationFormType = Field(
        ...,
        description="Standardized separation certificate or form type.",
    )
    separation_reason_raw: str | None = Field(
        default=None,
        description="Transcribed narrative reason for discharge or release authority.",
    )
    separation_code_raw: str | None = Field(
        default=None,
        description="Standard Separation Program Number (SPN) or Separation Designator (SPD).",
    )
    reentry_code_raw: str | None = Field(
        default=None,
        description="Selective Service / Armed Forces Reenlistment Eligibility Code (RE Code).",
    )
    foreign_service_months: int | None = Field(
        default=None,
        ge=0,
        le=MAX_FOREIGN_SERVICE_MONTHS,
        description="Cumulative creditable foreign/sea service in months.",
    )
    separation_facility_raw: str | None = Field(
        default=None,
        description="Verbatim military installation, separation center, or ship of release.",
    )
    separation_location_id: LocationID | None = Field(
        default=None,
        description="Resolved civil jurisdiction LocationID for the discharge station.",
    )
    decorations_raw: str | None = Field(
        default=None,
        description="Verbatim transcription of Block 13/24 awards and decorations list.",
    )
    travel_allowance_paid_usd: float | None = Field(
        default=None,
        ge=0.0,
        description="Final settlement travel/mileage reimbursement paid to place of entry.",
    )

    def __post_init__(self) -> None:
        """Enforce separation field hygiene and chronological release validation."""
        super().__post_init__()

        if self.separation_year is None:
            raise ModelFormatError(
                "SeparationDischargeRecord requires an explicit separation_year.",
                details={"service_record_id": str(self.service_record_id)},
            )
