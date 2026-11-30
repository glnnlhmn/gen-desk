"""Path: src/gda/model/entity/_compat/site.py

Temporary backward-compatibility scalar mutator mixin for Site.

Operational Role:
    Delegates legacy Site.update_* scalar methods to BaseEntity.evolve() so
    existing callers and tests remain green until Batch 5 migration completes.

Classes:
    SiteLegacyMutatorsMixin: Method-only mixin providing Site update_* wrappers.
"""

from __future__ import annotations

from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from typing import Any, Self

    from gda.core.enums.site import SiteType
    from gda.model.atom.id import LocationID
    from gda.model.base.address import Address
    from gda.model.base.date import TimePeriod
    from gda.model.base.geo import Coordinates
    from gda.model.base.name import NameThing

__version__ = "1.0.0+build.1"

__all__ = ["SiteLegacyMutatorsMixin"]


class SiteLegacyMutatorsMixin:
    """Temporary legacy scalar update_* mutators delegating to Site.evolve()."""

    if TYPE_CHECKING:

        def evolve(self, **changes: Any) -> Self: ...

    def update_name(self, name: NameThing | str) -> Self:
        """Return a new immutable copy with updated naming value object."""
        return self.evolve(name=name)

    def update_category(self, category: SiteType | str) -> Self:
        """Return a new immutable copy with updated site classification."""
        return self.evolve(category=category)

    def update_location(self, location_id: LocationID | str) -> Self:
        """Return a new immutable copy with updated governing jurisdiction."""
        return self.evolve(location_id=location_id)

    def update_address(self, address: Address | None) -> Self:
        """Return a new immutable copy with updated physical street address."""
        return self.evolve(address=address)

    def update_coordinates(self, coordinates: Coordinates | None) -> Self:
        """Return a new immutable copy with updated geospatial coordinates."""
        return self.evolve(coordinates=coordinates)

    def update_period(self, period: TimePeriod | None) -> Self:
        """Return a new immutable copy with updated temporal lifespan bounds."""
        return self.evolve(period=period)

    def update_active(self, is_active: bool) -> Self:
        """Return a new immutable copy with updated operational status."""
        return self.evolve(is_active=is_active)
