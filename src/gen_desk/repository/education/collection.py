"""Path: src/gen_desk/repository/education/collection.py

In-memory collection for Education archival source records.

Operational Role:
    Provides indexed in-memory collection management for AcademicCredentialRecord
    with editing, graveyard lifecycle, and SQLite/JSON synchronization.
"""

from __future__ import annotations

from collections import defaultdict
from typing import Any

from gen_desk.db.session import DatabaseSessionManager
from gen_desk.model.atom.id import IndividualID, LocationID, SourceID
from gen_desk.model.source.education.credential import AcademicCredentialRecord
from gen_desk.repository.collection import BaseSourceCollection
from gen_desk.repository.education.repository import AcademicCredentialRepository

__version__ = "1.0.1+build.1"

__all__ = [
    "AcademicCredentialCollection",
]


class AcademicCredentialCollection(
    BaseSourceCollection[AcademicCredentialRecord, AcademicCredentialRepository]
):
    """In-memory collection for AcademicCredentialRecord sources."""

    def __init__(
        self,
        repository: AcademicCredentialRepository | None = None,
    ) -> None:
        """Initialize AcademicCredentialCollection with subject and location buckets."""
        self._by_subject: dict[str, set[SourceID]] = defaultdict(set)
        self._by_location: dict[str, set[SourceID]] = defaultdict(set)
        super().__init__(repository=repository)

    def _create_default_repository(
        self,
        session_manager: DatabaseSessionManager | None = None,
    ) -> AcademicCredentialRepository:
        return AcademicCredentialRepository(session_manager=session_manager)

    def _deserialize_record(
        self,
        data: dict[str, Any],
    ) -> AcademicCredentialRecord:
        return AcademicCredentialRecord.from_dict(data)

    def _index_domain_fields(self, record: AcademicCredentialRecord) -> None:
        if record.subject_id is not None:
            self._by_subject[record.subject_id.value].add(record.source_id)
        if record.institution_location_id is not None:
            self._by_location[record.institution_location_id.value].add(record.source_id)

    def _unindex_domain_fields(self, record: AcademicCredentialRecord) -> None:
        if record.subject_id is not None:
            self._by_subject[record.subject_id.value].discard(record.source_id)
        if record.institution_location_id is not None:
            self._by_location[record.institution_location_id.value].discard(record.source_id)

    def find_by_subject(
        self,
        subject_id: IndividualID | str,
    ) -> list[AcademicCredentialRecord]:
        """Return active academic credentials for a subject IndividualID."""
        return self._records_for_ids(self._by_subject.get(str(subject_id).strip(), set()))

    def find_by_institution_location(
        self,
        location_id: LocationID | str,
    ) -> list[AcademicCredentialRecord]:
        """Return active academic credentials for an institution LocationID."""
        return self._records_for_ids(self._by_location.get(str(location_id).strip(), set()))
