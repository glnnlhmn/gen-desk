"""Path: src/gen_desk/model/source/military/draft/colonial.py

Colonial and Revolutionary War militia enrollment and levy record domain entity.

Operational Role:
    Extends MilitaryDraftRecord for pre-1862 conscription, colonial militia musters,
    provincial quotas, and Revolutionary War class levies (1607-1815). Enforces
    militia unit hierarchies, alarm list classifications, and equipment readiness.
"""

from __future__ import annotations

from typing import ClassVar

from pydantic import ConfigDict, Field
from pydantic.dataclasses import dataclass

from gen_desk.core.constants import COLONIAL_MILITIA_MAX_YEAR, COLONIAL_MILITIA_MIN_YEAR
from gen_desk.core.enums.military import (
    ColonialMilitiaClass,
    ColonialWarPeriod,
    DraftCardTier,
)
from gen_desk.core.errors import ModelFormatError
from gen_desk.model.atom.id import IndividualID
from gen_desk.model.source.military.draft.base import MilitaryDraftRecord

__version__ = "1.0.1+build.1"

__all__ = ["ColonialMilitiaClass", "ColonialMilitiaRecord", "ColonialWarPeriod"]


@dataclass(
    repr=False,
    config=ConfigDict(frozen=True, extra="forbid", strict=True),
    kw_only=True,
)
class ColonialMilitiaRecord(MilitaryDraftRecord):
    """Evidentiary record for colonial militia enrollments, muster rolls, and levies."""

    conflict_period: ColonialWarPeriod = Field(
        default=ColonialWarPeriod.REVOLUTIONARY_WAR,
        description="Historical conflict era governing the militia roll.",
    )
    militia_class: ColonialMilitiaClass = Field(
        default=ColonialMilitiaClass.TRAINBAND,
        description="Militia organization level or service requirement.",
    )
    colony_or_state_raw: str = Field(
        ...,
        description="Verbatim colony, province, or nascent state (e.g. 'Province of New Hampshire').",
    )
    regiment_verbatim: str | None = Field(
        default=None,
        description="Transcribed regiment name or numerical designation.",
    )
    company_officer_raw: str | None = Field(
        default=None,
        description="Commanding captain or officer under whom the subject enrolled.",
    )
    equipment_readiness_raw: str | None = Field(
        default=None,
        description="Recorded equipment observations (arms, powder, bayonet, knapsack).",
    )
    substitute_provided: bool = Field(
        default=False,
        description="Whether a substitute was furnished for a militia draft or class levy.",
    )
    substitute_individual_id: IndividualID | None = Field(
        default=None,
        description="Resolved IndividualID of the hired substitute if known.",
    )
    substitute_name_raw: str | None = Field(
        default=None,
        description="Transcribed raw name of the substitute provided.",
    )

    VALID_TIERS: ClassVar[frozenset[DraftCardTier]] = frozenset({DraftCardTier.OTHER})

    def __post_init__(self) -> None:
        """Enforce pre-1862 historical year boundaries and colonial raw string hygiene."""
        super().__post_init__()

        if not (COLONIAL_MILITIA_MIN_YEAR <= self.draft_year.value <= COLONIAL_MILITIA_MAX_YEAR):
            raise ModelFormatError(
                f"ColonialMilitiaRecord draft_year must be between "
                f"{COLONIAL_MILITIA_MIN_YEAR} and {COLONIAL_MILITIA_MAX_YEAR}, "
                f"got {self.draft_year.value}."
            )

        colony = self.colony_or_state_raw.strip()
        if not colony:
            raise ModelFormatError(
                "ColonialMilitiaRecord 'colony_or_state_raw' cannot be empty or whitespace.",
                details={"draft_record_id": str(self.draft_record_id)},
            )
        if colony != self.colony_or_state_raw:
            object.__setattr__(self, "colony_or_state_raw", colony)

        if self.substitute_provided and not (
            self.substitute_individual_id
            or (self.substitute_name_raw and self.substitute_name_raw.strip())
        ):
            raise ModelFormatError(
                "ColonialMilitiaRecord requires substitute_name_raw or substitute_individual_id "
                "when substitute_provided is True."
            )
