"""Path: src/gen_desk/model/source/military/pension/widow_dependent.py

Surviving spouse, minor orphan, and dependent parent pension claim records.

Operational Role:
    Extends MilitaryPensionRecord to represent claims filed by surviving spouses,
    guardians of minor orphans, and dependent parents. Preserves vital proofs
    such as marriage date/place, veteran date of death, and minor child schedules.
"""

from __future__ import annotations

from typing import ClassVar

from pydantic import ConfigDict, Field
from pydantic.dataclasses import dataclass

from gen_desk.core.constants import MAX_MINOR_CHILDREN_COUNT
from gen_desk.core.enums.military import PensionClaimantRole
from gen_desk.core.errors import ModelFormatError
from gen_desk.model.atom.id import IndividualID, LocationID
from gen_desk.model.atom.year import HistoricalYear
from gen_desk.model.source.military.pension.base import MilitaryPensionRecord

__version__ = "1.0.1+build.1"

__all__ = ["PensionWidowDependentRecord"]

_DEPENDENT_ROLES: frozenset[PensionClaimantRole] = frozenset(
    {
        PensionClaimantRole.WIDOW,
        PensionClaimantRole.REMARRIED_WIDOW,
        PensionClaimantRole.MINOR_CHILD,
        PensionClaimantRole.DEPENDENT_PARENT,
        PensionClaimantRole.OTHER_DEPENDENT,
    }
)


@dataclass(
    repr=False,
    config=ConfigDict(frozen=True, extra="forbid", strict=True),
    kw_only=True,
)
class PensionWidowDependentRecord(MilitaryPensionRecord):
    """Evidentiary military widow, orphan, or dependent parent pension claim record."""

    veteran_death_year: HistoricalYear | None = Field(
        default=None,
        description="Calendar year of veteran's death cited in the claim.",
    )
    marriage_year: HistoricalYear | None = Field(
        default=None,
        description="Calendar year of marriage between veteran and widow claimant.",
    )
    marriage_location_raw: str | None = Field(
        default=None,
        description="Verbatim location of marriage ceremony cited in supporting proof.",
    )
    marriage_location_id: LocationID | None = Field(
        default=None,
        description="Resolved civil jurisdiction LocationID of the marriage ceremony.",
    )
    remarriage_year: HistoricalYear | None = Field(
        default=None,
        description="Calendar year of widow's remarriage (terminating or modifying pension).",
    )
    guardian_id: IndividualID | None = Field(
        default=None,
        description="Canonical IndividualID of appointed legal guardian for minor orphan claims.",
    )
    guardian_name_raw: str | None = Field(
        default=None,
        description="Verbatim transcribed name of legal guardian executing claim for minors.",
    )
    minor_children_count: int | None = Field(
        default=None,
        ge=0,
        le=MAX_MINOR_CHILDREN_COUNT,
        description="Number of minor children under statutory age (e.g. 16) supported by claim.",
    )
    monthly_allowance_usd: float | None = Field(
        default=None,
        ge=0.0,
        description="Monthly pension stipend awarded in USD.",
    )

    ALLOWED_ROLES: ClassVar[frozenset[PensionClaimantRole]] = _DEPENDENT_ROLES

    def __post_init__(self) -> None:
        """Enforce dependent claimant role boundaries and chronological validity."""
        super().__post_init__()

        if self.claimant_role not in self.ALLOWED_ROLES:
            raise ModelFormatError(
                f"PensionWidowDependentRecord requires claimant_role in "
                f"{sorted(r.value for r in self.ALLOWED_ROLES)}, got '{self.claimant_role.value}'."
            )

        if (
            self.marriage_year is not None
            and self.veteran_death_year is not None
            and self.veteran_death_year.value < self.marriage_year.value
        ):
            raise ModelFormatError(
                f"veteran_death_year ({self.veteran_death_year.value}) cannot precede "
                f"marriage_year ({self.marriage_year.value})."
            )

        if (
            self.remarriage_year is not None
            and self.marriage_year is not None
            and self.remarriage_year.value < self.marriage_year.value
        ):
            raise ModelFormatError(
                f"remarriage_year ({self.remarriage_year.value}) cannot precede "
                f"marriage_year ({self.marriage_year.value})."
            )
