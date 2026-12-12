"""Path: src/gen_desk/repository/other/collection.py

In-memory collection for Other Miscellaneous archival source records.

Operational Role:
    Provides indexed in-memory collection management for
    OtherMiscellaneousRecord with editing, graveyard lifecycle, and SQLite/JSON
    synchronization.
"""

from __future__ import annotations

from collections import defaultdict
from typing import Any

from gen_desk.db.session import DatabaseSessionManager
from gen_desk.model.atom.id import LocationID, SourceID
from gen_desk.model.source.other.miscellaneous import OtherMiscellaneousRecord
from gen_desk.repository.collection import BaseSourceCollection
from gen_desk.repository.other.repository import OtherMiscellaneousRepository

__version__ = "1.0.1+build.1"

__all__ = [
    "OtherMiscellaneousCollection",
]


class OtherMiscellaneousCollection(
    BaseSourceCollection[
        OtherMiscellaneousRecord,
        OtherMiscellaneousRepository,
    ]
):
    """In-memory collection for OtherMiscellaneousRecord sources."""

    def __init__(
        self,
        repository: OtherMiscellaneousRepository | None = None,
    ) -> None:
        """Initialize OtherMiscellaneousCollection with location buckets."""
        self._by_location: dict[str, set[SourceID]] = defaultdict(set)
        super().__init__(repository=repository)

    def _create_default_repository(
        self,
        session_manager: DatabaseSessionManager | None = None,
    ) -> OtherMiscellaneousRepository:
        return OtherMiscellaneousRepository(session_manager=session_manager)

    def _deserialize_record(
        self,
        data: dict[str, Any],
    ) -> OtherMiscellaneousRecord:
        return OtherMiscellaneousRecord.from_dict(data)

    def _index_domain_fields(self, record: OtherMiscellaneousRecord) -> None:
        if record.organization_location_id is not None:
            self._by_location[record.organization_location_id.value].add(record.source_id)

    def _unindex_domain_fields(self, record: OtherMiscellaneousRecord) -> None:
        if record.organization_location_id is not None:
            self._by_location[record.organization_location_id.value].discard(record.source_id)

    def find_by_organization_location(
        self,
        location_id: LocationID | str,
    ) -> list[OtherMiscellaneousRecord]:
        """Return active miscellaneous records for a LocationID."""
        return self._records_for_ids(self._by_location.get(str(location_id).strip(), set()))
