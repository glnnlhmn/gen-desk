"""Path: src/gen_desk/repository/orgs/collection.py

In-memory collections for Organization archival source records.

Operational Role:
    Provides indexed in-memory collection managers for
    OrganizationMembershipRecord and OrganizationRosterRecord with editing,
    graveyard lifecycle, and SQLite/JSON synchronization.
"""

from __future__ import annotations

from collections import defaultdict
from typing import Any

from gen_desk.db.session import DatabaseSessionManager
from gen_desk.model.atom.id import IndividualID, LocationID, OrganizationID, SourceID
from gen_desk.model.source.orgs.membership import OrganizationMembershipRecord
from gen_desk.model.source.orgs.roster import OrganizationRosterRecord
from gen_desk.repository.collection import BaseSourceCollection
from gen_desk.repository.orgs.repository import (
    OrganizationMembershipRepository,
    OrganizationRosterRepository,
)

__version__ = "1.0.1+build.1"

__all__ = [
    "OrganizationMembershipCollection",
    "OrganizationRosterCollection",
]


class OrganizationMembershipCollection(
    BaseSourceCollection[
        OrganizationMembershipRecord,
        OrganizationMembershipRepository,
    ]
):
    """In-memory collection for OrganizationMembershipRecord sources."""

    def __init__(
        self,
        repository: OrganizationMembershipRepository | None = None,
    ) -> None:
        """Initialize OrganizationMembershipCollection with individual and org buckets."""
        self._by_individual: dict[str, set[SourceID]] = defaultdict(set)
        self._by_org: dict[str, set[SourceID]] = defaultdict(set)
        super().__init__(repository=repository)

    def _create_default_repository(
        self,
        session_manager: DatabaseSessionManager | None = None,
    ) -> OrganizationMembershipRepository:
        return OrganizationMembershipRepository(session_manager=session_manager)

    def _deserialize_record(
        self,
        data: dict[str, Any],
    ) -> OrganizationMembershipRecord:
        return OrganizationMembershipRecord.from_dict(data)

    def _index_domain_fields(
        self,
        record: OrganizationMembershipRecord,
    ) -> None:
        self._by_individual[record.individual_id.value].add(record.source_id)
        if record.org_id is not None:
            self._by_org[record.org_id.value].add(record.source_id)

    def _unindex_domain_fields(
        self,
        record: OrganizationMembershipRecord,
    ) -> None:
        self._by_individual[record.individual_id.value].discard(record.source_id)
        if record.org_id is not None:
            self._by_org[record.org_id.value].discard(record.source_id)

    def find_by_individual(
        self,
        individual_id: IndividualID | str,
    ) -> list[OrganizationMembershipRecord]:
        """Return active membership records for an IndividualID."""
        return self._records_for_ids(self._by_individual.get(str(individual_id).strip(), set()))

    def find_by_organization(
        self,
        org_id: OrganizationID | str,
    ) -> list[OrganizationMembershipRecord]:
        """Return active membership records for an OrganizationID."""
        return self._records_for_ids(self._by_org.get(str(org_id).strip(), set()))


class OrganizationRosterCollection(
    BaseSourceCollection[OrganizationRosterRecord, OrganizationRosterRepository]
):
    """In-memory collection for OrganizationRosterRecord sources."""

    def __init__(
        self,
        repository: OrganizationRosterRepository | None = None,
    ) -> None:
        """Initialize OrganizationRosterCollection with org and jurisdiction buckets."""
        self._by_org: dict[str, set[SourceID]] = defaultdict(set)
        self._by_jurisdiction: dict[str, set[SourceID]] = defaultdict(set)
        super().__init__(repository=repository)

    def _create_default_repository(
        self,
        session_manager: DatabaseSessionManager | None = None,
    ) -> OrganizationRosterRepository:
        return OrganizationRosterRepository(session_manager=session_manager)

    def _deserialize_record(
        self,
        data: dict[str, Any],
    ) -> OrganizationRosterRecord:
        return OrganizationRosterRecord.from_dict(data)

    def _index_domain_fields(self, record: OrganizationRosterRecord) -> None:
        if record.org_id is not None:
            self._by_org[record.org_id.value].add(record.source_id)
        if record.jurisdiction_id is not None:
            self._by_jurisdiction[record.jurisdiction_id.value].add(record.source_id)

    def _unindex_domain_fields(self, record: OrganizationRosterRecord) -> None:
        if record.org_id is not None:
            self._by_org[record.org_id.value].discard(record.source_id)
        if record.jurisdiction_id is not None:
            self._by_jurisdiction[record.jurisdiction_id.value].discard(record.source_id)

    def find_by_organization(
        self,
        org_id: OrganizationID | str,
    ) -> list[OrganizationRosterRecord]:
        """Return active roster records for an OrganizationID."""
        return self._records_for_ids(self._by_org.get(str(org_id).strip(), set()))

    def find_by_jurisdiction(
        self,
        jurisdiction_id: LocationID | str,
    ) -> list[OrganizationRosterRecord]:
        """Return active roster records for a jurisdiction LocationID."""
        return self._records_for_ids(self._by_jurisdiction.get(str(jurisdiction_id).strip(), set()))
