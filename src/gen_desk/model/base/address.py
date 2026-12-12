"""Path: src/gen_desk/model/base/address.py

Structured postal address representation using Pydantic dataclasses.

Operational Role:
    Defines the address representation ('Address') for physical sites,
    repositories, residences, and civil jurisdictions. Preserves street lines,
    city, state/province, postal codes, and binds optional geospatial Coordinates
    with copy-on-write mutators, factory instantiation, and serialization parity.
"""

from __future__ import annotations

import json
from dataclasses import replace
from typing import Any, Self

from pydantic import ConfigDict, Field
from pydantic.dataclasses import dataclass

from gen_desk.core.errors import ModelFormatError
from gen_desk.core.introspectable import IntrospectableMixin
from gen_desk.model.base._coerce import coerce_optional_str, parse_json_payload
from gen_desk.model.base.geo import Coordinates

__version__ = "1.0.1+build.1"

__all__ = ["Address"]


@dataclass(repr=False, config=ConfigDict(frozen=True, extra="forbid", strict=True))
class Address(IntrospectableMixin):
    """Structured postal address capturing street lines, city, state, postal codes, and coordinates."""

    address_line_1: str = Field(
        ..., description="Primary street line or rural route address descriptor."
    )
    address_line_2: str | None = Field(
        default=None,
        description="Optional secondary unit, suite, building, or apartment line.",
    )
    city: str | None = Field(
        default=None, description="Optional city, town, village, or municipality name."
    )
    state: str | None = Field(
        default=None,
        description="Optional state, province, region, or statoid descriptor.",
    )
    postal_code: str | None = Field(
        default=None, description="Optional postal or ZIP routing code."
    )
    coordinates: Coordinates | None = Field(
        default=None, description="Optional benchmark geospatial coordinate centroid."
    )

    def __post_init__(self) -> None:
        """Enforce non-empty primary street line and non-blank optional text fields."""
        if not self.address_line_1.strip():
            raise ModelFormatError(
                "Address address_line_1 cannot be empty or whitespace.",
                details={"field": "address_line_1"},
            )
        for field_name in ("address_line_2", "city", "state", "postal_code"):
            val = getattr(self, field_name)
            if val is not None and not val.strip():
                raise ModelFormatError(
                    f"Address {field_name} cannot be blank if provided.",
                    details={"field": field_name},
                )

    @property
    def formatted_address(self) -> str:
        """Render single-line formatted street address."""
        parts: list[str] = [self.address_line_1]
        if self.address_line_2:
            parts.append(self.address_line_2)
        if self.city and self.state:
            parts.append(f"{self.city}, {self.state}")
        elif self.city:
            parts.append(self.city)
        elif self.state:
            parts.append(self.state)
        if self.postal_code:
            parts.append(self.postal_code)
        return ", ".join(parts)

    @classmethod
    def create(
        cls,
        address_line_1: str,
        address_line_2: str | None = None,
        city: str | None = None,
        state: str | None = None,
        postal_code: str | None = None,
        coordinates: Coordinates | None = None,
    ) -> Address:
        """Factory constructor instantiating a validated Address."""
        clean_1 = coerce_optional_str(address_line_1)
        if clean_1 is None:
            raise ModelFormatError("Address address_line_1 cannot be empty or whitespace.")

        return cls(
            address_line_1=clean_1,
            address_line_2=coerce_optional_str(address_line_2),
            city=coerce_optional_str(city),
            state=coerce_optional_str(state),
            postal_code=coerce_optional_str(postal_code),
            coordinates=coordinates,
        )

    def update_line_1(self, address_line_1: str) -> Self:
        """Return a new immutable copy with updated primary street address line."""
        clean = coerce_optional_str(address_line_1)
        if clean is None:
            raise ModelFormatError("Address address_line_1 cannot be empty or whitespace.")
        if clean == self.address_line_1:
            return self
        return replace(self, address_line_1=clean)

    def update_line_2(self, address_line_2: str | None) -> Self:
        """Return a new immutable copy with updated secondary street address line."""
        clean = coerce_optional_str(address_line_2)
        if clean == self.address_line_2:
            return self
        return replace(self, address_line_2=clean)

    def update_city(self, city: str | None) -> Self:
        """Return a new immutable copy with updated city descriptor."""
        clean = coerce_optional_str(city)
        if clean == self.city:
            return self
        return replace(self, city=clean)

    def update_state(self, state: str | None) -> Self:
        """Return a new immutable copy with updated state descriptor."""
        clean = coerce_optional_str(state)
        if clean == self.state:
            return self
        return replace(self, state=clean)

    def update_postal_code(self, postal_code: str | None) -> Self:
        """Return a new immutable copy with updated postal code."""
        clean = coerce_optional_str(postal_code)
        if clean == self.postal_code:
            return self
        return replace(self, postal_code=clean)

    def update_coordinates(self, coordinates: Coordinates | None) -> Self:
        """Return a new immutable copy with updated geospatial coordinates."""
        if coordinates == self.coordinates:
            return self
        return replace(self, coordinates=coordinates)

    def to_dict(self) -> dict[str, Any]:
        """Serialize Address to a dictionary payload."""
        data: dict[str, Any] = {"address_line_1": self.address_line_1}
        if self.address_line_2 is not None:
            data["address_line_2"] = self.address_line_2
        if self.city is not None:
            data["city"] = self.city
        if self.state is not None:
            data["state"] = self.state
        if self.postal_code is not None:
            data["postal_code"] = self.postal_code
        if self.coordinates is not None:
            data["coordinates"] = self.coordinates.to_dict()
        return data

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> Address:
        """Deserialize a dictionary payload into an immutable Address."""
        if not isinstance(data, dict):
            raise ModelFormatError("Address payload must be a dictionary.")

        raw_1 = data.get("address_line_1")
        if not isinstance(raw_1, str) or not raw_1.strip():
            raise ModelFormatError("Missing required field 'address_line_1' for Address.")

        coords_obj: Coordinates | None = None
        raw_coords = data.get("coordinates")
        if isinstance(raw_coords, dict):
            coords_obj = Coordinates.from_dict(raw_coords)
        elif isinstance(raw_coords, Coordinates):
            coords_obj = raw_coords
        elif raw_coords is not None:
            raise ModelFormatError("Address 'coordinates' must be a dict or Coordinates instance.")

        return cls.create(
            address_line_1=raw_1,
            address_line_2=data.get("address_line_2"),
            city=data.get("city"),
            state=data.get("state"),
            postal_code=data.get("postal_code"),
            coordinates=coords_obj,
        )

    def to_json(self) -> str:
        """Serialize Address to a deterministic JSON string."""
        return json.dumps(self.to_dict(), sort_keys=True, ensure_ascii=False)

    @classmethod
    def from_json(cls, payload: str) -> Address:
        """Deserialize a JSON string directly into an Address instance."""
        return cls.from_dict(parse_json_payload(payload, "Address"))

    def __str__(self) -> str:
        """Render single-line formatted address."""
        return self.formatted_address

    def __repr__(self) -> str:
        """Render precise constructor representation."""
        return (
            f"Address(address_line_1='{self.address_line_1}', "
            f"address_line_2={self.address_line_2!r}, city={self.city!r}, "
            f"state={self.state!r}, postal_code={self.postal_code!r}, "
            f"coordinates={self.coordinates!r})"
        )
