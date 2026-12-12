"""Path: src/gen_desk/db/mapper/personas.py

Bidirectional SQLite row mappers for Individual and Family entities.

Operational Role:
    Translates Individual and Family domain models to and from flattened
    analytical rows in the individuals and families tables.
"""

from __future__ import annotations

import json
import sqlite3
from typing import Any

from gen_desk.core.enums.vital import UnionType
from gen_desk.db.exceptions import EntityMappingError
from gen_desk.db.mapper.base import (
    BaseRowMapper,
    _date_sort,
    _deserialize_notes,
    _deserialize_tombstone,
    _load_json_list,
    _opt_json_dump,
    _opt_val,
    _serialize_entity_envelope,
)
from gen_desk.model.atom.date import IsoTimestamp
from gen_desk.model.atom.id import FamilyID, IndividualID
from gen_desk.model.base.audit import AuditStamp
from gen_desk.model.base.date import EventDate, TimePeriod
from gen_desk.model.base.family import ChildLink, FamilyUnion
from gen_desk.model.base.name import NamePerson
from gen_desk.model.entity.family import Family
from gen_desk.model.entity.individual import Individual

__version__ = "1.0.1+build.1"

__all__ = [
    "FamilyRowMapper",
    "IndividualRowMapper",
]


class IndividualRowMapper(BaseRowMapper[Individual]):
    """Bidirectional row mapper for Individual domain entities."""

    def __init__(self) -> None:
        """Initialize IndividualRowMapper."""
        super().__init__(Individual)

    def to_row(self, entity: Individual) -> dict[str, Any]:
        """Project Individual entity into individuals table row parameters."""
        return {
            "id": entity.id.value,
            "canonical_urn": entity.canonical_urn,
            "raw_name": entity.name.raw,
            "canonical_name": entity.name.canonical,
            "prefix": entity.name.prefix,
            "given_name": entity.name.given,
            "middle_name": entity.name.middle,
            "surname": entity.name.surname,
            "suffix": entity.name.suffix,
            "married_names_json": json.dumps(list(entity.name.married), ensure_ascii=False),
            "aliases_json": json.dumps(list(entity.name.aliases), ensure_ascii=False),
            "alt_spellings_json": json.dumps(list(entity.name.alt_spellings), ensure_ascii=False),
            "name_comment": entity.name.comment,
            "gender": entity.gender.value,
            "is_deceased": 1 if entity.is_deceased else 0,
            "birth_year": entity.birth_year,
            "birth_date_sort": _date_sort(entity.birth_date),
            "birth_date_json": _opt_json_dump(entity.birth_date),
            "death_year": entity.death_year,
            "death_date_sort": _date_sort(entity.death_date),
            "death_date_json": _opt_json_dump(entity.death_date),
            "birth_place_id": _opt_val(entity.birth_place_id),
            "death_place_id": _opt_val(entity.death_place_id),
            **_serialize_entity_envelope(entity),
        }

    def from_row(self, row: sqlite3.Row | dict[str, Any]) -> Individual:
        """Hydrate Individual entity from individuals table row."""
        try:
            data = dict(row)
            name_obj = NamePerson(
                raw=data["raw_name"],
                canonical=data["canonical_name"],
                prefix=data.get("prefix"),
                given=data["given_name"],
                middle=data.get("middle_name"),
                surname=data.get("surname"),
                suffix=data.get("suffix"),
                married=_load_json_list(data.get("married_names_json")),
                aliases=_load_json_list(data.get("aliases_json")),
                alt_spellings=_load_json_list(data.get("alt_spellings_json")),
                comment=data.get("name_comment"),
            )
            b_date = (
                EventDate.from_dict(json.loads(data["birth_date_json"]))
                if data.get("birth_date_json")
                else None
            )
            d_date = (
                EventDate.from_dict(json.loads(data["death_date_json"]))
                if data.get("death_date_json")
                else None
            )
            return Individual.create(
                individual_id=IndividualID(data["id"]),
                name=name_obj,
                canonical_urn=data["canonical_urn"],
                gender=data.get("gender", "U"),
                birth_date=b_date,
                death_date=d_date,
                birth_place_id=data.get("birth_place_id"),
                death_place_id=data.get("death_place_id"),
                is_deceased=bool(data.get("is_deceased", 1)),
                audit=AuditStamp(
                    created_at=IsoTimestamp(data["created_at"]),
                    updated_at=IsoTimestamp(data["updated_at"]),
                ),
                tombstone=_deserialize_tombstone(data, IndividualID),
                notes=_deserialize_notes(data.get("notes_json")),
            )
        except Exception as err:
            raise EntityMappingError(
                f"Failed to map row to Individual: {err}",
                details={"entity": "Individual", "error": str(err)},
            ) from err


class FamilyRowMapper(BaseRowMapper[Family]):
    """Bidirectional row mapper for Family domain entities."""

    def __init__(self) -> None:
        """Initialize FamilyRowMapper."""
        super().__init__(Family)

    def to_row(self, entity: Family) -> dict[str, Any]:
        """Project Family entity into families table row parameters."""
        u_period = entity.union.period
        return {
            "id": entity.id.value,
            "canonical_urn": entity.canonical_urn,
            "union_type": entity.union.union_type.value,
            "dissolution_type": _opt_val(entity.union.dissolution_type),
            "start_date_json": _opt_json_dump(u_period.start_date if u_period else None),
            "end_date_json": _opt_json_dump(u_period.end_date if u_period else None),
            "partner_ids_json": json.dumps(
                [p.value for p in entity.partner_ids], ensure_ascii=False
            ),
            "children_json": json.dumps([c.to_dict() for c in entity.children], ensure_ascii=False),
            **_serialize_entity_envelope(entity),
        }

    def from_row(self, row: sqlite3.Row | dict[str, Any]) -> Family:
        """Hydrate Family entity from families table row."""
        try:
            data = dict(row)
            start_date = (
                EventDate.from_dict(json.loads(data["start_date_json"]))
                if data.get("start_date_json")
                else None
            )
            end_date = (
                EventDate.from_dict(json.loads(data["end_date_json"]))
                if data.get("end_date_json")
                else None
            )
            period = (
                TimePeriod(start_date=start_date, end_date=end_date)
                if start_date is not None or end_date is not None
                else None
            )
            union_obj = FamilyUnion.create(
                union_type=data.get("union_type", UnionType.UNKNOWN),
                dissolution_type=data.get("dissolution_type"),
                period=period,
            )
            children_objs = [
                ChildLink.from_dict(c)
                for c in _load_json_list(data.get("children_json"))
                if isinstance(c, dict)
            ]
            return Family.create(
                family_id=FamilyID(data["id"]),
                canonical_urn=data["canonical_urn"],
                union=union_obj,
                partner_ids=_load_json_list(data.get("partner_ids_json")),
                children=children_objs,
                audit=AuditStamp(
                    created_at=IsoTimestamp(data["created_at"]),
                    updated_at=IsoTimestamp(data["updated_at"]),
                ),
                tombstone=_deserialize_tombstone(data, FamilyID),
                notes=_deserialize_notes(data.get("notes_json")),
            )
        except Exception as err:
            raise EntityMappingError(
                f"Failed to map row to Family: {err}",
                details={"entity": "Family", "error": str(err)},
            ) from err
