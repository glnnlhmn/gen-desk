"""Path: src/gen_desk/model/entity/fact_participant.py

Associative participant value object for genealogical Fact assertions.

Operational Role:
    Defines the immutable FactParticipant value object linking secondary
    individuals to a Fact entity with a controlled AssociatedRole and optional
    testimony notes, along with role normalization, copy-on-write mutators,
    total ordering, and dict/JSON serialization parity.
"""

from __future__ import annotations

import json
from dataclasses import replace
from functools import total_ordering
from typing import Any, Self

from pydantic import ConfigDict, Field
from pydantic.dataclasses import dataclass

from gen_desk.core.enums import coerce_enum
from gen_desk.core.enums.core import AssociatedRole
from gen_desk.core.errors import ModelFormatError
from gen_desk.core.introspectable import IntrospectableMixin
from gen_desk.model.atom.id import IndividualID
from gen_desk.model.base.entity import parse_json_object

__version__ = "1.0.1+build.1"

__all__ = ["FactParticipant"]


# ==============================================================================
# 1. NORMALIZATION HELPERS
# ==============================================================================


def _normalize_role(role: AssociatedRole | str) -> AssociatedRole:
    """Resolve enum member or raw string token to canonical AssociatedRole."""
    # Delegate enum matching to Tier 0 coerce_enum and normalize failure message
    try:
        return coerce_enum(AssociatedRole, role, field_name="role")
    except ModelFormatError as exc:
        raise ModelFormatError(f"Cannot normalize '{role}' to a valid AssociatedRole.") from exc


def _opt_clean_str(val: str | None) -> str | None:
    """Strip optional string input while preserving None when absent."""
    return val.strip() if val is not None else None


# ==============================================================================
# 2. FACT PARTICIPANT VALUE OBJECT
# ==============================================================================


@total_ordering
@dataclass(
    repr=False,
    config=ConfigDict(frozen=True, extra="forbid", strict=True),
)
class FactParticipant(IntrospectableMixin):
    """Associative linkage connecting an individual to a fact in a secondary role."""

    individual_id: IndividualID = Field(
        ...,
        description="Canonical IndividualID of the participating individual.",
    )
    role: AssociatedRole = Field(
        default=AssociatedRole.WITNESS,
        description="Role in event: WITNESS, CLERGY, INFORMANT, OFFICIAL, OFFICIANT, etc.",
    )
    notes: str | None = Field(
        default=None,
        description="Optional specific notes on participation or testimony.",
    )

    @classmethod
    def create(
        cls,
        individual_id: IndividualID | str,
        role: AssociatedRole | str = AssociatedRole.WITNESS,
        notes: str | None = None,
    ) -> FactParticipant:
        """Factory constructor instantiating a validated FactParticipant."""
        resolved_id = (
            individual_id
            if isinstance(individual_id, IndividualID)
            else IndividualID(individual_id)
        )
        return cls(
            individual_id=resolved_id,
            role=_normalize_role(role),
            notes=_opt_clean_str(notes),
        )

    def update_role(self, role: AssociatedRole | str) -> Self:
        """Return a new immutable copy with updated participation role."""
        resolved_role = _normalize_role(role)
        # Preserve object identity on no-op role updates
        return self if resolved_role == self.role else replace(self, role=resolved_role)

    def update_notes(self, notes: str | None) -> Self:
        """Return a new immutable copy with updated notes."""
        clean = _opt_clean_str(notes)
        # Preserve object identity on no-op note updates
        return self if clean == self.notes else replace(self, notes=clean)

    def to_dict(self) -> dict[str, Any]:
        """Serialize FactParticipant to a dictionary."""
        data: dict[str, Any] = {
            "individual_id": self.individual_id.value,
            "role": self.role.value,
        }
        # Omit optional notes key when unset to keep payloads compact
        if self.notes is not None:
            data["notes"] = self.notes
        return data

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> FactParticipant:
        """Deserialize a dictionary payload into an immutable FactParticipant."""
        if not isinstance(data, dict):
            raise ModelFormatError("FactParticipant payload must be a dictionary.")
        ind_id = data.get("individual_id")
        if not ind_id:
            raise ModelFormatError("Missing required field 'individual_id' for FactParticipant.")
        return cls.create(
            individual_id=str(ind_id),
            role=data.get("role", AssociatedRole.WITNESS),
            notes=data.get("notes"),
        )

    def to_json(self) -> str:
        """Serialize FactParticipant to a JSON formatted string."""
        return json.dumps(self.to_dict(), ensure_ascii=False)

    @classmethod
    def from_json(cls, payload: str) -> FactParticipant:
        """Deserialize a JSON string directly into a FactParticipant instance."""
        return cls.from_dict(parse_json_object(payload, entity_name="FactParticipant"))

    def __str__(self) -> str:
        suffix = f" ({self.notes})" if self.notes else ""
        return f"{self.individual_id.value} [{self.role.value}]{suffix}"

    def __repr__(self) -> str:
        return (
            f"FactParticipant(individual_id={self.individual_id!r}, "
            f"role={self.role!r}, notes={self.notes!r})"
        )

    def __lt__(self, other: Any) -> bool:
        # Order deterministically by individual_id first, then role token
        if isinstance(other, FactParticipant):
            if self.individual_id != other.individual_id:
                return self.individual_id < other.individual_id
            return self.role.value < other.role.value
        return NotImplemented
