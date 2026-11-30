"""Path: src/gda/model/entity/_compat/individual.py

Temporary backward-compatibility scalar mutator mixin for Individual.

Operational Role:
    Delegates legacy Individual.update_* methods to BaseEntity.evolve(),
    preserving partial-update None-omission semantics on update_birth and
    update_death until Batch 5 migration completes.

Classes:
    IndividualLegacyMutatorsMixin: Method-only mixin providing Individual update_* wrappers.
"""

from __future__ import annotations

from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from typing import Any, Self

    from gda.core.enums.core import Sex
    from gda.model.atom.gender import GenderAtom
    from gda.model.atom.id import LocationID, SiteID
    from gda.model.base.date import EventDate
    from gda.model.base.name import NamePerson

__version__ = "1.0.0+build.1"

__all__ = ["IndividualLegacyMutatorsMixin"]


class IndividualLegacyMutatorsMixin:
    """Temporary legacy scalar/vital update_* mutators delegating to Individual.evolve()."""

    if TYPE_CHECKING:

        def evolve(self, **changes: Any) -> Self: ...

    def update_name(self, name: NamePerson | str) -> Self:
        """Return a new immutable copy with updated onomastic personal name."""
        return self.evolve(name=name)

    def update_gender(self, gender: GenderAtom | Sex | str) -> Self:
        """Return a new immutable copy with updated gender at birth atom."""
        return self.evolve(gender=gender)

    def update_birth(
        self,
        birth_date: EventDate | str | dict[str, Any] | None = None,
        birth_place_id: LocationID | SiteID | str | None = None,
    ) -> Self:
        """Return a new immutable copy with updated birth event bounds.

        Omitted (None) arguments preserve the existing birth_date or birth_place_id.
        """
        changes: dict[str, Any] = {}
        if birth_date is not None:
            changes["birth_date"] = birth_date
        if birth_place_id is not None:
            changes["birth_place_id"] = birth_place_id
        return self.evolve(**changes)

    def update_death(
        self,
        death_date: EventDate | str | dict[str, Any] | None = None,
        death_place_id: LocationID | SiteID | str | None = None,
        is_deceased: bool = True,
    ) -> Self:
        """Return a new immutable copy with updated death event bounds.

        Omitted (None) date/place arguments preserve existing values while
        updating is_deceased atomically.
        """
        changes: dict[str, Any] = {"is_deceased": is_deceased}
        if death_date is not None:
            changes["death_date"] = death_date
        if death_place_id is not None:
            changes["death_place_id"] = death_place_id
        return self.evolve(**changes)
