"""Path: src/gen_desk/repository/xref/collection.py

In-memory collections for Cross-Reference (gen_desk.model.xref) bridge and index models.

Operational Role:
    Provides the 9 concrete in-memory XRef collection managers (and re-exports
    BaseXRefCollection from gen_desk.repository.xref._base) with secondary lookup
    buckets, dirty tracking, SQLite persistence synchronization, and GDAJsonIO
    file export/import.
"""

from __future__ import annotations

from collections import defaultdict
from typing import Any

from gen_desk.db.session import DatabaseSessionManager
from gen_desk.model.atom.id import (
    AtomID,
    FactID,
    FamilyID,
    IndividualID,
    LocationID,
    MediaID,
    OrganizationID,
    SiteID,
    SourceID,
)
from gen_desk.model.xref import (
    FactParticipantXRef,
    IndividualFamilyXRef,
    IndividualOrganizationXRef,
    IndividualSourceXRef,
    IndividualSurnameXRef,
    LocationXRef,
    MediaXRef,
    SiteXRef,
    SurnameXRef,
)
from gen_desk.repository.xref._base import BaseXRefCollection
from gen_desk.repository.xref.repository import (
    FactParticipantXRefRepository,
    IndividualFamilyXRefRepository,
    IndividualOrganizationXRefRepository,
    IndividualSourceXRefRepository,
    IndividualSurnameXRefRepository,
    LocationXRefRepository,
    MediaXRefRepository,
    SiteXRefRepository,
    SurnameXRefRepository,
)
from gen_desk.util.text import clean_string

__version__ = "1.1.1+build.1"

__all__ = [
    "BaseXRefCollection",
    "FactParticipantXRefCollection",
    "IndividualFamilyXRefCollection",
    "IndividualOrganizationXRefCollection",
    "IndividualSourceXRefCollection",
    "IndividualSurnameXRefCollection",
    "LocationXRefCollection",
    "MediaXRefCollection",
    "SiteXRefCollection",
    "SurnameXRefCollection",
]


class FactParticipantXRefCollection(
    BaseXRefCollection[FactParticipantXRef, FactParticipantXRefRepository]
):
    """In-memory collection for FactParticipantXRef bridge records."""

    def __init__(
        self,
        repository: FactParticipantXRefRepository | None = None,
    ) -> None:
        """Initialize FactParticipantXRefCollection with fact and individual buckets."""
        self._by_fact: dict[str, set[str]] = defaultdict(set)
        self._by_individual: dict[str, set[str]] = defaultdict(set)
        super().__init__(repository=repository)

    def _create_default_repository(
        self,
        session_manager: DatabaseSessionManager | None = None,
    ) -> FactParticipantXRefRepository:
        return FactParticipantXRefRepository(session_manager=session_manager)

    def _deserialize_record(self, data: dict[str, Any]) -> FactParticipantXRef:
        return FactParticipantXRef.from_dict(data)

    def _index_domain_fields(self, record: FactParticipantXRef) -> None:
        self._by_fact[record.fact_id.value].add(record.xref_key)
        self._by_individual[record.individual_id.value].add(record.xref_key)

    def _unindex_domain_fields(self, record: FactParticipantXRef) -> None:
        self._by_fact[record.fact_id.value].discard(record.xref_key)
        self._by_individual[record.individual_id.value].discard(record.xref_key)

    def find_by_fact(
        self,
        fact_id: FactID | str,
    ) -> list[FactParticipantXRef]:
        """Return FactParticipantXRef rows for a FactID."""
        return self._records_for_keys(self._by_fact.get(str(fact_id).strip(), set()))

    def find_by_individual(
        self,
        individual_id: IndividualID | str,
    ) -> list[FactParticipantXRef]:
        """Return FactParticipantXRef rows for an IndividualID."""
        return self._records_for_keys(self._by_individual.get(str(individual_id).strip(), set()))


class IndividualFamilyXRefCollection(
    BaseXRefCollection[IndividualFamilyXRef, IndividualFamilyXRefRepository]
):
    """In-memory collection for IndividualFamilyXRef bridge records."""

    def __init__(
        self,
        repository: IndividualFamilyXRefRepository | None = None,
    ) -> None:
        """Initialize IndividualFamilyXRefCollection with family and individual buckets."""
        self._by_family: dict[str, set[str]] = defaultdict(set)
        self._by_individual: dict[str, set[str]] = defaultdict(set)
        super().__init__(repository=repository)

    def _create_default_repository(
        self,
        session_manager: DatabaseSessionManager | None = None,
    ) -> IndividualFamilyXRefRepository:
        return IndividualFamilyXRefRepository(session_manager=session_manager)

    def _deserialize_record(self, data: dict[str, Any]) -> IndividualFamilyXRef:
        return IndividualFamilyXRef.from_dict(data)

    def _index_domain_fields(self, record: IndividualFamilyXRef) -> None:
        self._by_family[record.family_id.value].add(record.xref_key)
        self._by_individual[record.individual_id.value].add(record.xref_key)

    def _unindex_domain_fields(self, record: IndividualFamilyXRef) -> None:
        self._by_family[record.family_id.value].discard(record.xref_key)
        self._by_individual[record.individual_id.value].discard(record.xref_key)

    def find_by_family(
        self,
        family_id: FamilyID | str,
    ) -> list[IndividualFamilyXRef]:
        """Return IndividualFamilyXRef rows for a FamilyID."""
        return self._records_for_keys(self._by_family.get(str(family_id).strip(), set()))

    def find_by_individual(
        self,
        individual_id: IndividualID | str,
    ) -> list[IndividualFamilyXRef]:
        """Return IndividualFamilyXRef rows for an IndividualID."""
        return self._records_for_keys(self._by_individual.get(str(individual_id).strip(), set()))


class IndividualOrganizationXRefCollection(
    BaseXRefCollection[
        IndividualOrganizationXRef,
        IndividualOrganizationXRefRepository,
    ]
):
    """In-memory collection for IndividualOrganizationXRef bridge records."""

    def __init__(
        self,
        repository: IndividualOrganizationXRefRepository | None = None,
    ) -> None:
        """Initialize IndividualOrganizationXRefCollection with org and individual buckets."""
        self._by_organization: dict[str, set[str]] = defaultdict(set)
        self._by_individual: dict[str, set[str]] = defaultdict(set)
        super().__init__(repository=repository)

    def _create_default_repository(
        self,
        session_manager: DatabaseSessionManager | None = None,
    ) -> IndividualOrganizationXRefRepository:
        return IndividualOrganizationXRefRepository(session_manager=session_manager)

    def _deserialize_record(
        self,
        data: dict[str, Any],
    ) -> IndividualOrganizationXRef:
        return IndividualOrganizationXRef.from_dict(data)

    def _index_domain_fields(self, record: IndividualOrganizationXRef) -> None:
        self._by_organization[record.organization_id.value].add(record.xref_key)
        self._by_individual[record.individual_id.value].add(record.xref_key)

    def _unindex_domain_fields(self, record: IndividualOrganizationXRef) -> None:
        self._by_organization[record.organization_id.value].discard(record.xref_key)
        self._by_individual[record.individual_id.value].discard(record.xref_key)

    def find_by_organization(
        self,
        organization_id: OrganizationID | str,
    ) -> list[IndividualOrganizationXRef]:
        """Return IndividualOrganizationXRef rows for an OrganizationID."""
        return self._records_for_keys(
            self._by_organization.get(str(organization_id).strip(), set())
        )

    def find_by_individual(
        self,
        individual_id: IndividualID | str,
    ) -> list[IndividualOrganizationXRef]:
        """Return IndividualOrganizationXRef rows for an IndividualID."""
        return self._records_for_keys(self._by_individual.get(str(individual_id).strip(), set()))


class IndividualSourceXRefCollection(
    BaseXRefCollection[IndividualSourceXRef, IndividualSourceXRefRepository]
):
    """In-memory collection for IndividualSourceXRef bridge records."""

    def __init__(
        self,
        repository: IndividualSourceXRefRepository | None = None,
    ) -> None:
        """Initialize IndividualSourceXRefCollection with source and individual buckets."""
        self._by_source: dict[str, set[str]] = defaultdict(set)
        self._by_individual: dict[str, set[str]] = defaultdict(set)
        super().__init__(repository=repository)

    def _create_default_repository(
        self,
        session_manager: DatabaseSessionManager | None = None,
    ) -> IndividualSourceXRefRepository:
        return IndividualSourceXRefRepository(session_manager=session_manager)

    def _deserialize_record(self, data: dict[str, Any]) -> IndividualSourceXRef:
        return IndividualSourceXRef.from_dict(data)

    def _index_domain_fields(self, record: IndividualSourceXRef) -> None:
        self._by_source[record.source_id.value].add(record.xref_key)
        self._by_individual[record.individual_id.value].add(record.xref_key)

    def _unindex_domain_fields(self, record: IndividualSourceXRef) -> None:
        self._by_source[record.source_id.value].discard(record.xref_key)
        self._by_individual[record.individual_id.value].discard(record.xref_key)

    def find_by_source(
        self,
        source_id: SourceID | str,
    ) -> list[IndividualSourceXRef]:
        """Return IndividualSourceXRef rows for a SourceID."""
        return self._records_for_keys(self._by_source.get(str(source_id).strip(), set()))

    def find_by_individual(
        self,
        individual_id: IndividualID | str,
    ) -> list[IndividualSourceXRef]:
        """Return IndividualSourceXRef rows for an IndividualID."""
        return self._records_for_keys(self._by_individual.get(str(individual_id).strip(), set()))


class IndividualSurnameXRefCollection(
    BaseXRefCollection[IndividualSurnameXRef, IndividualSurnameXRefRepository]
):
    """In-memory collection for IndividualSurnameXRef bridge records."""

    def __init__(
        self,
        repository: IndividualSurnameXRefRepository | None = None,
    ) -> None:
        """Initialize IndividualSurnameXRefCollection with surname and individual buckets."""
        self._by_surname: dict[str, set[str]] = defaultdict(set)
        self._by_individual: dict[str, set[str]] = defaultdict(set)
        super().__init__(repository=repository)

    def _create_default_repository(
        self,
        session_manager: DatabaseSessionManager | None = None,
    ) -> IndividualSurnameXRefRepository:
        return IndividualSurnameXRefRepository(session_manager=session_manager)

    def _deserialize_record(
        self,
        data: dict[str, Any],
    ) -> IndividualSurnameXRef:
        return IndividualSurnameXRef.from_dict(data)

    def _index_domain_fields(self, record: IndividualSurnameXRef) -> None:
        self._by_surname[record.surname].add(record.xref_key)
        self._by_individual[record.individual_id.value].add(record.xref_key)

    def _unindex_domain_fields(self, record: IndividualSurnameXRef) -> None:
        self._by_surname[record.surname].discard(record.xref_key)
        self._by_individual[record.individual_id.value].discard(record.xref_key)

    def find_by_surname(self, surname: str) -> list[IndividualSurnameXRef]:
        """Return IndividualSurnameXRef rows matching a surname."""
        norm = (clean_string(surname) or "").upper()
        return self._records_for_keys(self._by_surname.get(norm, set()))

    def find_by_individual(
        self,
        individual_id: IndividualID | str,
    ) -> list[IndividualSurnameXRef]:
        """Return IndividualSurnameXRef rows for an IndividualID."""
        return self._records_for_keys(self._by_individual.get(str(individual_id).strip(), set()))


class LocationXRefCollection(BaseXRefCollection[LocationXRef, LocationXRefRepository]):
    """In-memory collection for LocationXRef bridge records."""

    def __init__(self, repository: LocationXRefRepository | None = None) -> None:
        """Initialize LocationXRefCollection with location and target buckets."""
        self._by_location: dict[str, set[str]] = defaultdict(set)
        self._by_target: dict[str, set[str]] = defaultdict(set)
        super().__init__(repository=repository)

    def _create_default_repository(
        self,
        session_manager: DatabaseSessionManager | None = None,
    ) -> LocationXRefRepository:
        return LocationXRefRepository(session_manager=session_manager)

    def _deserialize_record(self, data: dict[str, Any]) -> LocationXRef:
        return LocationXRef.from_dict(data)

    def _index_domain_fields(self, record: LocationXRef) -> None:
        self._by_location[record.location_id.value].add(record.xref_key)
        self._by_target[record.target_id.value].add(record.xref_key)

    def _unindex_domain_fields(self, record: LocationXRef) -> None:
        self._by_location[record.location_id.value].discard(record.xref_key)
        self._by_target[record.target_id.value].discard(record.xref_key)

    def find_by_location(
        self,
        location_id: LocationID | str,
    ) -> list[LocationXRef]:
        """Return LocationXRef rows for a LocationID."""
        return self._records_for_keys(self._by_location.get(str(location_id).strip(), set()))

    def find_by_target(
        self,
        target_id: AtomID | SourceID | str,
    ) -> list[LocationXRef]:
        """Return LocationXRef rows for a target entity/source ID."""
        return self._records_for_keys(self._by_target.get(str(target_id).strip(), set()))


class MediaXRefCollection(BaseXRefCollection[MediaXRef, MediaXRefRepository]):
    """In-memory collection for MediaXRef bridge records."""

    def __init__(self, repository: MediaXRefRepository | None = None) -> None:
        """Initialize MediaXRefCollection with media and target buckets."""
        self._by_media: dict[str, set[str]] = defaultdict(set)
        self._by_target: dict[str, set[str]] = defaultdict(set)
        super().__init__(repository=repository)

    def _create_default_repository(
        self,
        session_manager: DatabaseSessionManager | None = None,
    ) -> MediaXRefRepository:
        return MediaXRefRepository(session_manager=session_manager)

    def _deserialize_record(self, data: dict[str, Any]) -> MediaXRef:
        return MediaXRef.from_dict(data)

    def _index_domain_fields(self, record: MediaXRef) -> None:
        self._by_media[record.media_id.value].add(record.xref_key)
        self._by_target[record.target_id.value].add(record.xref_key)

    def _unindex_domain_fields(self, record: MediaXRef) -> None:
        self._by_media[record.media_id.value].discard(record.xref_key)
        self._by_target[record.target_id.value].discard(record.xref_key)

    def find_by_media(self, media_id: MediaID | str) -> list[MediaXRef]:
        """Return MediaXRef rows for a MediaID."""
        return self._records_for_keys(self._by_media.get(str(media_id).strip(), set()))

    def find_by_target(
        self,
        target_id: AtomID | SourceID | str,
    ) -> list[MediaXRef]:
        """Return MediaXRef rows for a target entity/source ID."""
        return self._records_for_keys(self._by_target.get(str(target_id).strip(), set()))


class SiteXRefCollection(BaseXRefCollection[SiteXRef, SiteXRefRepository]):
    """In-memory collection for SiteXRef bridge records."""

    def __init__(self, repository: SiteXRefRepository | None = None) -> None:
        """Initialize SiteXRefCollection with site, location, and target buckets."""
        self._by_site: dict[str, set[str]] = defaultdict(set)
        self._by_location: dict[str, set[str]] = defaultdict(set)
        self._by_target: dict[str, set[str]] = defaultdict(set)
        super().__init__(repository=repository)

    def _create_default_repository(
        self,
        session_manager: DatabaseSessionManager | None = None,
    ) -> SiteXRefRepository:
        return SiteXRefRepository(session_manager=session_manager)

    def _deserialize_record(self, data: dict[str, Any]) -> SiteXRef:
        return SiteXRef.from_dict(data)

    def _index_domain_fields(self, record: SiteXRef) -> None:
        self._by_site[record.site_id.value].add(record.xref_key)
        self._by_location[record.location_id.value].add(record.xref_key)
        self._by_target[record.target_id.value].add(record.xref_key)

    def _unindex_domain_fields(self, record: SiteXRef) -> None:
        self._by_site[record.site_id.value].discard(record.xref_key)
        self._by_location[record.location_id.value].discard(record.xref_key)
        self._by_target[record.target_id.value].discard(record.xref_key)

    def find_by_site(self, site_id: SiteID | str) -> list[SiteXRef]:
        """Return SiteXRef rows for a SiteID."""
        return self._records_for_keys(self._by_site.get(str(site_id).strip(), set()))

    def find_by_location(
        self,
        location_id: LocationID | str,
    ) -> list[SiteXRef]:
        """Return SiteXRef rows for a LocationID."""
        return self._records_for_keys(self._by_location.get(str(location_id).strip(), set()))

    def find_by_target(
        self,
        target_id: AtomID | SourceID | str,
    ) -> list[SiteXRef]:
        """Return SiteXRef rows for a target entity/source ID."""
        return self._records_for_keys(self._by_target.get(str(target_id).strip(), set()))


class SurnameXRefCollection(BaseXRefCollection[SurnameXRef, SurnameXRefRepository]):
    """In-memory collection for SurnameXRef onomastic equivalence records."""

    def __init__(self, repository: SurnameXRefRepository | None = None) -> None:
        """Initialize SurnameXRefCollection with canonical and variant buckets."""
        self._by_canonical: dict[str, set[str]] = defaultdict(set)
        self._by_variant: dict[str, set[str]] = defaultdict(set)
        super().__init__(repository=repository)

    def _create_default_repository(
        self,
        session_manager: DatabaseSessionManager | None = None,
    ) -> SurnameXRefRepository:
        return SurnameXRefRepository(session_manager=session_manager)

    def _deserialize_record(self, data: dict[str, Any]) -> SurnameXRef:
        return SurnameXRef.from_dict(data)

    def _index_domain_fields(self, record: SurnameXRef) -> None:
        self._by_canonical[record.canonical_surname].add(record.xref_key)
        self._by_variant[record.variant_surname].add(record.xref_key)

    def _unindex_domain_fields(self, record: SurnameXRef) -> None:
        self._by_canonical[record.canonical_surname].discard(record.xref_key)
        self._by_variant[record.variant_surname].discard(record.xref_key)

    def find_by_canonical_surname(
        self,
        canonical_surname: str,
    ) -> list[SurnameXRef]:
        """Return SurnameXRef rows for a canonical surname."""
        norm = (clean_string(canonical_surname) or "").upper()
        return self._records_for_keys(self._by_canonical.get(norm, set()))

    def find_by_variant_surname(
        self,
        variant_surname: str,
    ) -> list[SurnameXRef]:
        """Return SurnameXRef rows for a variant surname."""
        norm = (clean_string(variant_surname) or "").upper()
        return self._records_for_keys(self._by_variant.get(norm, set()))
