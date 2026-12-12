"""Path: src/gen_desk/entity/families/util.py

Family persistence, graveyard lifecycle operations, and serialization routines.

Operational Role:
    Provides collection-level family persistence routines delegating SQLite and
    JSON pipelines to gda.entity._io, and safe tombstone/undelete lifecycle
    operators delegating baseline checks to gda.entity._lifecycle.
"""

from __future__ import annotations

from pathlib import Path
from typing import TYPE_CHECKING, Any

from gen_desk.entity._io import (
    deserialize_entity_notes,
    export_entity_collection_file,
    extract_audit_and_tombstone,
    import_entity_collection_file,
    load_collection_from_db,
    save_collection_to_db,
)
from gen_desk.entity._lifecycle import (
    can_tombstone_base,
    can_undelete_base,
    execute_tombstone,
    execute_undelete,
)
from gen_desk.entity.families.errors import FamilyValidationError
from gen_desk.model.atom.id import FamilyID
from gen_desk.model.base.audit import AuditStamp
from gen_desk.model.base.family import ChildLink
from gen_desk.model.entity.family import Family

if TYPE_CHECKING:
    from gen_desk.db.session import DatabaseSessionManager
    from gen_desk.entity.families.collection import Families
    from gen_desk.entity.individuals.collection import Individuals

__version__ = "1.0.1+build.1"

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


def _build_imported_family(
    item: dict[str, Any],
    default_audit: AuditStamp,
    audit_dict: dict[str, str],
) -> Family:
    """Hydrate a single Family entity from a JSON import dictionary."""
    audit_obj, tomb_obj = extract_audit_and_tombstone(item, default_audit, id_cls=FamilyID)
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
        notes=deserialize_entity_notes(item.get("notes", []), audit_dict),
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
    from gen_desk.db.mapper import FamilyRowMapper

    return load_collection_from_db(
        collection,
        table_name="families",
        mapper=FamilyRowMapper(),
        session_manager=session_manager,
    )


def save_to_db(
    collection: Families,
    session_manager: DatabaseSessionManager | None = None,
) -> int:
    """Commit collection entities to the SQLite database and mark the collection clean."""
    from gen_desk.db.mapper import FamilyRowMapper

    return save_collection_to_db(
        collection,
        table_name="families",
        mapper=FamilyRowMapper(),
        session_manager=session_manager,
    )


def import_file(collection: Families, path: Path | str) -> int:
    """Import families from a formatted JSON file, preserving audit and tombstone state."""
    return import_entity_collection_file(
        collection,
        path,
        collection_key="families",
        build_entity=_build_imported_family,
    )


def export_file(
    collection: Families,
    path: Path | str,
    include_graveyard: bool = True,
    *,
    create_backup: bool = False,
    backup_dir: Path | str | None = None,
) -> int:
    """Export family records from the collection to a formatted JSON file."""
    return export_entity_collection_file(
        collection,
        path,
        record_type="family_export",
        collection_key="families",
        serialize_entity=lambda fam: fam.to_dict(),
        include_graveyard=include_graveyard,
        create_backup=create_backup,
        backup_dir=backup_dir,
    )
