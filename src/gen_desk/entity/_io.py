"""Path: src/gen_desk/entity/_io.py

Shared SQLite persistence, JSON import/export, and hydration helpers for gen_desk.entity.

Operational Role:
    Centralizes repetitive load_from_db(), save_to_db(), import_file(), and
    export_file() workflows across all six domain entity collection managers
    (Facts, Families, Individuals, Locations, Organizations, Sites), alongside
    shared AuditStamp/Tombstone extraction, embedded Note hydration, and
    EventDate/TimePeriod parsers.
"""

from __future__ import annotations

import os
from collections.abc import Callable
from pathlib import Path
from typing import TYPE_CHECKING, Any, Protocol

from gen_desk.core.config import AppConfig, DatabaseConfig
from gen_desk.core.dates import utc_now_iso
from gen_desk.entity._base import BaseEntityCollection, EntityRecordProtocol
from gen_desk.io.json import GDAJsonIO
from gen_desk.model.atom.date import IsoTimestamp
from gen_desk.model.atom.id import AtomID, UUIDv4Str
from gen_desk.model.base.audit import AuditStamp
from gen_desk.model.base.date import EventDate, TimePeriod
from gen_desk.model.base.note import Note
from gen_desk.model.base.tombstone import Tombstone

if TYPE_CHECKING:
    from gen_desk.db.session import DatabaseSessionManager

__version__ = "1.1.1+build.2"

__all__ = [
    "deserialize_entity_notes",
    "export_entity_collection_file",
    "extract_audit_and_tombstone",
    "import_entity_collection_file",
    "load_collection_from_db",
    "parse_optional_event_date",
    "parse_optional_time_period",
    "save_collection_to_db",
]


class RowMapperProtocol[TEntity](Protocol):
    """Structural contract satisfied by concrete gda.db.mapper RowMapper classes."""

    def from_row(self, row: Any) -> TEntity:
        """Hydrate a domain entity from a SQLite row."""
        ...

    def to_row(self, entity: TEntity) -> dict[str, Any]:
        """Serialize a domain entity into a SQLite column dictionary."""
        ...


# ==============================================================================
# 1. SHARED TEMPORAL, AUDIT, TOMBSTONE & NOTE HYDRATION HELPERS
# ==============================================================================


def parse_optional_event_date(val: Any) -> EventDate | None:
    """Resolve an incoming raw value to an EventDate or None."""
    if val is None or isinstance(val, EventDate):
        return val
    if isinstance(val, dict):
        return EventDate.from_dict(val)
    return EventDate.create(str(val))


def parse_optional_time_period(raw: Any) -> TimePeriod | None:
    """Safely deserialize a raw dictionary or object representation into a TimePeriod."""
    if isinstance(raw, TimePeriod):
        return raw
    if not isinstance(raw, dict):
        return None
    start_obj = parse_optional_event_date(raw.get("start_date"))
    end_obj = parse_optional_event_date(raw.get("end_date"))
    if start_obj is None and end_obj is None:
        return None
    return TimePeriod(start_date=start_obj, end_date=end_obj)


def deserialize_entity_notes(
    raw_notes: list[Any],
    default_audit_dict: dict[str, str],
) -> list[Note]:
    """Deserialize embedded Note payloads, injecting default audit metadata when absent."""
    notes: list[Note] = []
    for raw in raw_notes:
        if isinstance(raw, Note):
            notes.append(raw)
        elif isinstance(raw, dict):
            note_dict = dict(raw)
            note_dict.setdefault("audit", default_audit_dict)
            notes.append(Note.from_dict(note_dict))
    return notes


def extract_audit_and_tombstone[TID: AtomID | UUIDv4Str | str](
    item: dict[str, Any],
    default_audit: AuditStamp,
    *,
    id_cls: type[TID],
) -> tuple[AuditStamp, Tombstone[TID]]:
    """Extract AuditStamp and typed Tombstone[TID] from a JSON import dictionary."""
    raw_audit = item.get("audit")
    audit_obj = AuditStamp.from_dict(raw_audit) if isinstance(raw_audit, dict) else default_audit
    raw_tomb = item.get("tombstone")
    tomb_obj = (
        Tombstone.from_dict(raw_tomb, id_cls=id_cls)
        if isinstance(raw_tomb, dict)
        else Tombstone[TID]()
    )
    return audit_obj, tomb_obj


# ==============================================================================
# 2. GENERIC SQLITE & JSON FILE PERSISTENCE PIPELINES
# ==============================================================================


def _has_configured_database_target() -> bool:
    """Return True when an explicit config file or GEN_DESK_DB_PATH is present."""
    if os.environ.get("GEN_DESK_DB_PATH") or os.environ.get("GEN_DESK_CONFIG_PATH"):
        return True
    cwd = Path.cwd()
    return (cwd / "gen_desk_config.toml").is_file() or (cwd / "pyproject.toml").is_file()


def _resolve_session_manager(
    session_manager: DatabaseSessionManager | None,
) -> DatabaseSessionManager:
    """Resolve an explicit session_manager or build one from configured AppConfig.

    Raises:
        ValueError: If session_manager is omitted and no explicit config file or
            GEN_DESK_DB_PATH resolves away from the relative default data/gda.db.
    """
    if session_manager is not None:
        return session_manager

    from gen_desk.db.session import DatabaseSessionManager

    app_cfg = AppConfig.load()
    default_rel_path = DatabaseConfig().db_path
    if app_cfg.database.db_path == default_rel_path and not _has_configured_database_target():
        raise ValueError(
            "No explicit session_manager or configured database path was resolved; "
            "pass session_manager or set GEN_DESK_DB_PATH / gen_desk_config.toml."
        )
    return DatabaseSessionManager(config=app_cfg.database)


def load_collection_from_db[TEntity: EntityRecordProtocol, TID](
    collection: BaseEntityCollection[TEntity, TID],
    *,
    table_name: str,
    mapper: RowMapperProtocol[TEntity],
    session_manager: DatabaseSessionManager | None = None,
) -> int:
    """Load all rows from table_name via mapper into collection and mark it clean."""
    from gen_desk.db.schema import SchemaManager

    session = _resolve_session_manager(session_manager)
    SchemaManager(session_manager=session).init_db()
    loaded_count = 0

    with session.get_connection() as conn:
        for row in conn.execute(f"SELECT * FROM {table_name} ORDER BY id").fetchall():
            collection.add(mapper.from_row(row))
            loaded_count += 1

    collection.mark_clean()
    return loaded_count


def save_collection_to_db[TEntity: EntityRecordProtocol, TID](
    collection: BaseEntityCollection[TEntity, TID],
    *,
    table_name: str,
    mapper: RowMapperProtocol[TEntity],
    session_manager: DatabaseSessionManager | None = None,
) -> int:
    """Commit all active and tombstoned entities in collection to table_name and mark clean."""
    from gen_desk.db.schema import SchemaManager

    session = _resolve_session_manager(session_manager)
    SchemaManager(session_manager=session).init_db()
    written = 0

    with session.transaction() as tx:
        for entity in collection.iter_all():
            row_dict = mapper.to_row(entity)
            columns = ", ".join(row_dict.keys())
            placeholders = ", ".join(f":{k}" for k in row_dict)
            tx.execute(
                f"INSERT OR REPLACE INTO {table_name} ({columns}) VALUES ({placeholders})",
                row_dict,
            )
            written += 1

    collection.mark_clean()
    return written


def import_entity_collection_file[TEntity: EntityRecordProtocol, TID](
    collection: BaseEntityCollection[TEntity, TID],
    path: Path | str,
    *,
    collection_key: str,
    build_entity: Callable[[dict[str, Any], AuditStamp, dict[str, str]], TEntity],
) -> int:
    """Import entities from a formatted JSON file using build_entity and add to collection."""
    json_path = Path(path)
    if not json_path.exists():
        return 0

    payload = GDAJsonIO.read(json_path)
    items_list = payload.get(collection_key, [])
    now = IsoTimestamp(utc_now_iso())
    default_audit = AuditStamp(created_at=now, updated_at=now)
    audit_dict = default_audit.to_dict()

    for item in items_list:
        collection.add(build_entity(item, default_audit, audit_dict))
    return len(items_list)


def export_entity_collection_file[TEntity: EntityRecordProtocol, TID](
    collection: BaseEntityCollection[TEntity, TID],
    path: Path | str,
    *,
    record_type: str,
    collection_key: str,
    serialize_entity: Callable[[TEntity], dict[str, Any]],
    include_graveyard: bool = True,
    create_backup: bool = False,
    backup_dir: Path | str | None = None,
) -> int:
    """Export active (and optionally tombstoned) entities to a formatted JSON file."""
    entities = list(collection.iter_all() if include_graveyard else collection)
    out_list = [serialize_entity(entity) for entity in entities]

    payload = {
        "schema_version": "1.0.0",
        "record_type": record_type,
        "total_count": len(out_list),
        collection_key: out_list,
    }
    dest = Path(path)
    dest.parent.mkdir(parents=True, exist_ok=True)
    GDAJsonIO.write(dest, payload, create_backup=create_backup, backup_dir=backup_dir)
    return len(out_list)
