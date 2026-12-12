"""Path: src/gen_desk/model/base/family.py

Relational value objects representing domestic unions and pedigree linkages.

Operational Role:
    Defines foundational domestic relational composites ChildLink and FamilyUnion.
    Delegates pedigree, union-type, and dissolution normalization to Tier 0
    gda.core.enums.vital normalizers while providing total ordering,
    copy-on-write mutators, and dict/JSON serialization parity.
"""

from __future__ import annotations

import json
from dataclasses import replace
from functools import total_ordering
from typing import Any, Self

from pydantic import ConfigDict, Field
from pydantic.dataclasses import dataclass

from gen_desk.core.enums.vital import (
    PedigreeType,
    UnionDissolutionType,
    UnionType,
    normalize_dissolution_type,
    normalize_pedigree,
    normalize_union_type,
)
from gen_desk.core.errors import ModelFormatError
from gen_desk.core.introspectable import IntrospectableMixin
from gen_desk.model.atom.id import IndividualID
from gen_desk.model.base._coerce import parse_json_payload
from gen_desk.model.base.date import EventDate, TimePeriod

__version__ = "1.0.1+build.1"

__all__ = ["ChildLink", "FamilyUnion"]


@total_ordering
@dataclass(repr=False, config=ConfigDict(frozen=True, extra="forbid", strict=True))
class ChildLink(IntrospectableMixin):
    """Associative child relationship link within a domestic or biological family unit."""

    child_id: IndividualID = Field(..., description="Canonical IndividualID of the child.")
    pedigree: PedigreeType = Field(
        default=PedigreeType.BIRTH,
        description="Lineage classification: Birth, Adopted, Step, Foster, Unknown.",
    )

    @classmethod
    def create(
        cls,
        child_id: IndividualID | str,
        pedigree: PedigreeType | str = PedigreeType.BIRTH,
    ) -> ChildLink:
        """Factory constructor instantiating a validated ChildLink."""
        cid = child_id if isinstance(child_id, IndividualID) else IndividualID(child_id)
        return cls(child_id=cid, pedigree=normalize_pedigree(pedigree))

    def update_pedigree(self, pedigree: PedigreeType | str) -> Self:
        """Return a new immutable copy with updated pedigree classification."""
        ped = normalize_pedigree(pedigree)
        if ped == self.pedigree:
            return self
        return replace(self, pedigree=ped)

    def to_dict(self) -> dict[str, Any]:
        """Serialize ChildLink to a dictionary."""
        return {
            "child_id": self.child_id.value,
            "pedigree": self.pedigree.value,
        }

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> ChildLink:
        """Deserialize a dictionary payload into an immutable ChildLink."""
        if not isinstance(data, dict):
            raise ModelFormatError("ChildLink payload must be a dictionary.")
        cid = data.get("child_id")
        if not isinstance(cid, (str, IndividualID)) or not str(cid).strip():
            raise ModelFormatError("Missing required field 'child_id' for ChildLink.")
        ped = data.get("pedigree", PedigreeType.BIRTH)
        return cls.create(child_id=cid, pedigree=ped)

    def to_json(self) -> str:
        """Serialize ChildLink to a deterministic JSON string."""
        return json.dumps(self.to_dict(), sort_keys=True, ensure_ascii=False)

    @classmethod
    def from_json(cls, payload: str) -> ChildLink:
        """Deserialize a JSON string directly into a ChildLink instance."""
        return cls.from_dict(parse_json_payload(payload, "ChildLink"))

    def __str__(self) -> str:
        """Render readable summary of the child linkage."""
        return f"{self.child_id.value} ({self.pedigree.value})"

    def __repr__(self) -> str:
        """Render explicit representation."""
        return f"ChildLink(child_id={self.child_id!r}, pedigree={self.pedigree})"

    def __lt__(self, other: Any) -> bool:
        """Support deterministic sorting by child_id and pedigree."""
        if isinstance(other, ChildLink):
            if self.child_id != other.child_id:
                return self.child_id < other.child_id
            return self.pedigree.value < other.pedigree.value
        return NotImplemented


@dataclass(repr=False, config=ConfigDict(frozen=True, extra="forbid", strict=True))
class FamilyUnion(IntrospectableMixin):
    """Characterization of union inception, dissolution, and temporal bounds."""

    union_type: UnionType = Field(
        default=UnionType.UNKNOWN,
        description="Classification of union formation (MARRIED, INFORMAL, etc.).",
    )
    dissolution_type: UnionDissolutionType | None = Field(
        default=None,
        description="Classification of termination (DIVORCE, SEPARATION, DEATH, etc.).",
    )
    period: TimePeriod | None = Field(
        default=None,
        description="Chronological bounds of the union (inception to termination).",
    )

    @classmethod
    def create(
        cls,
        union_type: UnionType | str = UnionType.UNKNOWN,
        dissolution_type: UnionDissolutionType | str | None = None,
        period: TimePeriod | None = None,
    ) -> FamilyUnion:
        """Factory constructor instantiating a validated FamilyUnion."""
        return cls(
            union_type=normalize_union_type(union_type),
            dissolution_type=normalize_dissolution_type(dissolution_type),
            period=period,
        )

    def update_type(self, union_type: UnionType | str) -> Self:
        """Return a new immutable copy with updated union type."""
        u_type = normalize_union_type(union_type)
        if u_type == self.union_type:
            return self
        return replace(self, union_type=u_type)

    def update_dissolution(self, dissolution_type: UnionDissolutionType | str | None) -> Self:
        """Return a new immutable copy with updated dissolution type."""
        d_type = normalize_dissolution_type(dissolution_type)
        if d_type == self.dissolution_type:
            return self
        return replace(self, dissolution_type=d_type)

    def update_period(self, period: TimePeriod | None) -> Self:
        """Return a new immutable copy with updated chronological period."""
        if period == self.period:
            return self
        return replace(self, period=period)

    def update_marriage_date(self, date: EventDate | str | None) -> Self:
        """Return a new immutable copy updating the start (marriage/union) date."""
        resolved_date = (
            date if (date is None or isinstance(date, EventDate)) else EventDate.create(date)
        )
        end = self.period.end_date if self.period is not None else None
        new_period = (
            None
            if resolved_date is None and end is None
            else TimePeriod(start_date=resolved_date, end_date=end)
        )
        return self.update_period(new_period)

    def update_dissolution_date(self, date: EventDate | str | None) -> Self:
        """Return a new immutable copy updating the end (dissolution) date."""
        resolved_date = (
            date if (date is None or isinstance(date, EventDate)) else EventDate.create(date)
        )
        start = self.period.start_date if self.period is not None else None
        new_period = (
            None
            if start is None and resolved_date is None
            else TimePeriod(start_date=start, end_date=resolved_date)
        )
        return self.update_period(new_period)

    def to_dict(self) -> dict[str, Any]:
        """Serialize FamilyUnion to a dictionary."""
        data: dict[str, Any] = {"union_type": self.union_type.value}
        if self.dissolution_type is not None:
            data["dissolution_type"] = self.dissolution_type.value
        if self.period is not None:
            data["period"] = self.period.to_dict()
        return data

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> FamilyUnion:
        """Deserialize a dictionary payload into an immutable FamilyUnion."""
        if not isinstance(data, dict):
            raise ModelFormatError("FamilyUnion payload must be a dictionary.")
        raw_period = data.get("period")
        period_obj: TimePeriod | None = None
        if isinstance(raw_period, dict):
            period_obj = TimePeriod.from_dict(raw_period)
        elif isinstance(raw_period, TimePeriod):
            period_obj = raw_period

        return cls.create(
            union_type=data.get("union_type", UnionType.UNKNOWN),
            dissolution_type=data.get("dissolution_type"),
            period=period_obj,
        )

    def to_json(self) -> str:
        """Serialize FamilyUnion to a deterministic JSON string."""
        return json.dumps(self.to_dict(), sort_keys=True, ensure_ascii=False)

    @classmethod
    def from_json(cls, payload: str) -> FamilyUnion:
        """Deserialize a JSON string directly into a FamilyUnion instance."""
        return cls.from_dict(parse_json_payload(payload, "FamilyUnion"))

    def __str__(self) -> str:
        """Render readable summary of the union state."""
        parts = [f"Type: {self.union_type.value}"]
        if self.dissolution_type:
            parts.append(f"Dissolved: {self.dissolution_type.value}")
        if self.period:
            parts.append(f"Period: {self.period}")
        return ", ".join(parts)

    def __repr__(self) -> str:
        return (
            f"FamilyUnion(union_type={self.union_type}, "
            f"dissolution_type={self.dissolution_type}, period={self.period!r})"
        )
