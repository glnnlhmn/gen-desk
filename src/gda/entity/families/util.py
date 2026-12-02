"""Path: src/gda/entity/families/util.py

Family persistence, graveyard lifecycle operations, and serialization routines.

Operational Role:
    Provides collection-level family persistence routines using FamilyRowMapper,
    import/export routines operating on formatted JSON payloads (preserving
    audit and tombstone metadata), and safe tombstone/undelete lifecycle
    operators delegating baseline checks to gda.entity._lifecycle.
"""

from __future__ import annotations

from pathlib import Path
from typing import TYPE_CHECKING, Any

from gda.core.dates import utc_now_iso
from gda.entity._lifecycle import (
    can_tombstone_base,
    can_undelete_base,
    execute_tombstone,
    execute_undelete,
)
from gda.entity.families.errors import FamilyValidationError
from gda.io.json import GDAJsonIO
from gda.model.atom.date import IsoTimestamp
from gda.model.atom.id import FamilyID
from gda.model.base.audit import AuditStamp
from gda.model.base.family import ChildLink
from gda.model.base.note import Note
from gda.model.base.tombstone import Tombstone
from gda.model.entity.family import Family

if TYPE_CHECKING:
    from gda.db.session import DatabaseSessionManager
    from gda.entity.families.collection import Families
    from gda.entity.individuals.collection import Individuals

__version__ = "1.0.0+build.4"

__all__ = [
    "can_tombstone",
    "can_undelete",
    "export_file",
    "import_file",
    "load_from_db",
    "save_to_db",
    "tombstone_family",
    "undelete_family",
]


# ==============================================================================
# 1. INTERNAL DESERIALIZATION HELPERS
# ==============================================================================


def _deserialize_family_notes(raw_notes: list[Any], audit_dict: dict[str, Any]) -> list[Note]:
    """Deserialize embedded Note payloads, injecting default audit metadata when absent."""
    notes: list[Note] = []
    for raw in raw_notes:
        if isinstance(raw, Note):
            notes.append(raw)
        elif isinstance(raw, dict):
            note_dict = dict(raw)
            note_dict.setdefault("audit", audit_dict)
            notes.append(Note.from_dict(note_dict))
    return notes


def _build_imported_family(
    item: dict[str, Any],
    default_audit: AuditStamp,
    audit_dict: dict[str, Any],
) -> Family:
    """Hydrate a single Family entity from a JSON import dictionary."""
    raw_audit = item.get("audit")
    audit_obj = AuditStamp.from_dict(raw_audit) if isinstance(raw_audit, dict) else default_audit
    raw_tomb = item.get("tombstone")
    tomb_obj = (
        Tombstone.from_dict(raw_tomb, id_cls=FamilyID)
        if isinstance(raw_tomb, dict)
        else Tombstone[FamilyID]()
    )
    children_list: list[ChildLink | tuple[Any, Any] | dict[str, Any]] = [
        c for c in item.get("children", []) if isinstance(c, (ChildLink, tuple, dict))
    ]
    return Family.create(
        family_id=FamilyID(item["id"]),
        canonical_urn=item["canonical_urn"],
        partner_ids=item.get("partner_ids", []),
        children=children_list,
        union=item.get("union"),
        audit=audit_obj,
        notes=_deserialize_family_notes(item.get("notes", []), audit_dict),
        tombstone=tomb_obj,
    )


# ==============================================================================
# 2. GRAVEYARD LIFECYCLE OPERATORS
# ==============================================================================


def can_tombstone(
    collection: Families,
    family_id: FamilyID | str,
    superseded_by: FamilyID | str | None = None,
) -> tuple[bool, str | None]:
    """Verify whether a family unit can be safely retired without violating integrity."""
    return can_tombstone_base(
        collection,
        family_id,
        id_cls=FamilyID,
        entity_label="Family",
        superseded_by=superseded_by,
    )


def tombstone_family(
    collection: Families,
    family_id: FamilyID | str,
    reason: str,
    superseded_by: FamilyID | str | None = None,
) -> Family:
    """Atomically retire a family entity, log reason, and update the registry."""
    return execute_tombstone(
        collection,
        family_id,
        id_cls=FamilyID,
        reason=reason,
        error_cls=FamilyValidationError,
        guard_result=can_tombstone(collection, family_id, superseded_by=superseded_by),
        superseded_by=superseded_by,
        default_error="Cannot tombstone family.",
    )


def can_undelete(
    collection: Families,
    family_id: FamilyID | str,
    individuals_collection: Individuals | None = None,
) -> tuple[bool, str | None]:
    """Verify whether a tombstoned family can be safely restored to active status."""
    ok, err, target = can_undelete_base(
        collection, family_id, id_cls=FamilyID, entity_label="Family"
    )
    if not ok or target is None:
        return False, err

    if individuals_collection is not None:
        for pid in target.partner_ids:
            if pid not in individuals_collection:
                return (
                    False,
                    f"Cannot undelete family '{target.id}'; partner individual "
                    f"'{pid}' is missing or tombstoned.",
                )
        for cid in target.child_ids:
            if cid not in individuals_collection:
                return (
                    False,
                    f"Cannot undelete family '{target.id}'; child individual "
                    f"'{cid}' is missing or tombstoned.",
                )

    return True, None


def undelete_family(
    collection: Families,
    family_id: FamilyID | str,
    individuals_collection: Individuals | None = None,
) -> Family:
    """Atomically restore a tombstoned family back to active status."""
    guard_result = can_undelete(
        collection=collection,
        family_id=family_id,
        individuals_collection=individuals_collection,
    )
    return execute_undelete(
        collection,
        family_id,
        id_cls=FamilyID,
        error_cls=FamilyValidationError,
        guard_result=guard_result,
        default_error="Cannot undelete family.",
    )


# ==============================================================================
# 3. DATABASE & JSON FILE PERSISTENCE
# ==============================================================================


def load_from_db(
    collection: Families,
    session_manager: DatabaseSessionManager | None = None,
) -> int:
    """Load all family records from the SQLite database directly into the collection."""
    from gda.db.mapper import FamilyRowMapper
    from gda.db.schema import SchemaManager
    from gda.db.session import DatabaseSessionManager

    session = session_manager or DatabaseSessionManager()
    SchemaManager(session_manager=session).init_db()
    mapper = FamilyRowMapper()
    loaded_count = 0

    with session.get_connection() as conn:
        for row in conn.execute("SELECT * FROM families ORDER BY id").fetchall():
            collection.add(mapper.from_row(row))
            loaded_count += 1

    collection.mark_clean()
    return loaded_count


def save_to_db(
    collection: Families,
    session_manager: DatabaseSessionManager | None = None,
) -> int:
    """Commit collection entities to the SQLite database and mark the collection clean."""
    from gda.db.mapper import FamilyRowMapper
    from gda.db.schema import SchemaManager
    from gda.db.session import DatabaseSessionManager

    session = session_manager or DatabaseSessionManager()
    SchemaManager(session_manager=session).init_db()
    mapper = FamilyRowMapper()
    written = 0

    with session.transaction() as tx:
        for entity in collection.iter_all():
            row_dict = mapper.to_row(entity)
            columns = ", ".join(row_dict.keys())
            placeholders = ", ".join(f":{k}" for k in row_dict)
            tx.execute(
                f"INSERT OR REPLACE INTO families ({columns}) VALUES ({placeholders})",
                row_dict,
            )
            written += 1

    collection.mark_clean()
    return written


def import_file(collection: Families, path: Path | str) -> int:
    """Import families from a formatted JSON file, preserving audit and tombstone state."""
    json_path = Path(path)
    if not json_path.exists():
        return 0

    payload = GDAJsonIO.read(json_path)
    families_list = payload.get("families", [])
    now = IsoTimestamp(utc_now_iso())
    default_audit = AuditStamp(created_at=now, updated_at=now)
    audit_dict = default_audit.to_dict()

    for item in families_list:
        collection.add(_build_imported_family(item, default_audit, audit_dict))
    return len(families_list)


def export_file(
    collection: Families,
    path: Path | str,
    include_graveyard: bool = True,
    *,
    create_backup: bool = False,
    backup_dir: Path | str | None = None,
) -> int:
    """Export family records from the collection to a formatted JSON file."""
    entities = list(collection.iter_all() if include_graveyard else collection)
    out_list: list[dict[str, Any]] = [fam.to_dict() for fam in entities]

    payload = {
        "schema_version": "1.0.0",
        "record_type": "family_export",
        "total_count": len(out_list),
        "families": out_list,
    }
    dest = Path(path)
    dest.parent.mkdir(parents=True, exist_ok=True)
    GDAJsonIO.write(dest, payload, create_backup=create_backup, backup_dir=backup_dir)
    return len(out_list)
