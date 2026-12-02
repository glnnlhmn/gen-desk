"""Path: src/gda/entity/locations/util.py

Authoritative jurisdictional hierarchy construction, graveyard lifecycle, and persistence.

Operational Role:
    Provides collection-level jurisdiction hierarchy builders, safe tombstone
    and undelete graveyard lifecycle operators delegating baseline checks to
    gda.entity._lifecycle, and SQLite/filesystem persistence routines operating
    on Locations instances.
"""

from __future__ import annotations

import dataclasses
from pathlib import Path
from typing import TYPE_CHECKING, Any

from gda.core.dates import utc_now_iso
from gda.core.enums.location import JurisdictionCategory
from gda.core.enums.vital import HistoricNameType
from gda.core.errors import ModelFormatError
from gda.entity._base import discard_from_bucket
from gda.entity._lifecycle import (
    can_tombstone_base,
    can_undelete_base,
    execute_tombstone,
    execute_undelete,
)
from gda.entity.locations.errors import LocationHierarchyError
from gda.io.json import GDAJsonIO
from gda.model.atom.date import IsoTimestamp
from gda.model.atom.id import LocationID
from gda.model.base.audit import AuditStamp
from gda.model.base.name import NameThing
from gda.model.base.note import Note
from gda.model.base.tombstone import Tombstone
from gda.model.entity.location import Location
from gda.util.text import clean_string, slugify

if TYPE_CHECKING:
    from gda.db.session import DatabaseSessionManager
    from gda.entity.locations.collection import Locations

__version__ = "1.0.0+build.51"

__all__ = [
    "build_jurisdiction_hierarchy",
    "can_tombstone",
    "can_undelete",
    "clean_string",
    "export_file",
    "import_file",
    "load_from_db",
    "save_to_db",
    "slugify",
    "tombstone_location",
    "undelete_location",
]


# ==============================================================================
# 1. JURISDICTION HIERARCHY BUILDER
# ==============================================================================


def _slugify_segment(val: str) -> str:
    """Delegate to gda.util.text.slugify configured for single URN path segments."""
    return slugify(val, delimiter="_")


def _get_or_create_node(
    collection: Locations,
    name: str,
    category: JurisdictionCategory,
    canonical_urn: str,
    parent_id: LocationID | None = None,
    is_primary_local_authority: bool = False,
    is_unincorporated: bool = False,
) -> Location:
    """Retrieve an existing location by URN or mint, create, and register a new Location."""
    existing = collection.get(canonical_urn)
    if existing is not None:
        return existing

    loc_id = collection.next_smart_id()
    now = IsoTimestamp(utc_now_iso())
    loc = Location.create(
        location_id=loc_id,
        audit=AuditStamp(created_at=now, updated_at=now),
        name=NameThing.create(raw=name, canonical=name),
        category=category,
        canonical_urn=canonical_urn,
        parent_id=parent_id,
        is_primary_local_authority=is_primary_local_authority,
        is_unincorporated=is_unincorporated,
        notes=[],
        tombstone=Tombstone[LocationID](),
    )
    collection.add(loc)
    return loc


def _clean_hierarchy_inputs(
    country: str,
    state: str | None,
    county: str | None,
    township: str | None,
    local: str | None,
) -> tuple[str, str | None, str | None, str | None, str | None]:
    """Sanitize and validate 5-tier hierarchy input dependencies."""
    c = clean_string(country)
    s = clean_string(state)
    co = clean_string(county)
    twp = clean_string(township)
    loc = clean_string(local)

    if not c:
        raise ModelFormatError("Location hierarchy must contain a country.")
    if (co or twp or loc) and not s:
        raise ModelFormatError("Cannot attach sub-tiers to country without state.")
    if twp and not co:
        raise ModelFormatError("Cannot attach township without county.")
    return c, s, co, twp, loc


def build_jurisdiction_hierarchy(
    collection: Locations,
    country: str,
    state: str | None = None,
    county: str | None = None,
    township: str | None = None,
    local: str | None = None,
) -> Location:
    """Build or resolve descending jurisdictional tiers enforcing structural rules."""
    c, s, co, twp, loc = _clean_hierarchy_inputs(country, state, county, township, local)

    curr = _get_or_create_node(
        collection, c, JurisdictionCategory.COUNTRY, f"urn:gda:loc:{_slugify_segment(c)}"
    )
    if not s:
        return curr

    curr = _get_or_create_node(
        collection,
        s,
        JurisdictionCategory.STATOID,
        f"{curr.canonical_urn}:{_slugify_segment(s)}",
        parent_id=curr.id,
    )
    if co:
        curr = _get_or_create_node(
            collection,
            co,
            JurisdictionCategory.COUNTY_EQUIVALENT,
            f"{curr.canonical_urn}:{_slugify_segment(co)}",
            parent_id=curr.id,
        )
    if twp:
        curr = _get_or_create_node(
            collection,
            twp,
            JurisdictionCategory.CIVIL_TOWNSHIP,
            f"{curr.canonical_urn}:{_slugify_segment(twp)}",
            parent_id=curr.id,
            is_primary_local_authority=True,
        )
    if loc:
        curr = _get_or_create_node(
            collection,
            loc,
            JurisdictionCategory.MUNICIPALITY,
            f"{curr.canonical_urn}:{_slugify_segment(loc)}",
            parent_id=curr.id,
        )
    return curr


# ==============================================================================
# 2. GRAVEYARD LIFECYCLE OPERATORS
# ==============================================================================


def _reparent_active_children(
    collection: Locations,
    target_id: LocationID,
    replacement_id: LocationID,
) -> None:
    """Reparent all active direct child locations from target_id to replacement_id."""
    active_children = [
        child
        for child in collection
        if child.parent_id == target_id and not child.tombstone.is_deprecated
    ]
    for child in active_children:
        reparented = dataclasses.replace(child, parent_id=replacement_id).mark_dirty()
        collection._registry[reparented.id] = reparented
        discard_from_bucket(collection._parent_index, target_id, reparented.id)
        collection._parent_index[replacement_id].add(reparented.id)


def _check_active_children_guard(
    collection: Locations,
    target_id: LocationID,
) -> str | None:
    """Return an error string if target_id has active child jurisdictions."""
    active_children = [
        child.id
        for child in collection
        if child.parent_id == target_id and not child.tombstone.is_deprecated
    ]
    if not active_children:
        return None
    preview = ", ".join(str(cid) for cid in active_children[:3])
    if len(active_children) > 3:
        preview += f", ... ({len(active_children)} total)"
    return (
        f"Cannot tombstone location '{target_id}' because it has active child "
        f"jurisdictions [{preview}] and no replacement 'superseded_by' was specified."
    )


def can_tombstone(
    collection: Locations,
    loc_id: LocationID | str,
    superseded_by: LocationID | str | None = None,
) -> tuple[bool, str | None]:
    """Verify whether an entity can be safely retired without violating graph integrity."""
    ok, err = can_tombstone_base(
        collection,
        loc_id,
        id_cls=LocationID,
        entity_label="Location",
        superseded_by=superseded_by,
    )
    if not ok:
        return False, err

    target_id = LocationID(str(loc_id))
    target = collection._registry[target_id]
    if not superseded_by:
        child_err = _check_active_children_guard(collection, target_id)
        if child_err is not None:
            return False, child_err
        return True, None

    replacement_id = LocationID(str(superseded_by))
    replacement = collection._registry[replacement_id]
    if replacement.category != target.category:
        return (
            False,
            f"Replacement entity '{replacement_id}' [{replacement.category.value}] "
            f"must match the jurisdiction tier of target '{target_id}' [{target.category.value}].",
        )
    return True, None


def tombstone_location(
    collection: Locations,
    loc_id: LocationID | str,
    reason: str,
    superseded_by: LocationID | str | None = None,
) -> Location:
    """Atomically retire an entity, reparent active children if needed, and update registry."""
    guard_result = can_tombstone(collection, loc_id, superseded_by=superseded_by)
    if not guard_result[0]:
        raise LocationHierarchyError(guard_result[1] or "Cannot tombstone location.")

    target_id = LocationID(str(loc_id))
    if superseded_by:
        _reparent_active_children(collection, target_id, LocationID(str(superseded_by)))

    return execute_tombstone(
        collection,
        loc_id,
        id_cls=LocationID,
        reason=reason,
        error_cls=LocationHierarchyError,
        guard_result=guard_result,
        superseded_by=superseded_by,
        default_error="Cannot tombstone location.",
    )


def can_undelete(
    collection: Locations,
    loc_id: LocationID | str,
) -> tuple[bool, str | None]:
    """Verify whether a tombstoned location can be safely restored to active status."""
    ok, err, target = can_undelete_base(
        collection, loc_id, id_cls=LocationID, entity_label="Location"
    )
    if not ok or target is None:
        return False, err

    if target.parent_id is not None and target.parent_id not in collection:
        return (
            False,
            f"Cannot undelete location '{target.id}'; parent jurisdiction "
            f"'{target.parent_id}' is missing or tombstoned.",
        )
    return True, None


def undelete_location(
    collection: Locations,
    loc_id: LocationID | str,
) -> Location:
    """Atomically restore a tombstoned location back to active status."""
    return execute_undelete(
        collection,
        loc_id,
        id_cls=LocationID,
        error_cls=LocationHierarchyError,
        guard_result=can_undelete(collection, loc_id),
        default_error="Cannot undelete location.",
    )


# ==============================================================================
# 3. DATABASE & JSON FILE PERSISTENCE
# ==============================================================================


def load_from_db(
    collection: Locations,
    session_manager: DatabaseSessionManager | None = None,
) -> int:
    """Load all location records from the SQLite database directly into the collection."""
    from gda.db.mapper import LocationRowMapper
    from gda.db.schema import SchemaManager
    from gda.db.session import DatabaseSessionManager

    session = session_manager or DatabaseSessionManager()
    SchemaManager(session_manager=session).init_db()
    mapper = LocationRowMapper()
    loaded_count = 0

    with session.get_connection() as conn:
        for row in conn.execute("SELECT * FROM locations ORDER BY id").fetchall():
            collection.add(mapper.from_row(row))
            loaded_count += 1

    collection.mark_clean()
    return loaded_count


def save_to_db(
    collection: Locations,
    session_manager: DatabaseSessionManager | None = None,
) -> int:
    """Commit collection entities to the SQLite database and mark the collection clean."""
    from gda.db.mapper import LocationRowMapper
    from gda.db.schema import SchemaManager
    from gda.db.session import DatabaseSessionManager

    session = session_manager or DatabaseSessionManager()
    SchemaManager(session_manager=session).init_db()
    mapper = LocationRowMapper()
    written = 0

    with session.transaction() as tx:
        for entity in collection.iter_all():
            row_dict = mapper.to_row(entity)
            columns = ", ".join(row_dict.keys())
            placeholders = ", ".join(f":{k}" for k in row_dict)
            tx.execute(
                f"INSERT OR REPLACE INTO locations ({columns}) VALUES ({placeholders})",
                row_dict,
            )
            written += 1

    collection.mark_clean()
    return written


def _append_historical_variant(name_obj: NameThing, h: dict[str, Any]) -> NameThing:
    """Append a historical name variant dictionary to NameThing if not already present."""
    h_raw = str(h.get("raw") or h.get("raw_name", ""))
    h_canonical = str(h.get("canonical") or h.get("canonical_name") or h_raw)
    h_type_raw = h.get("historic_name_type") or h.get("status", HistoricNameType.HISTORICAL)
    h_type = (
        h_type_raw if isinstance(h_type_raw, HistoricNameType) else HistoricNameType(h_type_raw)
    )
    existing_variants = {(v.raw, v.name, v.historic_name_type) for v in name_obj.historic}
    if (h_raw, h_canonical, h_type) in existing_variants:
        return name_obj
    return name_obj.add_historic_variant(raw=h_raw, name=h_canonical, historic_name_type=h_type)


def _parse_imported_location_name(item: dict[str, Any]) -> NameThing:
    """Reconstruct NameThing with aliases and historical variants from an export dict."""
    raw_name_val = item.get("name", "")
    if isinstance(raw_name_val, dict):
        name_obj = NameThing.from_dict(raw_name_val)
    else:
        raw_clean = str(raw_name_val).strip()
        name_obj = NameThing.create(raw=raw_clean, canonical=raw_clean)

    for h in item.get("historical_names", []):
        if isinstance(h, dict):
            name_obj = _append_historical_variant(name_obj, h)

    for alias in item.get("alternate_names") or item.get("aliases") or []:
        clean_alias = clean_string(alias)
        if clean_alias and clean_alias not in name_obj.aliases:
            name_obj = name_obj.add_alias(clean_alias)

    return name_obj


def _parse_imported_notes(raw_notes: list[Any], default_audit_dict: dict[str, str]) -> list[Note]:
    """Hydrate embedded Note list from raw JSON note items."""
    embedded_notes: list[Note] = []
    for n in raw_notes:
        if isinstance(n, Note):
            embedded_notes.append(n)
        elif isinstance(n, dict):
            note_dict = dict(n)
            note_dict.setdefault("audit", default_audit_dict)
            embedded_notes.append(Note.from_dict(note_dict))
    return embedded_notes


def import_file(collection: Locations, path: Path | str) -> int:
    """Import locations from formatted JSON file, preserving audit and tombstone state."""
    json_path = Path(path)
    if not json_path.exists():
        return 0

    payload = GDAJsonIO.read(json_path)
    locations_list = payload.get("locations", [])
    now = IsoTimestamp(utc_now_iso())
    default_audit = AuditStamp(created_at=now, updated_at=now)
    audit_dict = default_audit.to_dict()

    for item in locations_list:
        raw_audit = item.get("audit")
        raw_tomb = item.get("tombstone")
        loc = Location.create(
            location_id=LocationID(item["id"]),
            audit=(
                AuditStamp.from_dict(raw_audit) if isinstance(raw_audit, dict) else default_audit
            ),
            name=_parse_imported_location_name(item),
            category=JurisdictionCategory(item["category"]),
            canonical_urn=item["canonical_urn"],
            parent_id=LocationID(item["parent_id"]) if item.get("parent_id") else None,
            is_primary_local_authority=item.get("is_primary_local_authority", False),
            is_unincorporated=item.get("is_unincorporated", False),
            notes=_parse_imported_notes(item.get("notes", []), audit_dict),
            tombstone=(
                Tombstone.from_dict(raw_tomb, id_cls=LocationID)
                if isinstance(raw_tomb, dict)
                else Tombstone[LocationID]()
            ),
        )
        collection.add(loc)

    return len(locations_list)


def export_file(
    collection: Locations,
    path: Path | str,
    include_graveyard: bool = True,
    *,
    create_backup: bool = False,
    backup_dir: Path | str | None = None,
) -> int:
    """Export location records from the collection to a formatted JSON file."""
    entities = list(collection.iter_all() if include_graveyard else collection)
    out_list: list[dict[str, Any]] = []

    for e in entities:
        hist_list = [
            {
                "raw": h.raw,
                "canonical": h.name,
                "historic_name_type": h.historic_name_type.value,
            }
            for h in e.name.historic
        ]
        out_list.append(
            {
                "id": str(e.id),
                "name": e.name.to_dict(),
                "category": e.category.value,
                "canonical_urn": e.canonical_urn,
                "parent_id": str(e.parent_id) if e.parent_id else None,
                "is_primary_local_authority": e.is_primary_local_authority,
                "is_unincorporated": e.is_unincorporated,
                "alternate_names": list(e.aliases),
                "historical_names": hist_list,
                "notes": [n.to_dict() for n in e.notes],
                "audit": e.audit.to_dict(),
                "tombstone": e.tombstone.to_dict(),
            }
        )

    payload = {
        "schema_version": "1.0.0",
        "record_type": "location_export",
        "total_count": len(out_list),
        "locations": out_list,
    }
    dest = Path(path)
    dest.parent.mkdir(parents=True, exist_ok=True)
    GDAJsonIO.write(dest, payload, create_backup=create_backup, backup_dir=backup_dir)
    return len(out_list)
