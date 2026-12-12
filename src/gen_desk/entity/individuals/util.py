"""Path: src/gen_desk/entity/individuals/util.py

Individual persistence, graveyard lifecycle operations, and serialization routines.

Operational Role:
    Provides collection-level individual persistence routines delegating SQLite
    and JSON pipelines to gda.entity._io, and safe tombstone/undelete lifecycle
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
from gen_desk.entity.individuals.errors import IndividualValidationError
from gen_desk.model.atom.id import IndividualID, LocationID, SiteID
from gen_desk.model.base.audit import AuditStamp
from gen_desk.model.base.name import NamePerson
from gen_desk.model.entity.individual import Individual

if TYPE_CHECKING:
    from gen_desk.db.session import DatabaseSessionManager
    from gen_desk.entity.individuals.collection import Individuals
    from gen_desk.entity.locations.collection import Locations
    from gen_desk.entity.sites.collection import Sites

__version__ = "1.0.1+build.1"

__all__ = [
    "can_tombstone",
    "can_undelete",
    "export_file",
    "import_file",
    "load_from_db",
    "save_to_db",
    "tombstone_individual",
    "undelete_individual",
]


# ==============================================================================
# 1. INTERNAL PLACE-REF & DESERIALIZATION HELPERS
# ==============================================================================


def _check_place_ref(
    place_id: LocationID | SiteID | None,
    label: str,
    target_id: IndividualID,
    locations_collection: Locations | None,
    sites_collection: Sites | None,
) -> str | None:
    """Validate an optional LocationID or SiteID place reference against active collections."""
    if place_id is None:
        return None
    if isinstance(place_id, LocationID):
        if locations_collection is not None and place_id not in locations_collection:
            return (
                f"Cannot undelete individual '{target_id}'; {label} location "
                f"'{place_id}' is missing or tombstoned."
            )
    elif isinstance(place_id, SiteID):
        if sites_collection is not None and place_id not in sites_collection:
            return (
                f"Cannot undelete individual '{target_id}'; {label} site "
                f"'{place_id}' is missing or tombstoned."
            )
    return None


def _deserialize_individual_name(item: dict[str, Any]) -> NamePerson:
    """Hydrate NamePerson and attach optional aliases and married names from JSON item."""
    raw_name_val = item.get("name", "")
    if isinstance(raw_name_val, dict):
        name_obj = NamePerson.from_dict(raw_name_val)
    else:
        raw_str = str(raw_name_val).strip()
        tokens = raw_str.split()
        if len(tokens) >= 2:
            name_obj = NamePerson.create(
                raw=raw_str,
                given=" ".join(tokens[:-1]),
                surname=tokens[-1],
            )
        else:
            name_obj = NamePerson.create(raw=raw_str, given=tokens[0])

    for alias in item.get("alternate_names") or item.get("aliases") or []:
        if alias not in name_obj.aliases:
            name_obj = name_obj.add_alias(alias)

    for married in item.get("married_names") or []:
        if married not in name_obj.married:
            name_obj = name_obj.add_married(married)

    return name_obj


def _build_imported_individual(
    item: dict[str, Any],
    default_audit: AuditStamp,
    audit_dict: dict[str, str],
) -> Individual:
    """Hydrate a single Individual entity from a JSON import dictionary."""
    audit_obj, tomb_obj = extract_audit_and_tombstone(item, default_audit, id_cls=IndividualID)
    return Individual.create(
        individual_id=IndividualID(item["id"]),
        name=_deserialize_individual_name(item),
        canonical_urn=item["canonical_urn"],
        gender=item.get("gender") or item.get("sex"),
        birth_date=item.get("birth_date"),
        death_date=item.get("death_date"),
        birth_place_id=item.get("birth_place_id"),
        death_place_id=item.get("death_place_id"),
        is_deceased=item.get("is_deceased", True),
        audit=audit_obj,
        notes=deserialize_entity_notes(item.get("notes", []), audit_dict),
        tombstone=tomb_obj,
    )


# ==============================================================================
# 2. GRAVEYARD LIFECYCLE OPERATORS
# ==============================================================================


def can_tombstone(
    collection: Individuals,
    individual_id: IndividualID | str,
    superseded_by: IndividualID | str | None = None,
) -> tuple[bool, str | None]:
    """Verify whether an individual can be safely retired without violating integrity."""
    return can_tombstone_base(
        collection,
        individual_id,
        id_cls=IndividualID,
        entity_label="Individual",
        superseded_by=superseded_by,
    )


def tombstone_individual(
    collection: Individuals,
    individual_id: IndividualID | str,
    reason: str,
    superseded_by: IndividualID | str | None = None,
) -> Individual:
    """Atomically retire an individual entity, log reason, and update the registry."""
    return execute_tombstone(
        collection,
        individual_id,
        id_cls=IndividualID,
        reason=reason,
        error_cls=IndividualValidationError,
        guard_result=can_tombstone(collection, individual_id, superseded_by=superseded_by),
        superseded_by=superseded_by,
        default_error="Cannot tombstone individual.",
    )


def can_undelete(
    collection: Individuals,
    individual_id: IndividualID | str,
    locations_collection: Locations | None = None,
    sites_collection: Sites | None = None,
) -> tuple[bool, str | None]:
    """Verify whether a tombstoned individual can be safely restored to active status."""
    ok, err, target = can_undelete_base(
        collection, individual_id, id_cls=IndividualID, entity_label="Individual"
    )
    if not ok or target is None:
        return False, err

    birth_err = _check_place_ref(
        target.birth_place_id, "birth place", target.id, locations_collection, sites_collection
    )
    if birth_err is not None:
        return False, birth_err

    death_err = _check_place_ref(
        target.death_place_id, "death place", target.id, locations_collection, sites_collection
    )
    if death_err is not None:
        return False, death_err

    return True, None


def undelete_individual(
    collection: Individuals,
    individual_id: IndividualID | str,
    locations_collection: Locations | None = None,
    sites_collection: Sites | None = None,
) -> Individual:
    """Atomically restore a tombstoned individual back to active status."""
    guard_result = can_undelete(
        collection=collection,
        individual_id=individual_id,
        locations_collection=locations_collection,
        sites_collection=sites_collection,
    )
    return execute_undelete(
        collection,
        individual_id,
        id_cls=IndividualID,
        error_cls=IndividualValidationError,
        guard_result=guard_result,
        default_error="Cannot undelete individual.",
    )


# ==============================================================================
# 3. DATABASE & JSON FILE PERSISTENCE
# ==============================================================================


def load_from_db(
    collection: Individuals,
    session_manager: DatabaseSessionManager | None = None,
) -> int:
    """Load all individual records from the SQLite database directly into the collection."""
    from gen_desk.db.mapper import IndividualRowMapper

    return load_collection_from_db(
        collection,
        table_name="individuals",
        mapper=IndividualRowMapper(),
        session_manager=session_manager,
    )


def save_to_db(
    collection: Individuals,
    session_manager: DatabaseSessionManager | None = None,
) -> int:
    """Commit collection entities to the SQLite database and mark the collection clean."""
    from gen_desk.db.mapper import IndividualRowMapper

    return save_collection_to_db(
        collection,
        table_name="individuals",
        mapper=IndividualRowMapper(),
        session_manager=session_manager,
    )


def import_file(collection: Individuals, path: Path | str) -> int:
    """Import individuals from a formatted JSON file, preserving audit and tombstone state."""
    return import_entity_collection_file(
        collection,
        path,
        collection_key="individuals",
        build_entity=_build_imported_individual,
    )


def export_file(
    collection: Individuals,
    path: Path | str,
    include_graveyard: bool = True,
    *,
    create_backup: bool = False,
    backup_dir: Path | str | None = None,
) -> int:
    """Export individual records from the collection to a formatted JSON file."""
    return export_entity_collection_file(
        collection,
        path,
        record_type="individual_export",
        collection_key="individuals",
        serialize_entity=lambda ind: ind.to_dict(),
        include_graveyard=include_graveyard,
        create_backup=create_backup,
        backup_dir=backup_dir,
    )
