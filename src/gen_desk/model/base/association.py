"""Path: src/gen_desk/model/base/association.py

Associated participant representation using Pydantic dataclasses.

Operational Role:
    Defines the participant record ('AssociatedIndividual') for secondary
    individuals mentioned in historical evidentiary records. Enforces resolution
    via either a canonical IndividualID or verbatim name_raw, governed by
    authoritative core role enumerations, secondary site references, and
    lightweight contextual comments.
"""

from __future__ import annotations

import json
from dataclasses import replace
from typing import Any, Self

from pydantic import ConfigDict, Field
from pydantic.dataclasses import dataclass

from gen_desk.core.enums.core import AssociatedRole
from gen_desk.core.errors import ModelFormatError
from gen_desk.core.introspectable import IntrospectableMixin
from gen_desk.core.logging import GDALogger
from gen_desk.model.atom.id import IndividualID, SiteID
from gen_desk.model.base._coerce import coerce_model_enum, coerce_optional_str, parse_json_payload

__version__ = "1.0.1+build.1"

__all__ = ["AssociatedIndividual"]

_logger = GDALogger(__name__)


def _resolve_optional_individual_id(value: IndividualID | str | None) -> IndividualID | None:
    """Resolve an optional IndividualID or string token."""
    if value is None or isinstance(value, IndividualID):
        return value
    return IndividualID(value)


def _resolve_optional_site_id(value: SiteID | str | None) -> SiteID | None:
    """Resolve an optional SiteID or string token."""
    if value is None or isinstance(value, SiteID):
        return value
    return SiteID(value)


@dataclass(repr=False, config=ConfigDict(frozen=True, extra="forbid", strict=True))
class AssociatedIndividual(IntrospectableMixin):
    """Secondary participant mentioned in an archival source or assertion."""

    role: AssociatedRole = AssociatedRole.OTHER
    individual_id: IndividualID | None = None
    name_raw: str | None = None
    role_verbatim: str | None = None
    tertiary_roles: list[AssociatedRole] = Field(default_factory=list)
    residence: SiteID | None = None
    comment: str | None = None

    def __post_init__(self) -> None:
        """Enforce identity invariant and role disjointness rules."""
        has_id = self.individual_id is not None
        has_name = self.name_raw is not None and bool(self.name_raw.strip())

        if not has_id and not has_name:
            err_msg = (
                "AssociatedIndividual requires either a valid 'individual_id' "
                "or a non-empty 'name_raw'."
            )
            _logger.debug(
                "AssociatedIndividual identity validation failed",
                details={"role": self.role.value, "has_id": has_id, "has_name": has_name},
            )
            raise ModelFormatError(
                err_msg,
                details={"field": "individual_id/name_raw", "role": self.role.value},
            )

        if self.role in self.tertiary_roles:
            err_msg = (
                f"Primary role '{self.role.name}' cannot be duplicated "
                f"in tertiary_roles: {[r.name for r in self.tertiary_roles]}"
            )
            _logger.debug(
                "AssociatedIndividual role overlap detected",
                details={"role": self.role.value},
            )
            raise ModelFormatError(
                err_msg,
                details={"role": self.role.value, "field": "tertiary_roles"},
            )

        if len(self.tertiary_roles) != len(set(self.tertiary_roles)):
            err_msg = "Duplicate roles detected within tertiary_roles list."
            _logger.debug("AssociatedIndividual duplicate tertiary_roles detected")
            raise ModelFormatError(err_msg, details={"field": "tertiary_roles"})

    @classmethod
    def create(
        cls,
        individual_id: IndividualID | str | None = None,
        name_raw: str | None = None,
        role: AssociatedRole | str = AssociatedRole.OTHER,
        role_verbatim: str | None = None,
        tertiary_roles: list[AssociatedRole | str] | None = None,
        residence: SiteID | str | None = None,
        comment: str | None = None,
    ) -> AssociatedIndividual:
        """Factory constructor instantiating a validated AssociatedIndividual."""
        resolved_role = coerce_model_enum(AssociatedRole, role, field_name="role")
        resolved_tertiary = [
            coerce_model_enum(AssociatedRole, r, field_name="tertiary_roles")
            for r in (tertiary_roles or [])
        ]

        return cls(
            role=resolved_role,
            individual_id=_resolve_optional_individual_id(individual_id),
            name_raw=coerce_optional_str(name_raw),
            role_verbatim=coerce_optional_str(role_verbatim),
            tertiary_roles=resolved_tertiary,
            residence=_resolve_optional_site_id(residence),
            comment=coerce_optional_str(comment),
        )

    def update_role(self, role: AssociatedRole | str) -> Self:
        """Return a new immutable copy with updated primary role."""
        resolved_role = coerce_model_enum(AssociatedRole, role, field_name="role")
        if resolved_role == self.role:
            return self
        return replace(self, role=resolved_role)

    def update_residence(self, residence: SiteID | str | None) -> Self:
        """Return a new immutable copy with updated residence anchor."""
        resolved = _resolve_optional_site_id(residence)
        if resolved == self.residence:
            return self
        return replace(self, residence=resolved)

    def update_comment(self, comment: str | None) -> Self:
        """Return a new immutable copy with updated commentary."""
        clean = coerce_optional_str(comment)
        if clean == self.comment:
            return self
        return replace(self, comment=clean)

    def to_dict(self) -> dict[str, Any]:
        """Serialize associated individual into a primitive dictionary representation."""
        return {
            "role": self.role.value,
            "individual_id": str(self.individual_id) if self.individual_id else None,
            "name_raw": self.name_raw,
            "role_verbatim": self.role_verbatim,
            "tertiary_roles": [r.value for r in self.tertiary_roles],
            "residence": str(self.residence) if self.residence else None,
            "comment": self.comment,
        }

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> AssociatedIndividual:
        """Deserialize a dictionary payload into an immutable AssociatedIndividual."""
        if not isinstance(data, dict):
            raise ModelFormatError("AssociatedIndividual payload must be a dictionary.")
        return cls.create(
            role=data.get("role", AssociatedRole.OTHER),
            individual_id=data.get("individual_id"),
            name_raw=data.get("name_raw"),
            role_verbatim=data.get("role_verbatim"),
            tertiary_roles=data.get("tertiary_roles"),
            residence=data.get("residence"),
            comment=data.get("comment"),
        )

    def to_json(self) -> str:
        """Serialize AssociatedIndividual to a deterministic JSON string."""
        return json.dumps(self.to_dict(), sort_keys=True, ensure_ascii=False)

    @classmethod
    def from_json(cls, payload: str) -> AssociatedIndividual:
        """Deserialize a JSON string directly into an AssociatedIndividual instance."""
        return cls.from_dict(parse_json_payload(payload, "AssociatedIndividual"))

    def __str__(self) -> str:
        label = str(self.individual_id) if self.individual_id else (self.name_raw or "Unknown")
        roles_summary = [self.role.value, *(r.value for r in self.tertiary_roles)]
        return f"{label} ({', '.join(roles_summary)})"

    def __repr__(self) -> str:
        return (
            f"{self.__class__.__name__}(role={self.role}, "
            f"individual_id={self.individual_id!r}, name_raw={self.name_raw!r}, "
            f"role_verbatim={self.role_verbatim!r}, tertiary_roles={self.tertiary_roles!r}, "
            f"residence={self.residence!r}, comment={self.comment!r})"
        )
