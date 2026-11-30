"""Path: src/gda/model/entity/_compat/fact.py

Temporary backward-compatibility scalar mutator mixin for Fact.

Operational Role:
    Delegates legacy Fact.update_* scalar methods to BaseEntity.evolve() so
    existing callers and tests remain green until Batch 5 migration completes.

Classes:
    FactLegacyMutatorsMixin: Method-only mixin providing Fact update_* wrappers.
"""

from __future__ import annotations

from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from typing import Any, Self

    from gda.core.enums.core import FactType
    from gda.model.atom.id import LocationID, SiteID
    from gda.model.base.date import EventDate, TimePeriod

__version__ = "1.0.0+build.1"

__all__ = ["FactLegacyMutatorsMixin"]


class FactLegacyMutatorsMixin:
    """Temporary legacy scalar update_* mutators delegating to Fact.evolve()."""

    if TYPE_CHECKING:

        def evolve(self, **changes: Any) -> Self: ...

    def update_title(self, title: str) -> Self:
        """Return a new immutable copy with updated title summary."""
        return self.evolve(title=title)

    def update_fact_type(self, fact_type: FactType | str) -> Self:
        """Return a new immutable copy with updated fact classification."""
        return self.evolve(fact_type=fact_type)

    def update_date(self, date: EventDate | TimePeriod | str | dict[str, Any] | None) -> Self:
        """Return a new immutable copy with updated temporal bound."""
        return self.evolve(date=date)

    def update_location(self, location_id: LocationID | str | None) -> Self:
        """Return a new immutable copy with updated macro jurisdiction anchor."""
        return self.evolve(location_id=location_id)

    def update_site(self, site_id: SiteID | str | None) -> Self:
        """Return a new immutable copy with updated micro venue anchor."""
        return self.evolve(site_id=site_id)

    def update_value(self, value: str | None) -> Self:
        """Return a new immutable copy with updated assertion value."""
        return self.evolve(value=value)

    def update_description(self, description: str | None) -> Self:
        """Return a new immutable copy with updated structured description."""
        return self.evolve(description=description)

    def update_narrative(self, narrative: str | None) -> Self:
        """Return a new immutable copy with updated prose narrative."""
        return self.evolve(narrative=narrative)
