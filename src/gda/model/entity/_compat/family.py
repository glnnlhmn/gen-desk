"""Path: src/gda/model/entity/_compat/family.py

Temporary backward-compatibility union mutator mixin for Family.

Operational Role:
    Delegates legacy Family.update_* union methods to BaseEntity.evolve() so
    existing callers and tests remain green until Batch 5 migration completes.

Classes:
    FamilyLegacyMutatorsMixin: Method-only mixin providing Family update_* wrappers.
"""

from __future__ import annotations

from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from typing import Any, Self

    from gda.core.enums.vital import UnionDissolutionType, UnionType
    from gda.model.base.date import EventDate, TimePeriod
    from gda.model.base.family import FamilyUnion

__version__ = "1.0.0+build.1"

__all__ = ["FamilyLegacyMutatorsMixin"]


class FamilyLegacyMutatorsMixin:
    """Temporary legacy union update_* mutators delegating to Family.evolve()."""

    if TYPE_CHECKING:
        union: FamilyUnion

        def evolve(self, **changes: Any) -> Self: ...

    def update_union(self, union: FamilyUnion) -> Self:
        """Return a new immutable copy with updated FamilyUnion composite."""
        return self.evolve(union=union)

    def update_union_type(self, union_type: UnionType | str) -> Self:
        """Return a new immutable copy with updated union formation type."""
        return self.evolve(union=self.union.update_type(union_type))

    def update_dissolution(self, dissolution_type: UnionDissolutionType | str | None) -> Self:
        """Return a new immutable copy with updated union dissolution type."""
        return self.evolve(union=self.union.update_dissolution(dissolution_type))

    def update_period(self, period: TimePeriod | None) -> Self:
        """Return a new immutable copy with updated union temporal period."""
        return self.evolve(union=self.union.update_period(period))

    def update_marriage_date(self, date: EventDate | str | None) -> Self:
        """Return a new immutable copy with updated union inception date."""
        return self.evolve(union=self.union.update_marriage_date(date))

    def update_dissolution_date(self, date: EventDate | str | None) -> Self:
        """Return a new immutable copy with updated union dissolution date."""
        return self.evolve(union=self.union.update_dissolution_date(date))
