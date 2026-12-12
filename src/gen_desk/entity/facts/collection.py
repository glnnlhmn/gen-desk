"""Path: src/gen_desk/entity/facts/collection.py

Authoritative in-memory collection and relational lookup manager for evidentiary facts.

Operational Role:
    Acts as the primary domain API facade for creating, querying, tombstoning,
    undeleting, and indexing Fact entities across primary subjects (Individuals
    and Families), event classifications, geographic locations, physical sites,
    and secondary participants. Inherits shared registry, URN lookup, graveyard
    isolation, supersession resolution, and atomic evolve() from BaseEntityCollection.
"""

from __future__ import annotations

from collections import defaultdict
from pathlib import Path
from typing import TYPE_CHECKING, Any

from gen_desk.core.dates import utc_now_iso
from gen_desk.core.enums.coercion import coerce_enum
from gen_desk.core.enums.core import FactType, SmartIDPrefix
from gen_desk.core.errors import ModelFormatError
from gen_desk.entity._base import (
    BaseEntityCollection,
    active_entities_for_ids,
    sync_multi_bucket,
    sync_single_bucket,
)
from gen_desk.entity.facts.errors import FactNotFoundError, FactValidationError
from gen_desk.entity.facts.util import (
    _resolve_subject_id,
    export_file,
    import_file,
    load_from_db,
    save_to_db,
    tombstone_fact,
    undelete_fact,
)
from gen_desk.model.atom.date import IsoTimestamp
from gen_desk.model.atom.id import FactID, FamilyID, IndividualID, LocationID, SiteID
from gen_desk.model.base.audit import AuditStamp
from gen_desk.model.base.date import EventDate, TimePeriod
from gen_desk.model.base.note import Note
from gen_desk.model.base.source import SourceReference
from gen_desk.model.base.tombstone import Tombstone
from gen_desk.model.entity.fact import Fact, FactParticipant
from gen_desk.util.text import clean_string, slugify

if TYPE_CHECKING:
    from gen_desk.entity.families.collection import Families
    from gen_desk.entity.individuals.collection import Individuals
    from gen_desk.entity.locations.collection import Locations
    from gen_desk.entity.sites.collection import Sites

__version__ = "1.0.1+build.1"

__all__ = [
    "Facts",
]


# ==============================================================================
# 1. FOREIGN KEY & PLACE VALIDATION HELPERS
# ==============================================================================


def _validate_fact_subject_fk(
    res_subj: IndividualID | FamilyID,
    individuals_collection: Individuals | None,
    families_collection: Families | None,
) -> None:
    """Validate primary_subject_id against active Individuals or Families collections."""
    if isinstance(res_subj, IndividualID) and individuals_collection is not None:
        if res_subj not in individuals_collection:
            raise FactValidationError(
                f"Primary subject individual '{res_subj}' does not exist or is tombstoned."
            )
    elif isinstance(res_subj, FamilyID) and families_collection is not None:
        if res_subj not in families_collection:
            raise FactValidationError(
                f"Primary subject family '{res_subj}' does not exist or is tombstoned."
            )


def _resolve_and_validate_fact_places(
    location_id: LocationID | str | None,
    site_id: SiteID | str | None,
    locations_collection: Locations | None,
    sites_collection: Sites | None,
) -> tuple[LocationID | None, SiteID | None]:
    """Coerce and validate optional LocationID and SiteID references for Fact.create."""
    res_loc_id: LocationID | None = None
    if location_id is not None:
        res_loc_id = location_id if isinstance(location_id, LocationID) else LocationID(location_id)
        if locations_collection is not None and res_loc_id not in locations_collection:
            raise FactValidationError(
                f"Governing location '{res_loc_id}' does not exist or is tombstoned."
            )

    res_site_id: SiteID | None = None
    if site_id is not None:
        res_site_id = site_id if isinstance(site_id, SiteID) else SiteID(site_id)
        if sites_collection is not None and res_site_id not in sites_collection:
            raise FactValidationError(
                f"Venue site '{res_site_id}' does not exist or is tombstoned."
            )

    return res_loc_id, res_site_id


def _validate_fact_participant_fks(
    fact: Fact,
    individuals_collection: Individuals | None,
) -> None:
    """Verify all secondary participant IDs exist in individuals_collection when provided."""
    if individuals_collection is None:
        return
    for pid in fact.participant_ids:
        if pid not in individuals_collection:
            raise FactValidationError(
                f"Participant individual '{pid}' does not exist or is tombstoned."
            )


# ==============================================================================
# 2. FACTS COLLECTION MANAGER
# ==============================================================================


class Facts(BaseEntityCollection[Fact, FactID]):
    """Authoritative in-memory collection and relational lookup index for fact entities."""

    _ID_CLS = FactID
    _ID_PREFIX = SmartIDPrefix.FID
    _NOT_FOUND_ERROR = FactNotFoundError
    _ENTITY_LABEL = "Fact"

    def __init__(self, facts: list[Fact] | None = None) -> None:
        """Initialize fact registry and secondary URN, subject, type, place, and participant indexes."""
        super().__init__()
        self._subject_index: dict[IndividualID | FamilyID, set[FactID]] = defaultdict(set)
        self._type_index: dict[FactType, set[FactID]] = defaultdict(set)
        self._location_index: dict[LocationID, set[FactID]] = defaultdict(set)
        self._site_index: dict[SiteID, set[FactID]] = defaultdict(set)
        self._participant_index: dict[IndividualID, set[FactID]] = defaultdict(set)

        if facts:
            for fact in facts:
                self.add(fact)

    @classmethod
    def from_database(cls) -> Facts:
        """Factory method initializing a collection and loading fact records from SQLite."""
        instance = cls()
        load_from_db(instance)
        return instance

    def add(self, fact: Fact) -> None:
        """Add a fact entity to registry and update all secondary lookup indexes."""
        if not isinstance(fact, Fact):
            raise TypeError(f"Expected Fact instance, got {type(fact).__name__}")

        self._registry[fact.id] = fact
        self._urn_index[fact.canonical_urn] = fact.id
        self._subject_index[fact.primary_subject_id].add(fact.id)
        self._type_index[fact.fact_type].add(fact.id)

        if fact.location_id is not None:
            self._location_index[fact.location_id].add(fact.id)
        if fact.site_id is not None:
            self._site_index[fact.site_id].add(fact.id)
        for participant in fact.participants:
            self._participant_index[participant.individual_id].add(fact.id)

        self._is_dirty = True

    def update(self, fact: Fact) -> None:
        """Replace an existing fact in the collection, re-indexing URNs, subjects, FKs, and participants."""
        if not isinstance(fact, Fact):
            raise TypeError(f"Expected Fact instance, got {type(fact).__name__}")

        target_id = fact.id
        if target_id not in self._registry:
            raise FactNotFoundError(f"Cannot update fact '{target_id}'; not found in registry.")

        old_fact = self._registry[target_id]
        if old_fact.canonical_urn != fact.canonical_urn:
            self._urn_index.pop(old_fact.canonical_urn, None)

        sync_single_bucket(
            self._subject_index, old_fact.primary_subject_id, fact.primary_subject_id, target_id
        )
        sync_single_bucket(self._type_index, old_fact.fact_type, fact.fact_type, target_id)
        sync_single_bucket(self._location_index, old_fact.location_id, fact.location_id, target_id)
        sync_single_bucket(self._site_index, old_fact.site_id, fact.site_id, target_id)
        sync_multi_bucket(
            self._participant_index, old_fact.participant_ids, fact.participant_ids, target_id
        )
        self.add(fact)

    def soft_delete(
        self,
        item: FactID | str,
        reason: str | None = None,
        superseded_by: FactID | str | None = None,
    ) -> Fact:
        """Soft-delete a fact entity and mark the collection dirty."""
        retired = tombstone_fact(
            collection=self,
            fact_id=item,
            reason=reason or "Fact retired",
            superseded_by=superseded_by,
        )
        self._is_dirty = True
        return retired

    def undelete(
        self,
        item: FactID | str,
        locations_collection: Locations | None = None,
        sites_collection: Sites | None = None,
        individuals_collection: Individuals | None = None,
        families_collection: Families | None = None,
    ) -> Fact:
        """Restore a tombstoned fact back to active status and mark dirty."""
        restored = undelete_fact(
            collection=self,
            fact_id=item,
            locations_collection=locations_collection,
            sites_collection=sites_collection,
            individuals_collection=individuals_collection,
            families_collection=families_collection,
        )
        self._is_dirty = True
        return restored

    def find_by_subject(self, subject_id: IndividualID | FamilyID | str) -> list[Fact]:
        """Query all active facts for a primary subject, sorted chronologically by sort_key."""
        subj = _resolve_subject_id(subject_id)
        results = active_entities_for_ids(self._registry, self._subject_index.get(subj, set()))
        results.sort(key=lambda f: f.sort_key)
        return results

    def find_by_type(self, fact_type: FactType | str) -> list[Fact]:
        """Query all active facts matching a specific event classification."""
        ft = coerce_enum(FactType, fact_type, field_name="fact_type")
        return active_entities_for_ids(self._registry, self._type_index.get(ft, set()))

    def find_by_location(self, location_id: LocationID | str) -> list[Fact]:
        """Query all active facts anchored to a macro-jurisdictional LocationID."""
        loc_id = location_id if isinstance(location_id, LocationID) else LocationID(location_id)
        return active_entities_for_ids(self._registry, self._location_index.get(loc_id, set()))

    def find_by_site(self, site_id: SiteID | str) -> list[Fact]:
        """Query all active facts anchored to a micro-physical SiteID."""
        s_id = site_id if isinstance(site_id, SiteID) else SiteID(site_id)
        return active_entities_for_ids(self._registry, self._site_index.get(s_id, set()))

    def find_by_participant(self, individual_id: IndividualID | str) -> list[Fact]:
        """Query all active facts in which an individual participated in a secondary role."""
        ind_id = (
            individual_id
            if isinstance(individual_id, IndividualID)
            else IndividualID(individual_id)
        )
        return active_entities_for_ids(self._registry, self._participant_index.get(ind_id, set()))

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
        self._subject_index.clear()
        self._type_index.clear()
        self._location_index.clear()
        self._site_index.clear()
        self._participant_index.clear()
        loaded = load_from_db(self)
        self.mark_clean()
        return loaded

    def import_file(self, path: Path | str) -> int:
        """Import fact entities from a formatted JSON file via util helper."""
        return import_file(self, path)

    def export_file(self, path: Path | str, include_graveyard: bool = True) -> int:
        """Export fact entities to a JSON file via util helper."""
        return export_file(self, path, include_graveyard=include_graveyard)

    def create(
        self,
        fact_type: FactType | str,
        title: str,
        primary_subject_id: IndividualID | FamilyID | str,
        canonical_urn: str | None = None,
        date: EventDate | TimePeriod | str | dict[str, Any] | None = None,
        location_id: LocationID | str | None = None,
        site_id: SiteID | str | None = None,
        value: str | None = None,
        description: str | None = None,
        narrative: str | None = None,
        participants: list[FactParticipant | dict[str, Any]] | None = None,
        citations: list[SourceReference | dict[str, Any]] | None = None,
        notes: list[Note] | None = None,
        locations_collection: Locations | None = None,
        sites_collection: Sites | None = None,
        individuals_collection: Individuals | None = None,
        families_collection: Families | None = None,
    ) -> Fact:
        """Create, register, and index a new Fact entity using sequential smart ID minting."""
        cleaned_title = clean_string(title)
        if not cleaned_title:
            raise ModelFormatError("Fact title cannot be blank or whitespace.")

        res_type = coerce_enum(FactType, fact_type, field_name="fact_type")
        res_subj = _resolve_subject_id(primary_subject_id)
        _validate_fact_subject_fk(res_subj, individuals_collection, families_collection)
        res_loc_id, res_site_id = _resolve_and_validate_fact_places(
            location_id, site_id, locations_collection, sites_collection
        )

        fact_id = self.next_smart_id()
        if canonical_urn:
            urn = canonical_urn.strip()
        else:
            subj_slug = str(res_subj).lower().replace("-", "_")
            type_slug = slugify(res_type.value, delimiter="_")
            urn = f"urn:gda:fact:{subj_slug}:{type_slug}_f{fact_id.suffix.lower()}"

        now = IsoTimestamp(utc_now_iso())
        fact = Fact.create(
            fact_id=fact_id,
            canonical_urn=urn,
            fact_type=res_type,
            title=cleaned_title,
            primary_subject_id=res_subj,
            date=date,
            location_id=res_loc_id,
            site_id=res_site_id,
            value=value,
            description=description,
            narrative=narrative,
            participants=participants,
            citations=citations,
            audit=AuditStamp(created_at=now, updated_at=now),
            notes=notes or [],
            tombstone=Tombstone[FactID](),
        )
        _validate_fact_participant_fks(fact, individuals_collection)
        self.add(fact)
        return fact
