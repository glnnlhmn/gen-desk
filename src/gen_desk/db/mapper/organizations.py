"""Path: src/gen_desk/db/mapper/organizations.py

Bidirectional SQLite row mapper for Organization domain entities.

Operational Role:
    Translates Organization domain models to and from flattened analytical
    rows in the organizations table using shared envelope helpers.
"""

from __future__ import annotations

import json
import sqlite3
from typing import Any

from gen_desk.core.enums.orgs import OrganizationCategory
from gen_desk.db.exceptions import EntityMappingError
from gen_desk.db.mapper.base import (
    BaseRowMapper,
    _deserialize_name_thing,
    _deserialize_notes,
    _deserialize_tombstone,
    _extract_id_str,
    _load_json_list,
    _opt_json_dump,
    _opt_val,
    _serialize_entity_envelope,
    _serialize_name_thing,
)
from gen_desk.model.atom.date import IsoTimestamp
from gen_desk.model.atom.id import LocationID, OrganizationID, SiteID
from gen_desk.model.base.audit import AuditStamp
from gen_desk.model.base.date import TimePeriod
from gen_desk.model.entity.organization import Organization

__version__ = "1.0.1+build.1"

__all__ = [
    "OrganizationRowMapper",
]


class OrganizationRowMapper(BaseRowMapper[Organization]):
    """Bidirectional row mapper for Organization domain entities."""

    def __init__(self) -> None:
        """Initialize OrganizationRowMapper."""
        super().__init__(Organization)

    def to_row(self, entity: Organization) -> dict[str, Any]:
        """Project Organization entity into organizations table row parameters."""
        return {
            "id": entity.id.value,
            "canonical_urn": entity.canonical_urn,
            **_serialize_name_thing(entity.name),
            "category": entity.category.value,
            "parent_org_id": _opt_val(entity.parent_org_id),
            "location_id": _opt_val(entity.location_id),
            "meeting_site_id": _opt_val(entity.meeting_site_id),
            "is_active": 1 if entity.is_active else 0,
            "period_json": _opt_json_dump(entity.period),
            "predecessor_ids_json": json.dumps(
                [p.value for p in entity.predecessor_ids], ensure_ascii=False
            ),
            "successor_ids_json": json.dumps(
                [s.value for s in entity.successor_ids], ensure_ascii=False
            ),
            **_serialize_entity_envelope(entity),
        }

    def from_row(self, row: sqlite3.Row | dict[str, Any]) -> Organization:
        """Hydrate Organization entity from organizations table row."""
        try:
            data = dict(row)
            parent_str = _extract_id_str(data.get("parent_org_id"))
            loc_str = _extract_id_str(data.get("location_id"))
            site_str = _extract_id_str(data.get("meeting_site_id"))
            period_obj = (
                TimePeriod.from_dict(json.loads(data["period_json"]))
                if data.get("period_json")
                else None
            )
            return Organization.create(
                org_id=OrganizationID(data["id"]),
                name=_deserialize_name_thing(data),
                category=OrganizationCategory(data["category"]),
                canonical_urn=data["canonical_urn"],
                parent_org_id=OrganizationID(parent_str) if parent_str else None,
                predecessor_ids=_load_json_list(data.get("predecessor_ids_json")),
                successor_ids=_load_json_list(data.get("successor_ids_json")),
                location_id=LocationID(loc_str) if loc_str else None,
                meeting_site_id=SiteID(site_str) if site_str else None,
                period=period_obj,
                is_active=bool(data.get("is_active", 1)),
                audit=AuditStamp(
                    created_at=IsoTimestamp(data["created_at"]),
                    updated_at=IsoTimestamp(data["updated_at"]),
                ),
                tombstone=_deserialize_tombstone(data, OrganizationID),
                notes=_deserialize_notes(data.get("notes_json")),
            )
        except Exception as err:
            raise EntityMappingError(
                f"Failed to map row to Organization: {err}",
                details={"entity": "Organization", "error": str(err)},
            ) from err
