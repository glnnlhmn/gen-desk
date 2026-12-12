"""Path: src/gen_desk/db/mapper/facts.py

Bidirectional SQLite row mapper for Fact domain entities.

Operational Role:
    Translates Fact domain models to and from flattened analytical rows in
    the facts table, deriving chronological sort keys and 4-digit calendar years.
"""

from __future__ import annotations

import json
import sqlite3
from typing import Any

from gen_desk.core.dates import parse_iso_date_parts
from gen_desk.core.enums.core import FactType
from gen_desk.db.exceptions import EntityMappingError
from gen_desk.db.mapper.base import (
    BaseRowMapper,
    _deserialize_notes,
    _deserialize_tombstone,
    _extract_id_str,
    _load_json_list,
    _opt_json_dump,
    _opt_val,
    _serialize_entity_envelope,
)
from gen_desk.model.atom.date import IsoTimestamp
from gen_desk.model.atom.id import FactID, FamilyID, IndividualID, LocationID, SiteID
from gen_desk.model.base.audit import AuditStamp
from gen_desk.model.base.date import EventDate, TimePeriod
from gen_desk.model.base.source import SourceReference
from gen_desk.model.entity.fact import Fact, FactParticipant

__version__ = "1.0.1+build.1"

__all__ = [
    "FactRowMapper",
]


def _extract_fact_sort_and_year(
    date_obj: EventDate | TimePeriod | None,
) -> tuple[str | None, int | None]:
    """Derive chronological sort key and 4-digit calendar year from a Fact date."""
    fact_sort: str | None = None
    if isinstance(date_obj, EventDate):
        fact_sort = date_obj.date.value
    elif isinstance(date_obj, TimePeriod) and date_obj.start_date:
        fact_sort = date_obj.start_date.date.value
    fact_year = parse_iso_date_parts(fact_sort)[0] if fact_sort is not None else None
    return fact_sort, fact_year


class FactRowMapper(BaseRowMapper[Fact]):
    """Bidirectional row mapper for Fact domain entities."""

    def __init__(self) -> None:
        """Initialize FactRowMapper."""
        super().__init__(Fact)

    def to_row(self, entity: Fact) -> dict[str, Any]:
        """Project Fact entity into facts table row parameters."""
        fact_sort, fact_year = _extract_fact_sort_and_year(entity.date)
        return {
            "id": entity.id.value,
            "canonical_urn": entity.canonical_urn,
            "fact_type": entity.fact_type.value,
            "title": entity.title,
            "primary_subject_id": entity.primary_subject_id.value,
            "fact_year": fact_year,
            "fact_date_sort": fact_sort,
            "date_json": _opt_json_dump(entity.date),
            "location_id": _opt_val(entity.location_id),
            "site_id": _opt_val(entity.site_id),
            "value": entity.value,
            "description": entity.description,
            "narrative": entity.narrative,
            "participants_json": json.dumps(
                [p.to_dict() for p in entity.participants], ensure_ascii=False
            ),
            "citations_json": json.dumps(
                [c.to_dict() for c in entity.citations], ensure_ascii=False
            ),
            **_serialize_entity_envelope(entity),
        }

    def from_row(self, row: sqlite3.Row | dict[str, Any]) -> Fact:
        """Hydrate Fact entity from facts table row."""
        try:
            data = dict(row)
            raw_subj = str(data["primary_subject_id"])
            subj_id: IndividualID | FamilyID = (
                FamilyID(raw_subj) if raw_subj.startswith("FAM-") else IndividualID(raw_subj)
            )
            date_obj = json.loads(data["date_json"]) if data.get("date_json") else None
            loc_str = _extract_id_str(data.get("location_id"))
            site_str = _extract_id_str(data.get("site_id"))

            participants = [
                FactParticipant.from_dict(p)
                for p in _load_json_list(data.get("participants_json"))
                if isinstance(p, dict)
            ]
            citations = [
                SourceReference.from_dict(c)
                for c in _load_json_list(data.get("citations_json"))
                if isinstance(c, dict)
            ]

            return Fact.create(
                fact_id=FactID(data["id"]),
                canonical_urn=data["canonical_urn"],
                fact_type=FactType(data["fact_type"]),
                title=data["title"],
                primary_subject_id=subj_id,
                date=date_obj,
                location_id=LocationID(loc_str) if loc_str else None,
                site_id=SiteID(site_str) if site_str else None,
                value=data.get("value"),
                description=data.get("description"),
                narrative=data.get("narrative"),
                participants=participants,
                citations=citations,
                audit=AuditStamp(
                    created_at=IsoTimestamp(data["created_at"]),
                    updated_at=IsoTimestamp(data["updated_at"]),
                ),
                tombstone=_deserialize_tombstone(data, FactID),
                notes=_deserialize_notes(data.get("notes_json")),
            )
        except Exception as err:
            raise EntityMappingError(
                f"Failed to map row to Fact: {err}",
                details={"entity": "Fact", "error": str(err)},
            ) from err
