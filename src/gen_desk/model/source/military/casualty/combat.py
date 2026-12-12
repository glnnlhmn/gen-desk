"""Path: src/gen_desk/model/source/military/casualty/combat.py

Battlefield combat casualty records (KIA, WIA, DOW, MIA).

Operational Role:
    Extends MilitaryCasualtyRecord to capture battlefield engagement details,
    wounding causes, artillery/small-arms trauma, and aid station evacuations.
"""

from __future__ import annotations

from typing import ClassVar

from pydantic import ConfigDict, Field
from pydantic.dataclasses import dataclass

from gen_desk.core.enums.military import CasualtyCategory
from gen_desk.core.errors import ModelFormatError
from gen_desk.model.atom.id import LocationID
from gen_desk.model.atom.year import HistoricalYear
from gen_desk.model.source.military.casualty.base import MilitaryCasualtyRecord

__version__ = "1.0.1+build.1"

__all__ = ["CombatCasualtyRecord"]

_COMBAT_CATEGORIES: frozenset[CasualtyCategory] = frozenset(
    {
        CasualtyCategory.KILLED_IN_ACTION,
        CasualtyCategory.DIED_OF_WOUNDS,
        CasualtyCategory.WOUNDED_IN_ACTION,
        CasualtyCategory.MISSING_IN_ACTION,
        CasualtyCategory.DIED_OF_DISEASE,
    }
)


@dataclass(
    repr=False,
    config=ConfigDict(frozen=True, extra="forbid", strict=True),
    kw_only=True,
)
class CombatCasualtyRecord(MilitaryCasualtyRecord):
    """Evidentiary combat battlefield casualty entry."""

    engagement_name_raw: str | None = Field(
        default=None,
        description="Verbatim named battle, assault, action, or operation.",
    )
    cause_of_casualty_raw: str | None = Field(
        default=None,
        description="Verbatim weapon, ordnance, or cause (e.g. 'Gunshot wound', 'Artillery shell').",
    )
    aid_station_raw: str | None = Field(
        default=None,
        description="Verbatim field hospital, dressing station, or hospital ship.",
    )
    died_of_wounds_year: HistoricalYear | None = Field(
        default=None,
        description="Calendar year of death if wounded soldier subsequently died of wounds (DOW).",
    )
    evacuation_location_id: LocationID | None = Field(
        default=None,
        description="Resolved civil jurisdiction LocationID of receiving evacuation hospital.",
    )

    ALLOWED_CATEGORIES: ClassVar[frozenset[CasualtyCategory]] = _COMBAT_CATEGORIES

    def __post_init__(self) -> None:
        """Enforce combat casualty category constraints and chronology."""
        super().__post_init__()

        if self.casualty_category not in self.ALLOWED_CATEGORIES:
            raise ModelFormatError(
                f"CombatCasualtyRecord requires combat casualty_category in "
                f"{sorted(c.value for c in self.ALLOWED_CATEGORIES)}, got '{self.casualty_category.value}'."
            )

        if (
            self.died_of_wounds_year is not None
            and self.died_of_wounds_year.value < self.casualty_year.value
        ):
            raise ModelFormatError(
                f"died_of_wounds_year ({self.died_of_wounds_year.value}) cannot precede "
                f"casualty_year ({self.casualty_year.value})."
            )

        if self.engagement_name_raw is not None:
            eng = self.engagement_name_raw.strip()
            if not eng:
                raise ModelFormatError(
                    "CombatCasualtyRecord 'engagement_name_raw' cannot be empty or whitespace."
                )
            if eng != self.engagement_name_raw:
                object.__setattr__(self, "engagement_name_raw", eng)
