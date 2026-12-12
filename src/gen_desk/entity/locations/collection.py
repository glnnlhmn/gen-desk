"""Path: src/gen_desk/entity/locations/collection.py

Authoritative in-memory collection and relational graph manager for location records.

Operational Role:
    Acts as the primary domain API facade for creating, querying, tombstoning,
    undeleting, and navigating jurisdictional hierarchies of Location entities.
    Inherits shared registry, URN lookup, graveyard isolation, supersession
    resolution, and atomic evolve() from BaseEntityCollection.
"""

from __future__ import annotations

from collections import defaultdict
from pathlib import Path

from gen_desk.core.dates import utc_now_iso
from gen_desk.core.enums.core import SmartIDPrefix
from gen_desk.core.enums.location import JurisdictionCategory
from gen_desk.core.errors import ModelFormatError
from gen_desk.entity._base import (
    BaseEntityCollection,
    active_entities_for_ids,
    sync_multi_bucket,
    sync_single_bucket,
)
from gen_desk.entity.locations.errors import LocationNotFoundError
from gen_desk.entity.locations.util import (
    build_jurisdiction_hierarchy,
    export_file,
    import_file,
    load_from_db,
    save_to_db,
    tombstone_location,
    undelete_location,
)
from gen_desk.model.atom.date import IsoTimestamp
from gen_desk.model.atom.id import LocationID
from gen_desk.model.base.audit import AuditStamp
from gen_desk.model.base.name import NameThing
from gen_desk.model.base.note import Note
from gen_desk.model.base.tombstone import Tombstone
from gen_desk.model.entity.location import Location
from gen_desk.util.text import clean_string, slugify

__version__ = "1.0.1+build.1"

__all__ = [
    "Locations",
]


class Locations(BaseEntityCollection[Location, LocationID]):
    """Authoritative in-memory collection and relational graph for location entities."""

    _ID_CLS = LocationID
    _ID_PREFIX = SmartIDPrefix.LOC
    _NOT_FOUND_ERROR = LocationNotFoundError
    _ENTITY_LABEL = "Location"

    def __init__(self, locations: list[Location] | None = None) -> None:
        """Initialize location registry and secondary URN, alias, category, and parent indexes."""
        super().__init__()
        self._alias_index: dict[str, set[LocationID]] = defaultdict(set)
        self._category_index: dict[JurisdictionCategory, set[LocationID]] = defaultdict(set)
        self._parent_index: dict[LocationID, set[LocationID]] = defaultdict(set)

        if locations:
            for loc in locations:
                self.add(loc)

    @classmethod
    def from_database(cls) -> Locations:
        """Factory method initializing a collection and loading records from SQLite."""
        instance = cls()
        load_from_db(instance)
        return instance

    def add(self, location: Location) -> None:
        """Add a location entity to registry and update lookup indexes."""
        if not isinstance(location, Location):
            raise TypeError(f"Expected Location instance, got {type(location).__name__}")

        self._registry[location.id] = location
        self._urn_index[location.canonical_urn] = location.id
        self._category_index[location.category].add(location.id)

        if location.parent_id is not None:
            self._parent_index[location.parent_id].add(location.id)
        for alias in location.aliases:
            self._alias_index[alias.lower()].add(location.id)

        self._is_dirty = True

    def update(self, location: Location) -> None:
        """Replace an existing entity in the collection, re-indexing aliases, URNs, and hierarchy."""
        if not isinstance(location, Location):
            raise TypeError(f"Expected Location instance, got {type(location).__name__}")

        target_id = location.id
        if target_id not in self._registry:
            raise LocationNotFoundError(
                f"Cannot update location '{target_id}'; not found in registry."
            )

        old_loc = self._registry[target_id]
        if old_loc.canonical_urn != location.canonical_urn:
            self._urn_index.pop(old_loc.canonical_urn, None)

        sync_multi_bucket(
            self._alias_index,
            (a.lower() for a in old_loc.aliases),
            (a.lower() for a in location.aliases),
            target_id,
        )
        sync_single_bucket(self._category_index, old_loc.category, location.category, target_id)
        sync_single_bucket(self._parent_index, old_loc.parent_id, location.parent_id, target_id)
        self.add(location)

    def soft_delete(
        self,
        item: LocationID | str,
        reason: str | None = None,
        superseded_by: LocationID | str | None = None,
    ) -> Location:
        """Soft-delete a location, enforcing category parity and cascading URN updates."""
        retired = tombstone_location(
            collection=self,
            loc_id=item,
            reason=reason or "Jurisdiction retired",
            superseded_by=superseded_by,
        )
        self._is_dirty = True
        return retired

    def undelete(self, item: LocationID | str) -> Location:
        """Restore a tombstoned location back to active status and mark dirty."""
        restored = undelete_location(collection=self, loc_id=item)
        self._is_dirty = True
        return restored

    def find_by_alias(self, alias: str) -> list[Location]:
        """Query all active locations matching a normalized alias."""
        cleaned = clean_string(alias)
        if not cleaned:
            return []
        return active_entities_for_ids(
            self._registry, self._alias_index.get(cleaned.lower(), set())
        )

    def find_by_category(self, category: JurisdictionCategory | str) -> list[Location]:
        """Query all active locations matching a specific jurisdiction category."""
        cat = (
            category
            if isinstance(category, JurisdictionCategory)
            else JurisdictionCategory(category)
        )
        return active_entities_for_ids(self._registry, self._category_index.get(cat, set()))

    def find_children(self, parent_id: LocationID | str) -> list[Location]:
        """Query all active direct child locations of a parent jurisdiction."""
        p_id = parent_id if isinstance(parent_id, LocationID) else LocationID(parent_id)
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
        self._parent_index.clear()
        loaded = load_from_db(self)
        self.mark_clean()
        return loaded

    def import_file(self, path: Path | str) -> int:
        """Import location entities from a formatted JSON file via util helper."""
        return import_file(self, path)

    def export_file(self, path: Path | str, include_graveyard: bool = True) -> int:
        """Export location entities to a JSON file via util helper."""
        return export_file(self, path, include_graveyard=include_graveyard)

    def create(
        self,
        name: str,
        category: JurisdictionCategory,
        parent_id: LocationID | str | None = None,
        alternate_names: list[str] | None = None,
        notes: list[Note] | None = None,
        is_primary_local_authority: bool = False,
        is_unincorporated: bool = False,
    ) -> Location:
        """Create, register, and index a new Location entity using max + 1 ID minting."""
        cleaned_name = clean_string(name)
        if not cleaned_name:
            raise ModelFormatError("Location name cannot be blank or whitespace.")

        parent_loc_id: LocationID | None = None
        parent_urn: str = "urn:gda:loc"
        if parent_id:
            parent_loc = self[parent_id]
            parent_loc_id = parent_loc.id
            parent_urn = parent_loc.canonical_urn

        canonical_urn = f"{parent_urn}:{slugify(cleaned_name, delimiter='_')}"
        loc_id = self.next_smart_id()
        now = IsoTimestamp(utc_now_iso())

        name_obj = NameThing.create(raw=cleaned_name, canonical=cleaned_name)
        for alt in alternate_names or ():
            cleaned_alt = clean_string(alt)
            if cleaned_alt:
                name_obj = name_obj.add_alias(cleaned_alt)

        location = Location.create(
            location_id=loc_id,
            audit=AuditStamp(created_at=now, updated_at=now),
            name=name_obj,
            category=category,
            canonical_urn=canonical_urn,
            parent_id=parent_loc_id,
            notes=notes or [],
            is_primary_local_authority=is_primary_local_authority,
            is_unincorporated=is_unincorporated,
            tombstone=Tombstone[LocationID](),
        )
        self.add(location)
        return location

    def create_hierarchy(
        self,
        country: str,
        state: str | None = None,
        county: str | None = None,
        township: str | None = None,
        local: str | None = None,
    ) -> Location:
        """Create or resolve descending jurisdictional tiers via util builder."""
        return build_jurisdiction_hierarchy(
            collection=self,
            country=country,
            state=state,
            county=county,
            township=township,
            local=local,
        )
