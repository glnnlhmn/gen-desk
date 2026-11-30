"""Path: src/gda/model/entity/_compat/location.py

Temporary backward-compatibility scalar mutator mixin for Location.

Operational Role:
    Delegates legacy Location.update_* scalar methods to BaseEntity.evolve() so
    existing callers and tests remain green until Batch 5 migration completes.

Classes:
    LocationLegacyMutatorsMixin: Method-only mixin providing Location update_* wrappers.
"""

from __future__ import annotations

from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from typing import Any, Self

    from gda.core.enums.location import JurisdictionCategory
    from gda.model.atom.id import LocationID
    from gda.model.base.date import TimePeriod
    from gda.model.base.geo import Coordinates
    from gda.model.base.name import NameThing

__version__ = "1.0.0+build.1"

__all__ = ["LocationLegacyMutatorsMixin"]


class LocationLegacyMutatorsMixin:
    """Temporary legacy scalar update_* mutators delegating to Location.evolve()."""

    if TYPE_CHECKING:

        def evolve(self, **changes: Any) -> Self: ...

    def update_name(self, name: NameThing | str) -> Self:
        """Return a new immutable copy with updated naming value object."""
        return self.evolve(name=name)

    def update_category(self, category: JurisdictionCategory | str) -> Self:
        """Return a new immutable copy with updated jurisdictional category."""
        return self.evolve(category=category)

    def update_parent(self, parent_id: LocationID | str | None) -> Self:
        """Return a new immutable copy with updated parent jurisdiction."""
        return self.evolve(parent_id=parent_id)

    def update_authority(self, is_primary_local_authority: bool) -> Self:
        """Return a new immutable copy with updated primary local authority flag."""
        return self.evolve(is_primary_local_authority=is_primary_local_authority)

    def update_unincorporated(self, is_unincorporated: bool) -> Self:
        """Return a new immutable copy with updated municipal incorporation flag."""
        return self.evolve(is_unincorporated=is_unincorporated)

    def update_coordinates(self, coordinates: Coordinates | None) -> Self:
        """Return a new immutable copy with updated spatial coordinates."""
        return self.evolve(coordinates=coordinates)

    def update_period(self, period: TimePeriod | None) -> Self:
        """Return a new immutable copy with updated temporal bounds."""
        return self.evolve(period=period)
