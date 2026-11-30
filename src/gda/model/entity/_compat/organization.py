"""Path: src/gda/model/entity/_compat/organization.py

Temporary backward-compatibility scalar mutator mixin for Organization.

Operational Role:
    Delegates legacy Organization.update_* scalar methods to BaseEntity.evolve()
    so existing callers and tests remain green until Batch 5 migration completes.

Classes:
    OrganizationLegacyMutatorsMixin: Method-only mixin providing Organization update_* wrappers.
"""

from __future__ import annotations

from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from typing import Any, Self

    from gda.core.enums.orgs import OrganizationCategory
    from gda.model.atom.id import LocationID, OrganizationID, SiteID
    from gda.model.base.date import TimePeriod
    from gda.model.base.name import NameThing

__version__ = "1.0.0+build.1"

__all__ = ["OrganizationLegacyMutatorsMixin"]


class OrganizationLegacyMutatorsMixin:
    """Temporary legacy scalar update_* mutators delegating to Organization.evolve()."""

    if TYPE_CHECKING:

        def evolve(self, **changes: Any) -> Self: ...

    def update_name(self, name: NameThing | str) -> Self:
        """Return a new immutable copy with updated naming value object."""
        return self.evolve(name=name)

    def update_category(self, category: OrganizationCategory | str) -> Self:
        """Return a new immutable copy with updated organization classification."""
        return self.evolve(category=category)

    def update_parent_org(self, parent_org_id: OrganizationID | str | None) -> Self:
        """Return a new immutable copy with updated parent organization reference."""
        return self.evolve(parent_org_id=parent_org_id)

    def update_parent(self, parent_id: OrganizationID | str | None) -> Self:
        """Alias for update_parent_org providing parity with Location.update_parent."""
        return self.evolve(parent_org_id=parent_id)

    def update_location(self, location_id: LocationID | str | None) -> Self:
        """Return a new immutable copy with updated operating jurisdiction."""
        return self.evolve(location_id=location_id)

    def update_meeting_site(self, meeting_site_id: SiteID | str | None) -> Self:
        """Return a new immutable copy with updated physical meeting venue reference."""
        return self.evolve(meeting_site_id=meeting_site_id)

    def update_period(self, period: TimePeriod | None) -> Self:
        """Return a new immutable copy with updated temporal lifespan bounds."""
        return self.evolve(period=period)

    def update_active(self, is_active: bool) -> Self:
        """Return a new immutable copy with updated operational status."""
        return self.evolve(is_active=is_active)
