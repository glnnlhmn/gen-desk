"""Path: src/gen_desk/db/mapper/base.py

Base contract and shared serialization helpers for GDA SQLite row mappers.

Operational Role:
    Defines the generic BaseRowMapper[T] abstract class and shared helper
    functions for flattening and hydrating BaseEntity envelopes, Coordinates,
    NameThing, Note lists, Tombstone records, SmartIDs, calendar years,
    EventDates, and SourceRecord envelopes across all entity, archival source,
    and cross-reference row mappers.
"""

from __future__ import annotations

import json
import sqlite3
from abc import ABC, abstractmethod
from typing import Any

from gen_desk.core.dates import parse_iso_date_parts
from gen_desk.core.errors import ModelFormatError
from gen_desk.core.introspectable import IntrospectableMixin
from gen_desk.core.types import FOUR_DIGIT_YEAR_REGEX
from gen_desk.db.exceptions import EntityMappingError
from gen_desk.model.atom.date import IsoTimestamp
from gen_desk.model.atom.geo import Latitude, Longitude
from gen_desk.model.atom.id import AtomID
from gen_desk.model.base.date import EventDate
from gen_desk.model.base.entity import BaseEntity
from gen_desk.model.base.geo import Coordinates
from gen_desk.model.base.name import HistoricVariant, NameThing
from gen_desk.model.base.note import Note
from gen_desk.model.base.source import SourceRecord
from gen_desk.model.base.tombstone import Tombstone

__version__ = "1.0.1+build.1"

__all__ = [
    "BaseRowMapper",
    "_base_source_columns",
    "_date_sort",
    "_date_year",
    "_deserialize_coordinates",
    "_deserialize_name_thing",
    "_deserialize_notes",
    "_deserialize_tombstone",
    "_extract_id_str",
    "_extract_year_from_text",
    "_hydrate_from_payload",
    "_load_json_list",
    "_opt_bool_int",
    "_opt_json_dump",
    "_opt_val",
    "_opt_year",
    "_serialize_coordinates",
    "_serialize_entity_envelope",
    "_serialize_name_thing",
]


# ==============================================================================
# 1. SCALAR, TEMPORAL & JSON EXTRACTION HELPERS
# ==============================================================================


def _extract_id_str(val: Any) -> str | None:
    """Extract plain ID string from raw string, dict dump, or AtomID."""
    if val is None:
        return None
    if isinstance(val, dict):
        return str(val.get("value", "")).strip() or None
    return str(val).strip() or None


def _opt_val(val: Any) -> str | None:
    """Extract string value from an optional atom/enum or return None."""
    if val is None:
        return None
    return str(val.value) if hasattr(val, "value") else str(val)


def _opt_year(val: Any) -> int | None:
    """Extract optional integer year from a HistoricalYear or None."""
    if val is None:
        return None
    return int(val.value)


def _opt_bool_int(val: bool | None) -> int | None:
    """Convert an optional boolean into SQLite integer (1, 0, or None)."""
    if val is None:
        return None
    return 1 if val else 0


def _opt_json_dump(obj: Any) -> str | None:
    """Serialize an optional object supporting to_dict() into a JSON string, or None."""
    if obj is None:
        return None
    payload = obj.to_dict() if hasattr(obj, "to_dict") else obj
    return json.dumps(payload, ensure_ascii=False)


def _load_json_list(raw: str | None) -> list[Any]:
    """Parse an optional JSON array string into a Python list, defaulting to []."""
    if not raw:
        return []
    return list(json.loads(raw))


def _date_year(ev_date: EventDate | None) -> int | None:
    """Extract integer year from an optional EventDate using parse_iso_date_parts."""
    if ev_date is None:
        return None
    year, _, _ = parse_iso_date_parts(ev_date.date.value)
    return year


def _date_sort(ev_date: EventDate | None) -> str | None:
    """Extract sortable ISO date string from an optional EventDate."""
    if ev_date is None:
        return None
    return str(ev_date.date.value)


def _extract_year_from_text(date_text: str | None) -> int | None:
    """Extract 4-digit calendar year via parse_iso_date_parts with regex fallback for free text."""
    if not date_text:
        return None
    try:
        year, _, _ = parse_iso_date_parts(date_text)
        return year
    except ModelFormatError:
        match = FOUR_DIGIT_YEAR_REGEX.search(date_text)
        return int(match.group(1)) if match else None


# ==============================================================================
# 2. ENTITY, COORDINATES, NAME & SOURCE ENVELOPE HELPERS
# ==============================================================================


def _serialize_entity_envelope(entity: BaseEntity[Any]) -> dict[str, Any]:
    """Flatten shared BaseEntity tombstone, notes, and audit columns for SQLite."""
    tomb = entity.tombstone
    return {
        "is_deprecated": 1 if tomb.is_deprecated else 0,
        "deprecated_at": tomb.deprecated_at.value if tomb.deprecated_at else None,
        "superseded_by": tomb.superseded_by.value if tomb.superseded_by else None,
        "notes_json": json.dumps([n.to_dict() for n in entity.notes], ensure_ascii=False),
        "created_at": entity.audit.created_at.value,
        "updated_at": entity.audit.updated_at.value,
    }


def _serialize_coordinates(
    coords: Coordinates | None,
    prefix: str = "",
) -> dict[str, float | None]:
    """Flatten an optional Coordinates value object into prefixed latitude/longitude columns."""
    return {
        f"{prefix}latitude": coords.latitude.value if coords else None,
        f"{prefix}longitude": coords.longitude.value if coords else None,
    }


def _deserialize_coordinates(
    data: dict[str, Any],
    prefix: str = "",
) -> Coordinates | None:
    """Reconstruct an optional Coordinates value object from prefixed latitude/longitude columns."""
    lat_val = data.get(f"{prefix}latitude")
    lon_val = data.get(f"{prefix}longitude")
    if lat_val is None or lon_val is None:
        return None
    return Coordinates(
        latitude=Latitude(float(lat_val)),
        longitude=Longitude(float(lon_val)),
    )


def _base_source_columns(entity: SourceRecord) -> dict[str, Any]:
    """Extract shared SourceRecord envelope columns for SQLite persistence."""
    deprecated_at: str | None = None
    if entity.tombstone is not None and entity.tombstone.deprecated_at is not None:
        deprecated_at = str(entity.tombstone.deprecated_at.value)
    rec_type = _opt_val(getattr(entity, "record_type", None)) or str(entity.record_category.value)
    return {
        "id": entity.source_id.value,
        "canonical_urn": str(entity.source_urn.value),
        "record_category": str(entity.record_category.value),
        "record_type": rec_type,
        "repository_id": entity.repository_id.value,
        "description": entity.description,
        "created_at": str(entity.audit.created_at.value),
        "updated_at": str(entity.audit.updated_at.value),
        "deprecated_at": deprecated_at,
        "payload_json": json.dumps(entity.to_dict(), sort_keys=True),
    }


def _hydrate_from_payload[TSource: SourceRecord](
    row: sqlite3.Row | dict[str, Any],
    model_cls: type[TSource],
) -> TSource:
    """Hydrate a SourceRecord subclass from its row payload_json."""
    try:
        data = dict(row)
        raw_json = data.get("payload_json")
        if not raw_json or not isinstance(raw_json, str):
            raise EntityMappingError(f"Missing or invalid 'payload_json' for {model_cls.__name__}.")
        payload = json.loads(raw_json)
        return model_cls.from_dict(payload)
    except EntityMappingError:
        raise
    except Exception as err:
        raise EntityMappingError(f"Failed to hydrate {model_cls.__name__} from row: {err}") from err


def _serialize_name_thing(name: NameThing) -> dict[str, Any]:
    """Flatten a NameThing into analytical SQLite column values."""
    return {
        "raw_name": name.raw,
        "canonical_name": name.canonical,
        "aliases_json": json.dumps(list(name.aliases), ensure_ascii=False),
        "alt_spellings_json": json.dumps(list(name.alt_spellings), ensure_ascii=False),
        "historical_names_json": json.dumps(
            [h.to_dict() for h in name.historic], ensure_ascii=False
        ),
        "name_comment": name.comment,
    }


def _deserialize_name_thing(data: dict[str, Any]) -> NameThing:
    """Reconstruct a NameThing from flattened SQLite columns."""
    aliases = _load_json_list(data.get("aliases_json"))
    alt_spellings = _load_json_list(data.get("alt_spellings_json"))
    historic_raw = _load_json_list(data.get("historical_names_json"))
    historic_objs = [HistoricVariant.from_dict(h) for h in historic_raw if isinstance(h, dict)]
    return NameThing(
        raw=data["raw_name"],
        canonical=data["canonical_name"],
        aliases=aliases,
        alt_spellings=alt_spellings,
        historic=historic_objs,
        comment=data.get("name_comment"),
    )


def _deserialize_notes(raw_json: str | None) -> list[Note]:
    """Reconstruct a list of Note objects from a JSON string column."""
    if not raw_json:
        return []
    return [Note.from_dict(n) for n in json.loads(raw_json) if isinstance(n, dict)]


def _deserialize_tombstone[IDType: AtomID](
    data: dict[str, Any],
    id_cls: type[IDType],
) -> Tombstone[IDType]:
    """Reconstruct a typed Tombstone from flattened SQLite columns."""
    is_dep = bool(data.get("is_deprecated", 0))
    if not is_dep:
        return Tombstone[IDType]()

    dep_raw = data.get("deprecated_at") or data.get("updated_at")
    dep_ts = IsoTimestamp(str(dep_raw)) if dep_raw else None
    sup_str = _extract_id_str(data.get("superseded_by"))
    sup_id = id_cls(sup_str) if sup_str else None
    return Tombstone[IDType](
        is_deprecated=True,
        deprecated_at=dep_ts,
        superseded_by=sup_id,
    )


# ==============================================================================
# 3. BASE ROW MAPPER CONTRACT
# ==============================================================================


class BaseRowMapper[T](IntrospectableMixin, ABC):
    """Abstract base contract for bidirectional SQLite row mapping."""

    def __init__(self, model_cls: type[T]) -> None:
        """Initialize row mapper with bound model class."""
        self._model_cls = model_cls

    @property
    def model_cls(self) -> type[T]:
        """Return the bound domain entity class."""
        return self._model_cls

    @abstractmethod
    def to_row(self, entity: T) -> dict[str, Any]:
        """Convert a pure domain entity into flat SQLite row parameters."""

    @abstractmethod
    def from_row(self, row: sqlite3.Row | dict[str, Any]) -> T:
        """Reconstruct a pure domain entity from a SQLite row or dictionary."""
