"""Path: src/gda/entity/facts/util.py

Fact persistence, graveyard lifecycle operations, and serialization routines.

Operational Role:
    Provides collection-level fact persistence routines using FactRowMapper,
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
from gda.entity.facts.errors import FactValidationError
from gda.io.json import GDAJsonIO
from gda.model.atom.date import IsoTimestamp
from gda.model.atom.id import FactID, FamilyID, IndividualID, LocationID, SiteID
from gda.model.base.audit import AuditStamp
from gda.model.base.note import Note
from gda.model.base.source import SourceReference
from gda.model.base.tombstone import Tombstone
from gda.model.entity.fact import Fact, FactParticipant

if TYPE_CHECKING:
    from gda.db.session import DatabaseSessionManager
    from gda.entity.facts.collection import Facts
    from gda.entity.families.collection import Families
    from gda.entity.individuals.collection import Individuals
    from gda.entity.locations.collection import Locations
    from gda.entity.sites.collection import Sites

__version__ = "1.0.0+build.4"

__all__ = [
    "can_tombstone",
    "can_undelete",
    "export_file",
    "import_file",
    "load_from_db",
    "save_to_db",
    "tombstone_fact",
    "undelete_fact",
]


# ==============================================================================
# 1. INTERNAL RESOLUTION & DESERIALIZATION HELPERS
# ==============================================================================


def _resolve_subject_id(val: IndividualID | FamilyID | str) -> IndividualID | FamilyID:
    """Resolve raw subject identifier into an IndividualID or FamilyID."""
    if isinstance(val, (IndividualID, FamilyID)):
        return val
    raw = str(val).strip()
    if raw.startswith("FAM-"):
        return FamilyID(raw)
    return IndividualID(raw)


def _check_undelete_subject_and_participants(
    target: Fact,
    individuals_collection: Individuals | None,
    families_collection: Families | None,
) -> str | None:
    """Return an error string if subject or participant FKs block undeleting target."""
    subj = target.primary_subject_id
    if isinstance(subj, IndividualID) and individuals_collection is not None:
        if subj not in individuals_collection:
            return (
                f"Cannot undelete fact '{target.id}'; primary subject individual "
                f"'{subj}' is missing or tombstoned."
            )
    elif isinstance(subj, FamilyID) and families_collection is not None:
        if subj not in families_collection:
            return (
                f"Cannot undelete fact '{target.id}'; primary subject family "
                f"'{subj}' is missing or tombstoned."
            )

    if individuals_collection is not None:
        for pid in target.participant_ids:
            if pid not in individuals_collection:
                return (
                    f"Cannot undelete fact '{target.id}'; participant individual "
                    f"'{pid}' is missing or tombstoned."
                )
    return None


def _check_undelete_places(
    target: Fact,
    locations_collection: Locations | None,
    sites_collection: Sites | None,
) -> str | None:
    """Return an error string if location_id or site_id FKs block undeleting target."""
    if locations_collection is not None and target.location_id is not None:
        if target.location_id not in locations_collection:
            return (
                f"Cannot undelete fact '{target.id}'; governing location "
                f"'{target.location_id}' is missing or tombstoned."
            )
    if sites_collection is not None and target.site_id is not None:
        if target.site_id not in sites_collection:
            return (
                f"Cannot undelete fact '{target.id}'; venue site "
                f"'{target.site_id}' is missing or tombstoned."
            )
    return None


def _deserialize_fact_notes(raw_notes: list[Any], audit_dict: dict[str, Any]) -> list[Note]:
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


def _build_imported_fact(
    item: dict[str, Any],
    default_audit: AuditStamp,
    audit_dict: dict[str, Any],
) -> Fact:
    """Hydrate a single Fact entity from a JSON import dictionary."""
    raw_audit = item.get("audit")
    audit_obj = AuditStamp.from_dict(raw_audit) if isinstance(raw_audit, dict) else default_audit
    raw_tomb = item.get("tombstone")
    tomb_obj = (
        Tombstone.from_dict(raw_tomb, id_cls=FactID)
        if isinstance(raw_tomb, dict)
        else Tombstone[FactID]()
    )
    participants = [
        p for p in item.get("participants", []) if isinstance(p, (FactParticipant, dict))
    ]
    citations = [c for c in item.get("citations", []) if isinstance(c, (SourceReference, dict))]
    return Fact.create(
        fact_id=FactID(item["id"]),
        canonical_urn=item["canonical_urn"],
        fact_type=item["fact_type"],
        title=item["title"],
        primary_subject_id=_resolve_subject_id(item["primary_subject_id"]),
        date=item.get("date"),
        location_id=LocationID(item["location_id"]) if item.get("location_id") else None,
        site_id=SiteID(item["site_id"]) if item.get("site_id") else None,
        value=item.get("value"),
        description=item.get("description"),
        narrative=item.get("narrative"),
        participants=participants,
        citations=citations,
        audit=audit_obj,
        notes=_deserialize_fact_notes(item.get("notes", []), audit_dict),
        tombstone=tomb_obj,
    )


# ==============================================================================
# 2. GRAVEYARD LIFECYCLE OPERATORS
# ==============================================================================


def can_tombstone(
    collection: Facts,
    fact_id: FactID | str,
    superseded_by: FactID | str | None = None,
) -> tuple[bool, str | None]:
    """Verify whether a fact can be safely retired without violating integrity."""
    return can_tombstone_base(
        collection,
        fact_id,
        id_cls=FactID,
        entity_label="Fact",
        superseded_by=superseded_by,
    )


def tombstone_fact(
    collection: Facts,
    fact_id: FactID | str,
    reason: str,
    superseded_by: FactID | str | None = None,
) -> Fact:
    """Atomically retire a fact entity, log reason, and update the registry."""
    return execute_tombstone(
        collection,
        fact_id,
        id_cls=FactID,
        reason=reason,
        error_cls=FactValidationError,
        guard_result=can_tombstone(collection, fact_id, superseded_by=superseded_by),
        superseded_by=superseded_by,
        default_error="Cannot tombstone fact.",
    )


def can_undelete(
    collection: Facts,
    fact_id: FactID | str,
    locations_collection: Locations | None = None,
    sites_collection: Sites | None = None,
    individuals_collection: Individuals | None = None,
    families_collection: Families | None = None,
) -> tuple[bool, str | None]:
    """Verify whether a tombstoned fact can be safely restored to active status."""
    ok, err, target = can_undelete_base(collection, fact_id, id_cls=FactID, entity_label="Fact")
    if not ok or target is None:
        return False, err

    subj_err = _check_undelete_subject_and_participants(
        target, individuals_collection, families_collection
    )
    if subj_err is not None:
        return False, subj_err

    place_err = _check_undelete_places(target, locations_collection, sites_collection)
    if place_err is not None:
        return False, place_err

    return True, None


def undelete_fact(
    collection: Facts,
    fact_id: FactID | str,
    locations_collection: Locations | None = None,
    sites_collection: Sites | None = None,
    individuals_collection: Individuals | None = None,
    families_collection: Families | None = None,
) -> Fact:
    """Atomically restore a tombstoned fact back to active status."""
    guard_result = can_undelete(
        collection=collection,
        fact_id=fact_id,
        locations_collection=locations_collection,
        sites_collection=sites_collection,
        individuals_collection=individuals_collection,
        families_collection=families_collection,
    )
    return execute_undelete(
        collection,
        fact_id,
        id_cls=FactID,
        error_cls=FactValidationError,
        guard_result=guard_result,
        default_error="Cannot undelete fact.",
    )


# ==============================================================================
# 3. DATABASE & JSON FILE PERSISTENCE
# ==============================================================================


def load_from_db(
    collection: Facts,
    session_manager: DatabaseSessionManager | None = None,
) -> int:
    """Load all fact records from the SQLite database directly into the collection."""
    from gda.db.mapper import FactRowMapper
    from gda.db.schema import SchemaManager
    from gda.db.session import DatabaseSessionManager

    session = session_manager or DatabaseSessionManager()
    SchemaManager(session_manager=session).init_db()
    mapper = FactRowMapper()
    loaded_count = 0

    with session.get_connection() as conn:
        for row in conn.execute("SELECT * FROM facts ORDER BY id").fetchall():
            collection.add(mapper.from_row(row))
            loaded_count += 1

    collection.mark_clean()
    return loaded_count


def save_to_db(
    collection: Facts,
    session_manager: DatabaseSessionManager | None = None,
) -> int:
    """Commit collection entities to the SQLite database and mark the collection clean."""
    from gda.db.mapper import FactRowMapper
    from gda.db.schema import SchemaManager
    from gda.db.session import DatabaseSessionManager

    session = session_manager or DatabaseSessionManager()
    SchemaManager(session_manager=session).init_db()
    mapper = FactRowMapper()
    written = 0

    with session.transaction() as tx:
        for entity in collection.iter_all():
            row_dict = mapper.to_row(entity)
            columns = ", ".join(row_dict.keys())
            placeholders = ", ".join(f":{k}" for k in row_dict)
            tx.execute(
                f"INSERT OR REPLACE INTO facts ({columns}) VALUES ({placeholders})",
                row_dict,
            )
            written += 1

    collection.mark_clean()
    return written


def import_file(collection: Facts, path: Path | str) -> int:
    """Import facts from a formatted JSON file, preserving audit and tombstone state."""
    json_path = Path(path)
    if not json_path.exists():
        return 0

    payload = GDAJsonIO.read(json_path)
    facts_list = payload.get("facts", [])
    now = IsoTimestamp(utc_now_iso())
    default_audit = AuditStamp(created_at=now, updated_at=now)
    audit_dict = default_audit.to_dict()

    for item in facts_list:
        collection.add(_build_imported_fact(item, default_audit, audit_dict))
    return len(facts_list)


def export_file(
    collection: Facts,
    path: Path | str,
    include_graveyard: bool = True,
    *,
    create_backup: bool = False,
    backup_dir: Path | str | None = None,
) -> int:
    """Export fact records from the collection to a formatted JSON file."""
    entities = list(collection.iter_all() if include_graveyard else collection)
    out_list: list[dict[str, Any]] = [f.to_dict() for f in entities]

    payload = {
        "schema_version": "1.0.0",
        "record_type": "fact_export",
        "total_count": len(out_list),
        "facts": out_list,
    }
    dest = Path(path)
    dest.parent.mkdir(parents=True, exist_ok=True)
    GDAJsonIO.write(dest, payload, create_backup=create_backup, backup_dir=backup_dir)
    return len(out_list)
