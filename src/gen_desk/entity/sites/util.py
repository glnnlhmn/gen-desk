"""Path: src/gen_desk/entity/sites/util.py

Site persistence, graveyard lifecycle operations, and serialization routines.

Operational Role:
    Provides collection-level site persistence routines delegating SQLite and
    JSON pipelines to gda.entity._io, and safe tombstone/undelete lifecycle
    operators delegating baseline checks to gda.entity._lifecycle.
"""

from __future__ import annotations

from pathlib import Path
from typing import TYPE_CHECKING, Any

from gen_desk.core.enums.site import SiteType
from gen_desk.core.enums.vital import HistoricNameType
from gen_desk.core.errors import ModelError
from gen_desk.entity._io import (
    deserialize_entity_notes,
    export_entity_collection_file,
    extract_audit_and_tombstone,
    import_entity_collection_file,
    load_collection_from_db,
    save_collection_to_db,
)
from gen_desk.entity._io import (
    parse_optional_event_date as _parse_event_date,
)
from gen_desk.entity._io import (
    parse_optional_time_period as _parse_time_period,
)
from gen_desk.entity._lifecycle import (
    can_tombstone_base,
    can_undelete_base,
    execute_tombstone,
    execute_undelete,
)
from gen_desk.entity.sites.errors import SiteValidationError
from gen_desk.model.atom.id import LocationID, SiteID
from gen_desk.model.base.address import Address
from gen_desk.model.base.audit import AuditStamp
from gen_desk.model.base.geo import Coordinates
from gen_desk.model.base.name import NameThing
from gen_desk.model.entity.site import Site

if TYPE_CHECKING:
    from gen_desk.db.session import DatabaseSessionManager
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
    "tombstone_site",
    "undelete_site",
]

# Retained for backward-compatible test imports across existing util suites
_COMPAT_TEMPORAL_PARSERS = (_parse_event_date, _parse_time_period)


# ==============================================================================
# 1. GEOSPATIAL DESERIALIZATION & SERIALIZATION HELPERS
# ==============================================================================


def _parse_coordinates(raw: Any) -> Coordinates | None:
    """Safely deserialize raw dictionary representation into Coordinates."""
    if raw is None or isinstance(raw, Coordinates):
        return raw
    if not isinstance(raw, dict):
        return None
    if raw.get("latitude") is None or raw.get("longitude") is None:
        return None
    try:
        return Coordinates.from_dict(raw)
    except (ModelError, TypeError, ValueError):
        return None


def _export_coordinates(site: Site) -> dict[str, float] | None:
    """Extract coordinates mapping if defined on the site."""
    if site.coordinates is None:
        return None
    return {
        "latitude": float(site.coordinates.latitude),
        "longitude": float(site.coordinates.longitude),
    }


# ==============================================================================
# 2. GRAVEYARD LIFECYCLE OPERATORS
# ==============================================================================


def can_tombstone(
    collection: Sites,
    site_id: SiteID | str,
    superseded_by: SiteID | str | None = None,
) -> tuple[bool, str | None]:
    """Verify whether a site can be safely retired without violating integrity."""
    return can_tombstone_base(
        collection,
        site_id,
        id_cls=SiteID,
        entity_label="Site",
        superseded_by=superseded_by,
    )


def tombstone_site(
    collection: Sites,
    site_id: SiteID | str,
    reason: str,
    superseded_by: SiteID | str | None = None,
) -> Site:
    """Atomically retire a site entity, log reason, and update the registry."""
    return execute_tombstone(
        collection,
        site_id,
        id_cls=SiteID,
        reason=reason,
        error_cls=SiteValidationError,
        guard_result=can_tombstone(collection, site_id, superseded_by=superseded_by),
        superseded_by=superseded_by,
        default_error="Cannot tombstone site.",
    )


def can_undelete(
    collection: Sites,
    site_id: SiteID | str,
    locations_collection: Locations | None = None,
) -> tuple[bool, str | None]:
    """Verify whether a tombstoned site can be safely restored to active status."""
    ok, err, target = can_undelete_base(collection, site_id, id_cls=SiteID, entity_label="Site")
    if not ok or target is None:
        return False, err

    if locations_collection is not None and target.location_id not in locations_collection:
        return (
            False,
            f"Cannot undelete site '{target.id}'; governing location "
            f"'{target.location_id}' is missing or tombstoned.",
        )
    return True, None


def undelete_site(
    collection: Sites,
    site_id: SiteID | str,
    locations_collection: Locations | None = None,
) -> Site:
    """Atomically restore a tombstoned site back to active status."""
    guard_result = can_undelete(
        collection=collection,
        site_id=site_id,
        locations_collection=locations_collection,
    )
    return execute_undelete(
        collection,
        site_id,
        id_cls=SiteID,
        error_cls=SiteValidationError,
        guard_result=guard_result,
        default_error="Cannot undelete site.",
    )


# ==============================================================================
# 3. DATABASE & JSON FILE PERSISTENCE
# ==============================================================================


def load_from_db(
    collection: Sites,
    session_manager: DatabaseSessionManager | None = None,
) -> int:
    """Load all site records from the SQLite database directly into the collection."""
    from gen_desk.db.mapper import SiteRowMapper

    return load_collection_from_db(
        collection,
        table_name="sites",
        mapper=SiteRowMapper(),
        session_manager=session_manager,
    )


def save_to_db(
    collection: Sites,
    session_manager: DatabaseSessionManager | None = None,
) -> int:
    """Commit collection entities to the SQLite database and mark the collection clean."""
    from gen_desk.db.mapper import SiteRowMapper

    return save_collection_to_db(
        collection,
        table_name="sites",
        mapper=SiteRowMapper(),
        session_manager=session_manager,
    )


def _append_site_historical_variant(name_obj: NameThing, h: dict[str, Any]) -> NameThing:
    """Append a historical name variant dictionary to NameThing."""
    h_raw = str(h.get("raw") or h.get("raw_name", ""))
    h_canonical = str(h.get("canonical") or h.get("canonical_name") or h_raw)
    h_type_raw = h.get("historic_name_type") or h.get("status", HistoricNameType.HISTORICAL)
    h_type = (
        h_type_raw if isinstance(h_type_raw, HistoricNameType) else HistoricNameType(h_type_raw)
    )
    return name_obj.add_historic_variant(raw=h_raw, name=h_canonical, historic_name_type=h_type)


def _parse_imported_site_name(item: dict[str, Any]) -> NameThing:
    """Reconstruct NameThing with aliases and historical variants from a site export dict."""
    raw_name_val = item.get("name", "")
    if isinstance(raw_name_val, dict):
        name_obj = NameThing.from_dict(raw_name_val)
    else:
        name_obj = NameThing.create(raw=str(raw_name_val), canonical=str(raw_name_val))

    raw_historical = item.get("historical_names", [])
    if raw_historical and not name_obj.historic:
        for h in raw_historical:
            if isinstance(h, dict):
                name_obj = _append_site_historical_variant(name_obj, h)

    for alias in item.get("alternate_names") or item.get("aliases") or []:
        if alias not in name_obj.aliases:
            name_obj = name_obj.add_alias(alias)
    return name_obj


def _build_imported_site(
    item: dict[str, Any],
    default_audit: AuditStamp,
    audit_dict: dict[str, str],
) -> Site:
    """Hydrate a single Site entity from a JSON import dictionary."""
    raw_addr = item.get("address")
    audit_obj, tomb_obj = extract_audit_and_tombstone(item, default_audit, id_cls=SiteID)
    return Site.create(
        site_id=SiteID(item["id"]),
        audit=audit_obj,
        name=_parse_imported_site_name(item),
        category=SiteType(item["category"]),
        canonical_urn=item["canonical_urn"],
        location_id=LocationID(item["location_id"]),
        address=Address.from_dict(raw_addr) if isinstance(raw_addr, dict) else None,
        coordinates=_parse_coordinates(item.get("coordinates")),
        period=_parse_time_period(item.get("period")),
        is_active=item.get("is_active", True),
        notes=deserialize_entity_notes(item.get("notes", []), audit_dict),
        tombstone=tomb_obj,
    )


def _serialize_site_export_item(s: Site) -> dict[str, Any]:
    """Serialize a single Site entity into its JSON export dictionary."""
    hist_list = [
        {
            "raw": h.raw,
            "canonical": h.name,
            "historic_name_type": h.historic_name_type.value,
        }
        for h in s.name.historic
    ]
    return {
        "id": str(s.id),
        "name": s.name.to_dict(),
        "category": s.category.value,
        "canonical_urn": s.canonical_urn,
        "location_id": str(s.location_id),
        "is_active": s.is_active,
        "address": s.address.to_dict() if s.address else None,
        "coordinates": _export_coordinates(s),
        "period": (
            {
                "start_date": str(s.period.start_date) if s.period.start_date else None,
                "end_date": str(s.period.end_date) if s.period.end_date else None,
            }
            if s.period
            else None
        ),
        "alternate_names": list(s.aliases),
        "historical_names": hist_list,
        "notes": [n.to_dict() for n in s.notes],
        "audit": s.audit.to_dict(),
        "tombstone": s.tombstone.to_dict(),
    }


def import_file(collection: Sites, path: Path | str) -> int:
    """Import sites from a formatted JSON file, preserving audit and tombstone state."""
    return import_entity_collection_file(
        collection,
        path,
        collection_key="sites",
        build_entity=_build_imported_site,
    )


def export_file(
    collection: Sites,
    path: Path | str,
    include_graveyard: bool = True,
    *,
    create_backup: bool = False,
    backup_dir: Path | str | None = None,
) -> int:
    """Export site records from the collection to a formatted JSON file."""
    return export_entity_collection_file(
        collection,
        path,
        record_type="site_export",
        collection_key="sites",
        serialize_entity=_serialize_site_export_item,
        include_graveyard=include_graveyard,
        create_backup=create_backup,
        backup_dir=backup_dir,
    )
