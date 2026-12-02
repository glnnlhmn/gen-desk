"""Path: src/gda/entity/organizations/util.py

Organization persistence, graveyard lifecycle operations, and serialization routines.

Operational Role:
    Provides collection-level organization persistence routines using
    OrganizationRowMapper, import/export routines operating on formatted JSON
    payloads (preserving audit and tombstone state), and safe tombstone/undelete
    lifecycle operators delegating baseline checks to gda.entity._lifecycle.
"""

from __future__ import annotations

import dataclasses
from pathlib import Path
from typing import TYPE_CHECKING, Any

from gda.core.dates import utc_now_iso
from gda.core.enums.orgs import OrganizationCategory
from gda.core.enums.vital import HistoricNameType
from gda.entity._base import discard_from_bucket
from gda.entity._lifecycle import (
    can_tombstone_base,
    can_undelete_base,
    execute_tombstone,
    execute_undelete,
)
from gda.entity.organizations.errors import (
    OrganizationHierarchyError,
    OrganizationValidationError,
)
from gda.io.json import GDAJsonIO
from gda.model.atom.date import IsoTimestamp
from gda.model.atom.id import LocationID, OrganizationID, SiteID
from gda.model.base.audit import AuditStamp
from gda.model.base.date import EventDate, TimePeriod
from gda.model.base.name import NameThing
from gda.model.base.note import Note
from gda.model.base.tombstone import Tombstone
from gda.model.entity.organization import Organization

if TYPE_CHECKING:
    from gda.db.session import DatabaseSessionManager
    from gda.entity.locations.collection import Locations
    from gda.entity.organizations.collection import Organizations
    from gda.entity.sites.collection import Sites

__version__ = "1.0.0+build.7"

__all__ = [
    "can_tombstone",
    "can_undelete",
    "export_file",
    "import_file",
    "load_from_db",
    "save_to_db",
    "tombstone_organization",
    "undelete_organization",
]


# ==============================================================================
# 1. TEMPORAL & DESERIALIZATION HELPERS
# ==============================================================================


def _parse_event_date(val: Any) -> EventDate | None:
    """Resolve an incoming raw value to an EventDate or None."""
    if val is None or isinstance(val, EventDate):
        return val
    if isinstance(val, dict):
        return EventDate.from_dict(val)
    return EventDate.create(str(val))


def _parse_time_period(raw: Any) -> TimePeriod | None:
    """Safely deserialize raw dictionary or object representation into a TimePeriod."""
    if isinstance(raw, TimePeriod):
        return raw
    if not isinstance(raw, dict):
        return None
    start_obj = _parse_event_date(raw.get("start_date"))
    end_obj = _parse_event_date(raw.get("end_date"))
    if start_obj is None and end_obj is None:
        return None
    return TimePeriod(start_date=start_obj, end_date=end_obj)


# ==============================================================================
# 2. GRAVEYARD LIFECYCLE OPERATORS
# ==============================================================================


def _check_active_org_children_guard(
    collection: Organizations,
    target_id: OrganizationID,
) -> str | None:
    """Return an error string if target_id has active child organizations."""
    active_children = [
        child.id
        for child in collection
        if child.parent_org_id == target_id and not child.tombstone.is_deprecated
    ]
    if not active_children:
        return None
    preview = ", ".join(str(cid) for cid in active_children[:3])
    if len(active_children) > 3:
        preview += f", ... ({len(active_children)} total)"
    return (
        f"Cannot tombstone organization '{target_id}' because it has active child "
        f"organizations [{preview}] and no replacement 'superseded_by' was specified."
    )


def _reparent_active_org_children(
    collection: Organizations,
    target_id: OrganizationID,
    replacement_id: OrganizationID,
) -> None:
    """Reparent all active direct child organizations from target_id to replacement_id."""
    active_children = [
        child
        for child in collection
        if child.parent_org_id == target_id and not child.tombstone.is_deprecated
    ]
    for child in active_children:
        reparented = dataclasses.replace(child, parent_org_id=replacement_id).mark_dirty()
        collection._registry[reparented.id] = reparented
        discard_from_bucket(collection._parent_index, target_id, reparented.id)
        collection._parent_index[replacement_id].add(reparented.id)


def _check_undelete_org_places(
    target: Organization,
    locations_collection: Locations | None,
    sites_collection: Sites | None,
) -> str | None:
    """Return an error string if location_id or meeting_site_id blocks undeleting target."""
    if locations_collection is not None and target.location_id is not None:
        if target.location_id not in locations_collection:
            return (
                f"Cannot undelete organization '{target.id}'; governing location "
                f"'{target.location_id}' is missing or tombstoned."
            )
    if sites_collection is not None and target.meeting_site_id is not None:
        if target.meeting_site_id not in sites_collection:
            return (
                f"Cannot undelete organization '{target.id}'; meeting site "
                f"'{target.meeting_site_id}' is missing or tombstoned."
            )
    return None


def can_tombstone(
    collection: Organizations,
    org_id: OrganizationID | str,
    superseded_by: OrganizationID | str | None = None,
) -> tuple[bool, str | None]:
    """Verify whether an organization can be safely retired without violating integrity."""
    ok, err = can_tombstone_base(
        collection,
        org_id,
        id_cls=OrganizationID,
        entity_label="Organization",
        superseded_by=superseded_by,
    )
    if not ok:
        return False, err

    target_id = OrganizationID(str(org_id))
    target = collection._registry[target_id]
    if not superseded_by:
        child_err = _check_active_org_children_guard(collection, target_id)
        if child_err is not None:
            return False, child_err
        return True, None

    replacement_id = OrganizationID(str(superseded_by))
    replacement = collection._registry[replacement_id]
    if replacement.category != target.category:
        return (
            False,
            f"Replacement entity '{replacement_id}' [{replacement.category.value}] "
            f"must match the organization category of target '{target_id}' [{target.category.value}].",
        )
    return True, None


def tombstone_organization(
    collection: Organizations,
    org_id: OrganizationID | str,
    reason: str,
    superseded_by: OrganizationID | str | None = None,
) -> Organization:
    """Atomically retire an organization, reparent active child chapters if needed, and update registry."""
    guard_result = can_tombstone(collection, org_id, superseded_by=superseded_by)
    if not guard_result[0]:
        raise OrganizationHierarchyError(guard_result[1] or "Cannot tombstone organization.")

    target_id = OrganizationID(str(org_id))
    if superseded_by:
        _reparent_active_org_children(collection, target_id, OrganizationID(str(superseded_by)))

    return execute_tombstone(
        collection,
        org_id,
        id_cls=OrganizationID,
        reason=reason,
        error_cls=OrganizationHierarchyError,
        guard_result=guard_result,
        superseded_by=superseded_by,
        default_error="Cannot tombstone organization.",
    )


def can_undelete(
    collection: Organizations,
    org_id: OrganizationID | str,
    locations_collection: Locations | None = None,
    sites_collection: Sites | None = None,
) -> tuple[bool, str | None]:
    """Verify whether a tombstoned organization can be safely restored to active status."""
    ok, err, target = can_undelete_base(
        collection, org_id, id_cls=OrganizationID, entity_label="Organization"
    )
    if not ok or target is None:
        return False, err

    if target.parent_org_id is not None and target.parent_org_id not in collection:
        return (
            False,
            f"Cannot undelete organization '{target.id}'; parent organization "
            f"'{target.parent_org_id}' is missing or tombstoned.",
        )

    place_err = _check_undelete_org_places(target, locations_collection, sites_collection)
    if place_err is not None:
        return False, place_err

    return True, None


def undelete_organization(
    collection: Organizations,
    org_id: OrganizationID | str,
    locations_collection: Locations | None = None,
    sites_collection: Sites | None = None,
) -> Organization:
    """Atomically restore a tombstoned organization back to active status."""
    guard_result = can_undelete(
        collection=collection,
        org_id=org_id,
        locations_collection=locations_collection,
        sites_collection=sites_collection,
    )
    return execute_undelete(
        collection,
        org_id,
        id_cls=OrganizationID,
        error_cls=OrganizationValidationError,
        guard_result=guard_result,
        default_error="Cannot undelete organization.",
    )


# ==============================================================================
# 3. DATABASE & JSON FILE PERSISTENCE
# ==============================================================================


def load_from_db(
    collection: Organizations,
    session_manager: DatabaseSessionManager | None = None,
) -> int:
    """Load all organization records from the SQLite database directly into the collection."""
    from gda.db.mapper import OrganizationRowMapper
    from gda.db.schema import SchemaManager
    from gda.db.session import DatabaseSessionManager

    session = session_manager or DatabaseSessionManager()
    SchemaManager(session_manager=session).init_db()
    mapper = OrganizationRowMapper()
    loaded_count = 0

    with session.get_connection() as conn:
        for row in conn.execute("SELECT * FROM organizations ORDER BY id").fetchall():
            collection.add(mapper.from_row(row))
            loaded_count += 1

    collection.mark_clean()
    return loaded_count


def save_to_db(
    collection: Organizations,
    session_manager: DatabaseSessionManager | None = None,
) -> int:
    """Commit collection entities to the SQLite database and mark the collection clean."""
    from gda.db.mapper import OrganizationRowMapper
    from gda.db.schema import SchemaManager
    from gda.db.session import DatabaseSessionManager

    session = session_manager or DatabaseSessionManager()
    SchemaManager(session_manager=session).init_db()
    mapper = OrganizationRowMapper()
    written = 0

    with session.transaction() as tx:
        for entity in collection.iter_all():
            row_dict = mapper.to_row(entity)
            columns = ", ".join(row_dict.keys())
            placeholders = ", ".join(f":{k}" for k in row_dict)
            tx.execute(
                f"INSERT OR REPLACE INTO organizations ({columns}) VALUES ({placeholders})",
                row_dict,
            )
            written += 1

    collection.mark_clean()
    return written


def _append_org_historical_variant(name_obj: NameThing, h: dict[str, Any]) -> NameThing:
    """Append a historical name variant dictionary to NameThing."""
    h_raw = str(h.get("raw") or h.get("raw_name", ""))
    h_canonical = str(h.get("canonical") or h.get("canonical_name") or h_raw)
    h_type_raw = h.get("historic_name_type") or h.get("status", HistoricNameType.HISTORICAL)
    h_type = (
        h_type_raw if isinstance(h_type_raw, HistoricNameType) else HistoricNameType(h_type_raw)
    )
    return name_obj.add_historic_variant(raw=h_raw, name=h_canonical, historic_name_type=h_type)


def _parse_imported_org_name(item: dict[str, Any]) -> NameThing:
    """Reconstruct NameThing with aliases and historical variants from an org export dict."""
    raw_name_val = item.get("name", "")
    if isinstance(raw_name_val, dict):
        name_obj = NameThing.from_dict(raw_name_val)
    else:
        name_obj = NameThing.create(raw=str(raw_name_val), canonical=str(raw_name_val))

    raw_historical = item.get("historical_names", [])
    if raw_historical and not name_obj.historic:
        for h in raw_historical:
            if isinstance(h, dict):
                name_obj = _append_org_historical_variant(name_obj, h)

    for alias in item.get("alternate_names") or item.get("aliases") or []:
        if alias not in name_obj.aliases:
            name_obj = name_obj.add_alias(alias)
    return name_obj


def _parse_imported_org_notes(
    raw_notes: list[Any],
    default_audit_dict: dict[str, str],
) -> list[Note]:
    """Hydrate embedded Note list from raw JSON organization note items."""
    embedded_notes: list[Note] = []
    for n in raw_notes:
        if isinstance(n, Note):
            embedded_notes.append(n)
        elif isinstance(n, dict):
            note_dict = dict(n)
            note_dict.setdefault("audit", default_audit_dict)
            embedded_notes.append(Note.from_dict(note_dict))
    return embedded_notes


def import_file(collection: Organizations, path: Path | str) -> int:
    """Import organizations from a formatted JSON file, preserving audit and tombstone state."""
    json_path = Path(path)
    if not json_path.exists():
        return 0

    payload = GDAJsonIO.read(json_path)
    orgs_list = payload.get("organizations", [])
    now = IsoTimestamp(utc_now_iso())
    default_audit = AuditStamp(created_at=now, updated_at=now)
    audit_dict = default_audit.to_dict()

    for item in orgs_list:
        raw_audit = item.get("audit")
        raw_tomb = item.get("tombstone")
        org = Organization.create(
            org_id=OrganizationID(item["id"]),
            audit=(
                AuditStamp.from_dict(raw_audit) if isinstance(raw_audit, dict) else default_audit
            ),
            name=_parse_imported_org_name(item),
            category=OrganizationCategory(item["category"]),
            canonical_urn=item["canonical_urn"],
            parent_org_id=(
                OrganizationID(item["parent_org_id"]) if item.get("parent_org_id") else None
            ),
            predecessor_ids=[OrganizationID(p) for p in item.get("predecessor_ids", [])],
            successor_ids=[OrganizationID(s) for s in item.get("successor_ids", [])],
            location_id=LocationID(item["location_id"]) if item.get("location_id") else None,
            meeting_site_id=(
                SiteID(item["meeting_site_id"]) if item.get("meeting_site_id") else None
            ),
            period=_parse_time_period(item.get("period")),
            is_active=item.get("is_active", True),
            notes=_parse_imported_org_notes(item.get("notes", []), audit_dict),
            tombstone=(
                Tombstone.from_dict(raw_tomb, id_cls=OrganizationID)
                if isinstance(raw_tomb, dict)
                else Tombstone[OrganizationID]()
            ),
        )
        collection.add(org)

    return len(orgs_list)


def _export_org_period(period: TimePeriod | None) -> dict[str, str | None] | None:
    """Serialize an optional TimePeriod into start_date/end_date strings."""
    if period is None:
        return None
    return {
        "start_date": str(period.start_date) if period.start_date else None,
        "end_date": str(period.end_date) if period.end_date else None,
    }


def _serialize_org_export_item(org: Organization) -> dict[str, Any]:
    """Serialize a single Organization entity into its JSON export dictionary."""
    hist_list = [
        {
            "raw": h.raw,
            "canonical": h.name,
            "historic_name_type": h.historic_name_type.value,
        }
        for h in org.name.historic
    ]
    return {
        "id": str(org.id),
        "name": org.name.to_dict(),
        "category": org.category.value,
        "canonical_urn": org.canonical_urn,
        "parent_org_id": str(org.parent_org_id) if org.parent_org_id else None,
        "predecessor_ids": [str(p) for p in org.predecessor_ids],
        "successor_ids": [str(s) for s in org.successor_ids],
        "location_id": str(org.location_id) if org.location_id else None,
        "meeting_site_id": str(org.meeting_site_id) if org.meeting_site_id else None,
        "is_active": org.is_active,
        "period": _export_org_period(org.period),
        "alternate_names": list(org.aliases),
        "historical_names": hist_list,
        "notes": [n.to_dict() for n in org.notes],
        "audit": org.audit.to_dict(),
        "tombstone": org.tombstone.to_dict(),
    }


def export_file(
    collection: Organizations,
    path: Path | str,
    include_graveyard: bool = True,
    *,
    create_backup: bool = False,
    backup_dir: Path | str | None = None,
) -> int:
    """Export organization records from the collection to a formatted JSON file."""
    entities = list(collection.iter_all() if include_graveyard else collection)
    out_list = [_serialize_org_export_item(org) for org in entities]

    payload = {
        "schema_version": "1.0.0",
        "record_type": "organization_export",
        "total_count": len(out_list),
        "organizations": out_list,
    }
    dest = Path(path)
    dest.parent.mkdir(parents=True, exist_ok=True)
    GDAJsonIO.write(dest, payload, create_backup=create_backup, backup_dir=backup_dir)
    return len(out_list)
