"""Path: src/gen_desk/db/mapper/places.py

Bidirectional SQLite row mappers for Location and Site place entities.

Operational Role:
    Translates Location and Site domain models to and from flattened analytical
    rows in the locations and sites tables using shared envelope and coordinate
    serialization helpers from gen_desk.db.mapper.base.
"""

from __future__ import annotations

import json
import sqlite3
from typing import Any

from gen_desk.core.enums.location import JurisdictionCategory
from gen_desk.core.enums.site import SiteType
from gen_desk.db.exceptions import EntityMappingError
from gen_desk.db.mapper.base import (
    BaseRowMapper,
    _deserialize_coordinates,
    _deserialize_name_thing,
    _deserialize_notes,
    _deserialize_tombstone,
    _extract_id_str,
    _load_json_list,
    _opt_json_dump,
    _opt_val,
    _serialize_coordinates,
    _serialize_entity_envelope,
    _serialize_name_thing,
)
from gen_desk.model.atom.date import IsoTimestamp
from gen_desk.model.atom.id import LocationID, SiteID
from gen_desk.model.base.address import Address
from gen_desk.model.base.audit import AuditStamp
from gen_desk.model.base.date import TimePeriod
from gen_desk.model.entity.location import Location
from gen_desk.model.entity.site import Site

__version__ = "1.0.1+build.1"

__all__ = [
    "LocationRowMapper",
    "SiteRowMapper",
]


def _serialize_address(addr: Address | None) -> dict[str, Any]:
    """Flatten an optional Site Address into prefixed SQLite columns."""
    addr_coords = addr.coordinates if addr else None
    return {
        "address_line_1": addr.address_line_1 if addr else None,
        "address_line_2": addr.address_line_2 if addr else None,
        "address_city": addr.city if addr else None,
        "address_state": addr.state if addr else None,
        "address_postal_code": addr.postal_code if addr else None,
        **_serialize_coordinates(addr_coords, prefix="address_"),
    }


def _deserialize_address(data: dict[str, Any]) -> Address | None:
    """Reconstruct an optional Site Address from prefixed SQLite columns."""
    if not data.get("address_line_1"):
        return None
    return Address(
        address_line_1=data["address_line_1"],
        address_line_2=data.get("address_line_2"),
        city=data.get("address_city"),
        state=data.get("address_state"),
        postal_code=data.get("address_postal_code"),
        coordinates=_deserialize_coordinates(data, prefix="address_"),
    )


class LocationRowMapper(BaseRowMapper[Location]):
    """Bidirectional row mapper for Location domain entities."""

    def __init__(self) -> None:
        """Initialize LocationRowMapper."""
        super().__init__(Location)

    def to_row(self, entity: Location) -> dict[str, Any]:
        """Project Location entity into locations table row parameters."""
        return {
            "id": entity.id.value,
            "canonical_urn": entity.canonical_urn,
            **_serialize_name_thing(entity.name),
            "category": entity.category.value,
            "parent_id": _opt_val(entity.parent_id),
            "is_primary_local_authority": 1 if entity.is_primary_local_authority else 0,
            "is_unincorporated": 1 if entity.is_unincorporated else 0,
            **_serialize_coordinates(entity.coordinates),
            "period_json": _opt_json_dump(entity.period),
            "predecessor_ids_json": json.dumps(
                [p.value for p in entity.predecessor_ids], ensure_ascii=False
            ),
            "successor_ids_json": json.dumps(
                [s.value for s in entity.successor_ids], ensure_ascii=False
            ),
            **_serialize_entity_envelope(entity),
        }

    def from_row(self, row: sqlite3.Row | dict[str, Any]) -> Location:
        """Hydrate Location entity from locations table row."""
        try:
            data = dict(row)
            pid_str = _extract_id_str(data.get("parent_id"))
            period_obj = (
                TimePeriod.from_dict(json.loads(data["period_json"]))
                if data.get("period_json")
                else None
            )
            return Location.create(
                location_id=LocationID(data["id"]),
                name=_deserialize_name_thing(data),
                category=JurisdictionCategory(data["category"]),
                canonical_urn=data["canonical_urn"],
                audit=AuditStamp(
                    created_at=IsoTimestamp(data["created_at"]),
                    updated_at=IsoTimestamp(data["updated_at"]),
                ),
                tombstone=_deserialize_tombstone(data, LocationID),
                notes=_deserialize_notes(data.get("notes_json")),
                parent_id=LocationID(pid_str) if pid_str else None,
                predecessor_ids=_load_json_list(data.get("predecessor_ids_json")),
                successor_ids=_load_json_list(data.get("successor_ids_json")),
                is_primary_local_authority=bool(data.get("is_primary_local_authority", 0)),
                is_unincorporated=bool(data.get("is_unincorporated", 0)),
                period=period_obj,
                coordinates=_deserialize_coordinates(data),
            )
        except Exception as err:
            raise EntityMappingError(
                f"Failed to map row to Location: {err}",
                details={"entity": "Location", "error": str(err)},
            ) from err


class SiteRowMapper(BaseRowMapper[Site]):
    """Bidirectional row mapper for Site domain entities."""

    def __init__(self) -> None:
        """Initialize SiteRowMapper."""
        super().__init__(Site)

    def to_row(self, entity: Site) -> dict[str, Any]:
        """Project Site entity into sites table row parameters."""
        return {
            "id": entity.id.value,
            "canonical_urn": entity.canonical_urn,
            **_serialize_name_thing(entity.name),
            "category": entity.category.value,
            "location_id": entity.location_id.value,
            "is_active": 1 if entity.is_active else 0,
            **_serialize_address(entity.address),
            **_serialize_coordinates(entity.coordinates),
            "period_json": _opt_json_dump(entity.period),
            **_serialize_entity_envelope(entity),
        }

    def from_row(self, row: sqlite3.Row | dict[str, Any]) -> Site:
        """Hydrate Site entity from sites table row."""
        try:
            data = dict(row)
            period_obj = (
                TimePeriod.from_dict(json.loads(data["period_json"]))
                if data.get("period_json")
                else None
            )
            return Site.create(
                site_id=SiteID(data["id"]),
                name=_deserialize_name_thing(data),
                category=SiteType(data["category"]),
                canonical_urn=data["canonical_urn"],
                location_id=LocationID(data["location_id"]),
                is_active=bool(data.get("is_active", 1)),
                address=_deserialize_address(data),
                coordinates=_deserialize_coordinates(data),
                period=period_obj,
                audit=AuditStamp(
                    created_at=IsoTimestamp(data["created_at"]),
                    updated_at=IsoTimestamp(data["updated_at"]),
                ),
                tombstone=_deserialize_tombstone(data, SiteID),
                notes=_deserialize_notes(data.get("notes_json")),
            )
        except Exception as err:
            raise EntityMappingError(
                f"Failed to map row to Site: {err}",
                details={"entity": "Site", "error": str(err)},
            ) from err
