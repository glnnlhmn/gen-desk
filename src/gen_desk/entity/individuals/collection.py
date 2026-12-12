"""Path: src/gen_desk/entity/individuals/collection.py

Authoritative in-memory collection and relational lookup manager for individuals.

Operational Role:
    Acts as the primary domain API facade for creating, querying, tombstoning,
    undeleting, and indexing Individual persona entities across onomastic
    surnames (birth and married), multi-entity aliases, vital origin/conclusion
    places (Locations and Sites), and canonical URNs. Inherits shared registry,
    URN lookup, graveyard isolation, supersession resolution, and atomic evolve()
    from BaseEntityCollection.
"""

from __future__ import annotations

from collections import defaultdict
from pathlib import Path
from typing import TYPE_CHECKING, Any

from gen_desk.core.dates import utc_now_iso
from gen_desk.core.enums.core import Sex, SmartIDPrefix
from gen_desk.core.errors import ModelFormatError
from gen_desk.entity._base import (
    BaseEntityCollection,
    active_entities_for_ids,
    sync_multi_bucket,
)
from gen_desk.entity.individuals.errors import (
    IndividualNotFoundError,
    IndividualValidationError,
)
from gen_desk.entity.individuals.util import (
    export_file,
    import_file,
    load_from_db,
    save_to_db,
    tombstone_individual,
    undelete_individual,
)
from gen_desk.model.atom.date import IsoTimestamp
from gen_desk.model.atom.gender import GenderAtom
from gen_desk.model.atom.id import IndividualID, LocationID, SiteID
from gen_desk.model.base.audit import AuditStamp
from gen_desk.model.base.date import EventDate
from gen_desk.model.base.name import NamePerson
from gen_desk.model.base.note import Note
from gen_desk.model.base.tombstone import Tombstone
from gen_desk.model.entity.individual import Individual
from gen_desk.util.text import clean_string, slugify

if TYPE_CHECKING:
    from gen_desk.entity.locations.collection import Locations
    from gen_desk.entity.sites.collection import Sites

__version__ = "1.0.1+build.1"

__all__ = [
    "Individuals",
]


# ==============================================================================
# 1. INDEX KEY & FOREIGN KEY HELPERS
# ==============================================================================


def _extract_surname_keys(ind: Individual) -> set[str]:
    """Extract lowercase primary and married surname index keys for an Individual."""
    keys: set[str] = set()
    if ind.surname:
        keys.add(ind.surname.lower())
    for m_name in ind.married_names:
        keys.add(m_name.lower())
    return keys


def _extract_location_keys(ind: Individual) -> set[LocationID]:
    """Extract LocationIDs referenced by birth_place_id or death_place_id."""
    keys: set[LocationID] = set()
    if isinstance(ind.birth_place_id, LocationID):
        keys.add(ind.birth_place_id)
    if isinstance(ind.death_place_id, LocationID):
        keys.add(ind.death_place_id)
    return keys


def _extract_site_keys(ind: Individual) -> set[SiteID]:
    """Extract SiteIDs referenced by birth_place_id or death_place_id."""
    keys: set[SiteID] = set()
    if isinstance(ind.birth_place_id, SiteID):
        keys.add(ind.birth_place_id)
    if isinstance(ind.death_place_id, SiteID):
        keys.add(ind.death_place_id)
    return keys


def _coerce_place_id(raw: LocationID | SiteID | str | None) -> LocationID | SiteID | None:
    """Resolve an optional LocationID, SiteID, or prefixed string token."""
    if raw is None or isinstance(raw, (LocationID, SiteID)):
        return raw
    token = str(raw).strip()
    if token.startswith("SID-"):
        return SiteID(token)
    return LocationID(token)


def _validate_place_in_collections(
    place_id: LocationID | SiteID | None,
    label: str,
    locations_collection: Locations | None,
    sites_collection: Sites | None,
) -> None:
    """Validate an optional LocationID or SiteID against provided collections."""
    if isinstance(place_id, LocationID) and locations_collection is not None:
        if place_id not in locations_collection:
            raise IndividualValidationError(
                f"{label} location '{place_id}' does not exist or is tombstoned."
            )
    elif isinstance(place_id, SiteID) and sites_collection is not None:
        if place_id not in sites_collection:
            raise IndividualValidationError(
                f"{label} site '{place_id}' does not exist or is tombstoned."
            )


def _build_person_name(
    name: NamePerson | str,
    alternate_names: list[str] | None,
    married_names: list[str] | None,
) -> NamePerson:
    """Resolve a NamePerson or raw name string and attach optional aliases and married names."""
    if isinstance(name, NamePerson):
        name_obj = name
    else:
        cleaned_name = clean_string(str(name))
        if not cleaned_name:
            raise ModelFormatError("Individual name cannot be blank or whitespace.")
        tokens = cleaned_name.split()
        if len(tokens) >= 2:
            name_obj = NamePerson.create(
                raw=cleaned_name,
                given=" ".join(tokens[:-1]),
                surname=tokens[-1],
            )
        else:
            name_obj = NamePerson.create(raw=cleaned_name, given=tokens[0])

    for alt in alternate_names or ():
        cleaned = clean_string(alt)
        if cleaned:
            name_obj = name_obj.add_alias(cleaned)

    for m_name in married_names or ():
        cleaned = clean_string(m_name)
        if cleaned:
            name_obj = name_obj.add_married(cleaned)

    return name_obj


# ==============================================================================
# 2. INDIVIDUALS COLLECTION MANAGER
# ==============================================================================


class Individuals(BaseEntityCollection[Individual, IndividualID]):
    """Authoritative in-memory collection and relational lookup index for individual entities."""

    _ID_CLS = IndividualID
    _ID_PREFIX = SmartIDPrefix.IND
    _NOT_FOUND_ERROR = IndividualNotFoundError
    _ENTITY_LABEL = "Individual"

    def __init__(self, individuals: list[Individual] | None = None) -> None:
        """Initialize individual registry and secondary URN, alias, surname, location, and site indexes."""
        super().__init__()
        self._alias_index: dict[str, set[IndividualID]] = defaultdict(set)
        self._surname_index: dict[str, set[IndividualID]] = defaultdict(set)
        self._location_index: dict[LocationID, set[IndividualID]] = defaultdict(set)
        self._site_index: dict[SiteID, set[IndividualID]] = defaultdict(set)

        if individuals:
            for ind in individuals:
                self.add(ind)

    @classmethod
    def from_database(cls) -> Individuals:
        """Factory method initializing a collection and loading individual records from SQLite."""
        instance = cls()
        load_from_db(instance)
        return instance

    def add(self, individual: Individual) -> None:
        """Add an individual entity to registry and update all secondary lookup indexes."""
        if not isinstance(individual, Individual):
            raise TypeError(f"Expected Individual instance, got {type(individual).__name__}")

        self._registry[individual.id] = individual
        self._urn_index[individual.canonical_urn] = individual.id

        for s_key in _extract_surname_keys(individual):
            self._surname_index[s_key].add(individual.id)
        for loc_id in _extract_location_keys(individual):
            self._location_index[loc_id].add(individual.id)
        for site_id in _extract_site_keys(individual):
            self._site_index[site_id].add(individual.id)
        for alias in individual.aliases:
            self._alias_index[alias.lower()].add(individual.id)

        self._is_dirty = True

    def update(self, individual: Individual) -> None:
        """Replace an existing individual in the collection, re-indexing URNs, names, and places."""
        if not isinstance(individual, Individual):
            raise TypeError(f"Expected Individual instance, got {type(individual).__name__}")

        target_id = individual.id
        if target_id not in self._registry:
            raise IndividualNotFoundError(
                f"Cannot update individual '{target_id}'; not found in registry."
            )

        old_ind = self._registry[target_id]
        if old_ind.canonical_urn != individual.canonical_urn:
            self._urn_index.pop(old_ind.canonical_urn, None)

        sync_multi_bucket(
            self._alias_index,
            (a.lower() for a in old_ind.aliases),
            (a.lower() for a in individual.aliases),
            target_id,
        )
        sync_multi_bucket(
            self._surname_index,
            _extract_surname_keys(old_ind),
            _extract_surname_keys(individual),
            target_id,
        )
        sync_multi_bucket(
            self._location_index,
            _extract_location_keys(old_ind),
            _extract_location_keys(individual),
            target_id,
        )
        sync_multi_bucket(
            self._site_index,
            _extract_site_keys(old_ind),
            _extract_site_keys(individual),
            target_id,
        )
        self.add(individual)

    def soft_delete(
        self,
        item: IndividualID | str,
        reason: str | None = None,
        superseded_by: IndividualID | str | None = None,
    ) -> Individual:
        """Soft-delete an individual entity and mark the collection dirty."""
        retired = tombstone_individual(
            collection=self,
            individual_id=item,
            reason=reason or "Individual retired",
            superseded_by=superseded_by,
        )
        self._is_dirty = True
        return retired

    def undelete(
        self,
        item: IndividualID | str,
        locations_collection: Locations | None = None,
        sites_collection: Sites | None = None,
    ) -> Individual:
        """Restore a tombstoned individual back to active status and mark dirty."""
        restored = undelete_individual(
            collection=self,
            individual_id=item,
            locations_collection=locations_collection,
            sites_collection=sites_collection,
        )
        self._is_dirty = True
        return restored

    def find_by_alias(self, alias: str) -> list[Individual]:
        """Query all active individuals matching a normalized alias, sorted by sort_key."""
        cleaned = clean_string(alias)
        if not cleaned:
            return []
        results = active_entities_for_ids(
            self._registry, self._alias_index.get(cleaned.lower(), set())
        )
        results.sort(key=lambda ind: ind.sort_key)
        return results

    def find_by_surname(self, surname: str) -> list[Individual]:
        """Query all active individuals matching a birth or married surname, sorted by sort_key."""
        cleaned = clean_string(surname)
        if not cleaned:
            return []
        results = active_entities_for_ids(
            self._registry, self._surname_index.get(cleaned.lower(), set())
        )
        results.sort(key=lambda ind: ind.sort_key)
        return results

    def find_by_location(self, location_id: LocationID | str) -> list[Individual]:
        """Query all active individuals with birth or death anchored to a LocationID."""
        loc_id = location_id if isinstance(location_id, LocationID) else LocationID(location_id)
        return active_entities_for_ids(self._registry, self._location_index.get(loc_id, set()))

    def find_by_site(self, site_id: SiteID | str) -> list[Individual]:
        """Query all active individuals with birth or death anchored to a SiteID."""
        s_id = site_id if isinstance(site_id, SiteID) else SiteID(site_id)
        return active_entities_for_ids(self._registry, self._site_index.get(s_id, set()))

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
        self._surname_index.clear()
        self._location_index.clear()
        self._site_index.clear()
        loaded = load_from_db(self)
        self.mark_clean()
        return loaded

    def import_file(self, path: Path | str) -> int:
        """Import individual entities from a formatted JSON file via util helper."""
        return import_file(self, path)

    def export_file(self, path: Path | str, include_graveyard: bool = True) -> int:
        """Export individual entities to a JSON file via util helper."""
        return export_file(self, path, include_graveyard=include_graveyard)

    def create(
        self,
        name: NamePerson | str,
        canonical_urn: str | None = None,
        gender: GenderAtom | Sex | str | None = None,
        birth_date: EventDate | str | dict[str, Any] | None = None,
        death_date: EventDate | str | dict[str, Any] | None = None,
        birth_place_id: LocationID | SiteID | str | None = None,
        death_place_id: LocationID | SiteID | str | None = None,
        is_deceased: bool = True,
        alternate_names: list[str] | None = None,
        married_names: list[str] | None = None,
        notes: list[Note] | None = None,
        locations_collection: Locations | None = None,
        sites_collection: Sites | None = None,
    ) -> Individual:
        """Create, register, and index a new Individual entity using sequential smart ID minting."""
        name_obj = _build_person_name(name, alternate_names, married_names)
        res_birth_place = _coerce_place_id(birth_place_id)
        res_death_place = _coerce_place_id(death_place_id)

        _validate_place_in_collections(
            res_birth_place, "Birth place", locations_collection, sites_collection
        )
        _validate_place_in_collections(
            res_death_place, "Death place", locations_collection, sites_collection
        )

        ind_id = self.next_smart_id()
        if canonical_urn:
            urn = canonical_urn.strip()
        else:
            name_slug = slugify(name_obj.canonical, delimiter="_")
            urn = f"urn:gda:ind:{name_slug}_i{ind_id.suffix.lower()}"

        now = IsoTimestamp(utc_now_iso())
        ind = Individual.create(
            individual_id=ind_id,
            name=name_obj,
            canonical_urn=urn,
            gender=gender,
            birth_date=birth_date,
            death_date=death_date,
            birth_place_id=res_birth_place,
            death_place_id=res_death_place,
            is_deceased=is_deceased,
            audit=AuditStamp(created_at=now, updated_at=now),
            notes=notes or [],
            tombstone=Tombstone[IndividualID](),
        )
        self.add(ind)
        return ind
