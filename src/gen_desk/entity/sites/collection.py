"""Path: src/gen_desk/entity/sites/collection.py

Authoritative in-memory collection and relational lookup manager for site records.

Operational Role:
    Acts as the primary domain API facade for creating, querying, tombstoning,
    undeleting, and retrieving Site entities situated within civil jurisdictions.
    Inherits shared registry, URN lookup, graveyard isolation, supersession
    resolution, and atomic evolve() from BaseEntityCollection.
"""

from __future__ import annotations

from collections import defaultdict
from pathlib import Path
from typing import TYPE_CHECKING

from gen_desk.core.dates import utc_now_iso
from gen_desk.core.enums.coercion import coerce_enum
from gen_desk.core.enums.core import SmartIDPrefix
from gen_desk.core.enums.site import SiteType
from gen_desk.entity._base import (
    BaseEntityCollection,
    active_entities_for_ids,
    sync_multi_bucket,
    sync_single_bucket,
)
from gen_desk.entity.sites.errors import SiteNotFoundError, SiteValidationError
from gen_desk.entity.sites.util import (
    export_file,
    import_file,
    load_from_db,
    save_to_db,
    tombstone_site,
    undelete_site,
)
from gen_desk.model.atom.date import IsoTimestamp
from gen_desk.model.atom.id import LocationID, SiteID
from gen_desk.model.base.address import Address
from gen_desk.model.base.audit import AuditStamp
from gen_desk.model.base.date import TimePeriod
from gen_desk.model.base.geo import Coordinates
from gen_desk.model.base.name import NameThing
from gen_desk.model.base.note import Note
from gen_desk.model.base.tombstone import Tombstone
from gen_desk.model.entity.site import Site
from gen_desk.util.text import clean_string, slugify

if TYPE_CHECKING:
    from gen_desk.entity.locations.collection import Locations

__version__ = "1.0.1+build.1"

__all__ = [
    "Sites",
]


class Sites(BaseEntityCollection[Site, SiteID]):
    """Authoritative in-memory collection and relational lookup index for site entities."""

    _ID_CLS = SiteID
    _ID_PREFIX = SmartIDPrefix.SID
    _NOT_FOUND_ERROR = SiteNotFoundError
    _ENTITY_LABEL = "Site"

    def __init__(self, sites: list[Site] | None = None) -> None:
        """Initialize site registry, URN, alias, location, and category indexes."""
        super().__init__()
        self._alias_index: dict[str, set[SiteID]] = defaultdict(set)
        self._location_index: dict[LocationID, set[SiteID]] = defaultdict(set)
        self._category_index: dict[SiteType, set[SiteID]] = defaultdict(set)

        if sites:
            for s in sites:
                self.add(s)

    @classmethod
    def from_database(cls) -> Sites:
        """Factory method initializing a collection and loading site records from SQLite."""
        instance = cls()
        load_from_db(instance)
        return instance

    def add(self, site: Site) -> None:
        """Add a site entity to registry and update all secondary lookup indexes."""
        if not isinstance(site, Site):
            raise TypeError(f"Expected Site instance, got {type(site).__name__}")

        self._registry[site.id] = site
        self._urn_index[site.canonical_urn] = site.id
        self._location_index[site.location_id].add(site.id)
        self._category_index[site.category].add(site.id)

        for alias in site.aliases:
            self._alias_index[alias.lower()].add(site.id)

        self._is_dirty = True

    def update(self, site: Site) -> None:
        """Replace an existing entity in the collection, re-indexing aliases, URNs, and FKs."""
        if not isinstance(site, Site):
            raise TypeError(f"Expected Site instance, got {type(site).__name__}")

        target_id = site.id
        if target_id not in self._registry:
            raise SiteNotFoundError(f"Cannot update site '{target_id}'; not found in registry.")

        old_site = self._registry[target_id]
        if old_site.canonical_urn != site.canonical_urn:
            self._urn_index.pop(old_site.canonical_urn, None)

        sync_multi_bucket(
            self._alias_index,
            (a.lower() for a in old_site.aliases),
            (a.lower() for a in site.aliases),
            target_id,
        )
        sync_single_bucket(self._location_index, old_site.location_id, site.location_id, target_id)
        sync_single_bucket(self._category_index, old_site.category, site.category, target_id)
        self.add(site)

    def soft_delete(
        self,
        item: SiteID | str,
        reason: str | None = None,
        superseded_by: SiteID | str | None = None,
    ) -> Site:
        """Soft-delete a site entity and mark the collection dirty."""
        retired = tombstone_site(
            collection=self,
            site_id=item,
            reason=reason or "Site retired",
            superseded_by=superseded_by,
        )
        self._is_dirty = True
        return retired

    def undelete(
        self,
        item: SiteID | str,
        locations_collection: Locations | None = None,
    ) -> Site:
        """Restore a tombstoned site back to active status and mark dirty."""
        restored = undelete_site(
            collection=self,
            site_id=item,
            locations_collection=locations_collection,
        )
        self._is_dirty = True
        return restored

    def find_by_alias(self, alias: str) -> list[Site]:
        """Query all active sites matching a normalized alias."""
        cleaned = clean_string(alias)
        if not cleaned:
            return []
        return active_entities_for_ids(
            self._registry, self._alias_index.get(cleaned.lower(), set())
        )

    def find_by_location(self, location_id: LocationID | str) -> list[Site]:
        """Query all active sites situated within a governing jurisdiction."""
        loc_id = location_id if isinstance(location_id, LocationID) else LocationID(location_id)
        return active_entities_for_ids(self._registry, self._location_index.get(loc_id, set()))

    def find_by_category(self, category: SiteType | str) -> list[Site]:
        """Query all active sites matching a specific functional classification."""
        cat = coerce_enum(SiteType, category, field_name="category")
        return active_entities_for_ids(self._registry, self._category_index.get(cat, set()))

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
        self._location_index.clear()
        self._category_index.clear()
        loaded = load_from_db(self)
        self.mark_clean()
        return loaded

    def import_file(self, path: Path | str) -> int:
        """Import site entities from a formatted JSON file via util helper."""
        return import_file(self, path)

    def export_file(self, path: Path | str, include_graveyard: bool = True) -> int:
        """Export site entities to a JSON file via util helper."""
        return export_file(self, path, include_graveyard=include_graveyard)

    def create(
        self,
        name: str,
        category: SiteType | str,
        location_id: LocationID | str,
        canonical_urn: str | None = None,
        address: Address | None = None,
        coordinates: Coordinates | None = None,
        period: TimePeriod | None = None,
        alternate_names: list[str] | None = None,
        notes: list[Note] | None = None,
        is_active: bool = True,
        locations_collection: Locations | None = None,
    ) -> Site:
        """Create, register, and index a new Site entity using sequential smart ID and suffix."""
        res_cat = coerce_enum(SiteType, category, field_name="category")
        res_loc_id = location_id if isinstance(location_id, LocationID) else LocationID(location_id)

        if locations_collection is not None and res_loc_id not in locations_collection:
            raise SiteValidationError(
                f"Governing location '{res_loc_id}' does not exist or is tombstoned."
            )

        site_id = self.next_smart_id()
        if canonical_urn:
            urn = canonical_urn.strip()
        else:
            base_slug = slugify(name, delimiter="_")
            loc_slug = str(res_loc_id).lower().replace("-", "_")
            urn = f"urn:gda:site:{loc_slug}:{base_slug}_s{site_id.suffix.lower()}"

        now = IsoTimestamp(utc_now_iso())
        name_obj = NameThing.create(raw=name, canonical=name)
        for alt in alternate_names or ():
            name_obj = name_obj.add_alias(alt)

        site = Site.create(
            site_id=site_id,
            audit=AuditStamp(created_at=now, updated_at=now),
            name=name_obj,
            category=res_cat,
            canonical_urn=urn,
            location_id=res_loc_id,
            address=address,
            coordinates=coordinates,
            period=period,
            notes=notes or [],
            is_active=is_active,
            tombstone=Tombstone[SiteID](),
        )
        self.add(site)
        return site
