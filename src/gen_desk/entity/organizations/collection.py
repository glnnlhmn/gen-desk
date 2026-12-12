"""Path: src/gen_desk/entity/organizations/collection.py

Authoritative in-memory collection and relational lookup manager for organization records.

Operational Role:
    Acts as the primary domain API facade for creating, querying, tombstoning,
    undeleting, and navigating optional institutional hierarchies of Organization
    entities. Inherits shared registry, URN lookup, graveyard isolation,
    supersession resolution, and atomic evolve() from BaseEntityCollection.
"""

from __future__ import annotations

from collections import defaultdict
from pathlib import Path
from typing import TYPE_CHECKING

from gen_desk.core.dates import utc_now_iso
from gen_desk.core.enums.coercion import coerce_enum
from gen_desk.core.enums.core import SmartIDPrefix
from gen_desk.core.enums.orgs import OrganizationCategory
from gen_desk.core.errors import ModelFormatError
from gen_desk.entity._base import (
    BaseEntityCollection,
    active_entities_for_ids,
    sync_multi_bucket,
    sync_single_bucket,
)
from gen_desk.entity.organizations.errors import (
    OrganizationNotFoundError,
    OrganizationValidationError,
)
from gen_desk.entity.organizations.util import (
    export_file,
    import_file,
    load_from_db,
    save_to_db,
    tombstone_organization,
    undelete_organization,
)
from gen_desk.model.atom.date import IsoTimestamp
from gen_desk.model.atom.id import LocationID, OrganizationID, SiteID
from gen_desk.model.base.audit import AuditStamp
from gen_desk.model.base.date import TimePeriod
from gen_desk.model.base.name import NameThing
from gen_desk.model.base.note import Note
from gen_desk.model.base.tombstone import Tombstone
from gen_desk.model.entity.organization import Organization
from gen_desk.util.text import clean_string, slugify

if TYPE_CHECKING:
    from gen_desk.entity.locations.collection import Locations
    from gen_desk.entity.sites.collection import Sites

__version__ = "1.0.1+build.1"

__all__ = [
    "Organizations",
]


# ==============================================================================
# 1. FOREIGN KEY & URN HELPERS
# ==============================================================================


def _resolve_and_validate_org_places(
    location_id: LocationID | str | None,
    meeting_site_id: SiteID | str | None,
    locations_collection: Locations | None,
    sites_collection: Sites | None,
) -> tuple[LocationID | None, SiteID | None]:
    """Coerce and validate optional LocationID and meeting SiteID references."""
    res_loc_id: LocationID | None = None
    if location_id is not None:
        res_loc_id = location_id if isinstance(location_id, LocationID) else LocationID(location_id)
        if locations_collection is not None and res_loc_id not in locations_collection:
            raise OrganizationValidationError(
                f"Governing location '{res_loc_id}' does not exist or is tombstoned."
            )

    res_site_id: SiteID | None = None
    if meeting_site_id is not None:
        res_site_id = (
            meeting_site_id if isinstance(meeting_site_id, SiteID) else SiteID(meeting_site_id)
        )
        if sites_collection is not None and res_site_id not in sites_collection:
            raise OrganizationValidationError(
                f"Meeting site '{res_site_id}' does not exist or is tombstoned."
            )

    return res_loc_id, res_site_id


def _resolve_org_urn(
    canonical_urn: str | None,
    cleaned_name: str,
    org_id: OrganizationID,
    parent_urn_prefix: str | None,
    location_id: LocationID | None,
) -> str:
    """Resolve an explicit URN or mint a deterministic organization URN."""
    if canonical_urn:
        return canonical_urn.strip()
    base_slug = slugify(cleaned_name, delimiter="_")
    if parent_urn_prefix:
        return f"{parent_urn_prefix}:{base_slug}"
    if location_id is not None:
        loc_slug = str(location_id).lower().replace("-", "_")
        return f"urn:gda:org:{loc_slug}:{base_slug}_o{org_id.suffix.lower()}"
    return f"urn:gda:org:{base_slug}_o{org_id.suffix.lower()}"


# ==============================================================================
# 2. ORGANIZATIONS COLLECTION MANAGER
# ==============================================================================


class Organizations(BaseEntityCollection[Organization, OrganizationID]):
    """Authoritative in-memory collection and relational lookup index for organization entities."""

    _ID_CLS = OrganizationID
    _ID_PREFIX = SmartIDPrefix.ORG
    _NOT_FOUND_ERROR = OrganizationNotFoundError
    _ENTITY_LABEL = "Organization"

    def __init__(self, organizations: list[Organization] | None = None) -> None:
        """Initialize organization registry and secondary URN, alias, category, place, and parent indexes."""
        super().__init__()
        self._alias_index: dict[str, set[OrganizationID]] = defaultdict(set)
        self._category_index: dict[OrganizationCategory, set[OrganizationID]] = defaultdict(set)
        self._location_index: dict[LocationID, set[OrganizationID]] = defaultdict(set)
        self._site_index: dict[SiteID, set[OrganizationID]] = defaultdict(set)
        self._parent_index: dict[OrganizationID, set[OrganizationID]] = defaultdict(set)

        if organizations:
            for org in organizations:
                self.add(org)

    @classmethod
    def from_database(cls) -> Organizations:
        """Factory method initializing a collection and loading organization records from SQLite."""
        instance = cls()
        load_from_db(instance)
        return instance

    def add(self, organization: Organization) -> None:
        """Add an organization entity to registry and update all secondary lookup indexes."""
        if not isinstance(organization, Organization):
            raise TypeError(f"Expected Organization instance, got {type(organization).__name__}")

        self._registry[organization.id] = organization
        self._urn_index[organization.canonical_urn] = organization.id
        self._category_index[organization.category].add(organization.id)

        if organization.location_id is not None:
            self._location_index[organization.location_id].add(organization.id)
        if organization.meeting_site_id is not None:
            self._site_index[organization.meeting_site_id].add(organization.id)
        if organization.parent_org_id is not None:
            self._parent_index[organization.parent_org_id].add(organization.id)
        for alias in organization.aliases:
            self._alias_index[alias.lower()].add(organization.id)

        self._is_dirty = True

    def update(self, organization: Organization) -> None:
        """Replace an existing entity in the collection, re-indexing aliases, URNs, and foreign keys."""
        if not isinstance(organization, Organization):
            raise TypeError(f"Expected Organization instance, got {type(organization).__name__}")

        target_id = organization.id
        if target_id not in self._registry:
            raise OrganizationNotFoundError(
                f"Cannot update organization '{target_id}'; not found in registry."
            )

        old_org = self._registry[target_id]
        if old_org.canonical_urn != organization.canonical_urn:
            self._urn_index.pop(old_org.canonical_urn, None)

        sync_multi_bucket(
            self._alias_index,
            (a.lower() for a in old_org.aliases),
            (a.lower() for a in organization.aliases),
            target_id,
        )
        sync_single_bucket(self._category_index, old_org.category, organization.category, target_id)
        sync_single_bucket(
            self._location_index, old_org.location_id, organization.location_id, target_id
        )
        sync_single_bucket(
            self._site_index, old_org.meeting_site_id, organization.meeting_site_id, target_id
        )
        sync_single_bucket(
            self._parent_index, old_org.parent_org_id, organization.parent_org_id, target_id
        )
        self.add(organization)

    def soft_delete(
        self,
        item: OrganizationID | str,
        reason: str | None = None,
        superseded_by: OrganizationID | str | None = None,
    ) -> Organization:
        """Soft-delete an organization entity, reparenting active children if superseded."""
        retired = tombstone_organization(
            collection=self,
            org_id=item,
            reason=reason or "Organization retired",
            superseded_by=superseded_by,
        )
        self._is_dirty = True
        return retired

    def undelete(
        self,
        item: OrganizationID | str,
        locations_collection: Locations | None = None,
        sites_collection: Sites | None = None,
    ) -> Organization:
        """Restore a tombstoned organization back to active status and mark dirty."""
        restored = undelete_organization(
            collection=self,
            org_id=item,
            locations_collection=locations_collection,
            sites_collection=sites_collection,
        )
        self._is_dirty = True
        return restored

    def find_by_alias(self, alias: str) -> list[Organization]:
        """Query all active organizations matching a normalized alias."""
        cleaned = clean_string(alias)
        if not cleaned:
            return []
        return active_entities_for_ids(
            self._registry, self._alias_index.get(cleaned.lower(), set())
        )

    def find_by_category(self, category: OrganizationCategory | str) -> list[Organization]:
        """Query all active organizations matching a specific functional classification."""
        cat = coerce_enum(OrganizationCategory, category, field_name="category")
        return active_entities_for_ids(self._registry, self._category_index.get(cat, set()))

    def find_by_location(self, location_id: LocationID | str) -> list[Organization]:
        """Query all active organizations operating within a governing jurisdiction."""
        loc_id = location_id if isinstance(location_id, LocationID) else LocationID(location_id)
        return active_entities_for_ids(self._registry, self._location_index.get(loc_id, set()))

    def find_by_site(self, site_id: SiteID | str) -> list[Organization]:
        """Query all active organizations meeting at a specific physical site."""
        s_id = site_id if isinstance(site_id, SiteID) else SiteID(site_id)
        return active_entities_for_ids(self._registry, self._site_index.get(s_id, set()))

    def find_children(self, parent_org_id: OrganizationID | str) -> list[Organization]:
        """Query all active direct child chapters of a parent organization."""
        p_id = (
            parent_org_id
            if isinstance(parent_org_id, OrganizationID)
            else OrganizationID(parent_org_id)
        )
        return active_entities_for_ids(self._registry, self._parent_index.get(p_id, set()))

    def load_from_db(self) -> int:
        """Populate this collection directly from SQLite via util helper."""
        return load_from_db(self)

    def save_to_db(self) -> int:
        """Persist this collection directly to SQLite via util helper and refresh clean state."""
        written = save_to_db(self)
        self.mark_clean()
        return written

    def refresh(self) -> int:
        """Reload the collection state entirely from the database."""
        self._registry.clear()
        self._urn_index.clear()
        self._alias_index.clear()
        self._category_index.clear()
        self._location_index.clear()
        self._site_index.clear()
        self._parent_index.clear()
        loaded = load_from_db(self)
        self.mark_clean()
        return loaded

    def import_file(self, path: Path | str) -> int:
        """Import organization entities from a formatted JSON file via util helper."""
        return import_file(self, path)

    def export_file(self, path: Path | str, include_graveyard: bool = True) -> int:
        """Export organization entities to a JSON file via util helper."""
        return export_file(self, path, include_graveyard=include_graveyard)

    def create(
        self,
        name: str,
        category: OrganizationCategory | str,
        canonical_urn: str | None = None,
        parent_org_id: OrganizationID | str | None = None,
        predecessor_ids: list[OrganizationID | str] | None = None,
        successor_ids: list[OrganizationID | str] | None = None,
        location_id: LocationID | str | None = None,
        meeting_site_id: SiteID | str | None = None,
        period: TimePeriod | None = None,
        alternate_names: list[str] | None = None,
        notes: list[Note] | None = None,
        is_active: bool = True,
        locations_collection: Locations | None = None,
        sites_collection: Sites | None = None,
    ) -> Organization:
        """Create, register, and index a new Organization entity (parent_org_id is optional)."""
        cleaned_name = clean_string(name)
        if not cleaned_name:
            raise ModelFormatError("Organization name cannot be blank or whitespace.")

        res_cat = coerce_enum(OrganizationCategory, category, field_name="category")
        res_parent_id: OrganizationID | None = None
        parent_urn_prefix: str | None = None
        if parent_org_id is not None:
            parent_org = self[parent_org_id]
            res_parent_id = parent_org.id
            parent_urn_prefix = parent_org.canonical_urn

        res_loc_id, res_site_id = _resolve_and_validate_org_places(
            location_id, meeting_site_id, locations_collection, sites_collection
        )
        org_id = self.next_smart_id()
        urn = _resolve_org_urn(canonical_urn, cleaned_name, org_id, parent_urn_prefix, res_loc_id)

        now = IsoTimestamp(utc_now_iso())
        name_obj = NameThing.create(raw=cleaned_name, canonical=cleaned_name)
        for alt in alternate_names or ():
            cleaned_alt = clean_string(alt)
            if cleaned_alt:
                name_obj = name_obj.add_alias(cleaned_alt)

        org = Organization.create(
            org_id=org_id,
            audit=AuditStamp(created_at=now, updated_at=now),
            name=name_obj,
            category=res_cat,
            canonical_urn=urn,
            parent_org_id=res_parent_id,
            predecessor_ids=predecessor_ids,
            successor_ids=successor_ids,
            location_id=res_loc_id,
            meeting_site_id=res_site_id,
            period=period,
            notes=notes or [],
            is_active=is_active,
            tombstone=Tombstone[OrganizationID](),
        )
        self.add(org)
        return org
