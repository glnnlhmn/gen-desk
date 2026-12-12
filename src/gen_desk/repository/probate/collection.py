"""Path: src/gen_desk/repository/probate/collection.py

In-memory collections for Probate archival source records.

Operational Role:
    Provides indexed in-memory collection managers for ProbateRecord and
    EstateInventoryRecord with editing, graveyard lifecycle, and SQLite/JSON
    persistence synchronization.
"""

from __future__ import annotations

from collections import defaultdict
from typing import Any

from gen_desk.db.session import DatabaseSessionManager
from gen_desk.model.atom.id import IndividualID, LocationID, SourceID
from gen_desk.model.source.probate.inventory import EstateInventoryRecord
from gen_desk.model.source.probate.will import ProbateRecord
from gen_desk.repository.collection import BaseSourceCollection
from gen_desk.repository.probate.repository import (
    EstateInventoryRepository,
    ProbateRepository,
)

__version__ = "1.0.1+build.1"

__all__ = [
    "EstateInventoryCollection",
    "ProbateCollection",
]


class ProbateCollection(BaseSourceCollection[ProbateRecord, ProbateRepository]):
    """In-memory collection for ProbateRecord (wills, codicils, and letters)."""

    def __init__(self, repository: ProbateRepository | None = None) -> None:
        """Initialize ProbateCollection with decedent and court_location buckets."""
        self._by_decedent: dict[str, set[SourceID]] = defaultdict(set)
        self._by_court_location: dict[str, set[SourceID]] = defaultdict(set)
        super().__init__(repository=repository)

    def _create_default_repository(
        self,
        session_manager: DatabaseSessionManager | None = None,
    ) -> ProbateRepository:
        return ProbateRepository(session_manager=session_manager)

    def _deserialize_record(self, data: dict[str, Any]) -> ProbateRecord:
        return ProbateRecord.from_dict(data)

    def _index_domain_fields(self, record: ProbateRecord) -> None:
        if record.decedent_id is not None:
            self._by_decedent[record.decedent_id.value].add(record.source_id)
        if record.court_location_id is not None:
            self._by_court_location[record.court_location_id.value].add(record.source_id)

    def _unindex_domain_fields(self, record: ProbateRecord) -> None:
        if record.decedent_id is not None:
            self._by_decedent[record.decedent_id.value].discard(record.source_id)
        if record.court_location_id is not None:
            self._by_court_location[record.court_location_id.value].discard(record.source_id)

    def find_by_decedent(
        self,
        decedent_id: IndividualID | str,
    ) -> list[ProbateRecord]:
        """Return active probate records for a decedent IndividualID."""
        return self._records_for_ids(self._by_decedent.get(str(decedent_id).strip(), set()))

    def find_by_court_location(
        self,
        court_location_id: LocationID | str,
    ) -> list[ProbateRecord]:
        """Return active probate records for a court jurisdiction LocationID."""
        return self._records_for_ids(
            self._by_court_location.get(str(court_location_id).strip(), set())
        )


class EstateInventoryCollection(
    BaseSourceCollection[EstateInventoryRecord, EstateInventoryRepository]
):
    """In-memory collection for EstateInventoryRecord sources."""

    def __init__(
        self,
        repository: EstateInventoryRepository | None = None,
    ) -> None:
        """Initialize EstateInventoryCollection with decedent and parent buckets."""
        self._by_decedent: dict[str, set[SourceID]] = defaultdict(set)
        self._by_parent_probate: dict[str, set[SourceID]] = defaultdict(set)
        super().__init__(repository=repository)

    def _create_default_repository(
        self,
        session_manager: DatabaseSessionManager | None = None,
    ) -> EstateInventoryRepository:
        return EstateInventoryRepository(session_manager=session_manager)

    def _deserialize_record(self, data: dict[str, Any]) -> EstateInventoryRecord:
        return EstateInventoryRecord.from_dict(data)

    def _index_domain_fields(self, record: EstateInventoryRecord) -> None:
        if record.decedent_id is not None:
            self._by_decedent[record.decedent_id.value].add(record.source_id)
        if record.parent_probate_source_id is not None:
            self._by_parent_probate[record.parent_probate_source_id.value].add(record.source_id)

    def _unindex_domain_fields(self, record: EstateInventoryRecord) -> None:
        if record.decedent_id is not None:
            self._by_decedent[record.decedent_id.value].discard(record.source_id)
        if record.parent_probate_source_id is not None:
            self._by_parent_probate[record.parent_probate_source_id.value].discard(record.source_id)

    def find_by_decedent(
        self,
        decedent_id: IndividualID | str,
    ) -> list[EstateInventoryRecord]:
        """Return active estate inventory records for a decedent IndividualID."""
        return self._records_for_ids(self._by_decedent.get(str(decedent_id).strip(), set()))

    def find_by_parent_probate_source(
        self,
        parent_probate_source_id: SourceID | str,
    ) -> list[EstateInventoryRecord]:
        """Return active estate inventories for a parent ProbateRecord SourceID."""
        return self._records_for_ids(
            self._by_parent_probate.get(str(parent_probate_source_id).strip(), set())
        )
